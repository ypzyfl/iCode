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
import threading
import time
import zipfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from aixcoding.mock.update import server as update_server

from chrys import __version__ as CURRENT_VERSION
from chrys.app.aixcoding.update import flow as flow_module
from chrys.app.aixcoding.update.dialog import CONFIRM, LATER, SKIP, UpdateConfirmDialog
from chrys.service.aixcoding.update.client import AppUpdate, CheckOutcome, CheckResult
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
    """The flow only receives the screen; it never reads from it."""


def _ungate(monkeypatch: pytest.MonkeyPatch) -> None:
    """Clear every gate the flow checks, so the test drives the logic itself."""
    monkeypatch.setattr(flow_module, "_running_under_pytest", lambda: False)
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr(flow_module, "running_under_textual_web_driver", lambda: False)
    monkeypatch.setattr(flow_module, "detect_install_flavor", lambda: flow_module.InstallFlavor.PIP)
    monkeypatch.setattr(flow_module, "get_platform", lambda: SimpleNamespace(config_dir=Path("/fake-config")))


def _package_dir(tmp_path: Path, version: str = NEW_VERSION) -> Path:
    return tmp_path / flow_module.UPDATES_DIR_NAME / version


def _unpacked_dir(tmp_path: Path, version: str = NEW_VERSION) -> Path:
    return _package_dir(tmp_path, version) / flow_module._UNPACKED_DIR_NAME


def _make_installer(tmp_path: Path, *, name: str = "AIxCoding-999.0.0.deb", version: str = NEW_VERSION) -> Path:
    """The unpacked installer a real download leaves behind (revision 34)."""
    unpacked = _unpacked_dir(tmp_path, version)
    unpacked.mkdir(parents=True, exist_ok=True)
    installer = unpacked / name
    installer.write_bytes(b"!<arch>\n" + b"x" * 2048)
    return installer


def _make_release_zip(
    directory: Path,
    *,
    version: str = NEW_VERSION,
    name: str = "",
    member: str = "",
    payload: bytes | None = None,
) -> Path:
    """A release zip whose only member is a native installer (revision 34)."""
    directory.mkdir(parents=True, exist_ok=True)
    package = directory / (name or f"AIxCoding-{version}.zip")
    with zipfile.ZipFile(package, "w") as archive:
        archive.writestr(member or f"AIxCoding-{version}.deb", payload or b"!<arch>\n" + b"x" * 2048)
    return package


#: The download URL every drilled check hands out (a release zip, revision 34).
PACKAGE_URL = "http://m/AIxCoding-999.0.0.zip"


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
        """The stubbed check; a bare ``AppUpdate`` is shorthand for a candidate answer."""
        if not state["found"]:
            return CheckResult(CheckOutcome.FAILED)  # a failed check: the cache may stand in
        value = state["found"].pop(0)
        if isinstance(value, AppUpdate):
            return CheckResult(CheckOutcome.CANDIDATE, value)
        return value

    async def _download(config_dir: Any, update: AppUpdate, **_kwargs: Any) -> flow_module._DownloadOutcome:
        state["downloaded"].append((update.download_url, update.version))
        if not state["downloads"]:
            return flow_module._DownloadOutcome(reason="下载失败")
        value = state["downloads"].pop(0)
        if isinstance(value, flow_module._DownloadOutcome):
            return value
        if value is None:
            return flow_module._DownloadOutcome(reason="下载失败")
        return flow_module._DownloadOutcome(installer=value)

    async def _no_download_dialog(*_args: Any, **_kwargs: Any) -> None:
        return None

    monkeypatch.setattr(flow_module, "_ask_confirm", _ask_confirm)
    monkeypatch.setattr(flow_module, "_ask_ready", _ask_ready)
    monkeypatch.setattr(flow_module, "_open_download_dialog", _no_download_dialog)
    monkeypatch.setattr(flow_module, "_fetch_in_background", _fetch)
    monkeypatch.setattr(flow_module, "_download_in_background", _download)

    def _update(config_dir: Any, exit_app: Any, **kwargs: Any) -> bool:
        state["updates"].append((config_dir, kwargs))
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
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL)]
    board.state["answers"] = [LATER]

    app = _FakeApp()
    await flow_module._flow(app, _FakeScreen())

    assert board.state["found"] == [], "the fresh check still runs"
    assert board.state["shown"], "a leftover failure file never hides the dialog"
    assert app.notifications == [], "no skip notice any more — the failures are not read"


def test_safe_url_basename_reserves_the_metadata_file() -> None:
    """N2: a URL named package.json must not collide with the reuse metadata."""
    fallback = "aixcoding-update-package.zip"
    assert flow_module._safe_url_basename("http://m/package.json") == fallback
    assert flow_module._safe_url_basename("http://m/AIxCoding-999.0.0.zip") == "AIxCoding-999.0.0.zip"
    assert flow_module._safe_url_basename("http://m/") == fallback
    assert flow_module._safe_url_basename("http://m/..") == fallback


def test_safe_member_path_refuses_windows_device_names() -> None:
    """F5: ``aux.exe`` names a DOS device, so it must never become a destination."""
    for name in ("aux.exe", "unpacked/CON.txt", "nul", "Com1.deb", "lpt9/x.pkg"):
        assert flow_module._safe_member_path(name) is None, name
    assert flow_module._safe_member_path("AIxCoding-999.0.0.deb") is not None, "a real member still passes"
    assert flow_module._safe_member_path("nested/console.exe") is not None, "the check is name-exact"


def test_safe_url_basename_refuses_a_device_name() -> None:
    fallback = "aixcoding-update-package.zip"
    assert flow_module._safe_url_basename("http://m/con.zip") == fallback
    assert flow_module._safe_url_basename("http://m/nul") == fallback
    assert flow_module._safe_url_basename("http://m/AIxCoding-999.0.0.zip") == "AIxCoding-999.0.0.zip"


def test_unpack_refuses_a_device_named_installer(tmp_path: Path) -> None:
    """The same refusal holds on the unpack path, not only in the helper (F5)."""
    package = _make_release_zip(tmp_path / "payload", member="aux.exe", payload=b"MZ" + b"x" * 2048)
    directory = tmp_path / "package"
    directory.mkdir()

    assert flow_module._unpack_installer(package, directory) is None
    assert not (directory / flow_module._UNPACKED_DIR_NAME).exists(), "no half-written tree is left behind"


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
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL)]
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


async def test_no_update_answer_clears_a_cached_candidate(board: Any) -> None:
    """B1 drill: 999.0.0 cached + a fresh 204 must show nothing.

    The old code treated 204 as "check failed", kept ``latest`` and offered the
    stale candidate on every start; confirming then only produced the "no
    package" notice.  204 is a verdict, so the cache is retired.
    """
    write_state(board.tmp_path, UpdateState(checked_at=time.time(), latest=NEWER))
    board.state["found"] = [CheckResult(CheckOutcome.NO_UPDATE)]

    app = _FakeApp()
    await flow_module._flow(app, _FakeScreen())

    assert board.state["shown"] == [], "a 204 answer never re-offers the cached candidate"
    assert app.notifications == [], "and nothing is announced either"
    state = read_state(board.tmp_path)
    assert state.latest == "" and state.force_upgrade is False, "the stale verdict is cleared on disk"
    assert state.checked_at > 0, "the check itself is still stamped"


async def test_no_update_answer_clears_a_withdrawn_forced_candidate(board: Any) -> None:
    """A forced release the server stops advertising must stop nagging (B1)."""
    write_state(board.tmp_path, UpdateState(checked_at=time.time(), latest=NEWER, force_upgrade=True))
    board.state["found"] = [CheckResult(CheckOutcome.NO_UPDATE)]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["shown"] == [], "the forced dialog does not come back for a withdrawn release"
    assert read_state(board.tmp_path).force_upgrade is False


async def test_skipped_check_neither_offers_nor_clears_the_cache(board: Any) -> None:
    """Out-of-contract params are no verdict: nothing is offered and the cache stays (B1)."""
    write_state(board.tmp_path, UpdateState(checked_at=1.0, latest=NEWER))
    board.state["found"] = [CheckResult(CheckOutcome.SKIPPED)]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["shown"] == [], "no check ran, so nothing is offered"
    assert read_state(board.tmp_path) == UpdateState(checked_at=1.0, latest=NEWER), "the cache is untouched"


async def test_no_update_answer_leaves_the_user_skip_record(board: Any) -> None:
    """``skipped_version`` is version-scoped and survives a 204 (B1)."""
    write_state(board.tmp_path, UpdateState(checked_at=1.0, latest=NEWER, skipped_version=NEWER))
    board.state["found"] = [CheckResult(CheckOutcome.NO_UPDATE)]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert read_state(board.tmp_path).skipped_version == NEWER


async def test_confirm_downloads_then_ready_dialog_then_starts(board: Any) -> None:
    """The single install path: download → unzip → ready dialog → launcher."""
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL)]
    board.state["answers"] = [CONFIRM]
    installer_path = _make_installer(board.tmp_path)
    board.state["downloads"] = [installer_path]
    board.state["ready_answers"] = [CONFIRM]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["downloaded"] == [(PACKAGE_URL, NEWER)]
    assert len(board.state["ready_shown"]) == 1, "the ready dialog follows the download"
    (config_dir, kwargs), *_ = board.state["updates"]
    assert config_dir == board.tmp_path
    assert kwargs["package_path"] == installer_path
    assert kwargs["version"] == NEWER
    meta = (_package_dir(board.tmp_path) / "package.json").read_text(encoding="utf-8")
    assert NEWER in meta and "AIxCoding-999.0.0.zip" in meta, "the download is stamped for reuse"
    assert "installer" in meta and "unpacked" in meta, "the unpacked installer is recorded (revision 34)"


async def test_same_version_package_is_reused_without_a_download(board: Any) -> None:
    """A verified, already-unpacked zip skips the download and goes straight to the ready dialog."""
    meta_dir = _package_dir(board.tmp_path)
    package_path = _make_release_zip(meta_dir)
    installer_path = flow_module._unpack_installer(package_path, meta_dir)
    assert installer_path is not None
    flow_module._write_package_meta(board.tmp_path, AppUpdate(version=NEWER, download_url=PACKAGE_URL), installer_path)
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL)]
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
    package_path = _make_installer(board.tmp_path)
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL)]
    board.state["answers"] = [CONFIRM]
    board.state["downloads"] = [package_path]
    board.state["ready_answers"] = [None]  # the ready dialog never answered

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["updates"] == [], "no install without the ready dialog's confirm"


async def test_download_failure_notifies_and_never_writes_a_failure_file(board: Any) -> None:
    """Download failures notify and stop; nothing is tallied (revision 32 removed D2)."""
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL)]
    board.state["answers"] = [CONFIRM]
    board.state["downloads"] = [None]  # the download step fails

    app = _FakeApp()
    await flow_module._flow(app, _FakeScreen())

    assert app.notifications, "the user is told the download failed"
    assert board.state["ready_shown"] == [] and board.state["updates"] == []
    assert not (board.tmp_path / "update-failures").exists(), "no failure bookkeeping any more"


def test_package_problem_requires_a_zip_with_an_installer(tmp_path: Path) -> None:
    """Revision 34: only a zip that carries a native installer is launchable."""
    legacy_archive = tmp_path / "AIxCoding-999.0.0.tar.gz"
    legacy_archive.write_bytes(b"x" * flow_module._MIN_PACKAGE_BYTES)
    assert flow_module._package_problem(legacy_archive) is not None, (
        "a pre-34 archive is not the release shape any more"
    )

    tiny = tmp_path / "AIxCoding-999.0.0.zip"
    tiny.write_bytes(b"short")
    assert flow_module._package_problem(tiny) is not None, "a truncated body is not a package"

    html_as_zip = tmp_path / "AIxCoding-999.0.0.zip"
    html_as_zip.write_bytes(b"<html>" + b"x" * flow_module._MIN_PACKAGE_BYTES)
    assert flow_module._package_problem(html_as_zip) is not None, "an HTML page saved as .zip is rejected"

    broken_zip = tmp_path / "AIxCoding-999.0.0.zip"
    broken_zip.write_bytes(b"PK\x03\x04" + b"x" * flow_module._MIN_PACKAGE_BYTES)
    assert flow_module._package_problem(broken_zip) is not None, "the magic alone is not a valid archive"

    readme_only = _make_release_zip(tmp_path, member="readme.txt", payload=b"x" * 2048)
    assert flow_module._package_problem(readme_only) is not None, "a zip without an installer is useless"

    legacy_cli = _make_release_zip(tmp_path, name="legacy.zip", member="aixcoding-cli.exe", payload=b"MZ" + b"x" * 2048)
    assert flow_module._package_problem(legacy_cli) is not None, (
        "the pre-34 Windows entry is an archive member, not an installer (peer review)"
    )

    good = _make_release_zip(tmp_path, name="good.zip")
    assert flow_module._package_problem(good) is None, "a zip carrying the installer passes"


def test_unpack_returns_the_installer_and_keeps_it_under_unpacked(tmp_path: Path) -> None:
    package = _make_release_zip(tmp_path)
    directory = tmp_path / "updates" / NEW_VERSION

    installer = flow_module._unpack_installer(package, directory)

    assert installer is not None
    assert installer.parent == directory / flow_module._UNPACKED_DIR_NAME
    assert installer.name == f"AIxCoding-{NEW_VERSION}.deb"
    assert installer.read_bytes().startswith(b"!<arch>\n")


def test_unpack_refuses_a_member_that_escapes_the_directory(tmp_path: Path) -> None:
    """Zip-slip guard: a ``..`` member must not write outside ``unpacked/`` (revision 34)."""
    package = _make_release_zip(tmp_path, member="../evil.deb")
    directory = tmp_path / "updates" / NEW_VERSION

    assert flow_module._unpack_installer(package, directory) is None
    assert not (directory / "evil.deb").exists()
    assert not (directory / flow_module._UNPACKED_DIR_NAME).exists(), "the partial tree is removed"


def test_reuse_rejects_a_legacy_archive_cache(board: Any) -> None:
    """A pre-34 cache (tar.gz the old wrapper extracted itself) is deleted, not launched."""
    meta_dir = _package_dir(board.tmp_path)
    meta_dir.mkdir(parents=True)
    legacy = meta_dir / "AIxCoding-999.0.0.tar.gz"
    legacy.write_bytes(b"x" * flow_module._MIN_PACKAGE_BYTES)
    (meta_dir / "package.json").write_text(
        json.dumps({"version": NEWER, "package": legacy.name, "installer": "unpacked/aixcoding-cli"}),
        encoding="utf-8",
    )

    assert flow_module._find_ready_package(board.tmp_path, AppUpdate(version=NEWER, download_url=PACKAGE_URL)) is None
    assert not legacy.exists() and not (meta_dir / "package.json").exists(), "the bad cache is dropped"


def test_reuse_normalizes_a_backslash_installer_path(board: Any) -> None:
    """Metadata written on another platform joins correctly (peer review, low priority)."""
    meta_dir = _package_dir(board.tmp_path)
    package = _make_release_zip(meta_dir)
    installer = flow_module._unpack_installer(package, meta_dir)
    assert installer is not None
    (meta_dir / "package.json").write_text(
        json.dumps(
            {
                "version": NEWER,
                "package": package.name,
                "installer": f"{flow_module._UNPACKED_DIR_NAME}\\{installer.name}",
            }
        ),
        encoding="utf-8",
    )

    found = flow_module._find_ready_package(board.tmp_path, AppUpdate(version=NEWER, download_url=PACKAGE_URL))

    assert found == installer, "the normalized member resolves to the same file, not a cache miss"


def test_the_mock_release_zip_passes_the_client_check(tmp_path: Path) -> None:
    """Cross-module pin: the mock's default package must satisfy THIS client's checks."""
    package = tmp_path / "release-installers-linux-v999.0.0.zip"
    package.write_bytes(update_server._fake_release_zip(package.name, NEW_VERSION))

    assert flow_module._package_problem(package) is None, "mock contract and client validation must agree"
    installer = flow_module._unpack_installer(package, tmp_path)
    assert installer is not None and installer.suffix == ".deb"


def test_reuse_revalidates_a_truncated_zip(board: Any) -> None:
    """Reuse re-checks the zip each start, so a truncated cache is never launched."""
    meta_dir = _package_dir(board.tmp_path)
    package = _make_release_zip(meta_dir)
    installer = flow_module._unpack_installer(package, meta_dir)
    assert installer is not None
    flow_module._write_package_meta(board.tmp_path, AppUpdate(version=NEWER, download_url=PACKAGE_URL), installer)
    package.write_bytes(b"PK\x03\x04")  # truncated after the metadata was written

    assert flow_module._find_ready_package(board.tmp_path, AppUpdate(version=NEWER, download_url=PACKAGE_URL)) is None
    assert not package.exists(), "the truncated zip is removed so the next start downloads cleanly"


def _fake_download(monkeypatch: pytest.MonkeyPatch, payload: bytes) -> None:
    """Serve ``payload`` as the download body, without a network or an httpx install."""

    class _Response:
        def raise_for_status(self) -> None:
            pass

        @staticmethod
        def iter_bytes() -> Any:
            yield payload

    class _Stream:
        @staticmethod
        def __enter__() -> _Response:
            return _Response()

        @staticmethod
        def __exit__(*_exc: object) -> bool:
            return False

    class _Client:
        def __init__(self, **_kwargs: Any) -> None:
            pass

        @staticmethod
        def __enter__() -> _Client:
            return _Client()

        @staticmethod
        def __exit__(*_exc: object) -> bool:
            return False

        @staticmethod
        def stream(*_args: object, **_kwargs: object) -> _Stream:
            return _Stream()

    monkeypatch.setattr(flow_module.httpx, "Client", _Client)


def test_download_discards_a_package_that_fails_validation(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A saved HTML login page must never reach the OS installer (revision 34)."""
    _fake_download(monkeypatch, b"<html>gateway login</html>")

    assert flow_module._download_package(PACKAGE_URL, tmp_path) is None
    assert not (tmp_path / "AIxCoding-999.0.0.zip").exists(), "the rejected file is deleted, not installed"


def test_download_unpacks_the_zip_and_returns_the_installer(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The flow hands the launcher the installer inside the zip, not the zip (revision 34)."""
    package = _make_release_zip(tmp_path / "payload")
    _fake_download(monkeypatch, package.read_bytes())

    installer = flow_module._download_package(PACKAGE_URL, tmp_path)

    assert installer is not None
    assert installer.parent == tmp_path / flow_module._UNPACKED_DIR_NAME, "the extraction stays under unpacked/"
    assert installer.name == f"AIxCoding-{NEW_VERSION}.deb"
    assert (tmp_path / "AIxCoding-999.0.0.zip").is_file(), "the zip stays beside the unpacked tree"


async def test_fresh_check_skips_a_version_the_user_skipped_once(board: Any) -> None:
    """The skip is compared BEFORE the dialog, on the fresh path too (revision 32).

    A server that keeps advertising the skipped version must not re-ask on
    every start just because the answer came from the wire instead of the cache.
    """
    write_state(board.tmp_path, UpdateState(skipped_version=NEWER))
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL)]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["shown"] == [], "a skipped version never reaches the dialog"
    assert read_state(board.tmp_path).latest == NEWER, "the answer is still cached for the fallback"


async def test_force_upgrade_overrides_a_skip(board: Any) -> None:
    """``forceUpgrade`` outranks the earlier skip for the same version (owner correction, 2026-12-07).

    The user skipped the version while it was optional; the server later marked
    it mandatory, so the forced dialog must come back (it has no skip button).
    """
    write_state(board.tmp_path, UpdateState(skipped_version=NEWER))
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL, force_upgrade=True)]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert [item.version for item in board.state["shown"]] == [NEWER], "the forced dialog is shown again"
    assert board.state["shown"][0].force_upgrade is True, "and it is the forced variant"
    assert read_state(board.tmp_path).skipped_version == NEWER, "the recorded skip is left untouched"


async def test_fresh_check_of_the_running_version_shows_nothing(board: Any) -> None:
    """A 200 answer naming the running version is not a candidate (revision 9/32)."""
    board.state["found"] = [AppUpdate(version=CURRENT_VERSION, download_url=PACKAGE_URL)]

    await flow_module._flow(_FakeApp(), _FakeScreen())

    assert board.state["shown"] == [], "the running version is never offered as an update"


async def test_skip_records_the_version(board: Any) -> None:
    board.state["found"] = [AppUpdate(version=NEWER, download_url=PACKAGE_URL)]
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
    package_path = _make_installer(board.tmp_path, name="AIxCoding-9.9.9.deb", version="9.9.9")
    board.state["found"] = [AppUpdate(version="9.9.9", download_url=PACKAGE_URL)]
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
    board.state["found"] = [AppUpdate(version="9.9.9", download_url=PACKAGE_URL)]
    board.state["answers"] = [SKIP]

    with _user_decision_spy() as public, _detail_spy() as detail:
        await flow_module._flow(_FakeApp(), _FakeScreen())

    infos = [r.getMessage() for r in public if r.levelno == logging.INFO]
    assert any("已跳过版本 9.9.9" in m for m in infos)
    assert read_state(board.tmp_path).skipped_version == "9.9.9", "the skip still persists"
    detail_records = [r.getMessage() for r in detail if "已跳过版本" in r.getMessage()]
    assert detail_records, "PR #141 review C2: the skip INFO double-writes onto detail"


def test_safe_url_basename_appends_zip_for_extensionless_api_urls() -> None:
    """Extensionless download endpoints must still pass zip suffix validation."""
    assert flow_module._safe_url_basename("http://m/api/v2/download?id=42") == "download.zip"
    assert flow_module._safe_url_basename("http://m/attachments/12345") == "12345.zip"


def test_download_retries_and_resumes_with_range(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Transient transport error keeps the partial file and resumes via HTTP Range 206."""
    package = _make_release_zip(tmp_path / "payload")
    raw = package.read_bytes()
    split_at = len(raw) // 2
    seen_ranges: list[str | None] = []
    progress: list[tuple[int, int | None]] = []

    class _Response:
        def __init__(self, attempt: int, range_header: str | None) -> None:
            self._attempt = attempt
            if attempt == 1:
                self.status_code = 200
                self.headers = {"content-length": str(len(raw))}
            else:
                assert range_header == f"bytes={split_at}-"
                self.status_code = 206
                self.headers = {"content-range": f"bytes {split_at}-{len(raw) - 1}/{len(raw)}"}

        def raise_for_status(self) -> None:
            pass

        def iter_bytes(self) -> Any:
            if self._attempt == 1:
                yield raw[:split_at]
                raise httpx.ReadError("connection reset")
            yield raw[split_at:]

    attempt_counter = {"n": 0}

    class _Stream:
        def __init__(self, range_header: str | None) -> None:
            self._range_header = range_header

        def __enter__(self) -> _Response:
            attempt_counter["n"] += 1
            return _Response(attempt_counter["n"], self._range_header)

        def __exit__(self, *_exc: object) -> bool:
            return False

    class _Client:
        def __init__(self, **_kwargs: Any) -> None:
            pass

        def __enter__(self) -> _Client:
            return self

        def __exit__(self, *_exc: object) -> bool:
            return False

        @staticmethod
        def stream(_method: str, _url: str, *, headers: dict[str, str] | None = None) -> _Stream:
            range_header = (headers or {}).get("Range")
            seen_ranges.append(range_header)
            return _Stream(range_header)

    monkeypatch.setattr(flow_module.httpx, "Client", _Client)
    monkeypatch.setattr(flow_module, "_DOWNLOAD_RETRY_DELAYS", (0.0, 0.0))

    outcome = flow_module._download_package_with_outcome(
        PACKAGE_URL,
        tmp_path / "out",
        on_progress=lambda done, total: progress.append((done, total)),
    )

    assert outcome.installer is not None
    assert seen_ranges == [None, f"bytes={split_at}-"]
    assert progress and progress[-1] == (len(raw), len(raw))


def test_download_failure_logs_public_warning_with_reason(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Failed downloads log a visible WARNING reason on aixcoding.update and detail."""
    _fake_download(monkeypatch, b"<html>gateway login</html>")

    with _user_decision_spy() as public, _detail_spy() as detail:
        outcome = flow_module._download_package_with_outcome(PACKAGE_URL, tmp_path)

    assert outcome.installer is None
    assert outcome.reason == "安装包校验失败"
    warnings = [r.getMessage() for r in public if r.levelno == logging.WARNING]
    assert any("安装包校验失败" in msg for msg in warnings)
    assert any("安装包校验失败" in r.getMessage() for r in detail)


def test_download_cancel_cleans_up_partial(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Setting cancel_event aborts streaming and removes the partial file."""
    cancel_event = threading.Event()

    class _Response:
        status_code = 200

        def __init__(self) -> None:
            self.headers = {"content-length": "4096"}

        def raise_for_status(self) -> None:
            pass

        def iter_bytes(self) -> Any:
            yield b"PK\x03\x04" + b"x" * 100
            cancel_event.set()
            yield b"y" * 100

    class _Stream:
        def __enter__(self) -> _Response:
            return _Response()

        def __exit__(self, *_exc: object) -> bool:
            return False

    class _Client:
        def __init__(self, **_kwargs: Any) -> None:
            pass

        def __enter__(self) -> _Client:
            return self

        def __exit__(self, *_exc: object) -> bool:
            return False

        @staticmethod
        def stream(*_args: object, **_kwargs: object) -> _Stream:
            return _Stream()

    monkeypatch.setattr(flow_module.httpx, "Client", _Client)

    outcome = flow_module._download_package_with_outcome(PACKAGE_URL, tmp_path, cancel_event=cancel_event)

    assert outcome.cancelled is True
    assert outcome.installer is None
    assert not list(tmp_path.glob("*.part"))


async def test_acquire_package_retries_via_download_dialog(board: Any) -> None:
    """In-dialog retry re-runs the download and succeeds on the second attempt."""
    installer = _make_installer(board.tmp_path)
    board.state["downloads"] = [
        flow_module._DownloadOutcome(reason="下载超时"),
        flow_module._DownloadOutcome(installer=installer),
    ]
    errors_shown: list[str] = []
    closed_ready: list[bool] = []

    class _StubDownloadDialog:
        def __init__(self, on_retry: Any) -> None:
            self._on_retry = on_retry

        def update_progress(self, _done: int, _total: int | None) -> None:
            pass

        def set_unpacking(self) -> None:
            pass

        def show_error(self, reason: str) -> None:
            errors_shown.append(reason)
            self._on_retry()

        def close_ready(self) -> None:
            closed_ready.append(True)

    async def _open_dialog(_app: Any, _update: AppUpdate, *, on_cancel: Any, on_retry: Any, on_result: Any) -> Any:
        return _StubDownloadDialog(on_retry)

    board.monkeypatch.setattr(flow_module, "_open_download_dialog", _open_dialog)

    result = await flow_module._acquire_package(
        _FakeApp(),
        board.tmp_path,
        AppUpdate(version=NEWER, download_url=PACKAGE_URL),
    )

    assert result == installer
    assert errors_shown == ["下载超时"]
    assert closed_ready == [True]
    assert len(board.state["downloaded"]) == 2
