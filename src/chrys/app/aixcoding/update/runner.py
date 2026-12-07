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

_FAILURE_MESSAGE = "更新失败——输出见下方。"
# The wrapper outlives the TUI detached, so whether this hint lands before or
# after the shell's prompt is a race: phrase it conditionally (the prompt may
# already be on screen) — owner decision, design revision 10.
_PROMPT_HINT = "如未出现命令提示符，请按回车返回命令行。"
_MANUAL_RELAUNCH_HINT = f"更新完成。当前环境无法打开新终端窗口，请手动运行 {APP_COMMAND} 启动。"
# The install step's stdout/stderr is captured to a log instead of leaking
# into the shell the user just got back: success stays silent, failure replays
# the log to the terminal and points at the file for a fuller post-mortem.
_INSTALL_LOG_NAME = "install.log"
_LOG_HINT = "完整安装日志：{path}"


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
        return f"( osascript -e {shlex.quote(osascript)} >/dev/null 2>&1 || {hint} ) &"
    quoted = shlex.quote(command)
    return (
        f"cmd={quoted}; "
        'if [ -z "$DISPLAY$WAYLAND_DISPLAY" ]; then '
        f"{hint}; "
        # The emulator's own startup noise (GTK canberra / AT-SPI dconf
        # warnings on GNOME) must not scroll the shell that just got its
        # prompt back — silence the launcher's stderr, not the TUI in the
        # new window (that TUI keeps its own terminal).
        "elif command -v x-terminal-emulator >/dev/null 2>&1; then "
        'x-terminal-emulator -e sh -c "$cmd" >/dev/null 2>&1 & '
        "elif command -v gnome-terminal >/dev/null 2>&1; then "
        'gnome-terminal -- sh -c "$cmd" >/dev/null 2>&1 & '
        "elif command -v konsole >/dev/null 2>&1; then "
        'konsole -e sh -c "$cmd" >/dev/null 2>&1 & '
        "elif command -v xterm >/dev/null 2>&1; then "
        'xterm -e sh -c "$cmd" >/dev/null 2>&1 & '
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
    log_path: Path,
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

    The install command's output is captured to ``log_path`` (design revision
    25): success stays silent so the inherited terminal looks normally
    finished, failure replays the log to stderr and prints the log path —
    nothing about the install is lost, it just does not scroll the user's
    shell after its prompt has returned.
    """
    tally = shlex.quote(str(failures))
    marker = shlex.quote(str(fake_marker))
    package = shlex.quote(package_path)
    version_literal = shlex.quote(version)
    log = shlex.quote(str(log_path))
    log_hint = shlex.quote(_LOG_HINT.format(path=log_path))
    # One failure fragment, shared by every early exit.  Output order (peer
    # review #5, revision 27): failure sentence → captured log → log path →
    # conditional prompt hint.  The tally append is silenced (revision 22 ①)
    # so a failures file on a dead drive cannot mask the real message.
    fail = (
        # Cleanup first (peer review #1 revision 30): `fail` ends in exit 1,
        # so a trailing standalone `rm -rf "$work"` would never run and every
        # failed install leaked its extracted tree into $TMPDIR.  Guard against
        # an unset $work (mktemp itself may have failed) and never let cleanup
        # mask the real failure message.
        '[ -n "$work" ] && rm -rf "$work" 2>/dev/null || true; '
        f"date +%s >> {tally} 2>/dev/null || true; "
        f"echo {_FAILURE_MESSAGE!r} >&2; "
        f"[ -f {log} ] && cat {log} >&2 || true; "
        f"echo {log_hint} >&2; "
        f"echo {_PROMPT_HINT!r} >&2; "
        "exit 1"
    )
    statements = [
        f"while kill -0 {parent_pid} 2>/dev/null; do sleep 0.2; done",
        (
            f'if [ "$AIXCODING_UPDATE_FAKE_INSTALL" = "1" ]; then '
            f'mkdir -p "$(dirname {marker})"; printf \'%s %s\\n\' "$(date +%s)" {version_literal} >> {marker}; '
            f"{relaunch}\nexit 0; fi"
        ),
        f'work=$(mktemp -d "${{TMPDIR:-/tmp}}/aixcoding-update.XXXXXX") || {{ {fail}; }}',
        f'mkdir -p "$(dirname {log})" || {{ {fail}; }}',
        # Truncate ONCE here (peer review #4): both extraction and install
        # append to this log, so warnings survive and a retry starts fresh.
        f": > {log} || {{ {fail}; }}",
        "ok=1",
        f"case {package} in",
        # An absent extractor is fatal; a non-zero exit with files extracted
        # is only a warning — unzip/tar both use 1 for "warnings" (peer review
        # #2, revision 27).  The file check below is the real verdict.  Both
        # archive flavours stay supported (owner: packages may be zip OR tar).
        (
            "  *.zip) if command -v unzip >/dev/null 2>&1; then "
            f"unzip -q {package} -d \"$work\" 2>>{log} || echo 'unzip 返回非 0，继续（由包内文件检查裁决）' >>{log}; "
            f"else echo 'unzip 不可用' >>{log}; ok=0; fi ;;"
        ),
        (
            "  *) if command -v tar >/dev/null 2>&1; then "
            f"tar -xzf {package} -C \"$work\" 2>>{log} || echo 'tar 返回非 0，继续（由包内文件检查裁决）' >>{log}; "
            f"else echo 'tar 不可用' >>{log}; ok=0; fi ;;"
        ),
        "esac",
        (
            # Root-first, then recursive (peer review #2 revision 30): a
            # package may carry several same-named files; find's traversal
            # order is filesystem-dependent, so the canonical root location
            # wins.  `find` is POSIX mandatory; `head -n 1` avoids non-POSIX
            # -quit.
            f'exe="$work/aixcoding-cli"; '
            f'if [ ! -f "$exe" ]; then '
            f'exe=$(find "$work" -type f -name aixcoding-cli -print 2>>{log} | head -n 1); '
            "fi; "
            f'if [ "$ok" = 1 ] && [ -n "$exe" ] && [ -f "$exe" ]; then '
            f'chmod +x "$exe"; '
            f'if (cd "$(dirname "$exe")" && ./aixcoding-cli install >>{log} 2>&1 </dev/null); then '
            f'rm -rf "$work"; {relaunch}\nexit 0; '
            f"else {fail}; fi; fi"
        ),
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
    log_path: Path,
) -> list[str]:
    """The PowerShell wrapper: wait for the parent, install the LOCAL package, relaunch.

    ``Expand-Archive`` handles the Windows package (a zip); ``-ErrorAction
    Stop`` on it and ``throw`` on every hand check keep the whole install
    inside one catch block that tallies and stops — the relaunch sits
    OUTSIDE the try (peer review F6): a Start-Process failure must not tally
    "update failed" — the install itself has already succeeded by then.
    The fake-install knob mirrors the POSIX wrapper (design revision 21).

    Like POSIX, the install output is captured to ``log_path`` (revision 25):
    success is silent, failure replays the log and prints its path.

    The Windows package format is frozen to ``.zip`` (design revision 28):
    ``Expand-Archive`` ships with PowerShell 5.0+ and needs no host tool.
    A non-zip manifest is a contract violation and fails loudly — no probing
    for ``tar.exe``, whose presence varies across Windows installations.
    """
    tally = _ps_quote(str(failures))
    marker = _ps_quote(str(fake_marker))
    package = _ps_quote(package_path)
    version_literal = _ps_quote(version)
    log = _ps_quote(str(log_path))
    log_hint = _ps_quote(_LOG_HINT.format(path=log_path))
    # Frozen contract (design revision 28): Windows = zip only.  Expand-Archive
    # is built into PowerShell 5.0+ (guaranteed on Windows 10+), unlike tar.exe
    # (optional since Win10 1803, absent on many Server images).  A non-zip URL
    # is a backend contract violation: fail with an actionable message instead
    # of adding an environment probe that drifts from machine to machine.
    if package_path.lower().endswith(".zip"):
        extract = f"Expand-Archive -LiteralPath {package} -DestinationPath $work -ErrorAction Stop"
    else:
        extract = f"throw ('包格式与平台不符：Windows 仅支持 .zip 离线包；收到 ' + {package} + '；请核对 artifact.url')"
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
        # Create the log DIR before extraction; the file itself is created by
        # the first >>* write.  Deliberately no Set-Content here: PowerShell
        # 5.1's Set-Content writes UTF-16LE while 7 writes UTF-8, and >>* uses
        # the console encoding — pre-writing the file would give a mixed-
        # encoding log on one of them (design revision 28).  Remove a stale
        # log so a retry starts fresh; the encoding stays whatever >>* emits.
        (
            f"try {{ New-Item -ItemType Directory -Force -Path (Split-Path -Parent {log}) "
            f"-ErrorAction SilentlyContinue | Out-Null }} catch {{ }}"
        ),
        f"Remove-Item -LiteralPath {log} -ErrorAction SilentlyContinue",
        extract,
        # Root-first, then recursive (peer review #2 revision 30): a package
        # may carry several same-named files; the canonical root one wins.
        # Get-ChildItem -Recurse is built into PowerShell 3.0+, no host tool.
        "$exe = Join-Path $work 'aixcoding-cli.exe'",
        (
            "if (-not (Test-Path -LiteralPath $exe)) { "
            "$exe = @(Get-ChildItem -LiteralPath $work -Recurse "
            "-Filter 'aixcoding-cli.exe' -File -ErrorAction SilentlyContinue "
            "| Select-Object -First 1)[0].FullName }"
        ),
        "if (-not $exe -or -not (Test-Path -LiteralPath $exe)) { throw '包内未找到 aixcoding-cli.exe' }",
        "Push-Location (Split-Path -Parent $exe)",
        # A silently unwritable log would swallow install output while
        # $LASTEXITCODE could still be 0 — a false success (peer review #6).
        (
            f"try {{ $probe = [IO.File]::Open({log}, [IO.FileMode]::Append, [IO.FileAccess]::Write); "
            "$probe.Close() } catch { throw ('安装日志不可写：' + $_.Exception.Message) }"
        ),
        (
            # >>* appends every stream of the native command to the same log
            # (revision 27); success prints nothing, failure replays it below.
            "try { & .\\aixcoding-cli.exe install >>* " + log + "; "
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
            # Failure output order (peer review #5, revision 27): sentence →
            # log → path → hint.  Console.Error.WriteLine instead of
            # Write-Error (peer review #1): no per-line record wrapping, no
            # dependence on $ErrorActionPreference.
            f"[Console]::Error.WriteLine({_ps_quote(_FAILURE_MESSAGE)}); "
            # Surface the exception itself (design revision 28): a contract
            # violation thrown before install has an empty/absent log, so the
            # reason would otherwise be swallowed and the user sees only the
            # generic failure sentence.
            "if ($_.Exception.Message) { [Console]::Error.WriteLine($_.Exception.Message) }; "
            f"if (Test-Path -LiteralPath {log}) {{ Get-Content -LiteralPath {log} "
            f"| ForEach-Object {{ [Console]::Error.WriteLine($_) }} }}; "
            f"Write-Host {log_hint}; "
            f"Write-Host {_ps_quote(_PROMPT_HINT)}; exit 1"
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

    log_path = install_log_path(config_dir, version)
    if sys.platform == "win32":
        return build_windows_wrapper(
            str(package_path),
            version,
            _windows_relaunch_snippet(argv),
            parent_pid,
            failures_path(config_dir),
            fake_install_marker_path(config_dir),
            log_path,
        )
    return build_posix_wrapper(
        str(package_path),
        version,
        _posix_relaunch_snippet(argv),
        parent_pid,
        failures_path(config_dir),
        fake_install_marker_path(config_dir),
        log_path,
    )


def fake_install_marker_path(config_dir: Path) -> Path:
    """The marker the fake-install knob appends to (next to the D2 files)."""
    return config_dir / "update-fake-install-ok"


def install_log_path(config_dir: Path, version: str) -> Path:
    """Where the packaged install command's output is captured.

    Beside the package in ``<config_dir>/updates/<version>/`` — a stable path
    the user can open after a failed update even though the wrapper has long
    since exited.  Success leaves the log on disk but prints nothing to the
    terminal; failure replays it (see the build_*_wrapper functions).
    """
    # Resolve defensively: the production config_dir is already absolute
    # (get_platform().config_dir is real_path(...)), but a relative caller
    # would turn this into a path under the wrapper's extraction directory
    # once install does `cd "$(dirname "$exe")"` — the log would be deleted
    # before the user could ever replay it (final review #1).
    return (config_dir / "updates" / version / _INSTALL_LOG_NAME).resolve()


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
