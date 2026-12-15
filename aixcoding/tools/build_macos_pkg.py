#!/usr/bin/env python3
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Build unsigned AIxCoding-CLI PKGs on GitHub-hosted macOS runners only.

Uses only the standard library and Apple's native packaging tools. Local runs
cannot build or install a package; --help and pure staging helpers are harmless.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import plistlib
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.parsers import expat

PACKAGE_ID = "cn.bocsys.aicoding.cli"
PROGRAM = Path("usr/local/lib/aixcoding-cli/aixcoding-cli")
APP = Path("Applications/AIxCoding-CLI.app")
ARCHITECTURES = {0x0100000C: "aarch64", 0x01000007: "x86_64"}


class PackageError(Exception):
    """A refused input or a failed package invariant."""


def parse_xml(text: str) -> ET.Element:
    # Expat callbacks reject DTD/entity declarations before they can expand.
    # TreeBuilder only constructs nodes; it never parses untrusted XML itself.
    def reject_declaration(*_args):
        raise PackageError("DTD/entity declarations are not allowed in generated installer XML.")

    builder = ET.TreeBuilder()
    parser = expat.ParserCreate()
    parser.StartElementHandler = builder.start
    parser.EndElementHandler = builder.end
    parser.CharacterDataHandler = builder.data
    parser.StartDoctypeDeclHandler = reject_declaration
    parser.EntityDeclHandler = reject_declaration
    parser.ExternalEntityRefHandler = reject_declaration
    parser.Parse(text, True)
    return builder.close()


def require_runner() -> None:
    if (
        sys.platform != "darwin"
        or os.environ.get("GITHUB_ACTIONS") != "true"
        or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
    ):
        raise PackageError("PKG build/install requires a GitHub-hosted macOS runner; local packaging is disabled.")


def digest(path: Path) -> str:
    checksum = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def detect_architecture(binary: Path) -> str:
    with binary.open("rb") as source:
        header = source.read(32)
    if len(header) != 32:
        raise PackageError("Expected a complete 64-bit Mach-O executable header.")
    magic, cpu, _, filetype, *_ = struct.unpack("<8I", header)
    if magic != 0xFEEDFACF or cpu not in ARCHITECTURES or filetype != 2:
        raise PackageError("Expected a thin little-endian ARM64 or x86_64 Mach-O executable.")
    return ARCHITECTURES[cpu]


def receipt_version(version: str) -> str:
    match = re.fullmatch(r"([0-9]+\.[0-9]+\.[0-9]+)(?:-dev-[0-9a-f]{7,40})?", version)
    if match is None:
        raise PackageError("Invalid version; use X.Y.Z or X.Y.Z-dev-<commit>.")
    return match.group(1)


def _write_executable(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)


def stage_payload(binary: Path, root: Path, version: str) -> None:
    target = root / PROGRAM
    target.parent.mkdir(parents=True)
    shutil.copyfile(binary, target)
    target.chmod(0o755)
    for name in ("aixcoding-cli", "aixcoding"):
        link = root / "usr/local/bin" / name
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to("/" + PROGRAM.as_posix())
    contents = root / APP / "Contents"
    contents.mkdir(parents=True)
    info = {
        "CFBundleIdentifier": PACKAGE_ID + ".launcher",
        "CFBundleName": "AIxCoding-CLI",
        "CFBundleDisplayName": "AIxCoding-CLI",
        "CFBundlePackageType": "APPL",
        "CFBundleExecutable": "launcher",
        "CFBundleVersion": version,
        "CFBundleShortVersionString": version,
        "LSUIElement": True,
        # Script-only apps need an explicit native architecture to avoid Rosetta.
        "LSArchitecturePriority": ["arm64" if detect_architecture(binary) == "aarch64" else "x86_64"],
        "LSRequiresNativeExecution": True,
    }
    (contents / "Info.plist").write_bytes(plistlib.dumps(info))
    _write_executable(
        contents / "MacOS/launcher",
        '#!/bin/sh\nset -eu\ncontents=$(CDPATH= cd "$(dirname "$0")/.." && pwd)\n'
        'exec /usr/bin/open -a Terminal "$contents/Resources/AIxCoding-CLI.command"\n',
    )
    _write_executable(
        contents / "Resources/AIxCoding-CLI.command",
        '#!/bin/sh\ncd "$HOME" || exit 1\nexec /usr/local/lib/aixcoding-cli/aixcoding-cli "$@"\n',
    )


def distribution_xml(version: str, architecture: str) -> str:
    if architecture not in ARCHITECTURES.values():
        raise PackageError("Unsupported package architecture.")
    # Advertising both avoids evaluating Intel-only packages under Rosetta.
    # The physical CPU check then selects exactly the intended package.
    return f'''<?xml version="1.0" encoding="utf-8"?>
<installer-gui-script minSpecVersion="2">
  <title>AIxCoding-CLI</title>
  <options customize="never" require-scripts="true" hostArchitectures="arm64,x86_64"/>
  <domains enable_anywhere="false" enable_currentUserHome="false" enable_localSystem="true"/>
  <installation-check script="checkArchitecture()"/>
  <script><![CDATA[
    function checkArchitecture() {{
      var arm = false;
      // This selector may be absent on Intel; hw.cputype is the fallback.
      try {{ arm = Number(system.sysctl("hw.optional.arm64")) === 1; }} catch (e) {{}}
      var cpu = Number(system.sysctl("hw.cputype"));
      if (cpu === 12 || cpu === 16777228) arm = true;
      var host = arm ? "aarch64" : ((cpu === 7 || cpu === 16777223) ? "x86_64" : "unknown");
      if (host === "{architecture}") return true;
      my.result.type = "Fatal";
      my.result.message = "This AIxCoding-CLI package requires {architecture}. Download the matching Mac package.";
      return false;
    }}
  ]]></script>
  <choices-outline><line choice="default"/></choices-outline>
  <choice id="default" visible="false"><pkg-ref id="{PACKAGE_ID}"/></choice>
  <pkg-ref id="{PACKAGE_ID}" version="{version}" onConclusion="none">payload.pkg</pkg-ref>
</installer-gui-script>
'''


def architecture_probe_script(architecture: str) -> str:
    # Execute the exact shipped predicate, rather than a second implementation.
    predicate = parse_xml(distribution_xml("0.0.0", architecture)).find("script").text
    cases = [
        {"cpu": 16777228, "arm": 1, "host": "aarch64"},
        {"cpu": 7, "arm": None, "host": "x86_64"},
        {"cpu": 16777223, "arm": 0, "host": "x86_64"},
        {"cpu": 7, "arm": 1, "host": "aarch64"},  # Rosetta physical-host selector.
        {"cpu": 999, "arm": None, "host": "unknown"},
    ]
    return (
        predicate
        + "\n"
        + f'''
var cases = {json.dumps(cases)};
var system, my;
for (var i = 0; i < cases.length; i++) {{
  var current = cases[i];
  system = {{sysctl: function (key) {{
    if (key === "hw.cputype") return current.cpu;
    if (key !== "hw.optional.arm64") throw new Error("unexpected selector " + key);
    if (current.arm === null) throw new Error("unsupported selector");
    return current.arm;
  }}}};
  my = {{result: {{}}}};
  var expected = current.host === "{architecture}";
  if (checkArchitecture() !== expected) throw new Error("architecture predicate failed case " + i);
  if (!expected && my.result.type !== "Fatal") throw new Error("architecture rejection must be fatal");
}}
true;
'''
    )


def _run(command: list[str], *, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    allowed = {
        "/usr/bin/pkgbuild",
        "/usr/bin/productbuild",
        "/usr/sbin/pkgutil",
        "/usr/bin/sudo",
        "/usr/bin/osascript",
        "/usr/local/bin/aixcoding-cli",
        "/usr/local/bin/aixcoding",
    }
    if not command or command[0] not in allowed:
        raise PackageError("Unsupported native packaging command.")
    if command[0] == "/usr/bin/sudo" and command[:3] != ["/usr/bin/sudo", "-n", "/usr/sbin/installer"]:
        raise PackageError("Only the system installer may run with sudo.")
    return subprocess.run(  # noqa: S603 - fixed native argv, no shell; R13 approved in release-installers/design.md.
        command,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=600,
        env=env,
    )


def _component(root: Path, version: str, output: Path, config: Path) -> None:
    config.write_bytes(
        plistlib.dumps(
            [
                {
                    "RootRelativeBundlePath": APP.as_posix(),
                    "BundleIsRelocatable": False,
                    "BundleIsVersionChecked": False,
                    "BundleHasStrictIdentifier": True,
                    "BundleOverwriteAction": "upgrade",
                }
            ]
        )
    )
    _run(
        [
            "/usr/bin/pkgbuild",
            "--root",
            str(root),
            "--component-plist",
            str(config),
            "--identifier",
            PACKAGE_ID,
            "--version",
            version,
            "--install-location",
            "/",
            "--ownership",
            "recommended",
            "--compression",
            "legacy",
            str(output),
        ]
    )


def verify_payload(root: Path, binary_sha: str, version: str) -> None:
    program = root / PROGRAM
    if program.is_symlink() or digest(program) != binary_sha or stat.S_IMODE(program.stat().st_mode) != 0o755:
        raise PackageError("Packaged executable changed or lost its executable permissions.")
    for name in ("aixcoding-cli", "aixcoding"):
        link = root / "usr/local/bin" / name
        if not link.is_symlink() or os.readlink(link) != "/" + PROGRAM.as_posix():
            raise PackageError("Packaged CLI command link is incorrect.")
    contents = root / APP / "Contents"
    info = plistlib.loads((contents / "Info.plist").read_bytes())
    if info.get("CFBundleIdentifier") != PACKAGE_ID + ".launcher" or info.get("CFBundleShortVersionString") != version:
        raise PackageError("Packaged launcher identity/version is incorrect.")
    native_architecture = "arm64" if detect_architecture(program) == "aarch64" else "x86_64"
    if info.get("LSArchitecturePriority") != [native_architecture] or info.get("LSRequiresNativeExecution") is not True:
        raise PackageError("Packaged launcher native architecture policy is incorrect.")
    for entry in ("MacOS/launcher", "Resources/AIxCoding-CLI.command"):
        path = contents / entry
        if not path.is_file() or path.is_symlink() or stat.S_IMODE(path.stat().st_mode) != 0o755:
            raise PackageError("Packaged Terminal launcher is not executable.")


def _verify_package(package: Path, work: Path, binary_sha: str, version: str, architecture: str) -> None:
    expanded = work / "expanded"
    _run(["/usr/sbin/pkgutil", "--expand-full", str(package), str(expanded)])
    infos = list(expanded.glob("*/PackageInfo"))
    if len(infos) != 1:
        raise PackageError("Expected exactly one component in the installer.")
    metadata = parse_xml(infos[0].read_text(encoding="utf-8"))
    if any(
        metadata.get(key) != value
        for key, value in {
            "identifier": PACKAGE_ID,
            "version": version,
            "install-location": "/",
        }.items()
    ):
        raise PackageError("PKG identity, version or install location mismatch.")
    actual = parse_xml((expanded / "Distribution").read_text(encoding="utf-8"))
    expected = parse_xml(distribution_xml(version, architecture))
    for name in ("options", "domains", "installation-check"):
        node = actual.find(name)
        if node is None or any(node.get(key) != value for key, value in expected.find(name).attrib.items()):
            raise PackageError("Installer distribution/architecture check changed during packaging.")
    script = actual.find("script")
    reference = actual.find("pkg-ref")
    if (
        script is None
        or " ".join((script.text or "").split()) != " ".join(expected.find("script").text.split())
        or reference is None
        or reference.get("id") != PACKAGE_ID
        or reference.get("version") != version
        or (reference.text or "").strip().lstrip("#") != "payload.pkg"
    ):
        raise PackageError("Installer distribution/architecture reference is incorrect.")
    verify_payload(infos[0].parent / "Payload", binary_sha, version)


def _receipt(expected: str) -> None:
    result = _run(["/usr/sbin/pkgutil", "--pkg-info-plist", PACKAGE_ID])
    value = plistlib.loads(result.stdout.encode("utf-8"))
    if value.get("pkg-version") != expected:
        raise PackageError("Installed receipt version does not match.")


def _install_smoke(package: Path, work: Path, payload: Path, binary_sha: str, version: str) -> None:
    require_runner()
    if os.geteuid() == 0:
        raise PackageError("Run package checks as the regular runner user, not root.")
    _run(["/usr/bin/sudo", "-n", "/usr/sbin/installer", "-pkg", str(package), "-target", "/"])
    _receipt(version)
    verify_payload(Path("/"), binary_sha, version)
    # Synthetic older receipt and stale app resource exercise upgrade semantics
    # without downloading or installing a different release's executable.
    older_root = work / "older-root"
    shutil.copytree(payload, older_root, symlinks=True)
    old_info = older_root / APP / "Contents/Info.plist"
    info = plistlib.loads(old_info.read_bytes())
    info.update(CFBundleVersion="0.0.0", CFBundleShortVersionString="0.0.0")
    old_info.write_bytes(plistlib.dumps(info))
    obsolete = APP / "Contents/Resources/obsolete-upgrade-probe"
    (older_root / obsolete).write_text("old fixture", encoding="utf-8")
    older = work / "older.pkg"
    _component(older_root, "0.0.0", older, work / "older-components.plist")
    _run(["/usr/bin/sudo", "-n", "/usr/sbin/installer", "-pkg", str(older), "-target", "/"])
    _receipt("0.0.0")
    if not (Path("/") / obsolete).is_file():
        raise PackageError("Upgrade fixture was not installed.")
    for _ in range(2):
        _run(["/usr/bin/sudo", "-n", "/usr/sbin/installer", "-pkg", str(package), "-target", "/"])
        _receipt(version)
        verify_payload(Path("/"), binary_sha, version)
        if (Path("/") / obsolete).exists():
            raise PackageError("Upgrade/reinstall left an obsolete app resource behind.")
    # A fresh PyApp install directory guarantees this is a cold offline probe,
    # independently of the earlier raw-binary smoke test's installation cache.
    env = {
        **os.environ,
        "PYAPP_INSTALL_DIR_CHRYS": str(work / "cold-runtime"),
        "HTTP_PROXY": "http://127.0.0.1:1",
        "HTTPS_PROXY": "http://127.0.0.1:1",
        "ALL_PROXY": "http://127.0.0.1:1",
        "NO_PROXY": "",
    }
    for name in ("aixcoding-cli", "aixcoding"):
        result = _run([f"/usr/local/bin/{name}", "--version"], env=env)
        if result.stdout.rstrip("\r\n") != version:
            raise PackageError("Installed CLI reported an unexpected version.")
        sys.stdout.write(result.stdout)


def build(
    binary: Path,
    version: str,
    architecture: str,
    output_dir: Path,
    verify_install: bool = False,
    overwrite: bool = False,
) -> Path:
    require_runner()
    binary = binary.resolve()
    numeric_version = receipt_version(version)
    if detect_architecture(binary) != architecture:
        raise PackageError("Binary architecture does not match the matrix architecture.")
    name = f"aixcoding-cli-macos-{architecture}-v{version}.pkg"
    output_dir = output_dir.resolve()
    targets = tuple(output_dir / (name + suffix) for suffix in ("", ".sha256", ".build.json"))
    for target in targets:
        if target.resolve() == binary:
            raise PackageError("Output must not overwrite the source binary.")
        if target.exists() or target.is_symlink():
            if not overwrite:
                raise PackageError("Output already exists: " + str(target))
            if target.is_dir():
                raise PackageError("Output must not replace a directory: " + str(target))
    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".aixcoding-pkg-", dir=output_dir) as folder:
        work = Path(folder)
        payload = work / "root"
        binary_sha = digest(binary)
        stage_payload(binary, payload, numeric_version)
        verify_payload(payload, binary_sha, numeric_version)
        _run(["/usr/bin/osascript", "-l", "JavaScript", "-e", architecture_probe_script(architecture)])
        _component(payload, numeric_version, work / "payload.pkg", work / "components.plist")
        distribution = work / "Distribution.xml"
        distribution.write_text(distribution_xml(numeric_version, architecture), encoding="utf-8")
        package = work / name
        _run(["/usr/bin/productbuild", "--distribution", str(distribution), "--package-path", str(work), str(package)])
        _verify_package(package, work, binary_sha, numeric_version, architecture)
        if verify_install:
            _install_smoke(package, work, payload, binary_sha, numeric_version)
        checksum = digest(package)
        manifest = {
            "version": version,
            "receipt_version": numeric_version,
            "architecture": architecture,
            "identifier": PACKAGE_ID,
            "signed": False,
            "source": binary.name,
            "binary_sha256": binary_sha,
            "pkg_sha256": checksum,
            "native_validation": "pkgutil expand and payload/metadata verified",
            "runner_install_verified": verify_install,
            "target_gui_verified": False,
        }
        checksum_file, record = work / (name + ".sha256"), work / (name + ".build.json")
        checksum_file.write_text(f"{checksum}  {name}\n", encoding="utf-8")
        record.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        for index, staged in enumerate((package, checksum_file, record)):
            os.replace(staged, targets[index])
    return targets[0]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--architecture", choices=("aarch64", "x86_64"), required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--verify-install", action="store_true", help="Install/upgrade/reinstall on the disposable runner"
    )
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        output = build(
            args.binary, args.version, args.architecture, args.output_dir, args.verify_install, args.overwrite
        )
    except (PackageError, OSError, ValueError, subprocess.SubprocessError, ET.ParseError, expat.ExpatError) as exc:
        sys.stderr.write(f"PKG build failed: {exc}\n")
        if isinstance(exc, subprocess.CalledProcessError):
            sys.stderr.write((exc.stdout or "") + (exc.stderr or ""))
        return 1
    sys.stdout.write(f"Built unsigned PKG: {output}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
