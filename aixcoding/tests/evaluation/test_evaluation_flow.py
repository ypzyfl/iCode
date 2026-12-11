# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Flow tests: startup delay, turn trigger, modal stack, re-login guidance and submit.

The login side uses the real ``LoginSession`` with an in-memory credential
backend and an ``httpx.MockTransport``: no network, and the handler sees the
exact requests the product would send. Behaviour anchoring (DEVELOPMENT.md §5):
the successful-turn anchor calls the real ``TurnFinalizer`` method.

Design: aixcoding/docs/batches/user-evaluation/design.md §方案概述
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from textual.app import App
from textual.screen import ModalScreen

import chrys.app.aixcoding.tui.evaluation.flow as flow_module
import chrys.app.aixcoding.tui.login_actions as login_actions
from chrys.app.aixcoding.tui.evaluation.dialog import DialogResult, EvaluationDialog
from chrys.app.aixcoding.tui.evaluation.flow import (
    STARTUP_DELAY_SECONDS,
    EvaluationFlow,
    gated,
    note_completed_turn,
    start_evaluation_flow,
)
from chrys.kernel.aixcoding.auth.crypto import MemoryBackend
from chrys.kernel.aixcoding.auth.session import LoginSession
from chrys.kernel.aixcoding.auth.types import Environment, StoredCredential
from chrys.orchestration.engine.run.finalizer import TurnFinalizer
from chrys.service.aixcoding.evaluation.client import EvaluationAnswers, SubmitOutcome
from chrys.service.aixcoding.evaluation.client import submit as real_submit
from chrys.service.aixcoding.evaluation.state import EvaluationState, read_state, write_state

DAY = 24 * 60 * 60
NOW = 1_800_000_000.0
EHR = "12345678"
TOKEN = "tok-1"
ANSWERS = EvaluationAnswers(9, 8, 60, "有帮助")
WIRE_FIELDS = {
    "satisfactionScore",
    "efficiencyScore",
    "hvEngagement",
    "evaluationComment",
    "channel",
    "deptId",
    "deptName",
    "ehr",
    "osName",
    "version",
    "name",
}


class _Modal(ModalScreen[None]):
    pass


class _Harness(App[None]):
    def __init__(self) -> None:
        super().__init__()
        self.notifications: list[tuple[str, str]] = []


class _FakeScreen:
    """What the flow needs from MainScreen: notify, refresh hook, the app."""

    def __init__(self, app: App[None]) -> None:
        self.app = app
        self.notifications: list[tuple[str, str]] = []
        self.refreshed = 0

    def notify(self, message: str, *, severity: str = "information", **_kwargs: Any) -> None:
        self.notifications.append((message, severity))

    def refresh_login_indicator(self, *, account: Any = None) -> None:
        self.refreshed += 1


class _Sleep:
    """Records every delay and returns at once (optionally idling a real tick)."""

    def __init__(self, tick: float = 0) -> None:
        self.delays: list[float] = []
        self._tick = tick

    async def __call__(self, delay: float) -> None:
        self.delays.append(delay)
        await asyncio.sleep(self._tick)


def _due_state(**overrides: float | int) -> EvaluationState:
    return EvaluationState(**{"first_check_at": NOW - DAY, "suppress_until": 0, "completed_turns": 5, **overrides})


def _flow(tmp_path: Path, app: App[None], state: EvaluationState | None = None, tick: float = 0) -> EvaluationFlow:
    if state is not None:
        write_state(tmp_path, state)
    screen = _FakeScreen(app)
    return EvaluationFlow(
        app,
        screen,
        config_dir=tmp_path,
        sleep=_Sleep(tick),
        clock=lambda: NOW,  # type: ignore[arg-type]
    )


async def _until(predicate: Callable[[], bool], timeout: float = 3.0) -> None:
    for _ in range(int(timeout / 0.01)):
        if predicate():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("condition not reached in time")


def _ungate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(flow_module, "gated", lambda: False)


# -- startup and turn triggers ---------------------------------------------------


async def test_startup_check_waits_eight_seconds_then_checks_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ungate(monkeypatch)
    app = _Harness()
    async with app.run_test():
        flow = _flow(tmp_path, app)
        calls: list[int] = []
        checked = asyncio.Event()

        async def maybe_show() -> None:
            calls.append(1)
            checked.set()

        monkeypatch.setattr(flow, "maybe_show", maybe_show)
        task = asyncio.create_task(flow.run())
        await asyncio.wait_for(checked.wait(), 3)
        await asyncio.sleep(0.05)
        assert flow._sleep.delays == [STARTUP_DELAY_SECONDS] == [8.0]  # type: ignore[attr-defined]
        assert len(calls) == 1
        task.cancel()


async def test_completed_turn_triggers_a_check(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _ungate(monkeypatch)
    monkeypatch.setattr(flow_module, "get_platform", lambda: SimpleNamespace(config_dir=tmp_path))
    app = _Harness()
    async with app.run_test():
        flow = _flow(tmp_path, app)
        calls = 0
        checked = asyncio.Event()

        async def maybe_show() -> None:
            nonlocal calls
            calls += 1
            checked.set()

        monkeypatch.setattr(flow, "maybe_show", maybe_show)
        task = asyncio.create_task(flow.run())
        await asyncio.wait_for(checked.wait(), 3)
        checked.clear()

        note_completed_turn()
        await asyncio.wait_for(checked.wait(), 3)
        assert calls == 2
        assert read_state(tmp_path).completed_turns == 1
        task.cancel()


async def test_startup_check_sees_turns_finished_during_the_delay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A turn that completes inside the 8-second startup delay is not lost."""
    _ungate(monkeypatch)
    app = _Harness()
    async with app.run_test():
        flow = _flow(tmp_path, app, _due_state(completed_turns=4))
        monkeypatch.setattr(flow_module, "get_platform", lambda: SimpleNamespace(config_dir=tmp_path))
        monkeypatch.setattr(flow_module, "_logged_in", lambda: True)
        shown: list[object] = []

        async def show_dialog() -> None:
            shown.append(object())

        monkeypatch.setattr(flow, "_show_dialog", show_dialog)
        monkeypatch.setattr(flow, "_sleep", _Sleep(tick=0.05))
        task = asyncio.create_task(flow.run())
        await asyncio.sleep(0.02)
        note_completed_turn()
        await _until(lambda: bool(shown))
        assert read_state(tmp_path).completed_turns == 5
        task.cancel()


def test_interrupted_turn_is_not_counted() -> None:
    """Anchor U1: the real finalizer runs the callback only for a non-failed turn."""
    finalizer = TurnFinalizer.__new__(TurnFinalizer)
    calls: list[int] = []
    finalizer._on_successful_turn = lambda: calls.append(1)  # type: ignore[attr-defined]
    assert finalizer._run_success_callback(failed=True) is True  # type: ignore[arg-type]
    assert calls == []
    assert finalizer._run_success_callback(failed=False) is True  # type: ignore[arg-type]
    assert calls == [1]


# -- popup conditions ------------------------------------------------------------


async def test_no_check_while_dialog_shown(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(flow_module, "_logged_in", lambda: True)
    app = _Harness()
    async with app.run_test():
        flow = _flow(tmp_path, app, _due_state())
        flow._showing = True
        await flow.maybe_show()
        assert not any(isinstance(screen, ModalScreen) for screen in app.screen_stack)
        assert read_state(tmp_path).suppress_until == 0


async def test_check_pops_the_dialog_and_arms_suppression(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(flow_module, "_logged_in", lambda: True)
    app = _Harness()
    async with app.run_test():
        flow = _flow(tmp_path, app, _due_state())
        shown = asyncio.Event()
        closed: list[DialogResult] = []

        async def show_dialog() -> None:
            shown.set()

        monkeypatch.setattr(flow, "_show_dialog", show_dialog)
        await flow.maybe_show()
        assert shown.is_set()
        assert read_state(tmp_path).suppress_until == NOW + 3 * DAY
        assert closed == []


async def test_shows_on_top_of_other_modals_without_waiting(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Highest z-order (design §弹出条件): another modal on the stack neither delays
    nor blocks the popup, and is intact underneath once the popup closes."""
    monkeypatch.setattr(flow_module, "_logged_in", lambda: True)
    app = _Harness()
    async with app.run_test() as pilot:
        flow = _flow(tmp_path, app, _due_state())
        other = _Modal()
        await app.push_screen(other)
        check = asyncio.create_task(flow.maybe_show())
        await pilot.pause()
        await pilot.pause()
        assert [type(screen).__name__ for screen in app.screen_stack] == ["Screen", "_Modal", "EvaluationDialog"]
        assert isinstance(app.screen, EvaluationDialog)
        assert flow._showing is True
        assert read_state(tmp_path).suppress_until == NOW + 3 * DAY

        await pilot.press("escape")
        await asyncio.wait_for(check, 3)
        assert app.screen_stack[-1] is other
        assert flow._showing is False


# -- dismissal and re-login ------------------------------------------------------


class _ImmediateDialog(ModalScreen[DialogResult]):
    """Stands in for EvaluationDialog: reports ``result`` as soon as it is mounted."""

    result: DialogResult = DialogResult(dont_remind=False, submitted=False, unauthorized=False)

    def __init__(self, submit: Any, on_closed: Callable[[DialogResult], None]) -> None:
        super().__init__()
        self._on_closed = on_closed

    def on_mount(self) -> None:
        self._on_closed(type(self).result)
        self.dismiss()


async def test_unauthorized_closes_and_opens_login(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    app = _Harness()
    async with app.run_test():
        flow = _flow(tmp_path, app, _due_state())
        _ImmediateDialog.result = DialogResult(dont_remind=False, submitted=False, unauthorized=True)
        monkeypatch.setattr(flow_module, "EvaluationDialog", _ImmediateDialog)
        prompted: list[object] = []
        monkeypatch.setattr(login_actions, "open_login_dialog", prompted.append)
        await flow._show_dialog()
        assert flow._screen.notifications == [("登录已失效，请重新登录。", "warning")]
        assert prompted == [flow._screen]
        # No checkbox, no success: the 3-day suppression from display time stays.
        assert read_state(tmp_path).suppress_until == 0


async def test_close_with_dont_remind_records_fourteen_days(tmp_path: Path) -> None:
    app = _Harness()
    async with app.run_test():
        flow = _flow(tmp_path, app, _due_state(suppress_until=NOW + 3 * DAY))
        _ImmediateDialog.result = DialogResult(dont_remind=True, submitted=False, unauthorized=False)
        monkeypatch = pytest.MonkeyPatch()
        monkeypatch.setattr(flow_module, "EvaluationDialog", _ImmediateDialog)
        try:
            await flow._show_dialog()
        finally:
            monkeypatch.undo()
        assert read_state(tmp_path).suppress_until == NOW + 14 * DAY


async def test_flow_errors_are_silent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    app = _Harness()
    async with app.run_test():
        flow = _flow(tmp_path, app, _due_state())

        def boom(**_kwargs: Any) -> bool:
            raise RuntimeError("state unavailable")

        monkeypatch.setattr(flow_module, "check_popup", boom)
        await flow.maybe_show()  # no raise, no dialog

        monkeypatch.setattr(flow_module, "check_popup", lambda *_a, **_k: True)

        async def show_dialog() -> None:
            raise RuntimeError("dialog failed")

        monkeypatch.setattr(flow, "_show_dialog", show_dialog)
        await flow.maybe_show()
        assert flow._showing is False


@pytest.mark.parametrize(
    ("variable", "value"),
    [("PYTEST_CURRENT_TEST", "x"), ("CI", "1")],
)
def test_gated_environments(monkeypatch: pytest.MonkeyPatch, variable: str, value: str) -> None:
    monkeypatch.setenv("CI", "")
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setattr(flow_module, "_running_under_web_driver", lambda: False)
    assert gated() is False
    monkeypatch.setenv(variable, value)
    assert gated() is True


def test_gated_under_web_driver(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CI", "")
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setattr(flow_module, "_running_under_web_driver", lambda: True)
    assert gated() is True


async def test_start_evaluation_flow_returns_a_background_task(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _ungate(monkeypatch)
    monkeypatch.setattr(flow_module, "get_platform", lambda: SimpleNamespace(config_dir=tmp_path))
    app = _Harness()
    async with app.run_test():
        task = start_evaluation_flow(app, _FakeScreen(app))  # type: ignore[arg-type]
        assert isinstance(task, asyncio.Task)
        await asyncio.sleep(0)
        assert flow_module._active is not None
        task.cancel()


# -- submit answers through the real login session --------------------------------


def _session(tmp_path: Path, handler: Any) -> LoginSession:
    return LoginSession(
        environment=Environment.PROD,
        endpoints=("http://auth/api/v1", "http://data/api/v1"),
        config_dir=tmp_path,
        backend=MemoryBackend(),
        http=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        delegated=None,
    )


def _login(session: LoginSession) -> None:
    session.store.store(
        session.environment,
        StoredCredential.issued_now(environment_id="prod", user_id=EHR, token=TOKEN, ehr=EHR),
    )


def _logged_in_session(monkeypatch: pytest.MonkeyPatch, session: LoginSession, evaluation: Any) -> list[httpx.Request]:
    """Point the flow at ``session`` and route its evaluation POST to ``evaluation``."""
    import chrys.kernel.aixcoding.auth as auth

    monkeypatch.setattr(auth, "get_login_session", lambda: session)
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return evaluation(request)

    async def submit(token: str, payload: dict[str, Any]) -> SubmitOutcome:
        return await real_submit(token, payload, url="http://data/csas/web/evaluation/add", http=_client(handler))

    monkeypatch.setattr(flow_module, "submit", submit)
    return seen


def _client(handler: Any) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def _user_info(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"data": {"ehr": EHR, "name": "张三", "deptId": "D-1", "deptName": "示例部门"}})


def _offline(_request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("intranet unreachable")


async def test_submit_without_credential_is_unauthorized_without_requests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = _session(tmp_path, _offline)
    seen = _logged_in_session(monkeypatch, session, lambda _r: httpx.Response(200))
    flow = _flow(tmp_path, _Harness())
    assert await flow.submit_answers(ANSWERS) is SubmitOutcome.UNAUTHORIZED
    assert seen == []


async def test_submit_with_rejected_credential_is_unauthorized(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    session = _session(
        tmp_path, lambda _r: httpx.Response(200, json={"message": "用户不存在", "code": 400, "data": None})
    )
    _login(session)
    rejected: list[int] = []
    session.on_credential_rejected = lambda: rejected.append(1)
    seen = _logged_in_session(monkeypatch, session, lambda _r: httpx.Response(200))
    flow = _flow(tmp_path, _Harness())
    assert await flow.submit_answers(ANSWERS) is SubmitOutcome.UNAUTHORIZED
    assert session.stored_token is None
    assert rejected == [1]
    assert seen == []


async def test_submit_offline_is_failure_and_keeps_the_credential(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = _session(tmp_path, _offline)
    _login(session)
    seen = _logged_in_session(monkeypatch, session, lambda _r: httpx.Response(200))
    flow = _flow(tmp_path, _Harness())
    assert await flow.submit_answers(ANSWERS) is SubmitOutcome.FAILED
    assert session.stored_token == TOKEN
    assert seen == []


async def test_submit_success_posts_eleven_fields_and_suppresses_fourteen_days(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = _session(tmp_path, _user_info)
    _login(session)
    seen = _logged_in_session(monkeypatch, session, lambda _r: httpx.Response(200, json={"success": True, "code": 200}))
    flow = _flow(tmp_path, app=_Harness())
    assert await flow.submit_answers(ANSWERS) is SubmitOutcome.SUCCESS
    (request,) = seen
    assert request.headers["token"] == TOKEN
    body = json.loads(request.content)
    assert set(body) == WIRE_FIELDS
    assert (body["ehr"], body["name"], body["deptId"], body["deptName"]) == (EHR, "张三", "D-1", "示例部门")
    assert (body["satisfactionScore"], body["efficiencyScore"], body["hvEngagement"]) == (9, 8, 60)
    assert body["channel"] == "cli"
    assert read_state(tmp_path).suppress_until == NOW + 14 * DAY
