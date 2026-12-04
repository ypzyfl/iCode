# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Exit-update-relaunch orchestration (design §3.4, revision 21).

"Update now" hands the work to a detached wrapper process and exits the
TUI: the package installer refuses to run while a Chrys instance is alive,
so the wrapper first waits for this process to disappear, then installs
from the LOCAL package the flow downloaded (extract → run the packaged
``aixcoding-cli install``), and on success relaunches the TUI in a NEW
terminal window with the current session restored.  The old channel that
downloaded a mirror install script is retired (revision 21) — the single
install path is the manifest's ``artifact.url`` package already on disk.

A failure appends one line to the tally file, prints the error, and stops
(design Q4) — the user relaunches by hand.  The wrapper's only file
operations are that failure append and, under
``AIXCODING_UPDATE_FAKE_INSTALL=1``, the fake-install marker (the local
debugging escape hatch: skip extract/install, record, relaunch — protects
a developer's real ``~/.local/bin``); consuming and resetting the tally is
the flow's job on the next start.

Design: aixcoding/docs/batches/auto-update/design.md
"""

from __future__ import annotations

import logging
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from chrys.foundation.branding import APP_COMMAND

# AIxCoding logging (batches/logging-coverage): the update domain rides the
# aixcoding tree (ADR-0017, DEVELOPMENT.md §9) -- a wrapper that fails to
# start right after the user chose "update now" is a user-facing ERROR.
_log = logging.getLogger("aixcoding.update")
_detail_log = logging.getLogger("aixcoding.detail.update")
_DETAIL_LEVEL = 5  # mirrors diagnostics.logging_support (session.py precedent)

if TYPE_CHECKING:
    from collections.abc import Callable

_FAILURE_MESSAGE = "Update failed - see the output above."
# The wrapper outlives the TUI detached, so whether this hint lands before or
# after the shell's prompt is a race: phrase it conditionally (the prompt may
# already be on screen) — owner decision, design revision 10.
_PROMPT_HINT = "如未出现命令提示符，请按回车返回命令行。"
_MANUAL_RELAUNCH_HINT = f"更新完成。当前环境无法打开新终端窗口，请手动运行 {APP_COMMAND} 启动。"


def _launcher_fallback_dirs() -> tuple[Path, ...]:
    """The installer's known command locations, probed when PATH has no answer.

    Windows probes the installer's own bin directory (``installer.py`` puts
    ``chrys.exe`` + the ``aixcoding-cli`` alias under ``%LOCALAPPDATA%\\chrys\bin``);
    the POSIX list keeps its two standard locations.  ``/usr/local/bin`` stays
    OUT of the Windows list on purpose: as a Windows path it is the driveless
    ``\\usr\\local\\bin`` — a dead candidate that, had it ever matched, would hand
    the relaunch a target PowerShell resolves against a possibly-missing
    current drive (the 现场「驱动器不存在」记录 §5 D1, design revision 22 ③).
    """
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA")
        base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
        return (base / "chrys" / "bin",)
    return Path.home() / ".local" / "bin", Path("/usr/local/bin")


def _launcher_candidates() -> tuple[str, ...]:
    """Executable file names to probe inside the fallback dirs, per platform."""
    if sys.platform == "win32":
        return f"{APP_COMMAND}.exe", "chrys.exe"
    return (APP_COMMAND,)


def _probe_path() -> str | None:
    """PATH resolution of the bare command name (``shutil.which`` applies PATHEXT)."""
    return APP_COMMAND if shutil.which(APP_COMMAND) else None


def _probe_fallback_dirs() -> str | None:
    """The first existing, executable fallback candidate (str, or None)."""
    for directory in _launcher_fallback_dirs():
        for name in _launcher_candidates():
            candidate = directory / name
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
    return None


def relaunch_argv(session_id: str | None) -> list[str] | None:
    """The argv that restarts the TUI, restoring ``session_id`` when known.

    Resolved *before* the TUI exits (design D3).  The bare command name is
    trusted only after ``which`` proves it resolves in this process's
    environment; a miss falls back to the installer's known locations (this
    process's PATH and the login shell's can differ).  Ordering is per
    platform (design revision 22 ⑤): Windows probes the installer's own
    directory FIRST — its canonical location outranks PATH, so a stale PATH
    entry on a removable/mapped drive no longer wins; POSIX keeps PATH first,
    where a hit is normally the installer's ``~/.local/bin`` alias itself.
    ``None`` means no launcher exists at all — the callers print the
    manual-relaunch hint instead of executing an argv that is known to fail:
    the ``sys.argv[0]`` fallback this used to have is the entry script PyApp
    runs this process with, whose offline-flavor shebang names a build-machine
    interpreter that does not exist on the user machine, and a new window
    would swallow that error instantly (first real update, 2026-11-19).
    """
    if sys.platform == "win32":
        executable = _probe_fallback_dirs() or _probe_path()
    else:
        executable = _probe_path() or _probe_fallback_dirs()
    if executable is None:
        return None
    argv = [executable]
    if session_id:
        argv += ["-s", session_id]
    return argv


def _ps_quote(value: str) -> str:
    """A PowerShell single-quoted literal: embedded single quotes double."""
    return "'" + value.replace("'", "''") + "'"


def _posix_relaunch_snippet(argv: list[str] | None) -> str:
    """A sh snippet that launches ``argv`` in a NEW terminal window.

    The wrapper shares the terminal the TUI just left: an in-place relaunch
    interleaves the TUI with the user's shell (seen in the first real update,
    2026-11-19).  macOS opens a Terminal.app window via osascript, backgrounded
    so a first-time automation-authorization prompt cannot hang the wrapper;
    Linux walks the common terminal emulators (x-terminal-emulator covers the
    Debian alternatives system, then gnome-terminal/konsole/xterm), each
    branch gated on a display being present — ``command -v`` only proves the
    binary exists, not that it can open a window, and a backgrounded failure
    on a headless box would be swallowed silently (SSH into a GNOME machine,
    WSL).  Every no-window path prints the manual-relaunch hint, and with
    ``argv=None`` (no launcher found at all) the snippet is that hint alone.
    The update itself is already complete by this point, so no branch here
    can change the update's outcome — the design revision 20 decision is
    comfort, not correctness.
    """
    hint = f"echo {_MANUAL_RELAUNCH_HINT!r} >&2"
    if argv is None:
        return hint
    command = " ".join(shlex.quote(part) for part in argv)
    if sys.platform == "darwin":
        apple = command.replace("\\", "\\\\").replace('"', '\\"')
        osascript = f'tell application "Terminal" to do script "{apple}"'
        return f"( osascript -e {shlex.quote(osascript)} >/dev/null || {hint} ) &"
    quoted = shlex.quote(command)
    return (
        f"cmd={quoted}; "
        'if [ -z "$DISPLAY$WAYLAND_DISPLAY" ]; then '
        f"{hint}; "
        "elif command -v x-terminal-emulator >/dev/null 2>&1; then "
        'x-terminal-emulator -e sh -c "$cmd" & '
        "elif command -v gnome-terminal >/dev/null 2>&1; then "
        'gnome-terminal -- sh -c "$cmd" & '
        "elif command -v konsole >/dev/null 2>&1; then "
        'konsole -e sh -c "$cmd" & '
        "elif command -v xterm >/dev/null 2>&1; then "
        'xterm -e sh -c "$cmd" & '
        f"else {hint}; fi"
    )


def _windows_relaunch_snippet(argv: list[str] | None) -> str:
    """A PowerShell snippet that launches ``argv`` in a NEW console window.

    ``Start-Process`` resolves a bare command name through PATH (+PATHEXT) and
    opens its own console, so the relaunched TUI never shares the window with
    the user's shell.  The target is validated BEFORE launching (design
    revision 22 ④): an absolute path goes through ``[IO.File]::Exists()`` —
    .NET returns False for a dead drive where ``Test-Path`` throws
    DriveNotFound (the 现场「驱动器不存在」记录 §5 D3) — and a bare command
    name through ``Get-Command``; a dead target degrades to the manual-relaunch
    hint instead of a screenful of drive errors.  With ``argv=None`` (no
    launcher found), the snippet is that hint alone — never an execution of a
    known-bad path.
    """
    if argv is None:
        return f"Write-Host {_ps_quote(_MANUAL_RELAUNCH_HINT)}"
    exe, *args = argv
    exe_literal = _ps_quote(exe)
    # A path-qualified target is probed by .NET existence; a bare name by
    # PATH resolution — both answer "usable?" without drive-resolution errors.
    if "\\" in exe or "/" in exe:
        probe = f"[IO.File]::Exists({exe_literal})"
    else:
        probe = f"($null -ne (Get-Command -Name {exe_literal} -CommandType Application -ErrorAction SilentlyContinue))"
    snippet = f"if ({probe}) {{ Start-Process -FilePath {exe_literal}"
    if args:
        snippet += f" -ArgumentList {', '.join(_ps_quote(arg) for arg in args)}"
    snippet += f" }} else {{ Write-Host {_ps_quote(_MANUAL_RELAUNCH_HINT)} }}"
    return snippet


def build_posix_wrapper(
    package_path: str,
    version: str,
    relaunch: str,
    parent_pid: int,
    failures: Path,
    fake_marker: Path,
) -> list[str]:
    """The sh wrapper: wait for the parent, install the LOCAL package, relaunch.

    The package was downloaded by the flow (design revision 21); the wrapper
    extracts it to a temp dir and runs the packaged ``aixcoding-cli install``
    — the same step the internal install script performs for a ``--from``
    package, now without the script round-trip.  There is no digest step: the
    frozen contract's ``artifact`` carries none (design revision 24).  The
    fake-install knob (``AIXCODING_UPDATE_FAKE_INSTALL=1``) short-circuits
    everything between the parent wait and the relaunch: it appends one line
    to the marker file and relaunches, so the full chain (download → ready
    dialog → exit → wrapper → new window) can be rehearsed without touching
    a real install.
    """
    tally = shlex.quote(str(failures))
    marker = shlex.quote(str(fake_marker))
    package = shlex.quote(package_path)
    version_literal = shlex.quote(version)
    # The tally append is silenced (revision 22 ①): a failures file on a dead
    # drive must not mask the real failure message that follows it.
    fail = f"date +%s >> {tally} 2>/dev/null || true; echo {_FAILURE_MESSAGE!r} >&2; echo {_PROMPT_HINT!r} >&2; exit 1"
    statements = [
        f"while kill -0 {parent_pid} 2>/dev/null; do sleep 0.2; done",
        (
            f'if [ "$AIXCODING_UPDATE_FAKE_INSTALL" = "1" ]; then '
            f'mkdir -p "$(dirname {marker})"; printf \'%s %s\\n\' "$(date +%s)" {version_literal} >> {marker}; '
            f"{relaunch}\nexit 0; fi"
        ),
        f'work=$(mktemp -d "${{TMPDIR:-/tmp}}/aixcoding-update.XXXXXX") || {{ {fail}; }}',
        "ok=1",
        f"case {package} in",
        "  *.zip) command -v unzip >/dev/null 2>&1 && unzip -q " + package + ' -d "$work" || ok=0 ;;',
        f'  *) tar -xzf {package} -C "$work" || ok=0 ;;',
        "esac",
        (
            f'if [ "$ok" = 1 ] && [ -f "$work/aixcoding-cli" ]; then '
            f'chmod +x "$work/aixcoding-cli"; '
            f'if (cd "$work" && ./aixcoding-cli install </dev/null); then '
            f'rm -rf "$work"; {relaunch}\nexit 0; fi; fi'
        ),
        'rm -rf "$work"',
        fail,
    ]
    script = "\n".join(statements)
    return ["sh", "-c", script]


def build_windows_wrapper(
    package_path: str,
    version: str,
    relaunch: str,
    parent_pid: int,
    failures: Path,
    fake_marker: Path,
) -> list[str]:
    """The PowerShell wrapper: wait for the parent, install the LOCAL package, relaunch.

    ``Expand-Archive`` handles the Windows package (a zip); ``-ErrorAction
    Stop`` on it and ``throw`` on every hand check keep the whole install
    inside one catch block that tallies and stops — the relaunch sits
    OUTSIDE the try (peer review F6): a Start-Process failure must not tally
    "update failed" — the install itself has already succeeded by then.
    The fake-install knob mirrors the POSIX wrapper (design revision 21).
    """
    tally = _ps_quote(str(failures))
    marker = _ps_quote(str(fake_marker))
    package = _ps_quote(package_path)
    version_literal = _ps_quote(version)
    statements = [
        f"while (Get-Process -Id {parent_pid} -ErrorAction SilentlyContinue) {{ Start-Sleep -Milliseconds 200 }}",
        (
            f"if ($env:AIXCODING_UPDATE_FAKE_INSTALL -eq '1') {{ "
            f"try {{ Add-Content -LiteralPath {marker} -Value ((Get-Date -Format o) + ' ' + {version_literal}) "
            f"-ErrorAction SilentlyContinue }} catch {{ }}; "
            f"{relaunch}\nexit 0 }}"
        ),
        "$work = Join-Path ([System.IO.Path]::GetTempPath()) ('aixcoding-update-' + [guid]::NewGuid().ToString('N'))",
        "try {",
        f"Expand-Archive -LiteralPath {package} -DestinationPath $work -ErrorAction Stop",
        "$exe = Join-Path $work 'aixcoding-cli.exe'",
        "if (-not (Test-Path -LiteralPath $exe)) { throw '包内未找到 aixcoding-cli.exe' }",
        "Push-Location $work",
        (
            "try { & .\\aixcoding-cli.exe install; "
            "if ($LASTEXITCODE -ne 0) { throw ('安装命令失败（退出码 ' + $LASTEXITCODE + '）') } } "
            "finally { Pop-Location }"
        ),
        "Remove-Item -Recurse -Force $work -ErrorAction SilentlyContinue",
        "}",
        "catch {",
        "Remove-Item -Recurse -Force $work -ErrorAction SilentlyContinue",
        (
            # The tally must never mask the real failure: -LiteralPath (no
            # wildcard semantics), SilentlyContinue, and its own try/catch
            # (现场「驱动器不存在」记录 §5 D4, design revision 22 ①).
            f"try {{ Add-Content -LiteralPath {tally} -Value (Get-Date -Format o) "
            f"-ErrorAction SilentlyContinue }} catch {{ }}; "
            f"Write-Error {_ps_quote(_FAILURE_MESSAGE)}; Write-Host {_ps_quote(_PROMPT_HINT)}; exit 1"
        ),
        "}",
        relaunch,
    ]
    script = "\n".join(statements)
    return ["powershell", "-NoProfile", "-Command", script]


def build_wrapper(
    session_id: str | None,
    parent_pid: int,
    config_dir: Path,
    package_path: Path,
    version: str,
) -> list[str]:
    """The detached wrapper's argv for this platform (design §3.4, revision 21)."""
    argv = relaunch_argv(session_id)
    from chrys.service.aixcoding.update.state import failures_path

    if sys.platform == "win32":
        return build_windows_wrapper(
            str(package_path),
            version,
            _windows_relaunch_snippet(argv),
            parent_pid,
            failures_path(config_dir),
            fake_install_marker_path(config_dir),
        )
    return build_posix_wrapper(
        str(package_path),
        version,
        _posix_relaunch_snippet(argv),
        parent_pid,
        failures_path(config_dir),
        fake_install_marker_path(config_dir),
    )


def fake_install_marker_path(config_dir: Path) -> Path:
    """The marker the fake-install knob appends to (next to the D2 files)."""
    return config_dir / "update-fake-install-ok"


def spawn_wrapper(argv: list[str]) -> subprocess.Popen[bytes]:
    """Detach the wrapper so it outlives the TUI, keeping this terminal for its output."""
    if sys.platform == "win32":
        # Same console (the output stays visible after the TUI exits), own
        # process group (Ctrl+C in the terminal does not cut the update short).
        return subprocess.Popen(argv, stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    # New session: survives the TUI's death, keeps the inherited stdout.
    # The argv is built in this module, never from user input (the directory-level
    # S603 exemption in pyproject.toml is registered as C173).
    return subprocess.Popen(argv, stdin=subprocess.DEVNULL, start_new_session=True)


def start_update_and_exit(
    session_id: str | None,
    config_dir: Path,
    exit_app: Callable[[], object],
    *,
    package_path: Path,
    version: str = "",
    parent_pid: int | None = None,
) -> bool:
    """Spawn the detached wrapper and exit the TUI; False when the wrapper could not start.

    ``exit_app`` is expected to be ``ChrysApp.exit``; it runs only after the
    wrapper is alive, so a spawn failure leaves the session untouched.
    """
    pid = os.getpid() if parent_pid is None else parent_pid
    try:
        argv = build_wrapper(session_id, pid, config_dir, package_path, version)
        process = spawn_wrapper(argv)
    except Exception:
        _log.error("自动更新启动失败：更新助手未能启动，本次不会退出程序。")
        _detail_log.log(_DETAIL_LEVEL, "自动更新启动失败：更新助手未能启动，本次不会退出程序。", exc_info=True)
        return False
    _detail_log.log(_DETAIL_LEVEL, "更新助手已启动（pid %s）：%s", process.pid, argv)
    exit_app()
    return True
