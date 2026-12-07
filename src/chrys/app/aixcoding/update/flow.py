# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Startup orchestration for the internal update flow (design §3.5, revisions 21/32).

One asyncio task started next to the upstream update check once the main
screen is pushed.  Order: the gate (settings/CI/serve/pytest/source — the
same exemptions the upstream check grants), a FRESH check on every start
(the 24h interval gate is retired — owner decision, revision 21), the one
display decision (a candidate equal to the running version, or one the user
already skipped, shows nothing — revisions 9/32), the confirm dialog, and
on "update now" the single install path: download the manifest's
``artifact.url`` package to ``<config_dir>/updates/<version>/`` (reused when
the same version is already on disk and verifies), then the confirm-only
ready dialog, then the detached wrapper.  Everything is fail-safe: any
problem ends the task silently and the TUI starts exactly as it would
without it.  A failed install no longer gates anything (revision 32: the D2
failure tally and the skip-today marker are retired); download failures
notify and stop, and the next start simply checks again.

Design: aixcoding/docs/batches/auto-update/design.md
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import threading
import time
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import httpx

from chrys import __version__
from chrys.app.install_flavor import InstallFlavor, detect_install_flavor
from chrys.app.tui.terminal.title import running_under_textual_web_driver
from chrys.foundation.platform import get_platform
from chrys.service.aixcoding.update import (
    AppUpdate,
    check_for_update,
    read_state,
    write_state,
)
from chrys.service.aixcoding.update.state import mark_skipped

from .dialog import CONFIRM, SKIP, UpdateConfirmDialog, UpdateReadyDialog
from .runner import start_update_and_exit

if TYPE_CHECKING:
    from collections.abc import Callable

    from chrys.app.tui.app import ChrysApp
    from chrys.app.tui.screens.main.screen import MainScreen

# AIxCoding logging (batches/logging-coverage): the update domain rides the
# aixcoding tree (ADR-0017, DEVELOPMENT.md §9) -- user decisions (confirm /
# skip) are user-facing INFO on the main channel, technical trace is detail.
_log = logging.getLogger("aixcoding.update")
_detail_log = logging.getLogger("aixcoding.detail.update")
_DETAIL_LEVEL = 5  # mirrors diagnostics.logging_support (session.py precedent)

#: Startup-modal wait budgets (revision 13): how long phase 1 waits for the
#: agent-load dialog to appear, and how long phase 2 waits for every modal
#: to clear.  Constants (not magic literals) so tests can shrink them.
STARTUP_MODAL_GRACE_SECONDS = 5.0
STARTUP_MODAL_TIMEOUT_SECONDS = 600.0
_POLL_SECONDS = 0.25

#: Download client budgets: connect fast, but give each body chunk room —
#: the package is tens of MB over an intranet link.  There is no total
#: ceiling: a stalled download leaves the flow waiting (no dialog, the TUI
#: keeps working) on a daemon thread that is simply abandoned at exit.
_DOWNLOAD_CONNECT_TIMEOUT = 15.0
_DOWNLOAD_READ_TIMEOUT = 60.0

_LAUNCH_FAILED_NOTICE = "自动更新未能启动，请稍后重试或手动更新。"
_DOWNLOAD_START_NOTICE = "正在下载新版本 v{version}…"
_DOWNLOAD_FAILED_NOTICE = "新版本下载失败，本次不更新，将在下次启动时重试。"
_NO_PACKAGE_NOTICE = "暂时无法获取更新包，本次不更新，将在下次启动时重试。"

UPDATES_DIR_NAME = "updates"
_PACKAGE_META_NAME = "package.json"


def start_internal_update_flow(app: ChrysApp, screen: MainScreen) -> asyncio.Task[None]:
    """Wire the flow as one background task; the task itself never raises."""
    return asyncio.create_task(_run_flow(app, screen))


def _running_in_ci() -> bool:
    return os.environ.get("CI", "").strip().lower() not in {"", "0", "false", "no"}


def _running_under_pytest() -> bool:
    """True under pytest — the wiring must not fire real requests from the upstream TUI tests.

    A function of its own (not an inline env read) so tests can turn the guard
    off and drive the flow's logic: pytest re-sets ``PYTEST_CURRENT_TEST``
    between the fixture and the call phase, so a fixture-time ``delenv`` is
    undone before the test body runs.
    """
    return bool(os.environ.get("PYTEST_CURRENT_TEST"))


def _forced_for_local_smoke() -> bool:
    """Manual-smoke escape hatch: run the flow from a dev checkout anyway.

    ``AIXCODING_UPDATE_FORCE=1`` overrides only the SOURCE-flavour gate (the
    other exemptions — settings off, CI, serve, pytest — still hold), so the
    dialog chain can be driven by hand against the update mock from a repo
    checkout (design §3.5, revision 7).
    """
    return os.environ.get("AIXCODING_UPDATE_FORCE", "").strip().lower() not in {"", "0", "false", "no"}


def _gated(app: ChrysApp) -> bool:
    """The exemptions the upstream check grants, plus the pytest guard (design §3.5)."""
    if _running_under_pytest():
        # The C140 guard install uses the same marker to stay offline in tests.
        return True
    if _running_in_ci():
        return True
    if running_under_textual_web_driver():
        return True
    if detect_install_flavor() is InstallFlavor.SOURCE and not _forced_for_local_smoke():
        return True
    try:
        return not app.settings_handle.settings.update_check
    except Exception:
        # A settings read that cannot happen means the flow cannot be trusted
        # to respect its switch — stay quiet rather than guess.
        return True


def _notify(app: ChrysApp, message: str) -> None:
    with contextlib.suppress(Exception):
        app.notify(message, timeout=10)


def _should_ask(state) -> bool:
    """The one display rule, shared by a fresh answer and the cached fallback.

    "Remind next time" answers every start again: while a newer candidate
    exists and was not skipped, the dialog shows on each launch — the old
    once-per-calendar-day suppression is gone (owner decision, 2026-11-11).
    A candidate equal to the running version (a stale or dirty server answer)
    is not a candidate either, so it never reaches the dialog.

    ``force_upgrade`` outranks the user's skip (owner correction, 2026-12-07):
    a version the server now marks mandatory is offered even when it was
    skipped while still optional — otherwise exactly the users who must move
    would never see it again.  The forced dialog has no skip, so the earlier
    skip cannot re-arm itself.
    """
    if not state.latest or state.latest == __version__:
        return False
    if state.force_upgrade:
        return True
    return state.latest != state.skipped_version


async def _wait_for_startup_window(app: ChrysApp) -> None:
    """Hold the dialog until the startup modal window has passed (revision 13).

    The agent-load dialog (engine/tools build progress) is pushed right
    after the main screen — possibly *after* this flow starts — and eats
    every key while it is top, which reads as "Tab does not switch" on the
    update dialog.  Phase 1 waits briefly for it to appear (a fast build
    may never show one); phase 2 waits until no modal is on the stack at
    all.  Bounded both ways: a stuck build means no update dialog, never a
    broken one.
    """
    from chrys.app.tui.screens.dialogs.agent_load import AgentLoadDialog

    def _has_startup_modal() -> bool:
        with contextlib.suppress(Exception):
            return any(isinstance(screen, AgentLoadDialog) for screen in app.screen_stack)
        return False

    def _stack_clean() -> bool:
        with contextlib.suppress(Exception):
            return not any(screen.is_modal for screen in app.screen_stack)
        return False

    for _ in range(round(STARTUP_MODAL_GRACE_SECONDS / _POLL_SECONDS)):
        if _has_startup_modal():
            break
        await asyncio.sleep(_POLL_SECONDS)
    for _ in range(round(STARTUP_MODAL_TIMEOUT_SECONDS / _POLL_SECONDS)):
        if _stack_clean():
            return
        await asyncio.sleep(_POLL_SECONDS)


def _deliver_factory(loop: asyncio.AbstractEventLoop) -> tuple[Callable[[str], None], asyncio.Future[str]]:
    """A one-shot dialog answer deliverer bound to ``loop`` (flow's dialog plumbing)."""
    answered: asyncio.Future[str] = loop.create_future()

    def deliver(answer: str) -> None:
        if not answered.done():
            answered.set_result(answer)

    return deliver, answered


async def _ask_confirm(app: ChrysApp, update: AppUpdate) -> str | None:
    """The 3-button confirm dialog, shown when the update warrants it.

    ``None`` when the version is not a real candidate (current or empty);
    the startup-modal wait runs inside so tests stubbing this helper skip
    the TUI entirely.
    """
    if not update.version or update.version == __version__:
        return None
    await _wait_for_startup_window(app)
    deliver, answered = _deliver_factory(asyncio.get_running_loop())
    app.push_screen(UpdateConfirmDialog(update, deliver))
    return await answered


async def _ask_ready(app: ChrysApp, update: AppUpdate) -> str | None:
    """The package-is-ready dialog: confirm only (design revision 21)."""
    await _wait_for_startup_window(app)
    deliver, answered = _deliver_factory(asyncio.get_running_loop())
    app.push_screen(UpdateReadyDialog(update, deliver))
    return await answered


async def _run_flow(app: ChrysApp, screen: MainScreen) -> None:
    try:
        await _flow(app, screen)
    except asyncio.CancelledError:
        raise
    except Exception:
        _detail_log.log(_DETAIL_LEVEL, "自动更新流程失败。", exc_info=True)


async def _flow(app: ChrysApp, screen: MainScreen) -> None:
    if _gated(app):
        return
    config_dir = get_platform().config_dir

    # A fresh check on EVERY start (revision 21: the 24h interval gate is
    # retired) and no failure gate at all (revision 32: a failed install no
    # longer stops the next start from asking the server again).
    state = read_state(config_dir)
    found = await _fetch_in_background()
    if found is not None:
        state = replace(state, checked_at=time.time(), latest=found.version, force_upgrade=found.force_upgrade)
        write_state(config_dir, state)

    # One display decision for both paths (revisions 9/32): the answer -- fresh
    # or cached -- is compared against the running version and the version the
    # user skipped; only a real, un-skipped candidate reaches the dialog.
    if not _should_ask(state):
        _detail_log.log(
            _DETAIL_LEVEL,
            "无候选版本需提醒（最新 %r，当前 %r，已跳过 %r）。",
            state.latest,
            __version__,
            state.skipped_version,
        )
        return
    update = (
        found
        if found is not None
        else AppUpdate(version=state.latest, download_url="", force_upgrade=state.force_upgrade)
    )
    _log.info("发现新版本 %s（当前 %s），等待确认。", update.version, __version__)
    _detail_log.log(_DETAIL_LEVEL, "候选版本 %r（force_upgrade=%s），弹确认框。", update.version, update.force_upgrade)

    answer = await _ask_confirm(app, update)
    if answer != CONFIRM:
        # LATER needs no record: the dialog shows again on the next start
        # (revision 9).  SKIP persists the version.
        if answer == SKIP:
            state = mark_skipped(config_dir, state, update.version, now=time.time())
            _log.info("已跳过版本 %s，不再提醒。", update.version)
            _detail_log.log(_DETAIL_LEVEL, "已跳过版本 %s，不再提醒。", update.version)
        return

    package_path = await _confirm_update(app, config_dir, update)
    if package_path is None:
        return

    suffix = f"（新版本 {update.version}）"
    _log.info("已确认自动更新%s，程序即将退出并安装新版本。", suffix)
    _detail_log.log(_DETAIL_LEVEL, "已确认自动更新%s，程序即将退出并安装新版本。", suffix)
    _start_update(app, screen, config_dir, package_path, update.version)


async def _confirm_update(app: ChrysApp, config_dir, update: AppUpdate) -> Path | None:
    """Get the package on disk, then show the ready dialog; None stops the flow.

    The single install path (design revision 21): a same-version package
    already downloaded is reused; otherwise the manifest URL is downloaded
    now.  Download failures notify and stop — no dialog, and the next start
    simply retries (revision 32 retired the failure tally that used to count
    them).  There is no content-verification step: the frozen contract's
    ``artifact`` carries no digest (design revision 24).
    """
    package_path = _find_ready_package(config_dir, update)
    if package_path is None:
        if not update.download_url:
            # The cached-verdict fallback carries no URL (the fresh check had
            # failed, usually offline): say so instead of ending silently
            # (peer review N1) — the user just clicked 立即更新.
            _notify(app, _NO_PACKAGE_NOTICE)
            _detail_log.log(_DETAIL_LEVEL, "无下载地址且无可用本地包，跳过更新。")
            return None
        _notify(app, _DOWNLOAD_START_NOTICE.format(version=update.version))
        package_path = await _download_in_background(config_dir, update)
        if package_path is None:
            _notify(app, _DOWNLOAD_FAILED_NOTICE)
            return None
        _write_package_meta(config_dir, update, package_path)
    answer = await _ask_ready(app, update)
    return package_path if answer == CONFIRM else None


def _updates_root(config_dir) -> Path:
    return Path(config_dir) / UPDATES_DIR_NAME


def _package_dir(config_dir, version: str) -> Path:
    return _updates_root(config_dir) / version


def _safe_url_basename(url: str) -> str:
    """The URL's file name, sanitized; a nameless URL degrades to a fixed name.

    ``package.json`` is reserved out of the way too (peer review N2): it is
    this directory's metadata file, and a package written under that name
    would be overwritten by ``_write_package_meta`` and then handed to the
    wrapper's extractor as JSON.
    """
    name = Path(urlsplit(url).path).name.strip()
    if not name or name in {".", "..", _PACKAGE_META_NAME} or "/" in name or "\\" in name:
        return "aixcoding-update-package"
    return name


def _find_ready_package(config_dir, update: AppUpdate) -> Path | None:
    """A downloaded package for THIS version that is still on disk; None otherwise.

    Reuse requires the metadata written after the last successful download
    (same version) and the package file itself (``is_file()`` — a vanished or
    truncated-to-nothing file is simply re-downloaded).  There is no digest to
    re-check: the contract's ``artifact`` carries none (design revision 24).
    """
    directory = _package_dir(config_dir, update.version)
    try:
        meta = json.loads((directory / _PACKAGE_META_NAME).read_text(encoding="utf-8"))
        if not isinstance(meta, dict) or meta.get("version") != update.version:
            return None
        name = meta.get("package")
        if not isinstance(name, str) or not name or "/" in name or "\\" in name:
            return None
        package_path = directory / name
        if not package_path.is_file():
            return None
        return package_path
    except OSError, ValueError:
        return None


def _write_package_meta(config_dir, update: AppUpdate, package_path: Path) -> None:
    """Stamp the download as complete (the reuse marker for the next start)."""
    payload = json.dumps(
        {
            "version": update.version,
            "package": package_path.name,
            "url": update.download_url,
            "downloaded_at": time.time(),
        },
        ensure_ascii=False,
    )
    try:
        _package_dir(config_dir, update.version).mkdir(parents=True, exist_ok=True)
        (_package_dir(config_dir, update.version) / _PACKAGE_META_NAME).write_text(payload + "\n", encoding="utf-8")
    except OSError:
        _detail_log.log(_DETAIL_LEVEL, "无法写入更新包元数据。", exc_info=True)


def _download_package(url: str, directory: Path) -> Path | None:
    """Stream the package to ``<directory>/<url basename>``; None on any failure.

    Runs on a daemon thread (upstream's ``_fetch_in_background`` pattern —
    a hanging connection cannot be cancelled, so the thread is simply left
    behind at exit).  The body lands in a ``.part`` sibling and is renamed
    only on completion, so a killed download never leaves a usable package.
    ``trust_env=False`` like every aixcoding client: the intranet endpoint
    is reached directly, untouched by local proxy variables.
    """
    name = _safe_url_basename(url)
    target = directory / name
    partial = directory / f"{name}.part"
    try:
        directory.mkdir(parents=True, exist_ok=True)
        timeout = httpx.Timeout(
            _DOWNLOAD_CONNECT_TIMEOUT,
            read=_DOWNLOAD_READ_TIMEOUT,
            write=_DOWNLOAD_READ_TIMEOUT,
            pool=_DOWNLOAD_CONNECT_TIMEOUT,
        )
        with (
            httpx.Client(timeout=timeout, trust_env=False, follow_redirects=True) as client,
            client.stream("GET", url) as response,
        ):
            response.raise_for_status()
            with partial.open("wb") as sink:
                for chunk in response.iter_bytes():
                    sink.write(chunk)
        partial.replace(target)
        return target
    except Exception:
        _detail_log.log(_DETAIL_LEVEL, "新版本下载失败：%s", url, exc_info=True)
        with contextlib.suppress(OSError):
            partial.unlink(missing_ok=True)
        return None


async def _download_in_background(config_dir, update: AppUpdate) -> Path | None:
    """``_download_package`` on a daemon thread of its own; the flow awaits the result."""
    loop = asyncio.get_running_loop()
    answer: asyncio.Future[Path | None] = loop.create_future()

    def deliver(result: Path | None) -> None:
        if not answer.done():
            answer.set_result(result)

    def work() -> None:
        result = _download_package(update.download_url, _package_dir(config_dir, update.version))
        with contextlib.suppress(RuntimeError):  # the loop closed while the download ran
            loop.call_soon_threadsafe(deliver, result)

    threading.Thread(target=work, name="aixcoding-update-download", daemon=True).start()
    return await answer


def _start_update(
    app: ChrysApp,
    screen: MainScreen,
    config_dir,
    package_path: Path,
    version: str,
) -> None:
    session_id = (screen.chat_session_id or "").strip() or None
    if not start_update_and_exit(
        session_id,
        config_dir,
        app.exit,
        package_path=package_path,
        version=version,
    ):
        _notify(app, _LAUNCH_FAILED_NOTICE)


async def _fetch_in_background() -> AppUpdate | None:
    """``check_for_update`` on a daemon thread of its own (upstream's pattern).

    A hanging name lookup cannot be cancelled; on the event loop's worker
    threads it would hold up the app's exit until it gave up — a daemon
    thread is simply left behind.
    """
    loop = asyncio.get_running_loop()
    answer: asyncio.Future[AppUpdate | None] = loop.create_future()

    def deliver(found: AppUpdate | None) -> None:
        if not answer.done():
            answer.set_result(found)

    def work() -> None:
        try:
            found = asyncio.run(check_for_update())
        except Exception:
            # The rare asyncio.run-level failure: every network/status/parse
            # failure was already logged inside check_for_update's branches.
            _detail_log.log(_DETAIL_LEVEL, "更新检查任务异常。", exc_info=True)
            found = None
        with contextlib.suppress(RuntimeError):  # the loop closed while the check ran
            loop.call_soon_threadsafe(deliver, found)

    threading.Thread(target=work, name="aixcoding-update-check", daemon=True).start()
    return await answer
