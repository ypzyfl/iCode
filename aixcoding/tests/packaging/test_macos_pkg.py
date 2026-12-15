# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Check macOS package staging and release-installer workflow checks; never build/install locally."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import plistlib
import shutil
import stat
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[3]
TOOL = ROOT / "aixcoding/tools/build_macos_pkg.py"


@pytest.fixture(autouse=True)
def posix_permissions(monkeypatch):
    """Model requested POSIX modes on Windows, including copy2 metadata propagation."""
    if os.name != "nt":
        return
    original_stat, original_chmod = os.stat, os.chmod
    original_copytree, original_copy2 = shutil.copytree, shutil.copy2
    modes = {}

    def chmod(path, mode, *args, **kwargs):
        original_chmod(path, mode, *args, **kwargs)
        modes[os.path.normcase(os.path.abspath(path))] = stat.S_IMODE(mode)

    def file_stat(path, *args, **kwargs):
        result = original_stat(path, *args, **kwargs)
        if isinstance(path, int) or not stat.S_ISREG(result.st_mode):
            return result
        mode = modes.get(os.path.normcase(os.path.abspath(path)))
        if mode is None:
            return result
        return os.stat_result(
            ((result.st_mode & ~0o7777) | mode, *result[1:]),
            {name: getattr(result, name) for name in ("st_atime_ns", "st_mtime_ns", "st_ctime_ns")},
        )

    def copy_file(source, target):
        copied = original_copy2(source, target)
        # Windows CopyFile2 does not call chmod/copystat; propagate modeled modes.
        chmod(copied, stat.S_IMODE(file_stat(source).st_mode))
        return copied

    def copytree(
        source,
        target,
        symlinks=False,
        ignore=None,
        copy_function=copy_file,
        ignore_dangling_symlinks=False,
        dirs_exist_ok=False,
    ):
        return original_copytree(
            source, target, symlinks, ignore, copy_function, ignore_dangling_symlinks, dirs_exist_ok
        )

    replacements = {original_stat: file_stat, original_chmod: chmod}
    monkeypatch.setattr(
        os, "supports_follow_symlinks", {replacements.get(fn, fn) for fn in os.supports_follow_symlinks}
    )
    monkeypatch.setattr(shutil, "copytree", copytree)
    monkeypatch.setattr(os, "chmod", chmod)
    monkeypatch.setattr(os, "stat", file_stat)


def _tool():
    assert TOOL.is_file(), "The macOS PKG builder must be tracked under aixcoding/tools"
    spec = importlib.util.spec_from_file_location("macos_pkg_builder", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _macho(arch):
    return (
        struct.pack("<8I", 0xFEEDFACF, {"aarch64": 0x0100000C, "x86_64": 0x01000007}[arch], 0, 2, 0, 0, 0, 0)
        + b"test-only, never execute"
    )


@pytest.mark.parametrize("arch", ["aarch64", "x86_64"])
@pytest.mark.parametrize("version", ["0.35.4", "0.35.4-dev-abc1234"])
def test_staged_payload_preserves_binary_and_launches_terminal(tmp_path, arch, version):
    tool = _tool()
    source = tmp_path / "aixcoding-cli"
    source.write_bytes(_macho(arch))
    assert tool.detect_architecture(source) == arch
    root = tmp_path / "payload"
    tool.stage_payload(source, root, tool.receipt_version(version))
    assert (root / "usr/local/lib/aixcoding-cli/aixcoding-cli").read_bytes() == source.read_bytes()
    assert (root / "usr/local/lib/aixcoding-cli/aixcoding-cli").stat().st_mode & 0o777 == 0o755
    for name in ("aixcoding", "aixcoding-cli"):
        link = root / "usr/local/bin" / name
        assert link.is_symlink() and os.readlink(link) == "/usr/local/lib/aixcoding-cli/aixcoding-cli"
    app = root / "Applications/AIxCoding-CLI.app/Contents"
    info = plistlib.loads((app / "Info.plist").read_bytes())
    assert info["CFBundleShortVersionString"] == "0.35.4"
    assert info["CFBundleExecutable"] == "launcher"
    assert info["LSArchitecturePriority"] == [{"aarch64": "arm64", "x86_64": "x86_64"}[arch]]
    assert info["LSRequiresNativeExecution"] is True
    launcher = (app / "MacOS/launcher").read_text(encoding="utf-8")
    command = (app / "Resources/AIxCoding-CLI.command").read_text(encoding="utf-8")
    assert "/usr/bin/open -a Terminal" in launcher
    assert "osascript" not in launcher
    assert 'exec /usr/local/lib/aixcoding-cli/aixcoding-cli "$@"' in command
    assert "sudo" not in command and "curl" not in command
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    tool.verify_payload(root, digest, "0.35.4")
    for relative in (
        tool.PROGRAM,
        tool.APP / "Contents/MacOS/launcher",
        tool.APP / "Contents/Resources/AIxCoding-CLI.command",
    ):
        executable = root / relative
        executable.chmod(0o644)
        with pytest.raises(tool.PackageError, match=r"permissions|not executable"):
            tool.verify_payload(root, digest, "0.35.4")
        executable.chmod(0o755)


@pytest.mark.parametrize("arch", ["aarch64", "x86_64"])
@pytest.mark.parametrize(
    "changed", ["missing-priority", "wrong-architecture", "missing-native", "translated", "integer"]
)
def test_payload_rejects_changed_native_launch_policy(tmp_path, arch, changed):
    tool = _tool()
    binary = tmp_path / "binary"
    binary.write_bytes(_macho(arch))
    root = tmp_path / "payload"
    tool.stage_payload(binary, root, "0.35.4")
    plist = root / tool.APP / "Contents/Info.plist"
    info = plistlib.loads(plist.read_bytes())
    info.update(
        LSArchitecturePriority=[{"aarch64": "arm64", "x86_64": "x86_64"}[arch]],
        LSRequiresNativeExecution=True,
    )
    if changed == "missing-priority":
        del info["LSArchitecturePriority"]
    elif changed == "wrong-architecture":
        info["LSArchitecturePriority"] = ["x86_64" if arch == "aarch64" else "arm64"]
    elif changed == "missing-native":
        del info["LSRequiresNativeExecution"]
    else:
        info["LSRequiresNativeExecution"] = 1 if changed == "integer" else False
    plist.write_bytes(plistlib.dumps(info))
    with pytest.raises(tool.PackageError, match="native architecture"):
        tool.verify_payload(root, hashlib.sha256(binary.read_bytes()).hexdigest(), "0.35.4")


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"MZ",
        b"\x7fELF" + bytes(32),
        struct.pack("<8I", 0xFEEDFACF, 12, 0, 2, 0, 0, 0, 0),
        struct.pack("<8I", 0xFEEDFACF, 0x0100000C, 0, 6, 0, 0, 0, 0),
    ],
)
def test_bad_or_nonexecutable_macho_is_rejected(tmp_path, data):
    tool = _tool()
    binary = tmp_path / "binary"
    binary.write_bytes(data)
    with pytest.raises(tool.PackageError):
        tool.detect_architecture(binary)


@pytest.mark.parametrize("version", ["0.35.4/../../bad", "v0.35.4", "0.35.4\n", "0.35.4-dev-nohex", "0.35", ""])
def test_invalid_versions_are_rejected(version):
    tool = _tool()
    with pytest.raises(tool.PackageError):
        tool.receipt_version(version)


@pytest.mark.parametrize("arch", ["aarch64", "x86_64"])
def test_distribution_uses_native_installer_and_checks_physical_cpu(arch):
    xml = ET.fromstring(_tool().distribution_xml("0.35.4", arch))
    assert xml.find("options").get("hostArchitectures") == "arm64,x86_64"
    assert xml.find("domains").get("enable_currentUserHome") == "false"
    assert xml.find("installation-check").get("script") == "checkArchitecture()"
    script = xml.find("script").text
    assert "hw.optional.arm64" in script and "hw.cputype" in script
    assert arch in script and "Fatal" in script
    reference = xml.find("pkg-ref")
    assert reference.get("version") == "0.35.4"
    assert reference.text == "payload.pkg"


@pytest.fixture
def fake_native(monkeypatch):
    tool = _tool()
    monkeypatch.setattr(tool, "sys", SimpleNamespace(platform="darwin", stdout=sys.stdout, stderr=sys.stderr))
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("RUNNER_ENVIRONMENT", "github-hosted")
    calls = []
    facts = {}

    def run(command, *, env=None):
        calls.append((command, env))
        if command[0] == "/usr/bin/pkgbuild":
            facts["root"] = Path(command[command.index("--root") + 1])
            facts["version"] = command[command.index("--version") + 1]
            facts["components"] = plistlib.loads(Path(command[command.index("--component-plist") + 1]).read_bytes())
            Path(command[-1]).write_bytes(b"test component boundary")
        elif command[0] == "/usr/bin/productbuild":
            facts["distribution"] = Path(command[command.index("--distribution") + 1]).read_bytes()
            Path(command[-1]).write_bytes(b"test product boundary")
        elif command[0] == "/usr/bin/osascript":
            assert command[1:4] == ["-l", "JavaScript", "-e"]
            facts["architecture_probe"] = command[-1]
        elif command[:2] == ["/usr/sbin/pkgutil", "--expand-full"]:
            expanded = Path(command[-1])
            component = expanded / "payload.pkg"
            component.mkdir(parents=True)
            shutil.copytree(facts["root"], component / "Payload", symlinks=True)
            (expanded / "Distribution").write_bytes(facts["distribution"])
            (component / "PackageInfo").write_text(
                f'<pkg-info identifier="cn.bocsys.aicoding.cli" version="{facts["version"]}" install-location="/"/>',
                encoding="utf-8",
            )
        else:
            raise AssertionError(f"Unexpected native command: {command}")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setattr(tool, "_run", run)
    return tool, calls, facts


@pytest.mark.parametrize("arch", ["aarch64", "x86_64"])
def test_build_uses_unsigned_native_tools_and_records_outputs(tmp_path, fake_native, arch):
    tool, calls, facts = fake_native
    binary = tmp_path / "aixcoding-cli"
    binary.write_bytes(_macho(arch))
    output = tool.build(binary, "0.35.4-dev-abc1234", arch, tmp_path / "pkg")
    assert output.name == f"aixcoding-cli-macos-{arch}-v0.35.4-dev-abc1234.pkg"
    assert all("--sign" not in args and "notarytool" not in args for args, _ in calls)
    assert facts["components"][0]["BundleIsRelocatable"] is False
    assert facts["components"][0]["BundleIsVersionChecked"] is False
    assert facts["components"][0]["BundleOverwriteAction"] == "upgrade"
    assert facts["architecture_probe"] == tool.architecture_probe_script(arch)
    assert "architecture predicate failed case" in facts["architecture_probe"]
    manifest = json.loads(Path(str(output) + ".build.json").read_text(encoding="utf-8"))
    assert manifest["architecture"] == arch and manifest["signed"] is False
    assert manifest["version"] == "0.35.4-dev-abc1234" and manifest["receipt_version"] == "0.35.4"
    assert manifest["binary_sha256"] == hashlib.sha256(binary.read_bytes()).hexdigest()
    assert manifest["pkg_sha256"] == hashlib.sha256(output.read_bytes()).hexdigest()
    assert manifest["source"] == binary.name
    with pytest.raises(tool.PackageError, match="already exists"):
        tool.build(binary, "0.35.4-dev-abc1234", arch, output.parent)


def test_local_and_self_hosted_packaging_is_refused(tmp_path, monkeypatch):
    tool = _tool()
    monkeypatch.setenv("GITHUB_ACTIONS", "false")
    with pytest.raises(tool.PackageError, match="GitHub-hosted"):
        tool.build(tmp_path / "binary", "0.35.4", "aarch64", tmp_path / "out")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("RUNNER_ENVIRONMENT", "self-hosted")
    with pytest.raises(tool.PackageError, match="GitHub-hosted"):
        tool.build(tmp_path / "binary", "0.35.4", "aarch64", tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_expected_architecture_mismatch_stops_before_native_tools(tmp_path, fake_native):
    tool, calls, _ = fake_native
    binary = tmp_path / "binary"
    binary.write_bytes(_macho("aarch64"))
    with pytest.raises(tool.PackageError, match="architecture"):
        tool.build(binary, "0.35.4", "x86_64", tmp_path / "out")
    assert not calls


@pytest.mark.parametrize("suffix", ["", ".sha256", ".build.json"])
def test_all_outputs_protect_the_source(tmp_path, fake_native, suffix):
    tool, calls, _ = fake_native
    binary = tmp_path / ("aixcoding-cli-macos-aarch64-v0.35.4.pkg" + suffix)
    binary.write_bytes(_macho("aarch64"))
    with pytest.raises(tool.PackageError, match="source"):
        tool.build(binary, "0.35.4", "aarch64", tmp_path, overwrite=True)
    assert binary.read_bytes() == _macho("aarch64") and not calls


def test_native_xml_serialization_is_accepted_but_changed_architecture_is_not(tmp_path, fake_native, monkeypatch):
    tool, _, _ = fake_native
    original = tool._run
    change_cpu = False

    def run(command, *, env=None):
        result = original(command, env=env)
        if command[:2] == ["/usr/sbin/pkgutil", "--expand-full"]:
            distribution = Path(command[-1]) / "Distribution"
            xml = ET.fromstring(distribution.read_text(encoding="utf-8"))
            if change_cpu:
                xml.find("options").set("hostArchitectures", "x86_64")
            distribution.write_bytes(ET.tostring(xml, encoding="utf-8", xml_declaration=True))
        return result

    monkeypatch.setattr(tool, "_run", run)
    binary = tmp_path / "binary"
    binary.write_bytes(_macho("aarch64"))
    tool.build(binary, "0.35.4", "aarch64", tmp_path / "good")
    change_cpu = True
    with pytest.raises(tool.PackageError, match=r"distribution|architecture"):
        tool.build(binary, "0.35.4", "aarch64", tmp_path / "bad")
    assert not list((tmp_path / "bad").glob("*.pkg"))


def test_native_failure_cannot_publish_a_partial_output(tmp_path, fake_native, monkeypatch):
    tool, _, _ = fake_native

    def fail(command, *, env=None):
        raise subprocess.CalledProcessError(1, command, stderr="native packaging failed")

    monkeypatch.setattr(tool, "_run", fail)
    binary = tmp_path / "binary"
    binary.write_bytes(_macho("aarch64"))
    with pytest.raises(subprocess.CalledProcessError):
        tool.build(binary, "0.35.4", "aarch64", tmp_path / "out")
    assert not list((tmp_path / "out").glob("*.pkg*"))


def test_generated_xml_parser_refuses_dtd_entities():
    tool = _tool()
    with pytest.raises(tool.PackageError, match="DTD"):
        tool.parse_xml('<!DOCTYPE root [<!ENTITY value "expanded">]><root>&value;</root>')
    assert tool.parse_xml('<pkg-info version="0.35.4"/>').get("version") == "0.35.4"


def test_native_command_boundary_rejects_other_programs():
    tool = _tool()
    with pytest.raises(tool.PackageError, match="Unsupported"):
        tool._run(["/bin/sh", "-c", "false"])
    with pytest.raises(tool.PackageError, match="sudo"):
        tool._run(["/usr/bin/sudo", "-n", "/usr/local/bin/aixcoding-cli"])


@pytest.mark.parametrize("observed_version", ["0.35.4", "0.35.4rc1", "0.35.4-dev-other", "AIxCoding 0.35.4"])
def test_runner_install_probe_covers_first_install_upgrade_reinstall_and_user_bootstrap(
    tmp_path, fake_native, monkeypatch, observed_version
):
    tool, _, _ = fake_native
    binary = tmp_path / "binary"
    binary.write_bytes(_macho("aarch64"))
    payload = tmp_path / "payload"
    tool.stage_payload(binary, payload, "0.35.4")
    work = tmp_path / "work"
    work.mkdir()
    package = work / "current.pkg"
    package.write_bytes(b"native boundary")
    system_root = tmp_path / "simulated-system"
    user_data = system_root / "Users/runner/.chrys/session"
    user_data.parent.mkdir(parents=True)
    user_data.write_text("preserve", encoding="utf-8")
    calls = []
    installed_version = ""
    monkeypatch.setattr(tool, "Path", lambda value: system_root if str(value) == "/" else Path(value))
    monkeypatch.setattr(tool.os, "geteuid", lambda: 501, raising=False)

    def run(command, *, env=None):
        nonlocal installed_version
        calls.append((command, env))
        if command[0] == "/usr/bin/pkgbuild":
            Path(command[-1]).write_bytes(b"old package boundary")
        elif command[0] == "/usr/bin/sudo":
            assert command[:3] == ["/usr/bin/sudo", "-n", "/usr/sbin/installer"]
            old = Path(command[command.index("-pkg") + 1]).name == "older.pkg"
            source = work / "older-root" if old else payload
            installed_version = "0.0.0" if old else "0.35.4"
            if (system_root / tool.APP).exists():
                shutil.rmtree(system_root / tool.APP)
            for name in ("aixcoding", "aixcoding-cli"):
                (system_root / "usr/local/bin" / name).unlink(missing_ok=True)
            shutil.copytree(source, system_root, dirs_exist_ok=True, symlinks=True)
        elif command[:2] == ["/usr/sbin/pkgutil", "--pkg-info-plist"]:
            return subprocess.CompletedProcess(
                command, 0, plistlib.dumps({"pkg-version": installed_version}).decode(), ""
            )
        elif command[0] in ("/usr/local/bin/aixcoding-cli", "/usr/local/bin/aixcoding"):
            assert command[1:] == ["--version"] and env["HTTP_PROXY"] == "http://127.0.0.1:1"
            return subprocess.CompletedProcess(command, 0, observed_version + "\n", "")
        else:
            raise AssertionError(command)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(tool, "_run", run)
    if observed_version != "0.35.4":
        with pytest.raises(tool.PackageError, match="version"):
            tool._install_smoke(package, work, payload, hashlib.sha256(binary.read_bytes()).hexdigest(), "0.35.4")
        return
    tool._install_smoke(package, work, payload, hashlib.sha256(binary.read_bytes()).hexdigest(), "0.35.4")
    installs = [args[args.index("-pkg") + 1] for args, _ in calls if args[0] == "/usr/bin/sudo"]
    assert [Path(path).name for path in installs] == ["current.pkg", "older.pkg", "current.pkg", "current.pkg"]
    probes = [(args, env) for args, env in calls if args[0].startswith("/usr/local/bin/")]
    assert len(probes) == 2
    assert probes[0][1]["PYAPP_INSTALL_DIR_CHRYS"] == str(work / "cold-runtime")
    assert not (work / "cold-runtime").exists(), "The probe cache must be new, not the raw binary smoke cache"
    assert user_data.read_text(encoding="utf-8") == "preserve"


def test_local_cli_refuses_before_invoking_packaging(tmp_path):
    result = subprocess.run(
        [
            sys.executable,
            str(TOOL),
            "--binary",
            str(tmp_path / "does-not-exist"),
            "--version",
            "0.35.4",
            "--architecture",
            "aarch64",
            "--output-dir",
            str(tmp_path / "pkg"),
        ],
        env={**os.environ, "GITHUB_ACTIONS": "false"},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "GitHub-hosted macOS runner" in result.stderr
    assert not (tmp_path / "pkg").exists()
