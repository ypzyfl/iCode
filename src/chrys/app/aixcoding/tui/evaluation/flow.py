# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Startup and turn orchestration for the user-evaluation popup.

One asyncio task started once the main screen is pushed. It checks the popup
conditions 8 seconds after startup (one check per launch) and again after every
normally completed turn. Everything is fail-safe: any problem ends the check
silently and the TUI behaves exactly as it would without the feature.

The upstream wiring is two lines in ``app/tui/app.py`` (design R2):
``start_evaluation_flow`` next to the update flow, and
:func:`note_completed_turn` inside the successful-turn callback.

Design: aixcoding/docs/batches/user-evaluation/design.md
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import time
from pathlib import Path
from typing import TYPE_CHECKING

from chrys.foundation.platform import get_platform
from chrys.service.aixcoding.evaluation import (
    EvaluationAnswers,
    SubmitOutcome,
    build_payload,
    check_popup,
    mark_popup_closed,
    mark_submitted,
    submit,
)
from chrys.service.aixcoding.evaluation import note_completed_turn as record_completed_turn

from .dialog import DialogResult, EvaluationDialog

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from chrys.app.tui.app import ChrysApp
    from chrys.app.tui.screens.main.screen import MainScreen

# AIxCoding logging (DEVELOPMENT.md §9): technical trace rides the detail
# volume only. The popup itself is not a user-facing *event* to record; the
# submit outcome is logged where it is decided (service client).
_detail_log = logging.getLogger("aixcoding.detail.evaluation")
_DETAIL_LEVEL = 5  # mirrors diagnostics.logging_support (session.py precedent)

STARTUP_DELAY_SECONDS = 8.0
#: The popup shows on top of any other modal (update prompt, agent load) the
#: moment its conditions are met; it never queues behind another dialog
#: (design §弹出条件: highest z-order, decided by the owner on review F2).

_RELOGIN_NOTICE = "登录已失效，请重新登录。"

_active: EvaluationFlow | None = None


def _running_in_ci() -> bool:
    return os.environ.get("CI", "").strip().lower() not in {"", "0", "false", "no"}


def _running_under_pytest() -> bool:
    """True under pytest -- the wiring must not fire real requests from TUI tests."""
    return bool(os.environ.get("PYTEST_CURRENT_TEST"))


def _running_under_web_driver() -> bool:
    from chrys.app.tui.terminal.title import running_under_textual_web_driver

    return running_under_textual_web_driver()


def gated() -> bool:
    """The environments where the flow must not run (design §不弹出的运行环境)."""
    return _running_under_pytest() or _running_in_ci() or _running_under_web_driver()


def note_completed_turn() -> None:
    """Upstream hook: count one normally completed turn and wake the running flow.

    The count deliberately ignores gated(): turns completed before the flow
    starts, or under pytest/CI/web-driver where the flow is gated off, are
    still tallied. Never raises.
    """
    try:
        record_completed_turn(get_platform().config_dir)
    except Exception:
        _detail_log.log(_DETAIL_LEVEL, "记录回答轮次失败。", exc_info=True)
    flow = _active
    if flow is not None:
        flow.wake()


def start_evaluation_flow(app: ChrysApp, screen: MainScreen) -> asyncio.Task[None]:
    """Wire the flow as one background task; the task itself never raises."""
    flow = EvaluationFlow(app, screen)
    return asyncio.create_task(flow.run(), name="aixcoding-evaluation")


def _logged_in() -> bool:
    """Whether a login credential is available locally (no network I/O)."""
    try:
        from chrys.kernel.aixcoding.auth import get_login_session

        return bool(get_login_session().stored_token)
    except Exception:
        _detail_log.log(_DETAIL_LEVEL, "读取登录状态失败。", exc_info=True)
        return False


class EvaluationFlow:
    """The popup orchestration; one instance per TUI process."""

    def __init__(
        self,
        app: ChrysApp,
        screen: MainScreen,
        *,
        config_dir: Path | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._app = app
        self._screen = screen
        self._config_dir = config_dir if config_dir is not None else get_platform().config_dir
        self._sleep = sleep
        self._clock = clock
        self._showing = False
        self._wake = asyncio.Event()
        self._loop: asyncio.AbstractEventLoop | None = None

    def wake(self) -> None:
        """Ask the flow for a fresh condition check (safe from any thread).

        Before ``run`` starts there is nothing to wake: the turn is already
        tallied on disk and the startup check will see it.
        """
        if self._loop is not None:
            with contextlib.suppress(RuntimeError):  # the loop closed while exiting
                self._loop.call_soon_threadsafe(self._wake.set)

    async def run(self) -> None:
        """Startup delay, one check, then one check per completed turn; never raises."""
        global _active
        if gated():
            return
        _active = self
        self._loop = asyncio.get_running_loop()
        try:
            await self._sleep(STARTUP_DELAY_SECONDS)
            self._wake.clear()
            await self.maybe_show()
            while True:
                await self._wake.wait()
                self._wake.clear()
                await self.maybe_show()
        except asyncio.CancelledError:
            raise
        except Exception:
            _detail_log.log(_DETAIL_LEVEL, "用户评价流程失败。", exc_info=True)
        finally:
            if _active is self:
                _active = None
            self._loop = None

    async def maybe_show(self) -> None:
        """Check the conditions and show the dialog when they are met; never raises."""
        try:
            due = check_popup(
                self._config_dir,
                logged_in=_logged_in(),
                showing=self._showing,
                now=self._clock(),
            )
        except Exception:
            _detail_log.log(_DETAIL_LEVEL, "用户评价弹出条件判断失败。", exc_info=True)
            return
        if not due:
            return
        self._showing = True
        try:
            await self._show_dialog()
        except asyncio.CancelledError:
            raise
        except Exception:
            _detail_log.log(_DETAIL_LEVEL, "显示用户评价弹窗失败。", exc_info=True)
        finally:
            self._showing = False

    async def _show_dialog(self) -> None:
        loop = asyncio.get_running_loop()
        closed: asyncio.Future[DialogResult] = loop.create_future()

        def deliver(result: DialogResult) -> None:
            if not closed.done():
                closed.set_result(result)

        self._app.push_screen(EvaluationDialog(self.submit_answers, deliver))
        result = await closed
        with contextlib.suppress(Exception):
            mark_popup_closed(self._config_dir, dont_remind=result.dont_remind, now=self._clock())
        if result.unauthorized:
            self._guide_relogin()

    async def submit_answers(self, answers: EvaluationAnswers) -> SubmitOutcome:
        """Verify the login (and fetch name/department), then post the answers."""
        from chrys import __version__
        from chrys.kernel.aixcoding.auth import get_login_session

        session = get_login_session()
        token = session.stored_token
        if not token:
            return SubmitOutcome.UNAUTHORIZED
        account = await session.verify_live_credential()
        if account is None:
            # A rejected credential is cleared by the verify; one still present
            # means the server could not be reached.
            return SubmitOutcome.FAILED if session.stored_token else SubmitOutcome.UNAUTHORIZED
        outcome = await submit(token, build_payload(answers, account=account, version=__version__))
        if outcome is SubmitOutcome.SUCCESS:
            mark_submitted(self._config_dir, now=self._clock())
        return outcome

    def _guide_relogin(self) -> None:
        with contextlib.suppress(Exception):
            self._screen.notify(_RELOGIN_NOTICE, severity="warning")
            from chrys.app.aixcoding.tui.login_actions import open_login_dialog

            open_login_dialog(self._screen)
