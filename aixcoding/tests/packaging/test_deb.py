# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Exercise DEB packaging bytes and release-installer workflow checks without executing payloads."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import io
import json
import os
import struct
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
TOOL = ROOT / "aixcoding/tools/build_deb.py"
MAINTAINER = "AIxCoding Team <AIxCoding@bocsoft.com>"


def _tool():
    assert TOOL.is_file(), "The standalone DEB tool must be versioned under aixcoding/tools"
    spec = importlib.util.spec_from_file_location("deb_builder", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _elf(machine=183, elf_class=2, byte_order=1):
    header = bytearray(128)
    header[:7] = b"\x7fELF" + bytes([elf_class, byte_order, 1])
    struct.pack_into("<HHI", header, 16, 3, machine, 1)
    return bytes(header) + b"DO NOT EXECUTE: test payload"


def _archive(path, binary, member="./aixcoding-cli", duplicate=False, kind=tarfile.REGTYPE):
    if path.suffix == ".zip":
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(member, binary)
    else:
        with tarfile.open(path, "w:gz") as archive:
            entry = tarfile.TarInfo(member)
            entry.type = kind
            entry.linkname = "unrelated" if kind in (tarfile.SYMTYPE, tarfile.LNKTYPE) else ""
            entry.size = len(binary) if kind == tarfile.REGTYPE else 0
            archive.addfile(entry, io.BytesIO(binary) if entry.size else None)
            if duplicate:
                archive.addfile(entry, io.BytesIO(binary) if entry.size else None)
    return path


def _ar_member(path, name):
    with path.open("rb") as archive:
        assert archive.read(8) == b"!<arch>\n"
        while header := archive.read(60):
            assert len(header) == 60 and header[-2:] == b"`\n"
            size = int(header[48:58])
            data = archive.read(size)
            assert len(data) == size
            if size % 2:
                assert archive.read(1) == b"\n"
            if header[:16].decode().strip().rstrip("/") == name:
                return data
    raise AssertionError(f"Missing ar member {name}")


def _control(path):
    with tarfile.open(fileobj=io.BytesIO(_ar_member(path, "control.tar.gz")), mode="r:gz") as archive:
        return dict(
            line.split(": ", 1)
            for line in archive.extractfile("./control").read().decode().splitlines()
            if ": " in line
        )


@pytest.mark.parametrize(("machine", "arch", "floor"), [(183, "arm64", "2.18"), (62, "amd64", "2.17")])
@pytest.mark.parametrize("extension", ["zip", "tar.gz"])
def test_architecture_comes_from_elf_and_payload_is_unchanged(tmp_path, machine, arch, floor, extension):
    tool = _tool()
    binary = _elf(machine)
    source = _archive(tmp_path / f"unrelated-name.{extension}", binary)
    output = tool.build(source, "0.35.4", MAINTAINER, tmp_path / "out")
    assert output.name == f"aixcoding-cli_0.35.4_{arch}.deb"
    assert _ar_member(output, "debian-binary") == b"2.0\n"
    control = _control(output)
    assert control["Package"] == "aixcoding-cli"
    assert control["Version"] == "0.35.4"
    assert control["Architecture"] == arch
    assert control["Depends"] == f"libc6 (>= {floor})"
    with tarfile.open(fileobj=io.BytesIO(_ar_member(output, "data.tar.gz")), mode="r:gz") as data:
        executable = data.getmember("./opt/aixcoding-cli/aixcoding-cli")
        assert executable.mode == 0o755
        assert data.extractfile(executable).read() == binary
        for command in ("aixcoding", "aixcoding-cli"):
            link = data.getmember(f"./usr/bin/{command}")
            assert link.issym() and link.linkname == "/opt/aixcoding-cli/aixcoding-cli"
        assert b"Terminal=true" in data.extractfile("./usr/share/applications/aixcoding-cli.desktop").read()
    manifest = json.loads(Path(str(output) + ".build.json").read_text(encoding="utf-8"))
    checksum = hashlib.sha256(output.read_bytes()).hexdigest()
    assert manifest["architecture"] == arch
    assert manifest["binary_sha256"] == hashlib.sha256(binary).hexdigest()
    assert manifest["source_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    assert manifest["deb_sha256"] == checksum
    assert Path(str(output) + ".sha256").read_text(encoding="utf-8") == f"{checksum}  {output.name}\n"
    with pytest.raises(tool.PackageError, match="already exists"):
        tool.build(source, "0.35.4", MAINTAINER, output.parent)
    tool.build(source, "0.35.4", MAINTAINER, output.parent, overwrite=True)
    assert hashlib.sha256(output.read_bytes()).hexdigest() == checksum


@pytest.mark.parametrize(("machine", "source_arch", "arch"), [(183, "aarch64", "arm64"), (62, "x86_64", "amd64")])
@pytest.mark.parametrize("version", ["0.35.4", "0.35.4-dev-abc1234"])
@pytest.mark.parametrize("extension", ["zip", "tar.gz"])
def test_cli_infers_versions_and_architectures(tmp_path, machine, source_arch, arch, version, extension):
    _tool()
    source = _archive(tmp_path / f"aixcoding-cli-linux-{source_arch}-v{version}-offline.{extension}", _elf(machine))
    result = subprocess.run(
        [sys.executable, str(TOOL), str(source), "--output-dir", str(tmp_path / "out")],
        env={**os.environ, "AIXCODING_DEB_MAINTAINER": MAINTAINER},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert _control(tmp_path / "out" / f"aixcoding-cli_{version}_{arch}.deb")["Version"] == version


@pytest.mark.parametrize("binary", [_elf(3), _elf(243), _elf(62, elf_class=1), _elf(183, byte_order=2), b"MZ", b""])
def test_invalid_executables_are_rejected(tmp_path, binary):
    tool = _tool()
    source = _archive(tmp_path / "bad.tar.gz", binary)
    with pytest.raises(tool.PackageError):
        tool.build(source, "0.35.4", MAINTAINER, tmp_path / "out")
    assert not list((tmp_path / "out").glob("*.deb"))


@pytest.mark.parametrize(
    ("member", "duplicate", "kind"),
    [
        ("nested/aixcoding-cli", False, tarfile.REGTYPE),
        ("../aixcoding-cli", False, tarfile.REGTYPE),
        ("aixcoding-cli", True, tarfile.REGTYPE),
        ("aixcoding-cli", False, tarfile.SYMTYPE),
        ("aixcoding-cli", False, tarfile.LNKTYPE),
        ("aixcoding-cli", False, tarfile.FIFOTYPE),
    ],
)
def test_ambiguous_and_nonregular_tar_members_are_rejected(tmp_path, member, duplicate, kind):
    tool = _tool()
    source = _archive(tmp_path / "bad.tar.gz", _elf(), member, duplicate, kind)
    with pytest.raises(tool.PackageError):
        tool.build(source, "0.35.4", MAINTAINER, tmp_path / "out")
    assert not list((tmp_path / "out").glob("*.deb"))


@pytest.mark.parametrize("version", ["", "v0.35.4", "0.35.4\nInjected: yes", "2:abc", "0.35.4-!bad"])
def test_invalid_versions_are_rejected(tmp_path, version):
    tool = _tool()
    with pytest.raises(tool.PackageError, match=r"version|revision|epoch"):
        tool.build(_archive(tmp_path / "source.zip", _elf()), version, MAINTAINER, tmp_path / "out")


def test_standalone_tool_keeps_python38_syntax():
    _tool()
    ast.parse(TOOL.read_text(encoding="utf-8"), feature_version=(3, 8))


@pytest.mark.parametrize("kind", ["symlink", "fifo", "directory", "duplicate", "missing", "corrupt"])
def test_bad_zip_or_corrupt_input_leaves_no_deb(tmp_path, kind):
    tool = _tool()
    source = tmp_path / "source.zip"
    if kind == "corrupt":
        source.write_bytes(b"not an archive")
    else:
        with zipfile.ZipFile(source, "w") as archive:
            member = zipfile.ZipInfo("aixcoding-cli" if kind != "missing" else "unrelated")
            if kind in {"symlink", "fifo", "directory"}:
                member.create_system = 3
                member.external_attr = {"symlink": 0o120777, "fifo": 0o010600, "directory": 0o040755}[kind] << 16
            archive.writestr(member, _elf())
            if kind == "duplicate":
                # Distinct spellings still resolve to the same required root member.
                archive.writestr("./aixcoding-cli", _elf())
    with pytest.raises(tool.PACKAGING_ERRORS):
        tool.build(source, "0.35.4", MAINTAINER, tmp_path / "out")
    assert not list((tmp_path / "out").glob("*.deb"))


@pytest.mark.parametrize("suffix", ["", ".sha256", ".build.json"])
def test_source_cannot_be_overwritten_even_with_overwrite(tmp_path, suffix):
    tool = _tool()
    source = _archive(tmp_path / ("aixcoding-cli_0.35.4_arm64.deb" + suffix), _elf())
    original = source.read_bytes()
    with pytest.raises(tool.PackageError, match="source archive"):
        tool.build(source, "0.35.4", MAINTAINER, tmp_path, overwrite=True)
    assert source.read_bytes() == original


@pytest.mark.parametrize("suffix", [".sha256", ".build.json"])
@pytest.mark.parametrize("existing_kind", ["file", "directory"])
def test_existing_sidecars_are_checked_before_publishing(tmp_path, suffix, existing_kind):
    tool = _tool()
    source = _archive(tmp_path / "source.zip", _elf())
    sidecar = tmp_path / ("aixcoding-cli_0.35.4_arm64.deb" + suffix)
    if existing_kind == "directory":
        sidecar.mkdir()
    else:
        sidecar.write_text("keep existing", encoding="utf-8")
    with pytest.raises(tool.PackageError):
        tool.build(source, "0.35.4", MAINTAINER, tmp_path)
    assert not list(tmp_path.glob("*.deb"))
    if existing_kind == "file":
        assert sidecar.read_text(encoding="utf-8") == "keep existing"
    else:
        with pytest.raises(tool.PackageError):
            tool.build(source, "0.35.4", MAINTAINER, tmp_path, overwrite=True)
        assert not list(tmp_path.glob("*.deb"))


def test_record_write_failure_does_not_publish_deb(tmp_path, monkeypatch):
    tool = _tool()
    source = _archive(tmp_path / "source.zip", _elf())
    write_text = Path.write_text

    def fail_record(path, data, *args, **kwargs):
        if path.name.endswith(".build.json"):
            raise OSError("record write failed")
        return write_text(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_record)
    with pytest.raises(OSError, match="record write failed"):
        tool.build(source, "0.35.4", MAINTAINER, tmp_path)
    assert not list(tmp_path.glob("*.deb"))
