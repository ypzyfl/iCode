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
import shutil
import stat
import threading
import time
import uuid
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass, replace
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
    CheckOutcome,
    CheckResult,
    check_for_update,
    read_state,
    write_state,
)
from chrys.service.aixcoding.update.state import mark_skipped

from .dialog import CONFIRM, SKIP, UpdateConfirmDialog, UpdateDownloadDialog, UpdateReadyDialog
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
_DOWNLOAD_MAX_ATTEMPTS = 3
_DOWNLOAD_RETRY_DELAYS = (1.0, 2.0)
_RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})
_PROGRESS_MIN_BYTES = 256 * 1024
_PROGRESS_MIN_INTERVAL = 0.1

_LAUNCH_FAILED_NOTICE = "自动更新未能启动，请稍后重试或手动更新。"

#: The download is a ZIP for every platform (design revision 34): the backend
#: wraps the native installer inside it, so the client unpacks the archive and
#: launches the installer it finds.  Only a zip is accepted — a pre-34 archive
#: (``.tar.gz`` / the old Windows ``.zip`` of ``aixcoding-cli.exe``) must never
#: reach the OS installer.
_PACKAGE_SUFFIX = ".zip"
_PACKAGE_MAGIC = b"PK\x03\x04"
_MIN_PACKAGE_BYTES = 1024
#: Member suffixes the release zip may carry as "the installer to launch".
_INSTALLER_SUFFIXES = frozenset({".exe", ".msi", ".pkg", ".deb", ".rpm"})
#: The pre-34 package's own entry — an archive member, never an installer.
_LEGACY_INSTALLER_NAME = "aixcoding-cli.exe"
_UNPACKED_DIR_NAME = "unpacked"
#: Windows reserved device names (extension included): ``aux.exe`` opens the
#: DOS device rather than a file, so such a member (or URL basename) is refused
#: instead of being written (peer review F5).
_WINDOWS_DEVICE_NAMES = frozenset(
    {"con", "prn", "aux", "nul"} | {f"com{index}" for index in range(1, 10)} | {f"lpt{index}" for index in range(1, 10)}
)
_DOWNLOAD_START_NOTICE = "正在下载新版本 v{version}…"
_DOWNLOAD_FAILED_NOTICE = "新版本下载失败，本次不更新，将在下次启动时重试。"
_DOWNLOAD_FAILED_WITH_REASON_NOTICE = "新版本下载失败（{reason}），本次不更新，将在下次启动时重试。"
_NO_PACKAGE_NOTICE = "暂时无法获取更新包，本次不更新，将在下次启动时重试。"

UPDATES_DIR_NAME = "updates"
_PACKAGE_META_NAME = "package.json"


@dataclass(frozen=True, slots=True)
class _DownloadOutcome:
    """Result of one download+validate+unpack attempt."""

    installer: Path | None = None
    reason: str = ""
    cancelled: bool = False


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


async def _open_download_dialog(
    app: ChrysApp,
    update: AppUpdate,
    *,
    on_cancel: Callable[[], None],
    on_retry: Callable[[], None],
    on_result: Callable[[str], None],
) -> UpdateDownloadDialog | None:
    """Push the live download-progress dialog onto the TUI."""
    await _wait_for_startup_window(app)
    dialog = UpdateDownloadDialog(update, on_result, on_cancel=on_cancel, on_retry=on_retry)
    app.push_screen(dialog)
    return dialog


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
    result = await _fetch_in_background()
    if result.outcome is CheckOutcome.CANDIDATE and result.update is not None:
        state = replace(
            state,
            checked_at=time.time(),
            latest=result.update.version,
            force_upgrade=result.update.force_upgrade,
        )
        write_state(config_dir, state)
    elif result.outcome is CheckOutcome.NO_UPDATE:
        # 204/304 is a verdict, not a failure: the server has nothing for this
        # machine, so a cached candidate (and its force flag) is stale and must
        # not resurface (design revision 35, peer review B1).  ``skipped_version``
        # is version-scoped and stays: it records what the user refused, which
        # the server cannot contradict.
        state = replace(state, checked_at=time.time(), latest="", force_upgrade=False)
        write_state(config_dir, state)
    elif result.outcome is CheckOutcome.SKIPPED:
        # The query could not be built, so there is no verdict either way; the
        # cache may not drive a dialog on such a machine.
        _detail_log.log(_DETAIL_LEVEL, "本次未检查（查询参数不可构造），不弹更新提示。")
        return
    # FAILED keeps the cached verdict: the offline fallback below is exactly
    # the case it exists for (N1 notifies when that stale candidate has no URL).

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
        result.update
        if result.update is not None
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
    _start_update(app, config_dir, package_path, update.version)


async def _acquire_package(app: ChrysApp, config_dir, update: AppUpdate) -> Path | None:
    """Download with live dialog progress, cancel support, and in-place retry."""
    loop = asyncio.get_running_loop()
    retry_requested = asyncio.Event()
    dismissed: asyncio.Future[str] = loop.create_future()
    cancel_event = threading.Event()

    def on_cancel() -> None:
        cancel_event.set()

    def on_retry() -> None:
        retry_requested.set()

    def on_result(answer: str) -> None:
        if not dismissed.done():
            dismissed.set_result(answer)

    dialog = await _open_download_dialog(
        app,
        update,
        on_cancel=on_cancel,
        on_retry=on_retry,
        on_result=on_result,
    )
    if dialog is None:
        _notify(app, _DOWNLOAD_START_NOTICE.format(version=update.version))

    while True:
        cancel_event = threading.Event()
        retry_requested.clear()

        def on_progress(downloaded: int, total: int | None) -> None:
            if dialog is not None and not dismissed.done():
                with contextlib.suppress(Exception):
                    dialog.update_progress(downloaded, total)

        def on_unpacking() -> None:
            if dialog is not None and not dismissed.done():
                with contextlib.suppress(Exception):
                    dialog.set_unpacking()

        outcome = await _download_in_background(
            config_dir,
            update,
            on_progress=on_progress,
            on_unpacking=on_unpacking,
            cancel_event=cancel_event,
        )
        if outcome.cancelled or dismissed.done():
            return None
        if outcome.installer is not None:
            if dialog is not None:
                with contextlib.suppress(Exception):
                    dialog.close_ready()
            return outcome.installer
        if dialog is None:
            notice = (
                _DOWNLOAD_FAILED_WITH_REASON_NOTICE.format(reason=outcome.reason)
                if outcome.reason
                else _DOWNLOAD_FAILED_NOTICE
            )
            _notify(app, notice)
            return None
        with contextlib.suppress(Exception):
            dialog.show_error(outcome.reason)
        retry_task = asyncio.create_task(retry_requested.wait())
        done, _pending = await asyncio.wait({dismissed, retry_task}, return_when=asyncio.FIRST_COMPLETED)
        if retry_task not in done:
            retry_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await retry_task
            return None
        if dismissed.done():
            return None


async def _confirm_update(app: ChrysApp, config_dir, update: AppUpdate) -> Path | None:
    """Get the installer on disk, then show the ready dialog; None stops the flow.

    The single install path (design revision 21, package shape revision 34): a
    same-version zip already downloaded, verified and unpacked is reused;
    otherwise the manifest URL is downloaded, verified and unpacked now.
    There is no content-digest step: the frozen contract's ``artifact`` carries
    none (design revision 24).
    """
    # Off the event loop: the reuse check opens the zip (tens of MB, central
    # directory plus magic) and drops a rejected cache tree, so it would stall
    # the TUI for as long as those disk reads take (peer review F7).
    installer_path = await asyncio.to_thread(_find_ready_package, config_dir, update)
    if installer_path is None:
        if not update.download_url:
            # The cached-verdict fallback carries no URL (the fresh check had
            # failed, usually offline): say so instead of ending silently
            # (peer review N1) — the user just clicked 立即更新.
            _notify(app, _NO_PACKAGE_NOTICE)
            _detail_log.log(_DETAIL_LEVEL, "无下载地址且无可用本地包，跳过更新。")
            return None
        installer_path = await _acquire_package(app, config_dir, update)
        if installer_path is None:
            return None
        _write_package_meta(config_dir, update, installer_path)
    answer = await _ask_ready(app, update)
    return installer_path if answer == CONFIRM else None


def _updates_root(config_dir) -> Path:
    return Path(config_dir) / UPDATES_DIR_NAME


def _package_dir(config_dir, version: str) -> Path:
    return _updates_root(config_dir) / version


def _safe_url_basename(url: str) -> str:
    """The URL's file name, sanitized; a nameless URL degrades to a fixed zip name.

    ``package.json`` is reserved out of the way too (peer review N2): it is
    this directory's metadata file, and a package written under that name
    would be overwritten by ``_write_package_meta`` and then handed to the
    unzip step as JSON.  The fallback keeps the release suffix so a nameless
    URL still produces a file ``_package_problem`` can accept (revision 34).
    """
    name = Path(urlsplit(url).path).name.strip()
    if (
        not name
        or name in {".", "..", _PACKAGE_META_NAME}
        or "/" in name
        or "\\" in name
        or _is_windows_device_name(name)
    ):
        return f"aixcoding-update-package{_PACKAGE_SUFFIX}"
    # Extensionless API/presigned download URLs (e.g. /download?id=123) still
    # deliver a release zip; normalize the local filename so validation checks
    # the actual archive instead of rejecting a missing URL suffix.
    if not Path(name).suffix:
        return f"{name}{_PACKAGE_SUFFIX}"
    return name


def _find_ready_package(config_dir, update: AppUpdate) -> Path | None:
    """The unpacked installer for THIS version that is still usable; None otherwise.

    Reuse requires the metadata written after the last successful download
    (same version), the zip itself — re-validated on EVERY start (revision 34,
    peer review): a truncated download or a pre-34 cache (an archive the old
    wrapper extracted itself) would otherwise be handed to the OS installer —
    and the installer already unpacked from it.  A cache that fails any check
    is deleted, metadata included, so the caller downloads cleanly again.
    """
    directory = _package_dir(config_dir, update.version)
    meta_path = directory / _PACKAGE_META_NAME
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None
    if not isinstance(meta, dict) or meta.get("version") != update.version:
        return None
    name = meta.get("package")
    installer_name = meta.get("installer")
    if not _is_plain_file_name(name) or not isinstance(installer_name, str):
        return None
    # Join the NORMALIZED member, not the raw string: a metadata path written on
    # another platform may use backslashes, and Path would then treat it as one
    # file name (peer review: benign miss, never a security issue).
    installer_member = _safe_member_path(installer_name)
    if installer_member is None:
        return None
    package_path = directory / name
    problem = _package_problem(package_path)
    if problem is not None:
        _detail_log.log(_DETAIL_LEVEL, "缓存的更新包校验失败：%s（%s）", problem, package_path)
        _drop_cached_package(directory, name)
        return None
    installer_path = directory / installer_member
    if not installer_path.is_file():
        _detail_log.log(_DETAIL_LEVEL, "缓存的安装程序缺失，重新下载（%s）。", installer_path)
        _drop_cached_package(directory, name)
        return None
    return installer_path


def _is_plain_file_name(value: object) -> bool:
    """A bare file name with no directory part (metadata may not point out of its dir)."""
    return (
        isinstance(value, str) and bool(value) and value not in {".", ".."} and "/" not in value and "\\" not in value
    )


def _drop_cached_package(directory: Path, package_name: str) -> None:
    """Best-effort removal of a cache this client will not reuse (revision 34).

    The zip, its metadata and the unpacked tree go together: a partial removal
    would let the next start trust a half-deleted cache again.
    """
    for victim in (directory / package_name, directory / _PACKAGE_META_NAME):
        with contextlib.suppress(OSError):
            victim.unlink(missing_ok=True)
    shutil.rmtree(directory / _UNPACKED_DIR_NAME, ignore_errors=True)


def _write_package_meta(config_dir, update: AppUpdate, installer_path: Path) -> None:
    """Stamp the download as complete (the reuse marker for the next start).

    ``package`` names the zip on disk (the same sanitized basename the download
    used), ``installer`` its unpacked launch target relative to the version
    directory — the reuse path re-checks both (revision 34).
    """
    payload = json.dumps(
        {
            "version": update.version,
            "package": _safe_url_basename(update.download_url),
            "installer": installer_path.relative_to(_package_dir(config_dir, update.version)).as_posix(),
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


def _package_problem(path: Path) -> str | None:
    """Why the downloaded file is not a release zip carrying an installer, or None.

    Structural checks only (revision 34): the suffix is ``.zip``, the file is
    big enough and starts with the zip magic, the archive opens, and it holds
    at least one native installer member.  A pre-34 archive (``.tar.gz``, or
    the old Windows ``.zip`` whose entry was ``aixcoding-cli.exe``) fails the
    suffix or member check, so it can never be launched as an installer.
    Authenticity stays the platform's job (Authenticode / Developer ID / dpkg
    signature), never a home-grown digest.
    """
    suffix = path.suffix.lower()
    if suffix != _PACKAGE_SUFFIX:
        return f"扩展名不是 {_PACKAGE_SUFFIX}（收到 {suffix or '无扩展名'}）"
    try:
        size = path.stat().st_size
        if size < _MIN_PACKAGE_BYTES:
            return f"文件过小（{size} 字节，至少 {_MIN_PACKAGE_BYTES}）"
        with path.open("rb") as stream:
            prefix = stream.read(len(_PACKAGE_MAGIC))
        if prefix != _PACKAGE_MAGIC:
            return f"文件头 {prefix!r} 不是 zip（期望 {_PACKAGE_MAGIC!r}）"
        with zipfile.ZipFile(path) as archive:
            members = [info.filename for info in archive.infolist() if not info.is_dir()]
    except OSError as exc:
        return f"无法读取：{exc}"
    except zipfile.BadZipFile as exc:
        return f"不是有效的 zip：{exc}"
    if not any(_is_installer_member(name) for name in members):
        return "压缩包内未找到安装程序（.exe/.msi/.pkg/.deb/.rpm）"
    return None


def _member_name(name: str) -> str:
    """A zip member's file name with either separator style normalized."""
    return name.replace("\\", "/").rsplit("/", 1)[-1].lower()


def _is_installer_member(name: str) -> bool:
    """True for a member that is a native installer, not the legacy CLI entry."""
    base = _member_name(name)
    if base == _LEGACY_INSTALLER_NAME:
        return False
    return Path(base).suffix.lower() in _INSTALLER_SUFFIXES


def _is_windows_device_name(name: str) -> bool:
    """True for a reserved DOS device name (``con``, ``nul``, ``com1``, ... (F5))."""
    stem = name.split(".", 1)[0].rstrip(" ").lower()
    return stem in _WINDOWS_DEVICE_NAMES


def _safe_member_path(name: str) -> Path | None:
    """A member's destination relative to the unpack root, or None when it escapes.

    The zip arrives over plain HTTP and its content is executed after unpacking
    (revision 34), so absolute names, drive letters, ``..`` components and
    Windows device names are refused instead of being written outside
    ``unpacked/`` (or into a device — peer review F5).
    """
    normalized = name.replace("\\", "/")
    if normalized.startswith("/") or (len(normalized) > 1 and normalized[1] == ":"):
        return None
    parts = [part for part in normalized.split("/") if part not in {"", "."}]
    if not parts or ".." in parts:
        return None
    if any(_is_windows_device_name(part) for part in parts):
        return None
    return Path(*parts)


def _unpack_installer(package: Path, directory: Path) -> Path | None:
    """Extract the release zip under ``unpacked/`` and return the installer inside.

    Runs on the download thread (never on the event loop): the archive can be
    tens of MB.  Extracts into a per-process staging directory before swapping
    into ``unpacked/`` so concurrent TUI windows do not corrupt each other.
    Symlink members are refused, and the first installer member (shallowest
    path, so a deterministic pick) becomes the launch target.
    """
    root = directory / _UNPACKED_DIR_NAME
    staging = directory / f".{_UNPACKED_DIR_NAME}.{os.getpid()}.{uuid.uuid4().hex[:8]}"
    shutil.rmtree(staging, ignore_errors=True)
    try:
        with zipfile.ZipFile(package) as archive:
            members = [info for info in archive.infolist() if not info.is_dir()]
            installers: list[Path] = []
            for info in members:
                relative = _safe_member_path(info.filename)
                if relative is None or stat.S_ISLNK(info.external_attr >> 16):
                    raise ValueError(f"unsafe member: {info.filename!r}")
                destination = staging / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as source, destination.open("wb") as sink:
                    shutil.copyfileobj(source, sink)
                if _is_installer_member(info.filename):
                    installers.append(relative)
        if not installers:
            shutil.rmtree(staging, ignore_errors=True)
            return None
        chosen = min(installers, key=lambda path: (len(path.parts), str(path)))
        shutil.rmtree(root, ignore_errors=True)
        staging.replace(root)
        return root / chosen
    except OSError, ValueError, zipfile.BadZipFile:
        shutil.rmtree(staging, ignore_errors=True)
        return None


def _log_download_failure(
    reason: str,
    detail_message: str,
    *detail_args: object,
    exc_info: bool = False,
) -> None:
    """Double-write the user-facing failure reason; keep technical details on detail only."""
    _log.warning("新版本下载失败（%s），本次不更新。", reason)
    _detail_log.log(_DETAIL_LEVEL, "新版本下载失败（%s），本次不更新。", reason)
    _detail_log.log(_DETAIL_LEVEL, detail_message, *detail_args, exc_info=exc_info)


def _parse_total_bytes(response: object, *, resuming: bool) -> int | None:
    """Best-effort total size from Content-Range (206) or Content-Length (200)."""
    headers = getattr(response, "headers", None)
    if not isinstance(headers, Mapping):
        return None
    if resuming:
        content_range = headers.get("content-range")
        if isinstance(content_range, str) and "/" in content_range:
            tail = content_range.rsplit("/", 1)[-1].strip()
            if tail.isdigit():
                return int(tail)
    content_length = headers.get("content-length")
    if isinstance(content_length, str) and content_length.strip().isdigit():
        return int(content_length.strip())
    return None


def _wait_retry_delay(delay: float, cancel_event: threading.Event | None) -> bool:
    """Sleep ``delay`` seconds; returns True if cancelled while waiting."""
    if cancel_event is not None:
        return cancel_event.wait(delay)
    time.sleep(delay)
    return False


def _download_package_with_outcome(
    url: str,
    directory: Path,
    *,
    on_progress: Callable[[int, int | None], None] | None = None,
    on_unpacking: Callable[[], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> _DownloadOutcome:
    """Download the release zip with retry/resume, validate, and unpack it."""
    name = _safe_url_basename(url)
    target = directory / name
    partial = directory / f"{name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.part"
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        _log_download_failure("无法创建下载目录", "无法创建更新下载目录 %s：%s", directory, exc, exc_info=True)
        return _DownloadOutcome(reason="无法创建下载目录")

    timeout = httpx.Timeout(
        _DOWNLOAD_CONNECT_TIMEOUT,
        read=_DOWNLOAD_READ_TIMEOUT,
        write=_DOWNLOAD_READ_TIMEOUT,
        pool=_DOWNLOAD_CONNECT_TIMEOUT,
    )

    for attempt in range(1, _DOWNLOAD_MAX_ATTEMPTS + 1):
        if cancel_event is not None and cancel_event.is_set():
            with contextlib.suppress(OSError):
                partial.unlink(missing_ok=True)
            return _DownloadOutcome(cancelled=True)
        try:
            existing = partial.stat().st_size if partial.is_file() else 0
            headers = {"Range": f"bytes={existing}-"} if existing > 0 else {}
            with (
                httpx.Client(timeout=timeout, trust_env=False, follow_redirects=True) as client,
                client.stream("GET", url, headers=headers) as response,
            ):
                status = getattr(response, "status_code", 200)
                if status == 416 and existing > 0 and attempt < _DOWNLOAD_MAX_ATTEMPTS:
                    with contextlib.suppress(OSError):
                        partial.unlink(missing_ok=True)
                    _detail_log.log(_DETAIL_LEVEL, "断点续传范围无效（HTTP 416），将从头重试：%s", url)
                    continue
                if status in _RETRYABLE_STATUS_CODES and attempt < _DOWNLOAD_MAX_ATTEMPTS:
                    delay = _DOWNLOAD_RETRY_DELAYS[min(attempt - 1, len(_DOWNLOAD_RETRY_DELAYS) - 1)]
                    _detail_log.log(
                        _DETAIL_LEVEL,
                        "更新包下载收到 HTTP %s（第 %d/%d 次），%.1fs 后重试：%s",
                        status,
                        attempt,
                        _DOWNLOAD_MAX_ATTEMPTS,
                        delay,
                        url,
                    )
                    if _wait_retry_delay(delay, cancel_event):
                        with contextlib.suppress(OSError):
                            partial.unlink(missing_ok=True)
                        return _DownloadOutcome(cancelled=True)
                    continue
                response.raise_for_status()
                resuming = existing > 0 and status == 206
                downloaded = existing if resuming else 0
                total = _parse_total_bytes(response, resuming=resuming)
                last_reported = downloaded
                last_report_at = time.monotonic()
                if on_progress is not None:
                    on_progress(downloaded, total)
                mode = "ab" if resuming else "wb"
                with partial.open(mode) as sink:
                    for chunk in response.iter_bytes():
                        if cancel_event is not None and cancel_event.is_set():
                            with contextlib.suppress(OSError):
                                partial.unlink(missing_ok=True)
                            return _DownloadOutcome(cancelled=True)
                        sink.write(chunk)
                        downloaded += len(chunk)
                        if on_progress is not None:
                            now = time.monotonic()
                            if (
                                downloaded - last_reported >= _PROGRESS_MIN_BYTES
                                or now - last_report_at >= _PROGRESS_MIN_INTERVAL
                            ):
                                on_progress(downloaded, total)
                                last_reported = downloaded
                                last_report_at = now
                if on_progress is not None and downloaded != last_reported:
                    on_progress(downloaded, total)
            break
        except httpx.HTTPStatusError as exc:
            with contextlib.suppress(OSError):
                partial.unlink(missing_ok=True)
            reason = f"服务器返回 HTTP {exc.response.status_code}"
            _log_download_failure(reason, "新版本下载失败（HTTP %s）：%s", exc.response.status_code, url, exc_info=True)
            return _DownloadOutcome(reason=reason)
        except (httpx.TimeoutException, httpx.TransportError, OSError) as exc:
            if attempt < _DOWNLOAD_MAX_ATTEMPTS:
                delay = _DOWNLOAD_RETRY_DELAYS[min(attempt - 1, len(_DOWNLOAD_RETRY_DELAYS) - 1)]
                _detail_log.log(
                    _DETAIL_LEVEL,
                    "新版本下载中断（第 %d/%d 次，%s: %s），%.1fs 后重试：%s",
                    attempt,
                    _DOWNLOAD_MAX_ATTEMPTS,
                    type(exc).__name__,
                    exc,
                    delay,
                    url,
                )
                if _wait_retry_delay(delay, cancel_event):
                    with contextlib.suppress(OSError):
                        partial.unlink(missing_ok=True)
                    return _DownloadOutcome(cancelled=True)
                continue
            with contextlib.suppress(OSError):
                partial.unlink(missing_ok=True)
            if isinstance(exc, httpx.TimeoutException):
                reason = "下载超时"
            elif isinstance(exc, httpx.TransportError):
                reason = "网络连接中断"
            else:
                reason = "文件写入失败"
            _log_download_failure(reason, "新版本下载失败（%s）：%s", type(exc).__name__, url, exc_info=True)
            return _DownloadOutcome(reason=reason)
        except Exception as exc:
            with contextlib.suppress(OSError):
                partial.unlink(missing_ok=True)
            _log_download_failure("下载异常", "新版本下载失败（%s）：%s", type(exc).__name__, url, exc_info=True)
            return _DownloadOutcome(reason="下载异常")

    try:
        partial.replace(target)
    except OSError as exc:
        with contextlib.suppress(OSError):
            partial.unlink(missing_ok=True)
        _log_download_failure("文件写入失败", "新版本安装包落盘失败：%s（%s）", exc, target, exc_info=True)
        return _DownloadOutcome(reason="文件写入失败")

    problem = _package_problem(target)
    if problem is not None:
        _log_download_failure("安装包校验失败", "新版本安装包校验失败：%s（url=%s）", problem, url)
        with contextlib.suppress(OSError):
            target.unlink(missing_ok=True)
        return _DownloadOutcome(reason="安装包校验失败")

    if on_unpacking is not None:
        on_unpacking()
    installer = _unpack_installer(target, directory)
    if installer is None:
        _log_download_failure("安装包解压失败", "新版本安装包解压失败：%s（url=%s）", target, url)
        return _DownloadOutcome(reason="安装包解压失败")
    return _DownloadOutcome(installer=installer)


def _download_package(url: str, directory: Path) -> Path | None:
    """Download the release zip, unpack it, and return the installer inside."""
    return _download_package_with_outcome(url, directory).installer


async def _download_in_background(
    config_dir,
    update: AppUpdate,
    *,
    on_progress: Callable[[int, int | None], None] | None = None,
    on_unpacking: Callable[[], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> _DownloadOutcome:
    """``_download_package_with_outcome`` on a daemon thread of its own — zip, check, unpack."""
    loop = asyncio.get_running_loop()
    answer: asyncio.Future[_DownloadOutcome] = loop.create_future()

    def deliver(result: _DownloadOutcome) -> None:
        if not answer.done():
            answer.set_result(result)

    def dispatch_progress(downloaded: int, total: int | None) -> None:
        if on_progress is not None:
            with contextlib.suppress(RuntimeError):
                loop.call_soon_threadsafe(on_progress, downloaded, total)

    def dispatch_unpacking() -> None:
        if on_unpacking is not None:
            with contextlib.suppress(RuntimeError):
                loop.call_soon_threadsafe(on_unpacking)

    def work() -> None:
        result = _download_package_with_outcome(
            update.download_url,
            _package_dir(config_dir, update.version),
            on_progress=dispatch_progress if on_progress is not None else None,
            on_unpacking=dispatch_unpacking if on_unpacking is not None else None,
            cancel_event=cancel_event,
        )
        with contextlib.suppress(RuntimeError):  # the loop closed while the download ran
            loop.call_soon_threadsafe(deliver, result)

    threading.Thread(target=work, name="aixcoding-update-download", daemon=True).start()
    return await answer


def _start_update(
    app: ChrysApp,
    config_dir,
    package_path: Path,
    version: str,
) -> None:
    if not start_update_and_exit(
        config_dir,
        app.exit,
        package_path=package_path,
        version=version,
    ):
        _notify(app, _LAUNCH_FAILED_NOTICE)


async def _fetch_in_background() -> CheckResult:
    """``check_for_update`` on a daemon thread of its own (upstream's pattern).

    A hanging name lookup cannot be cancelled; on the event loop's worker
    threads it would hold up the app's exit until it gave up — a daemon
    thread is simply left behind.  The outcome (candidate / no update / failed
    / skipped) crosses the thread boundary intact: the flow's cache decision
    depends on it (design revision 35).
    """
    loop = asyncio.get_running_loop()
    answer: asyncio.Future[CheckResult] = loop.create_future()

    def deliver(result: CheckResult) -> None:
        if not answer.done():
            answer.set_result(result)

    def work() -> None:
        try:
            result = asyncio.run(check_for_update())
        except Exception:
            # The rare asyncio.run-level failure: every network/status/parse
            # failure was already logged inside check_for_update's branches.
            _detail_log.log(_DETAIL_LEVEL, "更新检查任务异常。", exc_info=True)
            result = CheckResult(CheckOutcome.FAILED)
        with contextlib.suppress(RuntimeError):  # the loop closed while the check ran
            loop.call_soon_threadsafe(deliver, result)

    threading.Thread(target=work, name="aixcoding-update-check", daemon=True).start()
    return await answer
