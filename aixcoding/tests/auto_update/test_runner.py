# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Runner tests: the native-installer wrapper per OS, its failure reporting, the
fake-install escape hatch, and the detached wait-launch order end-to-end (POSIX
only — the Windows sequence depends on real console behaviour; R13 skip, design
§10, revision 33).

Design: aixcoding/docs/batches/auto-update/design.md §3.4
"""

from __future__ import annotations

import shlex
import subprocess
import sys
import time
from pathlib import Path

import pytest

from chrys.app.aixcoding.update import runner as runner_module
from chrys.app.aixcoding.update.runner import (
    build_posix_wrapper,
    build_windows_wrapper,
    build_wrapper,
    fake_install_marker_path,
    posix_installer_snippet,
    spawn_wrapper,
    start_update_and_exit,
    windows_installer_snippet,
)

WIN32 = sys.platform == "win32"

# POSIX wrapper e2e needs sh; Windows CI asserts the command string only,
# real-console e2e is manual smoke item 8.
_NEEDS_SH = pytest.mark.skipif(
    WIN32,
    reason="POSIX wrapper e2e needs sh; Windows CI asserts the command string only (manual smoke item 8)",
)


def _build(
    tmp_path: Path,
    package: str,
    parent_pid: int,
    *,
    launcher: str = ":",
    version: str = "9.9.9",
) -> list[str]:
    return build_posix_wrapper(package, version, parent_pid, fake_install_marker_path(tmp_path), launcher)


def test_posix_installer_snippet_opens_the_package_like_a_double_click(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    assert posix_installer_snippet("/Users/me/Downloads/AIxCoding-9.9.9.pkg") == (
        f"open {shlex.quote('/Users/me/Downloads/AIxCoding-9.9.9.pkg')}"
    ), "macOS hands the .pkg to Installer.app, which asks for admin rights itself"

    monkeypatch.setattr(sys, "platform", "linux")
    assert posix_installer_snippet("/tmp/AIxCoding-9.9.9.deb") == "xdg-open /tmp/AIxCoding-9.9.9.deb", (
        "Linux hands the .deb to the desktop's package frontend"
    )


def test_posix_installer_snippet_quotes_a_spaced_path() -> None:
    snippet = posix_installer_snippet("/Users/me/My Downloads/AIxCoding 9.9.9.pkg")

    assert "'/Users/me/My Downloads/AIxCoding 9.9.9.pkg'" in snippet, "shlex.quote keeps one shell word"


def test_posix_wrapper_shape(tmp_path: Path) -> None:
    package = str(tmp_path / "AIxCoding-9.9.9.pkg")
    argv = _build(tmp_path, package, 4242)

    assert argv[0:2] == ["sh", "-c"]
    script = argv[2]
    assert "while kill -0 4242 2>/dev/null; do sleep 0.2; done" in script, (
        "the native installer refuses to run while a Chrys instance is alive"
    )
    assert "AIXCODING_UPDATE_FAKE_INSTALL" in script, "the local-debugging escape hatch"
    assert 'mkdir -p "$(dirname ' in script, "a spaced path must survive the fake-install mkdir"
    assert f"[ -f {shlex.quote(package)} ]" in script, "a vanished package fails before the launch"
    assert script.index("while kill -0") < script.index("AIXCODING_UPDATE_FAKE_INSTALL"), (
        "the fake-install rehearsal also waits for the parent"
    )
    assert "如未出现命令提示符" in script, "the failure prints the conditional prompt hint (revision 10)"
    assert "exec" not in script, "the wrapper never takes over the terminal"
    assert "update-failures" not in script, "no failure tally any more (revision 32)"
    assert "update-skip-today" not in script, "the wrapper never touches the flow's state files"


def test_posix_wrapper_retires_the_archive_machinery(tmp_path: Path) -> None:
    """Revision 33: no extraction, no packaged CLI, no install subprocess, no log, no relaunch."""
    script = _build(tmp_path, str(tmp_path / "AIxCoding-9.9.9.pkg"), 4242)[2]

    for retired in ("tar ", "unzip", "find ", "rm -rf", "aixcoding-cli", "shasum", "sha256sum"):
        assert retired not in script, f"the archive channel is gone: no {retired!r} left"
    assert "install-fake" not in script and "update-install-log" not in script, "no install log path"


def test_posix_wrapper_silences_the_launcher_and_reports_a_failure(tmp_path: Path) -> None:
    script = _build(tmp_path, str(tmp_path / "AIxCoding-9.9.9.pkg"), 4242, launcher="xdg-open")[2]

    assert "if xdg-open >/dev/null 2>&1; then exit 0; fi" in script, (
        "GTK/dconf chatter must not scroll the shell the user just got back (revision 33)"
    )
    for message in (
        runner_module._MISSING_PACKAGE_MESSAGE,
        runner_module._LAUNCH_FAILED_MESSAGE,
        runner_module._PROMPT_HINT,
    ):
        assert message in script, "both failure paths report the sentence, the package and the hint"


def test_posix_wrapper_scripts_are_valid_shell(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Cheap regression against quote/nesting breakage in the generated script."""
    for platform_hint, launcher in (("linux", "xdg-open"), ("darwin", "open")):
        monkeypatch.setattr(sys, "platform", platform_hint)
        argv = _build(tmp_path, str(tmp_path / "have space/AIxCoding 9.9.9.pkg"), 4242, launcher=launcher)
        target = tmp_path / f"wrapper-{platform_hint}.sh"
        target.write_text(argv[2], encoding="utf-8")

        subprocess.run(["sh", "-n", str(target)], check=True, capture_output=True)


def test_windows_installer_snippet_uses_start_process() -> None:
    snippet = windows_installer_snippet(r"C:\Users\me\Downloads\AIxCoding-9.9.9.exe")

    assert snippet == "Start-Process -FilePath 'C:\\Users\\me\\Downloads\\AIxCoding-9.9.9.exe' -ErrorAction Stop", (
        "Start-Process shows the installer's UI and its UAC prompt"
    )


def test_windows_installer_snippet_doubles_embedded_quotes() -> None:
    assert "it''s" in windows_installer_snippet("C:\\it\\it's\\AIxCoding-9.9.9.exe"), (
        "PowerShell single-quoted literals double embedded quotes"
    )


def test_windows_wrapper_shape(tmp_path: Path) -> None:
    argv = build_windows_wrapper(
        r"C:\tmp\AIxCoding-9.9.9.exe",
        "9.9.9",
        4242,
        fake_install_marker_path(tmp_path),
        windows_installer_snippet(r"C:\tmp\AIxCoding-9.9.9.exe"),
    )

    assert argv[0:3] == ["powershell", "-NoProfile", "-Command"]
    script = argv[3]
    assert "Get-Process -Id 4242" in script, "wait for the parent first"
    assert "AIXCODING_UPDATE_FAKE_INSTALL" in script, "the local-debugging escape hatch"
    assert "[IO.File]::Exists('C:\\tmp\\AIxCoding-9.9.9.exe')" in script, (
        "Test-Path would throw DriveNotFound on a dead drive (现场记录 §5 D3)"
    )
    assert "Start-Process -FilePath 'C:\\tmp\\AIxCoding-9.9.9.exe'" in script, (
        "the installer is started, not run inline"
    )
    assert "try { Start-Process" in script, "a launch failure is caught and reported"
    assert "如未出现命令提示符" in script, "the failure prints the conditional prompt hint (revision 10)"
    assert "[IO.Directory]::CreateDirectory" in script, (
        "the marker's directory is created first — config_dir may not exist yet (peer review)"
    )
    assert "Add-Content -LiteralPath" in script and "ForEach-Object" not in script, (
        "the fake-install marker is a single append"
    )
    assert "update-failures" not in script, "no failure tally any more (revision 32)"
    assert "update-skip-today" not in script, "the wrapper never touches the flow's state files"
    for retired in ("Expand-Archive", "tar.exe", "Get-FileHash", "aixcoding-cli.exe install", "install-log"):
        assert retired not in script, f"the archive channel is gone: no {retired!r} left"


def test_build_wrapper_selects_the_installer_per_platform(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    package = tmp_path / "AIxCoding-9.9.9.pkg"

    monkeypatch.setattr(sys, "platform", "darwin")
    argv = build_wrapper(4242, tmp_path, package, "9.9.9")
    assert argv[0:2] == ["sh", "-c"] and f"open {shlex.quote(str(package))}" in argv[2]

    monkeypatch.setattr(sys, "platform", "linux")
    argv = build_wrapper(4242, tmp_path, package, "9.9.9")
    assert f"xdg-open {shlex.quote(str(package))}" in argv[2]

    monkeypatch.setattr(sys, "platform", "win32")
    argv = build_wrapper(4242, tmp_path, package.with_suffix(".exe"), "9.9.9")
    assert argv[0] == "powershell" and "Start-Process -FilePath" in argv[3]


def test_start_update_and_exit_reports_a_spawn_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A wrapper that cannot start leaves the session untouched (False, no exit)."""
    exited: list[bool] = []

    def _raise(_argv: list[str]) -> subprocess.Popen[bytes]:
        raise OSError("no shell")

    monkeypatch.setattr(runner_module, "spawn_wrapper", _raise)

    started = start_update_and_exit(
        tmp_path,
        lambda: exited.append(True),
        package_path=tmp_path / "AIxCoding-9.9.9.pkg",
        version="9.9.9",
        parent_pid=4242,
    )

    assert started is False
    assert exited == [], "a spawn failure must not quit the app"


def test_start_update_and_exit_starts_the_wrapper_then_exits(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    exited: list[bool] = []
    spawned: list[list[str]] = []

    class _Process:
        pid = 777

    def _spawn(argv: list[str]) -> _Process:
        spawned.append(argv)
        return _Process()

    monkeypatch.setattr(runner_module, "spawn_wrapper", _spawn)
    monkeypatch.setattr(sys, "platform", "linux")

    started = start_update_and_exit(
        tmp_path,
        lambda: exited.append(True),
        package_path=tmp_path / "AIxCoding-9.9.9.deb",
        version="9.9.9",
        parent_pid=4242,
    )

    assert started is True
    assert exited == [True], "the TUI exits only once the wrapper is alive"
    assert spawned and "xdg-open" in spawned[0][2], "the wrapper owns the installer launch"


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


def _run(argv: list[str]) -> tuple[int, str]:
    """Run a wrapper with a dead parent pid and return (exit code, stderr text)."""
    wrapper = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        _out, err = wrapper.communicate(timeout=30)
        return wrapper.returncode or 0, (err or b"").decode("utf-8", errors="replace")
    finally:
        if wrapper.poll() is None:
            wrapper.kill()
            wrapper.wait()


@_NEEDS_SH
def test_wrapper_launches_the_package_after_the_parent_exits(tmp_path: Path) -> None:
    """Wait for the parent, then start the installer exactly once (revision 33)."""
    launched = tmp_path / "launched"
    package = tmp_path / "AIxCoding-9.9.9.pkg"
    package.write_bytes(b"x" * 2048)
    launcher = f"sh -c 'echo ok > {shlex.quote(str(launched))}'"

    parent = subprocess.Popen(["sleep", "30"])
    try:
        wrapper = spawn_wrapper(_build(tmp_path, str(package), parent.pid, launcher=launcher))
        assert not launched.exists(), "the wrapper must not launch before the parent exits"
        exit_code = _finish(parent, wrapper)
    finally:
        _cleanup(parent, wrapper)

    assert exit_code == 0
    assert launched.exists(), "the installer is started once the app is gone"
    assert not (tmp_path / "update-failures").exists(), "nothing writes a failure tally any more"


@_NEEDS_SH
def test_wrapper_reports_a_missing_package(tmp_path: Path) -> None:
    """A package path that does not exist fails before the launch, printing why."""
    launched = tmp_path / "launched"
    missing = tmp_path / "missing" / "AIxCoding-9.9.9.pkg"
    launcher = f"sh -c 'echo bad > {shlex.quote(str(launched))}'"

    argv = _build(tmp_path, str(missing), 999999, launcher=launcher)  # a dead pid: no wait
    exit_code, captured = _run(argv)

    assert exit_code != 0
    assert runner_module._MISSING_PACKAGE_MESSAGE in captured
    assert str(missing) in captured, "the user is told which file is missing"
    assert runner_module._PROMPT_HINT in captured
    assert not launched.exists(), "a missing package never launches anything"
    assert not (tmp_path / "update-failures").exists(), "no tally is written (revision 32)"


@_NEEDS_SH
def test_wrapper_reports_a_launch_failure(tmp_path: Path) -> None:
    """A launcher that exits non-zero reports the failure, the path and the hint."""
    package = tmp_path / "AIxCoding-9.9.9.pkg"
    package.write_bytes(b"x" * 2048)

    argv = _build(tmp_path, str(package), 999999, launcher="false")
    exit_code, captured = _run(argv)

    assert exit_code != 0
    assert runner_module._LAUNCH_FAILED_MESSAGE in captured
    assert str(package) in captured, "the user can double-click the package themselves"
    assert runner_module._PROMPT_HINT in captured


@_NEEDS_SH
def test_wrapper_fake_install_marks_and_skips_the_launcher(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """AIXCODING_UPDATE_FAKE_INSTALL=1: marker instead of a launch, exit 0."""
    monkeypatch.setenv("AIXCODING_UPDATE_FAKE_INSTALL", "1")
    launched = tmp_path / "launched"
    marker = fake_install_marker_path(tmp_path)
    package = tmp_path / "AIxCoding-9.9.9.pkg"
    package.write_bytes(b"x" * 2048)
    launcher = f"sh -c 'echo ok > {shlex.quote(str(launched))}'"

    argv = _build(tmp_path, str(package), 999999, launcher=launcher)
    exit_code, captured = _run(argv)

    assert exit_code == 0, "the fake install is a success path"
    assert marker.exists() and "9.9.9" in marker.read_text(encoding="utf-8")
    assert runner_module._FAKE_INSTALL_NOTICE in captured
    assert not launched.exists(), "the installer never runs — a developer's real install is untouched"


@_NEEDS_SH
def test_wrapper_fake_install_rehearses_without_the_package(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The rehearsal branch is checked before the file probe: no package needed."""
    monkeypatch.setenv("AIXCODING_UPDATE_FAKE_INSTALL", "1")
    marker = fake_install_marker_path(tmp_path)

    exit_code, _captured = _run(_build(tmp_path, str(tmp_path / "missing.pkg"), 999999, launcher="false"))

    assert exit_code == 0, "the fake-install branch exits before the file probe"
    assert marker.exists()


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
