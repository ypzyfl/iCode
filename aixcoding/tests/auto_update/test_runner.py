# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Runner tests: wrapper command construction per OS, the local-package install
step, the fake-install escape hatch, and the detached wait-install-relaunch
order end-to-end (POSIX only — the Windows sequence depends on real console
behaviour; R13 skip, design §10, revision 21).

Design: aixcoding/docs/batches/auto-update/design.md §3.4
"""

from __future__ import annotations

import io
import shlex
import subprocess
import sys
import tarfile
import time
from pathlib import Path

import pytest

from chrys.app.aixcoding.update import runner as runner_module
from chrys.app.aixcoding.update.runner import (
    build_posix_wrapper,
    build_windows_wrapper,
    fake_install_marker_path,
    relaunch_argv,
    spawn_wrapper,
)

WIN32 = sys.platform == "win32"

# POSIX wrapper e2e needs sh; Windows CI asserts the command string only,
# real-console e2e is manual smoke item 8.
_NEEDS_SH = pytest.mark.skipif(
    WIN32,
    reason="POSIX wrapper e2e needs sh; Windows CI asserts the command string only (manual smoke item 8)",
)


def _make_fake_package(tmp_path: Path, *, install_writes: Path | None = None) -> Path:
    """A tar.gz whose ``aixcoding-cli install`` records success (e2e stand-in)."""
    if install_writes is not None:
        body = f'#!/bin/sh\ncase "$1" in install) echo ok > {shlex.quote(str(install_writes))};; esac\n'
    else:
        body = '#!/bin/sh\ncase "$1" in install) exit 1;; esac\n'
    package = tmp_path / "AIxCoding-9.9.9.tar.gz"
    with tarfile.open(package, mode="w:gz") as archive:
        payload = body.encode("utf-8")
        info = tarfile.TarInfo(name="aixcoding-cli")
        info.size = len(payload)
        info.mode = 0o755
        archive.addfile(info, io.BytesIO(payload))
    return package


def _build(
    tmp_path: Path,
    package: str,
    relaunch: str,
    parent_pid: int,
) -> list[str]:
    return build_posix_wrapper(
        package,
        "9.9.9",
        relaunch,
        parent_pid,
        tmp_path / "update-failures",
        fake_install_marker_path(tmp_path),
    )


def test_posix_wrapper_shape(tmp_path: Path) -> None:
    argv = _build(tmp_path, str(tmp_path / "pkg.tar.gz"), "/bin/aixcoding-cli -s s1", 4242)

    assert argv[0:2] == ["sh", "-c"]
    script = argv[2]
    assert "while kill -0 4242 2>/dev/null" in script, "wait for the parent first (installer blocks otherwise)"
    assert "AIXCODING_UPDATE_FAKE_INSTALL" in script, "the local-debugging escape hatch (revision 21)"
    assert 'mkdir -p "$(dirname ' in script, "a spaced path must survive the fake-install mkdir (peer review P4)"
    assert "tar -xzf" in script and "unzip -q" in script, "both archive flavours the manifest may hand out"
    assert "./aixcoding-cli install" in script, "the packaged installer is the single install step"
    assert "/bin/aixcoding-cli -s s1" in script
    assert "exec" not in script, "the relaunch never takes over the wrapper's terminal (revision 20)"
    assert ">> " in script and "update-failures" in script, "a failure appends one tally line"
    assert ">> " in script and "2>/dev/null || true" in script, (
        "the tally append is silenced so a dead drive cannot mask the failure (revision 22 ①)"
    )
    assert "如未出现命令提示符" in script, "the failure prints the conditional prompt hint (revision 10)"
    assert "update-skip-today" not in script, "the wrapper never deletes the flow's state files (design D2)"


def test_posix_wrapper_has_no_digest_step(tmp_path: Path) -> None:
    """Design revision 24: the contract carries no digest — no hash step anywhere."""
    argv = _build(tmp_path, str(tmp_path / "pkg.tar.gz"), "/bin/aixcoding-cli", 4242)

    assert "shasum" not in argv[2] and "sha256sum" not in argv[2]


def test_posix_relaunch_snippet_opens_a_new_terminal_window(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    snippet = runner_module._posix_relaunch_snippet(["aixcoding-cli", "-s", "sess-1"])

    assert 'if [ -z "$DISPLAY$WAYLAND_DISPLAY" ]' in snippet, (
        "command -v alone cannot prove a window can open (SSH into a GNOME box, WSL)"
    )
    assert "x-terminal-emulator -e sh -c" in snippet, "Debian alternatives first (Ubuntu default)"
    assert "gnome-terminal -- sh -c" in snippet
    assert "konsole -e sh -c" in snippet
    assert "xterm -e sh -c" in snippet
    assert "aixcoding-cli" in snippet and "sess-1" in snippet
    assert "手动运行" in snippet, "every no-window path prints the manual hint"


def test_posix_relaunch_snippet_on_macos_uses_osascript(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")

    snippet = runner_module._posix_relaunch_snippet(["aixcoding-cli"])

    assert snippet.startswith("( osascript") and snippet.endswith(") &"), (
        "backgrounded: a first-time Terminal automation prompt must not hang the wrapper"
    )
    assert "do script" in snippet, "Terminal.app opens the new window"
    assert "aixcoding-cli" in snippet
    assert "手动运行" in snippet, "osascript failure still tells the user how to start"


def test_posix_relaunch_snippet_without_a_launcher_is_only_the_hint() -> None:
    snippet = runner_module._posix_relaunch_snippet(None)

    assert snippet == f"echo {runner_module._MANUAL_RELAUNCH_HINT!r} >&2", (
        "no launcher — the hint alone, never an execution of a known-bad argv"
    )


def test_windows_relaunch_snippet_validates_a_bare_command() -> None:
    """A bare command name is probed via Get-Command before Start-Process (revision 22 ④)."""
    snippet = runner_module._windows_relaunch_snippet(["aixcoding-cli", "-s", "sess-1"])

    assert "[IO.File]::Exists" not in snippet, "a bare name must not take the .NET existence branch"
    assert "(Get-Command -Name 'aixcoding-cli' -CommandType Application -ErrorAction SilentlyContinue)" in snippet
    assert "Start-Process -FilePath 'aixcoding-cli' -ArgumentList '-s', 'sess-1'" in snippet, (
        "Start-Process resolves PATH (+PATHEXT) and opens its own console window"
    )
    assert "Write-Host" in snippet, "a failed probe degrades to the manual hint"


def test_windows_relaunch_snippet_validates_an_absolute_path_with_dotnet() -> None:
    """An absolute path goes through [IO.File]::Exists — dead drives answer False, not DriveNotFound."""
    snippet = runner_module._windows_relaunch_snippet([r"C:\bin\aixcoding-cli.exe"])

    assert "[IO.File]::Exists('C:\\bin\\aixcoding-cli.exe')" in snippet, (
        "Test-Path would throw DriveNotFound on a dead drive (现场记录 §5 D3)"
    )
    assert "Start-Process -FilePath 'C:\\bin\\aixcoding-cli.exe'" in snippet
    assert "Write-Host" in snippet, "a dead target prints the manual hint instead of drive errors"


def test_windows_relaunch_snippet_escapes_embedded_quotes() -> None:
    snippet = runner_module._windows_relaunch_snippet(["aixcoding-cli", "-s", "it's"])

    assert "it''s" in snippet, "PowerShell single-quoted literals double embedded quotes"


def test_windows_relaunch_snippet_without_a_launcher_is_only_the_hint() -> None:
    snippet = runner_module._windows_relaunch_snippet(None)

    assert snippet.startswith("Write-Host '") and snippet.endswith("'"), (
        "no launcher — the hint alone, never an execution of a known-bad argv"
    )


def test_windows_fallback_dirs_use_the_install_layout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Revision 22 ③: %LOCALAPPDATA%\\chrys\\bin — never the driveless \\usr\\local\\bin."""
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", r"D:\Users\me\AppData\Local")

    (directory,) = runner_module._launcher_fallback_dirs()
    assert directory == Path(r"D:\Users\me\AppData\Local") / "chrys" / "bin"
    assert runner_module._launcher_candidates() == ("aixcoding-cli.exe", "chrys.exe")


def test_posix_fallback_dirs_keep_the_installer_locations(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")

    assert runner_module._launcher_fallback_dirs() == (
        Path.home() / ".local" / "bin",
        Path("/usr/local/bin"),
    )
    assert runner_module._launcher_candidates() == ("aixcoding-cli",)


def test_relaunch_argv_on_windows_prefers_the_install_dir_over_path(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Revision 22 ⑤: a stale PATH entry (mapped drive) must not win on Windows."""
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(runner_module.shutil, "which", lambda _: r"J:\stale\aixcoding-cli.exe")
    monkeypatch.setattr(runner_module, "_launcher_fallback_dirs", lambda: (tmp_path / "bin",))
    (tmp_path / "bin").mkdir(parents=True)
    launcher = tmp_path / "bin" / "aixcoding-cli.exe"
    launcher.write_text("", encoding="utf-8")
    launcher.chmod(0o755)

    assert relaunch_argv("sess-1") == [str(launcher), "-s", "sess-1"], (
        "the installer's canonical location outranks PATH on Windows"
    )


@_NEEDS_SH
@pytest.mark.parametrize("platform_hint", ["linux", "darwin"])
def test_posix_wrapper_scripts_are_valid_shell(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, platform_hint: str
) -> None:
    """Cheap regression against quote/nesting breakage in the generated script (review 9)."""
    monkeypatch.setattr(sys, "platform", platform_hint)
    relaunch = runner_module._posix_relaunch_snippet(["aixcoding-cli", "-s", "sess-1"])
    argv = _build(tmp_path, str(tmp_path / "pkg.tar.gz"), relaunch, 4242)
    target = tmp_path / f"wrapper-{platform_hint}.sh"
    target.write_text(argv[2], encoding="utf-8")

    subprocess.run(["sh", "-n", str(target)], check=True, capture_output=True)


def test_windows_wrapper_shape(tmp_path: Path) -> None:
    relaunch = "Start-Process -FilePath 'aixcoding-cli' -ArgumentList '-s', 'sess-1'"
    argv = build_windows_wrapper(
        str(tmp_path / "pkg.zip"),
        "9.9.9",
        relaunch,
        4242,
        tmp_path / "update-failures",
        fake_install_marker_path(tmp_path),
    )

    assert argv[0:3] == ["powershell", "-NoProfile", "-Command"]
    script = argv[3]
    assert "Get-Process -Id 4242" in script, "wait for the parent first"
    assert "AIXCODING_UPDATE_FAKE_INSTALL" in script, "the local-debugging escape hatch (revision 21)"
    assert "Expand-Archive -LiteralPath" in script, (
        "the Windows package is a zip; -LiteralPath kills wildcards (rev 22 ②)"
    )
    assert "aixcoding-cli.exe install" in script, "the packaged installer is the single install step"
    assert "Get-FileHash" not in script, "no digest step: the contract carries none (design revision 24)"
    assert "try { Add-Content -LiteralPath" in script and "update-failures" in script, (
        "the tally is literal-pathed and cannot mask the install failure (revision 22 ①)"
    )
    assert "Add-Content -Path" not in script, "no wildcard-sensitive -Path left anywhere (revision 22 ②)"
    assert "如未出现命令提示符" in script, "the failure prints the conditional prompt hint (revision 10)"
    assert script.rstrip().endswith(relaunch), "the relaunch sits OUTSIDE the try (peer review F6)"
    assert "update-skip-today" not in script, "the wrapper never deletes the flow's state files (design D2)"


def test_relaunch_argv_launches_by_bare_command_when_on_path(monkeypatch: pytest.MonkeyPatch) -> None:
    # The installer puts the product command on PATH, so the relaunch uses the
    # bare name — the new-window launchers resolve it through the wrapper's
    # inherited PATH, and the bare name survives the install replacing version
    # directories behind any absolute path.
    monkeypatch.setattr(runner_module.shutil, "which", lambda _: "/usr/local/bin/aixcoding-cli")

    assert relaunch_argv(None) == [runner_module.APP_COMMAND]
    assert relaunch_argv("sess-1") == [runner_module.APP_COMMAND, "-s", "sess-1"]


def test_relaunch_argv_falls_back_to_the_installer_locations(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # This process's PATH and the login shell's can differ; the installer's
    # known directories are probed before giving up.
    monkeypatch.setattr(runner_module.shutil, "which", lambda _: None)
    monkeypatch.setattr(runner_module, "_launcher_fallback_dirs", lambda: (tmp_path / "bin",))
    (tmp_path / "bin").mkdir(parents=True)
    launcher = tmp_path / "bin" / runner_module.APP_COMMAND
    launcher.write_text("#!/bin/sh\n", encoding="utf-8")
    launcher.chmod(0o755)

    assert relaunch_argv(None) == [str(launcher)]
    assert relaunch_argv("sess-1") == [str(launcher), "-s", "sess-1"]


def test_relaunch_argv_is_none_when_no_launcher_exists(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # A None result becomes the manual-relaunch hint — never an execution of
    # the argv[0] entry script, whose offline shebang names a build-machine
    # interpreter that does not exist on the user machine (revision 20).
    monkeypatch.setattr(runner_module.shutil, "which", lambda _: None)
    monkeypatch.setattr(runner_module, "_launcher_fallback_dirs", lambda: (tmp_path / "empty",))

    assert relaunch_argv(None) is None
    assert relaunch_argv("sess-1") is None


def _cleanup(parent: subprocess.Popen[bytes], wrapper: subprocess.Popen[bytes]) -> None:
    """Best-effort reaping of the stand-in parent and the wrapper under test."""
    if parent.poll() is None:
        parent.kill()
    if wrapper.poll() is None:
        wrapper.kill()


def _finish(parent: subprocess.Popen[bytes], wrapper: subprocess.Popen[bytes]) -> int:
    parent.terminate()
    parent.wait(timeout=10)
    try:
        return wrapper.wait(timeout=30)
    finally:
        _cleanup(parent, wrapper)


@_NEEDS_SH
def test_wrapper_installs_the_local_package_and_relaunches(tmp_path: Path) -> None:
    """End-to-end with a real fake package: wait, extract, install, relaunch (revision 21)."""
    done = tmp_path / "done"
    relaunched = tmp_path / "relaunched"
    package = _make_fake_package(tmp_path, install_writes=done)
    relaunch = f"sh -c 'echo ok > {relaunched}'"

    parent = subprocess.Popen(["sleep", "30"])
    try:
        wrapper = spawn_wrapper(_build(tmp_path, str(package), relaunch, parent.pid))
        assert not done.exists(), "the wrapper must not run before the parent exits"
        exit_code = _finish(parent, wrapper)
    finally:
        _cleanup(parent, wrapper)

    assert exit_code == 0
    assert done.exists(), "the packaged install command ran"
    assert relaunched.exists(), "a success relaunches"
    assert not (tmp_path / "update-failures").exists(), "a success never tallies"


@_NEEDS_SH
def test_wrapper_install_failure_tallies_and_stops(tmp_path: Path) -> None:
    """A failing packaged install appends one tally line and does not relaunch (design Q4/D2)."""
    relaunched = tmp_path / "relaunched"
    tally = tmp_path / "update-failures"
    package = _make_fake_package(tmp_path)  # `install` exits 1
    relaunch = f"sh -c 'echo bad > {relaunched}'"

    parent = subprocess.Popen(["sleep", "30"])
    try:
        wrapper = spawn_wrapper(_build(tmp_path, str(package), relaunch, parent.pid))
        exit_code = _finish(parent, wrapper)
    finally:
        _cleanup(parent, wrapper)

    assert exit_code != 0, "the wrapper surfaces the update failure"
    assert tally.exists() and len(tally.read_text(encoding="utf-8").strip().splitlines()) == 1
    assert not relaunched.exists(), "a failure must not relaunch"


@_NEEDS_SH
def test_wrapper_fake_install_skips_the_install_and_marks(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """AIXCODING_UPDATE_FAKE_INSTALL=1: marker instead of install, relaunch still runs (revision 21 ⑥)."""
    monkeypatch.setenv("AIXCODING_UPDATE_FAKE_INSTALL", "1")
    relaunched = tmp_path / "relaunched"
    done = tmp_path / "done"
    tally = tmp_path / "update-failures"
    marker = fake_install_marker_path(tmp_path)
    package = _make_fake_package(tmp_path, install_writes=done)
    relaunch = f"sh -c 'echo ok > {relaunched}'"

    parent = subprocess.Popen(["sleep", "30"])
    try:
        wrapper = spawn_wrapper(_build(tmp_path, str(package), relaunch, parent.pid))
        exit_code = _finish(parent, wrapper)
    finally:
        _cleanup(parent, wrapper)

    assert exit_code == 0, "the fake install is a success path"
    assert marker.exists() and "9.9.9" in marker.read_text(encoding="utf-8")
    assert not done.exists(), "the packaged install never ran"
    assert relaunched.exists(), "the relaunch still runs — the full chain is rehearsed"
    assert not tally.exists()


@_NEEDS_SH
def test_wrapper_missing_package_file_tallies_and_stops(tmp_path: Path) -> None:
    """A package path that does not exist is a failure, never a relaunch."""
    relaunched = tmp_path / "relaunched"
    tally = tmp_path / "update-failures"
    missing = tmp_path / "missing" / "AIxCoding-9.9.9.tar.gz"
    relaunch = f"sh -c 'echo bad > {relaunched}'"

    parent = subprocess.Popen(["sleep", "30"])
    try:
        wrapper = spawn_wrapper(_build(tmp_path, str(missing), relaunch, parent.pid))
        exit_code = _finish(parent, wrapper)
    finally:
        _cleanup(parent, wrapper)

    assert exit_code != 0
    assert tally.exists() and len(tally.read_text(encoding="utf-8").strip().splitlines()) == 1
    assert not relaunched.exists()


def test_spawn_wrapper_detaches_without_blocking(tmp_path: Path) -> None:
    marker = tmp_path / "touched"
    # A Python child, not `sh -c`: a POSIX shell eats the backslashes in a
    # Windows tmp_path (PR #119). The point under test is the detach itself.
    process = spawn_wrapper(
        [
            sys.executable,
            "-c",
            f"from pathlib import Path; Path({str(marker)!r}).write_text('ok', encoding='utf-8')",
        ]
    )
    try:
        assert process.pid > 0
        for _ in range(100):
            if marker.exists():
                break
            time.sleep(0.05)
        assert marker.exists(), "the detached wrapper keeps running to completion"
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
