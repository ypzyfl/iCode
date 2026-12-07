# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Flow tests: the gate matrix, the display decision, and the state transitions.

The dialogs and the network fetch are stubbed — their contracts are pinned
by ``test_dialog.py`` and ``test_client.py``; here the sequencing is the
object under test (design §3.5, revisions 21/32: a fresh check on every
start with no failure gate, one display decision for fresh and cached
answers, then the confirm dialog, then the single install path — download or
reuse the local package, the ready dialog, the wrapper).

Design: aixcoding/docs/batches/auto-update/design.md §3.5
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from chrys import __version__ as CURRENT_VERSION
from chrys.app.aixcoding.update import flow as flow_module
from chrys.app.aixcoding.update.dialog import CONFIRM, LATER, SKIP, UpdateConfirmDialog
from chrys.service.aixcoding.update.client import AppUpdate
from chrys.service.aixcoding.update.state import UpdateState, read_state, write_state

NEW_VERSION = "999.0.0"
NEWER = NEW_VERSION if CURRENT_VERSION != NEW_VERSION else "999.0.1"


class _FakeApp:
    """The surface the flow touches on ChrysApp, recorded."""

    def __init__(self, *, update_check: bool = True, settings_error: bool = False) -> None:
        self._settings_error = settings_error
        self._settings = SimpleNamespace(update_check=update_check)
        self.notifications: list[str] = []
        self.exited: list[bool] = []

    @property
    def settings_handle(self) -> Any:
        if self._settings_error:
            raise RuntimeError("unreadable settings")
        return SimpleNamespace(settings=self._settings)

    def notify(self, message: str, **_kwargs: Any) -> None:
        self.notifications.append(message)

    def exit(self, *_args: Any, **_kwargs: Any) -> None:
        self.exited.append(True)


class _FakeScreen:
    chat_session_id = "sess-1"


def _ungate(monkeypatch: pytest.MonkeyPatch) -> None:
    """Clear every gate the flow checks, so the test drives the logic itself."""
    monkeypatch.setattr(flow_module, "_running_under_pytest", lambda: False)
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr(flow_module, "running_under_textual_web_driver", lambda: False)
    monkeypatch.setattr(flow_module, "detect_install_flavor", lambda: flow_module.InstallFlavor.PIP)
    monkeypatch.setattr(flow_module, "get_platform", lambda: SimpleNamespace(config_dir=Path("/fake-config")))


def _make_package(tmp_path: Path, *, name: str = "AIxCoding-999.0.0.tar.gz") -> Path:
    """A real one-entry package file (download drills)."""
    package_path = tmp_path / name
    package_path.write_bytes(b"fake package payload")
    return package_path


@pytest.fixture
def board(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Any:
    """An ungated flow over ``tmp_path``: answers scripted, network stubbed."""
    _ungate(monkeypatch)
    monkeypatch.setattr(flow_module, "get_platform", lambda: SimpleNamespace(config_dir=tmp_path))

    state: dict[str, Any] = {
        "answers": [],  # what the confirm dialog will say, in order (None = not shown)
        "ready_answers": [],  # what the ready dialog will say, in order
        "shown": [],  # what the confirm dialog was asked about
        "ready_shown": [],  # what the ready dialog was asked about
        "found": [],  # what the network fetch will return, in order
        "downloads": [],  # what the download step will return, in order
        "downloaded": [],  # (url, version) the download step was asked for
        "updates": [],  # start_update_and_exit calls
    }

    async def _ask_confirm(app: Any, update: AppUpdate) -> str | None:
        state["shown"].append(update)
        if not state["answers"]:
            return None
        answer = state["answers"].pop(0)
        return None if answer is None else answer

    async def _ask_ready(app: Any, update: AppUpdate) -> str | None:
        state["ready_shown"].append(update)
        if not state["ready_answers"]:
            return None
        answer = state["ready_answers"].pop(0)
        return None if answer is None else answer

    async def _fetch() -> Any:
        if not state["found"]:
            return None
        return state["found"].pop(0)

    async def _download(config_dir: Any, update: AppUpdate) -> Path | None:
        state["downloaded"].append((update.download_url, update.version))
        if not state["downloads"]:
            return None
        return state["downloads"].pop(0)

    monkeypatch.setattr(flow_module, "_ask_confirm", _ask_confirm)
    monkeypatch.setattr(flow_module, "_ask_ready", _ask_ready)
    monkeypatch.setattr(flow_module, "_fetch_in_background", _fetch)
    monkeypatch.setattr(flow_module, "_download_in_background", _download)

    def _update(session_id: Any, config_dir: Any, exit_app: Any, **kwargs: Any) -> bool:
        state["updates"].append((session_id, config_dir, kwargs))
        exit_app()
        return True

    monkeypatch.setattr(flow_module, "start_update_and_exit", _update)
    return SimpleNamespace(state=state, tmp_path=tmp_path, monkeypatch=monkeypatch)


async def test_gates_silence_the_flow(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each exemption alone keeps the flow from even reading the state files."""
    for gate in ("pytest", "ci", "served", "source", "settings-off", "settings-error"):
        _ungate(monkeypatch)
        monkeypatch.setattr(flow_module, "read_state", lambda *_a, **_k: (_ for _ in ()).throw(AssertionError()))
        app = _FakeApp()
        if gate == "pytest":
            monkeypatch.setattr(flow_module, "_running_under_pytest", lambda: True)
        elif gate == "ci":
            monkeypatch.setenv("CI", "true")
        elif gate == "served":
            monkeypatch.setattr(flow_module, "running_under_textual_web_driver", lambda: True)
        elif gate == "source":
            monkeypatch.setattr(flow_module, "detect_install_flavor", lambda: flow_module.InstallFlavor.SOURCE)
        elif gate == "settings-off":
            app = _FakeApp(update_check=False)
        else:
            app = _FakeApp(settings_error=True)

        await flow_module._flow(app, _FakeScreen())  # must not touch read_state


async def test_source_gate_yields_to_the_local_smoke_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """AIXCODING_UPDATE_FORCE=1 overrides only the SOURCE gate (design §3.5 rev 7)."""
    _ungate(monkeypatch)
    monkeypatch.setattr(flow_module, "detect_install_flavor", lambda: flow_module.InstallFlavor.SOURCE)

    monkeypatch.delenv("AIXCODING_UPDATE_FORCE", raising=False)
    assert flow_module._gated(_FakeApp()) is True, "a source checkout stays gated without the override"

    monkeypatch.setenv("AIXCODING_UPDATE_FORCE", "1")
    assert flow_module._gated(_FakeApp()) is False, "the override lets a source checkout run the flow"

    monkeypatch.setenv("CI", "true")
    assert flow_module._gated(_FakeApp()) is True, "no other gate is weakened by the override"


async def test_leftover_failure_files_no_longer_gate_the_flow(board: Any) -> None:
    """Revision 32: the D2 files are inert — an old install failure never skips the check."""
    (board.tmp_path / "update-failures").write_text("1\n2\n3\n", encoding="utf-8")
    (board.tmp_path / "update-skip-today").write_text("x\n", encoding="utf-8")
    board.state["found"] = [AppUpdate(version=NEWER, download_url="http://m/x.tar.gz")]
    board.state["answers"] = [LATER]

    app = _FakeApp()
    await flow_module._flow(app, _FakeScreen())

    assert board.state["found"] == [], "the fresh check still runs"
    assert board.state["shown"], "a leftover failure file never hides the dialog"
    assert app.notifications == [], "no skip notice any more — the failures are not read"


def test_safe_url_basename_reserves_the_metadata_file() -> None:
    """N2: a URL named package.json must not collide with the reuse metadata."""
    assert flow_module._safe_url_basename("http://m/package.json") == "aixcoding-update-package"
    assert flow_module._safe_url_basename("http://m/AIxCoding-999.0.0.tar.gz") == "AIxCoding-999.0.0.tar.gz"
    assert flow_module._safe_url_basename("http://m/") == "aixcoding-update-package"
    assert flow_module._safe_url_basename("http://m/..") == "aixcoding-update-package"


def test_should_ask_rules() -> None:
    assert flow_module._should_ask(UpdateState(latest=NEWER)) is True
    assert flow_module._should_ask(UpdateState(latest=CURRENT_VERSION)) is False
    assert flow_module._should_ask(UpdateState(latest="")) is False
    assert flow_module._should_ask(UpdateState(latest=NEWER, skipped_version=NEWER)) is False
    # "Remind next time" suppresses nothing: the dialog shows on every start
    # while a newer candidate exists (design revision 9).
    assert flow_module._should_ask(UpdateState(latest=NEWER, force_upgrade=True)) is True
    # A forced answer outranks the earlier skip (owner correction 2026-12-07).
    assert flow_module._should_ask(UpdateState(latest=NEWER, skipped_version=NEWER, force_upgrade=True)) is True
    assert flow_module._should_ask(UpdateState(latest=CURRENT_VERSION, force_upgrade=True)) is False


async def test_fresh_check_happens_on_every_start(board: Any) -> None:
    """Revision 21: the 24h interval gate is retired — every start is a real check."""
    write_state(board.tmp_path, UpdateState(checked_at=time.time()))  # stamped seconds ago
    board.state["found"] = [AppUpdate(version=NEWER, download_url="http://m/x.tar.gz")]
    board.state["answers"] = [LATER]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["found"] == [], "the check ran even though the cache was stamped this second"
    state = read_state(board.tmp_path)
    assert state.latest == NEWER, "the fetched candidate is cached for the offline fallback"
    assert state.checked_at > 0


async def test_failed_check_falls_back_to_the_cached_verdict(board: Any) -> None:
    write_state(board.tmp_path, UpdateState(checked_at=time.time(), latest=NEWER))
    board.state["answers"] = [LATER]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["shown"], "the cached verdict still shows when the fresh check fails"


async def test_no_candidate_when_the_check_fails_and_the_cache_is_empty(board: Any) -> None:
    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["shown"] == [] and board.state["ready_shown"] == []


async def test_confirm_downloads_then_ready_dialog_then_starts(board: Any) -> None:
    """The single install path (revision 21): download → ready dialog → wrapper."""
    board.state["found"] = [AppUpdate(version=NEWER, download_url="http://m/AIxCoding-999.0.0.tar.gz")]
    board.state["answers"] = [CONFIRM]
    package_path = _make_package(board.tmp_path)
    board.state["downloads"] = [package_path]
    board.state["ready_answers"] = [CONFIRM]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["downloaded"] == [("http://m/AIxCoding-999.0.0.tar.gz", NEWER)]
    assert len(board.state["ready_shown"]) == 1, "the ready dialog follows the download"
    (session_id, config_dir, kwargs), *_ = board.state["updates"]
    assert session_id == "sess-1", "the relaunch restores the current session (design Q3)"
    assert config_dir == board.tmp_path
    assert kwargs["package_path"] == package_path
    assert kwargs["version"] == NEWER
    meta = (board.tmp_path / "updates" / NEW_VERSION / "package.json").read_text(encoding="utf-8")
    assert NEWER in meta and "AIxCoding-999.0.0.tar.gz" in meta, "the download is stamped for reuse"


async def test_same_version_package_is_reused_without_a_download(board: Any) -> None:
    """A ready package on disk skips the download and goes straight to the ready dialog."""
    meta_dir = board.tmp_path / "updates" / NEW_VERSION
    meta_dir.mkdir(parents=True)
    package_path = _make_package(meta_dir)
    (meta_dir / "package.json").write_text(
        json.dumps({"version": NEWER, "package": package_path.name}),
        encoding="utf-8",
    )
    board.state["found"] = [AppUpdate(version=NEWER, download_url="http://m/AIxCoding-999.0.0.tar.gz")]
    board.state["answers"] = [CONFIRM]
    board.state["ready_answers"] = [CONFIRM]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["downloaded"] == [], "an existing verified package is never re-downloaded"
    assert board.state["updates"], "the ready path still starts the update"


async def test_cached_fallback_confirm_without_a_package_notifies(board: Any) -> None:
    """N1: the cached-verdict path has no URL — confirming must say so, not end silently.

    Only the fallback constructs an ``AppUpdate`` with an empty ``download_url``
    (fresh checks always carry one), so this is exactly the "check failed, user
    still clicked 立即更新" path.
    """
    write_state(board.tmp_path, UpdateState(checked_at=time.time(), latest=NEWER))
    board.state["answers"] = [CONFIRM]  # no "found", so the cached verdict is shown
    board.state["downloads"] = []  # and no ready package: _download is never reached

    app = _FakeApp()
    await flow_module._flow(app, _FakeScreen())

    assert board.state["shown"], "the cached verdict still opens the dialog"
    assert app.notifications, "the user is told why nothing happened (peer review N1)"
    assert board.state["downloaded"] == [], "no URL — no download attempt"
    assert board.state["ready_shown"] == [] and board.state["updates"] == []


async def test_ready_dialog_answer_is_the_only_install_trigger(board: Any) -> None:
    package_path = _make_package(board.tmp_path)
    board.state["found"] = [AppUpdate(version=NEWER, download_url="http://m/x.tar.gz")]
    board.state["answers"] = [CONFIRM]
    board.state["downloads"] = [package_path]
    board.state["ready_answers"] = [None]  # the ready dialog never answered

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["updates"] == [], "no install without the ready dialog's confirm"


async def test_download_failure_notifies_and_never_writes_a_failure_file(board: Any) -> None:
    """Download failures notify and stop; nothing is tallied (revision 32 removed D2)."""
    board.state["found"] = [AppUpdate(version=NEWER, download_url="http://m/x.tar.gz")]
    board.state["answers"] = [CONFIRM]
    board.state["downloads"] = [None]  # the download step fails

    app = _FakeApp()
    await flow_module._flow(app, _FakeScreen())

    assert app.notifications, "the user is told the download failed"
    assert board.state["ready_shown"] == [] and board.state["updates"] == []
    assert not (board.tmp_path / "update-failures").exists(), "no failure bookkeeping any more"


async def test_fresh_check_skips_a_version_the_user_skipped_once(board: Any) -> None:
    """The skip is compared BEFORE the dialog, on the fresh path too (revision 32).

    A server that keeps advertising the skipped version must not re-ask on
    every start just because the answer came from the wire instead of the cache.
    """
    write_state(board.tmp_path, UpdateState(skipped_version=NEWER))
    board.state["found"] = [AppUpdate(version=NEWER, download_url="http://m/x.tar.gz")]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["shown"] == [], "a skipped version never reaches the dialog"
    assert read_state(board.tmp_path).latest == NEWER, "the answer is still cached for the fallback"


async def test_force_upgrade_overrides_a_skip(board: Any) -> None:
    """``forceUpgrade`` outranks the earlier skip for the same version (owner correction, 2026-12-07).

    The user skipped the version while it was optional; the server later marked
    it mandatory, so the forced dialog must come back (it has no skip button).
    """
    write_state(board.tmp_path, UpdateState(skipped_version=NEWER))
    board.state["found"] = [AppUpdate(version=NEWER, download_url="http://m/x.tar.gz", force_upgrade=True)]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert [item.version for item in board.state["shown"]] == [NEWER], "the forced dialog is shown again"
    assert board.state["shown"][0].force_upgrade is True, "and it is the forced variant"
    assert read_state(board.tmp_path).skipped_version == NEWER, "the recorded skip is left untouched"


async def test_fresh_check_of_the_running_version_shows_nothing(board: Any) -> None:
    """A 200 answer naming the running version is not a candidate (revision 9/32)."""
    board.state["found"] = [AppUpdate(version=CURRENT_VERSION, download_url="http://m/x.tar.gz")]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["shown"] == [], "the running version is never offered as an update"


async def test_skip_records_the_version(board: Any) -> None:
    board.state["found"] = [AppUpdate(version=NEWER, download_url="http://m/x.tar.gz")]
    board.state["answers"] = [SKIP]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    state = read_state(board.tmp_path)
    assert state.skipped_version == NEWER


async def test_ask_confirm_waits_for_the_startup_modal_to_clear() -> None:
    """The dialog must not race the agent-load modal: it eats every Tab while top (revision 11)."""
    from chrys.app.tui.screens.dialogs.agent_load import AgentLoadDialog

    class _StackApp(_FakeApp):
        def __init__(self, stack: list[object]) -> None:
            super().__init__()
            self._stack = stack
            self.pushed: list[object] = []

        @property
        def screen_stack(self) -> list[object]:
            return self._stack

        def push_screen(self, dialog: object, _callback: object | None = None) -> None:
            self.pushed.append(dialog)

    # Covered: _ask_confirm must not push the dialog while an AgentLoadDialog is on the stack.
    app = _StackApp([object(), AgentLoadDialog()])
    ask_task = asyncio.create_task(flow_module._ask_confirm(app, AppUpdate(version=NEWER, download_url="")))
    await asyncio.sleep(0.2)
    assert app.pushed == [], "no dialog while the startup modal covers the stack"

    # The modal clears: the pending _ask_confirm proceeds and pushes.
    app._stack.clear()
    for _ in range(50):
        if app.pushed:
            break
        await asyncio.sleep(0.05)
    ask_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await ask_task

    assert len(app.pushed) == 1 and isinstance(app.pushed[0], UpdateConfirmDialog), (
        "the dialog pushes as soon as the stack is clean"
    )


async def test_ask_confirm_pushes_at_once_when_the_stack_is_already_clean(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(flow_module, "STARTUP_MODAL_GRACE_SECONDS", 0.0)

    class _CleanApp(_FakeApp):
        def __init__(self) -> None:
            super().__init__()
            self._stack: list[object] = []
            self.pushed: list[object] = []

        @property
        def screen_stack(self) -> list[object]:
            return self._stack

        def push_screen(self, dialog: object, _callback: object | None = None) -> None:
            self.pushed.append(dialog)

    app = _CleanApp()
    ask_task = asyncio.create_task(flow_module._ask_confirm(app, AppUpdate(version=NEWER, download_url="")))
    for _ in range(50):
        if app.pushed:
            break
        await asyncio.sleep(0.05)
    ask_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await ask_task

    assert len(app.pushed) == 1, "a clean stack shows the dialog without waiting"


async def test_ask_confirm_skips_a_current_version() -> None:
    class _NoPushApp(_FakeApp):
        def __init__(self) -> None:
            super().__init__()
            self.pushed: list[object] = []

        def push_screen(self, dialog: object, _callback: object | None = None) -> None:
            self.pushed.append(dialog)

    app = _NoPushApp()
    assert await flow_module._ask_confirm(app, AppUpdate(version=CURRENT_VERSION, download_url="")) is None
    assert app.pushed == [], "the current version never opens the dialog"


# --------------------------------------------------------------------- logging


@contextlib.contextmanager
def _user_decision_spy() -> Any:
    """Capture records on the public update logger (batches/logging-coverage).

    The tree may inherit root's WARNING threshold, which would silently drop
    the INFO records under test -- pin the logger's own level and restore it.
    """
    logger = logging.getLogger("aixcoding.update")
    saved_level = logger.level
    records: list[logging.LogRecord] = []

    class _Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    handler = _Capture()
    handler.setLevel(logging.NOTSET)
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    try:
        yield records
    finally:
        logger.removeHandler(handler)
        logger.setLevel(saved_level)


@contextlib.contextmanager
def _detail_spy() -> Any:
    """Capture records on the detail update logger (PR #141 review C2).

    The detail logger emits at custom level 5 (below DEBUG), which root
    thresholds would drop -- pin the logger's own level and restore it.
    """
    logger = logging.getLogger("aixcoding.detail.update")
    saved_level = logger.level
    records: list[logging.LogRecord] = []

    class _Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    handler = _Capture()
    handler.setLevel(logging.NOTSET)
    logger.setLevel(5)
    logger.addHandler(handler)
    try:
        yield records
    finally:
        logger.removeHandler(handler)
        logger.setLevel(saved_level)


async def test_confirm_logs_user_decision_info(board: Any) -> None:
    """Coverage acceptance 2b: confirming the update is a user-facing INFO event."""
    package_path = _make_package(board.tmp_path)
    board.state["found"] = [AppUpdate(version="9.9.9", download_url="http://m/x.tar.gz")]
    board.state["answers"] = [CONFIRM]
    board.state["downloads"] = [package_path]
    board.state["ready_answers"] = [CONFIRM]

    with _user_decision_spy() as public, _detail_spy() as detail:
        await flow_module._flow(_FakeApp(), _FakeScreen())

    infos = [r.getMessage() for r in public if r.levelno == logging.INFO]
    assert any("已确认自动更新" in m and "9.9.9" in m for m in infos)
    assert board.state["updates"], "the confirm path still starts the update"
    detail_records = [r.getMessage() for r in detail if "已确认自动更新" in r.getMessage()]
    assert detail_records, "PR #141 review C2: the confirm INFO double-writes onto detail"


async def test_skip_logs_user_decision_info(board: Any) -> None:
    """Coverage acceptance 2b: skipping a version is a user-facing INFO event."""
    board.state["found"] = [AppUpdate(version="9.9.9", download_url="http://m/x.tar.gz")]
    board.state["answers"] = [SKIP]

    with _user_decision_spy() as public, _detail_spy() as detail:
        await flow_module._flow(_FakeApp(), _FakeScreen())

    infos = [r.getMessage() for r in public if r.levelno == logging.INFO]
    assert any("已跳过版本 9.9.9" in m for m in infos)
    assert read_state(board.tmp_path).skipped_version == "9.9.9", "the skip still persists"
    detail_records = [r.getMessage() for r in detail if "已跳过版本" in r.getMessage()]
    assert detail_records, "PR #141 review C2: the skip INFO double-writes onto detail"
