#!/usr/bin/env python3
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Repack an AIxCoding Linux ARM64/x86_64 archive as a .deb, without executing it.

Python 3.8+, standard library only. Works on macOS, Linux and Windows.
Example:
  python3 build_deb.py aixcoding-cli-linux-aarch64-v0.35.4-offline.tar.gz \
      --maintainer 'Your Team <your-real-email@company.com>'
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import stat
import struct
import sys
import tarfile
import tempfile
import zipfile
from contextlib import ExitStack
from pathlib import Path


class PackageError(Exception):
    pass


ARCHITECTURES = {
    183: ("arm64", "ARM64", "2.18"),
    62: ("amd64", "x86_64", "2.17"),
}
PACKAGING_ERRORS = (PackageError, OSError, tarfile.TarError, zipfile.BadZipFile, ValueError)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def normalized(name):
    while name.startswith("./"):
        name = name[2:]
    return name


def extract_binary(archive, target):
    # Copy only this exact archive member; never extract paths supplied by an archive.
    if zipfile.is_zipfile(str(archive)):
        with zipfile.ZipFile(str(archive)) as z:
            candidates = [m for m in z.infolist() if normalized(m.filename) == "aixcoding-cli"]
            if (
                len(candidates) != 1
                or candidates[0].is_dir()
                or stat.S_IFMT(candidates[0].external_attr >> 16) not in (0, stat.S_IFREG)
            ):
                raise PackageError("ZIP must contain exactly one regular root file named aixcoding-cli.")
            with z.open(candidates[0]) as source, target.open("wb") as output:
                shutil.copyfileobj(source, output, 1024 * 1024)
    else:
        with tarfile.open(str(archive), "r:*") as t:
            candidates = [m for m in t.getmembers() if normalized(m.name) == "aixcoding-cli"]
            if len(candidates) != 1 or not candidates[0].isfile():
                raise PackageError("Tar archive must contain exactly one regular root file named aixcoding-cli.")
            source = t.extractfile(candidates[0])
            if source is None:
                raise PackageError("Cannot read the executable.")
            with source, target.open("wb") as output:
                shutil.copyfileobj(source, output, 1024 * 1024)
    with target.open("rb") as f:
        header = f.read(64)
    if len(header) < 64 or header[:7] != b"\x7fELF\x02\x01\x01":
        raise PackageError("Executable must be a little-endian ELF64 file (ARM64 or x86_64).")
    if struct.unpack_from("<H", header, 16)[0] not in (2, 3):
        raise PackageError("ELF is not an executable/shared executable.")
    machine = struct.unpack_from("<H", header, 18)[0]
    if machine not in ARCHITECTURES:
        raise PackageError(f"Unsupported ELF architecture {machine}. Only ARM64 and x86_64 are supported.")
    return ARCHITECTURES[machine]


def validate_version(value):
    if not re.fullmatch(r"[0-9][A-Za-z0-9.+:~\-]*", value):
        raise PackageError("Invalid Debian version. Example: 0.35.3 or 0.35.3-1.")
    body = value
    if ":" in body:
        epoch, body = body.split(":", 1)
        if not epoch.isdigit() or not body or not body[0].isdigit() or ":" in body:
            raise PackageError("Invalid Debian version epoch.")
    if "-" in body and not re.fullmatch(r"[A-Za-z0-9+.~]+", body.rsplit("-", 1)[1]):
        raise PackageError("Invalid Debian revision.")


def tar_info(name, size=0, mode=0o644, kind=tarfile.REGTYPE, link=""):
    entry = tarfile.TarInfo(name)
    entry.size, entry.mode, entry.type, entry.linkname = size, mode, kind, link
    entry.uid = entry.gid = 0
    entry.uname = entry.gname = "root"
    entry.mtime = 0
    return entry


def tar_gzip(path, writer):
    # ExitStack keeps this multi-resource scope valid on Python 3.8 too.
    with ExitStack() as stack:
        raw = stack.enter_context(path.open("wb"))
        compressed = stack.enter_context(gzip.GzipFile(filename="", fileobj=raw, mode="wb", compresslevel=6, mtime=0))
        t = stack.enter_context(tarfile.open(fileobj=compressed, mode="w", format=tarfile.GNU_FORMAT))
        writer(t)


def add_text(t, name, data):
    t.addfile(tar_info(name, len(data)), io.BytesIO(data))


def write_ar(path, members):
    with path.open("wb") as output:
        output.write(b"!<arch>\n")
        for name, source in members:
            size = source.stat().st_size
            if size >= 10**10:
                raise PackageError("Archive member exceeds the ar format size limit.")
            header = ("{:<16}{:<12}{:<6}{:<6}{:<8}{:<10}`\n".format(name + "/", 0, 0, 0, "100644", size)).encode(
                "ascii"
            )
            if len(header) != 60:
                raise PackageError("Invalid ar member header.")
            output.write(header)
            with source.open("rb") as content:
                shutil.copyfileobj(content, output, 1024 * 1024)
            if size % 2:
                output.write(b"\n")


def verify_ar(path, expected):
    # Verify every emitted byte against the staged archives, not just the filename.
    with path.open("rb") as f:
        if f.read(8) != b"!<arch>\n":
            raise PackageError("Invalid .deb signature.")
        for expected_name, staged in expected:
            header = f.read(60)
            if len(header) != 60 or header[-2:] != b"`\n":
                raise PackageError("Invalid ar header.")
            name = header[:16].decode("ascii").strip().rstrip("/")
            size = int(header[48:58])
            if name != expected_name or size != staged.stat().st_size:
                raise PackageError("Incorrect .deb member metadata.")
            h = hashlib.sha256()
            remaining = size
            while remaining:
                block = f.read(min(remaining, 1024 * 1024))
                if not block:
                    raise PackageError("Truncated .deb.")
                h.update(block)
                remaining -= len(block)
            if h.hexdigest() != digest(staged):
                raise PackageError("Archive content changed during packaging.")
            if size % 2 and f.read(1) != b"\n":
                raise PackageError("Invalid ar padding.")
        if f.read(1):
            raise PackageError("Unexpected trailing archive data.")


def build(archive, version, maintainer, output_dir, overwrite=False):
    archive = archive.resolve()
    if not archive.is_file():
        raise PackageError("Source archive not found: " + str(archive))
    validate_version(version)
    if not re.fullmatch(r"[^<>\r\n]+ <[^<>\s@]+@[^<>\s@]+\.[^<>\s@]+>", maintainer):
        raise PackageError("Use a real maintainer in the form: Team Name <email@company.com>.")
    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".aixcoding-deb-", dir=str(output_dir)) as folder:
        work = Path(folder)
        binary = work / "aixcoding-cli"
        architecture, architecture_label, glibc_floor = extract_binary(archive, binary)
        name = "aixcoding-cli_{}_{}.deb".format(version.replace(":", "%3a"), architecture)
        output = (output_dir / name).absolute()
        targets = (output, Path(str(output) + ".sha256"), Path(str(output) + ".build.json"))
        for target in targets:
            if target.resolve() == archive:
                raise PackageError("Output must not overwrite the source archive.")
            if target.exists() or target.is_symlink():
                if not overwrite:
                    raise PackageError("Output already exists; use --overwrite to replace it: " + str(target))
                if target.is_dir():
                    raise PackageError("Output must not replace a directory: " + str(target))
        binary_sha = digest(binary)
        desktop = (
            b"[Desktop Entry]\nType=Application\nName=AIxCoding-CLI\n"
            b"Comment=AIxCoding terminal coding assistant\nExec=/usr/bin/aixcoding-cli\n"
            b"Icon=utilities-terminal\nTerminal=true\nCategories=Development;\n"
        )
        readme = (
            "AIxCoding-CLI " + version + " (Linux " + architecture_label + ")\n\n"
            "This package preserves the original offline executable unchanged.\n"
            "Use the system package manager to install, upgrade and remove it.\n"
            "Do not use the application's install/uninstall commands for this .deb.\n"
            "User settings and sessions are preserved.\n"
            "An old ~/.local/bin command may shadow /usr/bin; verify using\n"
            "/usr/bin/aixcoding-cli --version.\n"
            "Repacking does not change the executable's OS/runtime compatibility.\n"
        ).encode("utf-8")
        installed_size = (binary.stat().st_size + len(desktop) + len(readme) + 1023) // 1024
        control = (
            "Package: aixcoding-cli\nVersion: " + version + "\nSection: devel\nPriority: optional\n"
            "Architecture: "
            + architecture
            + "\nMaintainer: "
            + maintainer
            + "\nDepends: libc6 (>= "
            + glibc_floor
            + ")\n"
            "Installed-Size: " + str(installed_size) + "\n"
            "Description: AIxCoding-CLI terminal coding assistant\n"
            " Repacked Linux " + architecture_label + " offline release with embedded Python runtime.\n"
            " No download or per-user installer runs during package installation.\n"
        ).encode("utf-8")

        def write_control(t):
            t.addfile(tar_info("./", mode=0o755, kind=tarfile.DIRTYPE))
            add_text(t, "./control", control)

        def write_data(t):
            for directory in (
                "./",
                "./opt/",
                "./opt/aixcoding-cli/",
                "./usr/",
                "./usr/bin/",
                "./usr/share/",
                "./usr/share/applications/",
                "./usr/share/doc/",
                "./usr/share/doc/aixcoding-cli/",
            ):
                t.addfile(tar_info(directory, mode=0o755, kind=tarfile.DIRTYPE))
            with binary.open("rb") as f:
                t.addfile(tar_info("./opt/aixcoding-cli/aixcoding-cli", binary.stat().st_size, 0o755), f)
            for command in ("aixcoding-cli", "aixcoding"):
                t.addfile(
                    tar_info(
                        "./usr/bin/" + command,
                        mode=0o777,
                        kind=tarfile.SYMTYPE,
                        link="/opt/aixcoding-cli/aixcoding-cli",
                    )
                )
            add_text(t, "./usr/share/applications/aixcoding-cli.desktop", desktop)
            add_text(t, "./usr/share/doc/aixcoding-cli/README.Debian", readme)

        tar_gzip(work / "control.tar.gz", write_control)
        tar_gzip(work / "data.tar.gz", write_data)
        # Read the payload back independently before publishing the package.
        with tarfile.open(str(work / "data.tar.gz"), "r:gz") as t:
            f = t.extractfile("./opt/aixcoding-cli/aixcoding-cli")
            if f is None:
                raise PackageError("Generated payload is missing its executable.")
            h = hashlib.sha256()
            with f:
                for block in iter(lambda: f.read(1024 * 1024), b""):
                    h.update(block)
            if h.hexdigest() != binary_sha:
                raise PackageError("Executable changed during tar packaging.")
        (work / "debian-binary").write_bytes(b"2.0\n")
        members = [(value, work / value) for value in ("debian-binary", "control.tar.gz", "data.tar.gz")]
        candidate = work / "package.deb"
        write_ar(candidate, members)
        verify_ar(candidate, members)
        sha = digest(candidate)
        manifest = {
            "version": version,
            "architecture": architecture,
            "maintainer": maintainer,
            "source": archive.name,
            "source_sha256": digest(archive),
            "binary_sha256": binary_sha,
            "deb_sha256": sha,
            "validation": "ELF architecture, ar members, tar payload and unchanged executable verified; target installation not performed",
        }
        checksum = work / (name + ".sha256")
        record = work / (name + ".build.json")
        checksum.write_text(sha + "  " + name + "\n", encoding="utf-8")
        record.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        # Stage the complete set before publishing; each same-directory rename is atomic.
        for index, staged in enumerate((candidate, checksum, record)):
            os.replace(str(staged), str(targets[index]))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "archive", type=Path, help="Linux ARM64 or x86_64 offline .zip/.tar.gz; architecture detected from ELF"
    )
    parser.add_argument("--version", help="Default: infer from standard release filename")
    parser.add_argument(
        "--maintainer",
        default=os.environ.get("AIXCODING_DEB_MAINTAINER"),
        help="Team Name <real-email@company.com>; or AIXCODING_DEB_MAINTAINER",
    )
    parser.add_argument("--output-dir", type=Path, default=Path.cwd())
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    match = re.fullmatch(
        r"aixcoding-cli-linux-(?:aarch64|arm64|x86_64|amd64)-v(.+)-offline\.(?:tar\.gz|tgz|zip|tar)", args.archive.name
    )
    version = args.version or (match.group(1) if match else None)
    if not version:
        parser.error("Cannot infer version; provide --version.")
    if not args.maintainer:
        parser.error("Provide --maintainer or set AIXCODING_DEB_MAINTAINER once.")
    try:
        output = build(args.archive, version, args.maintainer, args.output_dir, args.overwrite)
    except PACKAGING_ERRORS as exc:
        sys.stderr.write("Packaging failed: " + str(exc) + "\n")
        return 1
    sys.stdout.write("Built: " + str(output) + "\n")
    sys.stdout.write("SHA256 and build record written alongside it. Test on Kylin before publishing.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
