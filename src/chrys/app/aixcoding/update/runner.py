# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Exit-and-launch-the-installer orchestration (design §3.4, revisions 33/34).

"Update now" hands the work to a detached wrapper process and exits the TUI:
the native installer refuses to run while a Chrys instance is alive, so the
wrapper first waits for this process to disappear, then starts the installer
the way a double-click would — macOS ``open <pkg>``, Linux ``xdg-open <deb>``,
Windows ``Start-Process <exe>``.  The package given here is already the
unpacked installer: the release zip that carries it is downloaded, verified
and unpacked by ``flow`` (revision 34), never by this wrapper.  From that
moment the OS installer owns the flow (privilege prompt, wizard, progress):
Chrys does not install, does not watch, does not judge success and does not
relaunch; the user reopens the app when the wizard is done.

The archive channel is retired together with its machinery: no extraction, no
"find the packaged ``aixcoding-cli``", no ``install`` subprocess, no install
log, no relaunch argv (revision 33 supersedes revisions 21 and 25-30 for the
packaging side).  What the installer does afterwards — upgrade in place,
remove the previous version, ask for administrator rights — belongs to the
installer and the user; this module neither knows nor judges it.

A launch failure prints the failure sentence, the package path and the
conditional prompt hint, then exits 1 (design Q4: report and stop — revision
32 retired the failure tally, so the next start simply checks again).
``AIXCODING_UPDATE_FAKE_INSTALL=1`` rehearses the chain without launching
anything: it records the version in the marker file, prints the fake-install
notice with the package path, and exits 0, so a developer's real installation
is never touched.

Design: aixcoding/docs/batches/auto-update/design.md
"""

from __future__ import annotations

import base64
import logging
import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

# AIxCoding logging (batches/logging-coverage): the update domain rides the
# aixcoding tree (ADR-0017, DEVELOPMENT.md §9) -- a wrapper that fails to
# start right after the user chose "update now" is a user-facing ERROR.
_log = logging.getLogger("aixcoding.update")
_detail_log = logging.getLogger("aixcoding.detail.update")
_DETAIL_LEVEL = 5  # mirrors diagnostics.logging_support (session.py precedent)

if TYPE_CHECKING:
    from collections.abc import Callable

#: Every wrapper message is ASCII on purpose (design revision 35, peer review
#: B2): ASCII bytes are identical under every console code page (936 / 65001 /
#: 437), so the text reads correctly no matter where the encoding breaks — and
#: this is the language the pre-revision-34 wrapper already used
#: (``Update failed - see the output above.``).  The package PATH may still hold
#: non-ASCII (a Chinese account name), which is why the Windows wrapper keeps
#: ``WriteConsoleW`` for it.
_LAUNCH_FAILED_MESSAGE = (
    "AIxCoding could not start the installer. Double-click the package below to install it manually."
)
_MISSING_PACKAGE_MESSAGE = "The package is gone (it may have been cleaned up). Start the update again."
_PACKAGE_HINT = "Package: {path}"
# The wrapper outlives the TUI detached, so whether this hint lands before or
# after the shell's prompt is a race: phrase it conditionally (the prompt may
# already be on screen) — owner decision, design revision 10.
_PROMPT_HINT = "If no command prompt reappears, press Enter to return to it."
_FAKE_INSTALL_NOTICE = "Fake install: the installer was not started."


def _ps_quote(value: str) -> str:
    """A PowerShell single-quoted literal: embedded single quotes double."""
    return "'" + value.replace("'", "''") + "'"


def _ps_encoded_command(script: str) -> str:
    """The ``-EncodedCommand`` payload: base64 of the UTF-16LE script.

    With the script in this form the process boundary carries ASCII only, so no
    console/ANSI code page is involved in argv and PowerShell decodes the UTF-16
    itself (design revision 35, peer review B2).  ``powershell.exe`` 5.1 and
    ``pwsh`` both accept it; the 32K command-line limit leaves ample room for
    this script.
    """
    return base64.b64encode(script.encode("utf-16-le")).decode("ascii")


#: PowerShell prelude for the Windows wrapper.  Every user-facing line goes
#: through ``WriteConsoleW``, which writes UTF-16 straight to the console handle
#: and ignores the console code page (936 / 65001 / 437); when the console is
#: redirected or absent the call fails and the ``[Console]`` fallback takes over.
#: Both halves are best-effort by design: a hardened host that blocks ``Add-Type``
#: still prints through the fallback (design revision 35, peer review B2).
_WINDOWS_CONSOLE_HELPER = r"""
function Write-UpdateMessage([string]$text, [bool]$toError) {
    try {
        if (-not ('AIxCoding.ConsoleIo' -as [type])) {
            Add-Type -Namespace AIxCoding -Name ConsoleIo -MemberDefinition @'
[DllImport("kernel32.dll", SetLastError = true)]
public static extern System.IntPtr GetStdHandle(int nStdHandle);
[DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
public static extern bool WriteConsoleW(System.IntPtr h, string s, int len, out int written, System.IntPtr reserved);
'@
        }
        $handle = [AIxCoding.ConsoleIo]::GetStdHandle($(if ($toError) { -12 } else { -11 }))
        $line = $text + "`r`n"
        $written = 0
        if ([AIxCoding.ConsoleIo]::WriteConsoleW($handle, $line, $line.Length, [ref]$written, [IntPtr]::Zero)) {
            return
        }
    } catch { }
    if ($toError) { [Console]::Error.WriteLine($text) } else { [Console]::Out.WriteLine($text) }
}
""".strip()


def posix_installer_snippet(package_path: str) -> str:
    """The sh command that starts the installer the way a double-click would.

    macOS hands the ``.pkg`` to Installer.app (which asks for administrator
    rights itself); Linux hands the ``.deb`` to the desktop's package frontend
    through ``xdg-open``.  A minimal/headless box has no handler — the wrapper
    then prints the path and stops, which is the documented downgrade.
    """
    quoted = shlex.quote(package_path)
    if sys.platform == "darwin":
        return f"open {quoted}"
    return f"xdg-open {quoted}"


def windows_installer_snippet(package_path: str) -> str:
    """The PowerShell expression that starts the ``.exe`` installer (UI/UAC shown)."""
    return f"Start-Process -FilePath {_ps_quote(package_path)} -ErrorAction Stop"


def build_posix_wrapper(
    package_path: str,
    version: str,
    parent_pid: int,
    fake_marker: Path,
    launcher: str,
) -> list[str]:
    """The sh wrapper: wait for the parent, then start the installer and exit.

    ``launcher`` is the double-click equivalent (``open`` / ``xdg-open``),
    injected so tests can assert the exact command without a desktop session.
    Nothing is captured and nothing is judged after the launch: the process
    belongs to the OS installer once it starts.
    """
    marker = shlex.quote(str(fake_marker))
    package = shlex.quote(package_path)
    version_literal = shlex.quote(version)
    package_hint = shlex.quote(_PACKAGE_HINT.format(path=package_path))
    missing = f"echo {_MISSING_PACKAGE_MESSAGE!r} >&2; echo {package_hint} >&2; echo {_PROMPT_HINT!r} >&2; exit 1"
    failed = f"echo {_LAUNCH_FAILED_MESSAGE!r} >&2; echo {package_hint} >&2; echo {_PROMPT_HINT!r} >&2; exit 1"
    statements = [
        f"while kill -0 {parent_pid} 2>/dev/null; do sleep 0.2; done",
        (
            f'if [ "$AIXCODING_UPDATE_FAKE_INSTALL" = "1" ]; then '
            f'mkdir -p "$(dirname {marker})"; printf \'%s %s\\n\' "$(date +%s)" {version_literal} >> {marker}; '
            f"echo {_FAKE_INSTALL_NOTICE!r} {package_hint} >&2; "
            "exit 0; fi"
        ),
        f"[ -f {package} ] || {{ {missing}; }}",
        # The launcher's own chatter (GTK/dconf warnings, xdg-open notices)
        # must not scroll the shell the user just got back; only a non-zero
        # exit is worth reporting.
        f"if {launcher} >/dev/null 2>&1; then exit 0; fi",
        failed,
    ]
    return ["sh", "-c", "\n".join(statements)]


def build_windows_wrapper(
    package_path: str,
    version: str,
    parent_pid: int,
    fake_marker: Path,
    launcher: str,
) -> list[str]:
    """The PowerShell wrapper: wait for the parent, then start the ``.exe`` installer.

    Delivery and output are both encoding-proof (design revision 35, peer review
    B2): the script travels as ``-EncodedCommand`` (ASCII argv, UTF-16 inside) and
    every user-facing line goes through ``WriteConsoleW`` (console code page
    ignored).  ``Start-Process`` detaches the installer into its own UI
    (UAC/SmartScreen prompts are the user's business); the wrapper does not wait
    for it, does not read an exit code and does not relaunch.
    """
    marker = _ps_quote(str(fake_marker))
    package = _ps_quote(package_path)
    version_literal = _ps_quote(version)
    package_hint = _ps_quote(_PACKAGE_HINT.format(path=package_path))
    missing = (
        f"Write-UpdateMessage {_ps_quote(_MISSING_PACKAGE_MESSAGE)} $true; "
        f"Write-UpdateMessage {package_hint} $true; "
        f"Write-UpdateMessage {_ps_quote(_PROMPT_HINT)} $false; "
        "exit 1"
    )
    failed = (
        f"Write-UpdateMessage {_ps_quote(_LAUNCH_FAILED_MESSAGE)} $true; "
        "if ($_.Exception.Message) { Write-UpdateMessage $_.Exception.Message $true }; "
        f"Write-UpdateMessage {package_hint} $true; "
        f"Write-UpdateMessage {_ps_quote(_PROMPT_HINT)} $false; "
        "exit 1"
    )
    statements = [
        f"while (Get-Process -Id {parent_pid} -ErrorAction SilentlyContinue) {{ Start-Sleep -Milliseconds 200 }}",
        (
            f"if ($env:AIXCODING_UPDATE_FAKE_INSTALL -eq '1') {{ "
            f"try {{ [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName({marker})) | Out-Null; "
            f"Add-Content -LiteralPath {marker} -Value ((Get-Date -Format o) + ' ' + {version_literal}) "
            f"-ErrorAction SilentlyContinue }} catch {{ }}; "
            f"Write-UpdateMessage ({_ps_quote(_FAKE_INSTALL_NOTICE)} + ' ' + {package_hint}) $false; "
            "exit 0 }"
        ),
        f"if (-not [IO.File]::Exists({package})) {{ {missing} }}",
        f"try {{ {launcher} }} catch {{ {failed} }}",
    ]
    script = "\n".join([_WINDOWS_CONSOLE_HELPER, *statements])
    return ["powershell", "-NoProfile", "-EncodedCommand", _ps_encoded_command(script)]


def build_wrapper(
    parent_pid: int,
    config_dir: Path,
    package_path: Path,
    version: str,
) -> list[str]:
    """The detached wrapper's argv for this platform (design §3.4, revision 33)."""
    marker = fake_install_marker_path(config_dir)
    if sys.platform == "win32":
        return build_windows_wrapper(
            str(package_path), version, parent_pid, marker, windows_installer_snippet(str(package_path))
        )
    return build_posix_wrapper(
        str(package_path), version, parent_pid, marker, posix_installer_snippet(str(package_path))
    )


def fake_install_marker_path(config_dir: Path) -> Path:
    """The marker the fake-install knob appends to."""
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
    config_dir: Path,
    exit_app: Callable[[], object],
    *,
    package_path: Path,
    version: str = "",
    parent_pid: int | None = None,
) -> bool:
    """Spawn the detached wrapper and exit the TUI; False when the wrapper could not start.

    ``exit_app`` is expected to be ``ChrysApp.exit``; it runs only after the
    wrapper is alive, so a spawn failure leaves the session untouched.  There
    is no session to restore: the flow no longer relaunches the TUI.
    """
    pid = os.getpid() if parent_pid is None else parent_pid
    try:
        argv = build_wrapper(pid, config_dir, package_path, version)
        process = spawn_wrapper(argv)
    except Exception:
        _log.error("自动更新启动失败：更新助手未能启动，本次不会退出程序。")
        _detail_log.log(_DETAIL_LEVEL, "自动更新启动失败：更新助手未能启动，本次不会退出程序。", exc_info=True)
        return False
    _detail_log.log(_DETAIL_LEVEL, "更新助手已启动（pid %s）：%s", process.pid, argv)
    exit_app()
    return True
