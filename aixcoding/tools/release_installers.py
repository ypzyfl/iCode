#!/usr/bin/env python3
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Validate formal Release inputs for the standalone installer workflow."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path


class PackageError(Exception):
    """Release input cannot be safely repackaged."""


def release_version(tag: str) -> str:
    if re.fullmatch(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", tag) is None:
        raise PackageError("Use a formal Release tag vX.Y.Z; test/dev/prerelease tags are not accepted.")
    return tag[1:]


def plan_release(metadata: dict, tag: str) -> dict:
    release_version(tag)
    if not isinstance(metadata, dict):
        raise PackageError("Release metadata must be a JSON object.")
    if (
        metadata.get("tag_name") != tag
        or metadata.get("draft") is not False
        or metadata.get("prerelease") is not False
        or not isinstance(metadata.get("published_at"), str)
        or not metadata["published_at"]
        or type(metadata.get("id")) is not int
        or metadata["id"] <= 0
    ):
        raise PackageError("Expected the specified published, non-draft, non-prerelease Release.")
    assets = {}
    if not isinstance(metadata.get("assets"), list):
        raise PackageError("Release assets are missing.")
    for asset in metadata["assets"]:
        if not isinstance(asset, dict) or not isinstance(asset.get("name"), str) or asset["name"] in assets:
            raise PackageError("Release asset names must be unique.")
        if type(asset.get("id")) is not int or asset["id"] <= 0:
            raise PackageError("Release asset ID is invalid.")
        assets[asset["name"]] = asset
    if "SHA256SUMS.txt" not in assets:
        raise PackageError("Release SHA256SUMS.txt is missing.")
    rows = []
    for platform, arch, runner in (
        ("linux", "x86_64", "ubuntu-latest"),
        ("linux", "aarch64", "ubuntu-24.04-arm"),
        ("macos", "x86_64", "macos-15-large"),
        ("macos", "aarch64", "macos-15-xlarge"),
        ("windows", "x86_64", "windows-latest"),
        ("windows", "aarch64", "windows-11-arm"),
    ):
        base = f"aixcoding-cli-{platform}-{arch}-{tag}-offline"
        extensions = (".zip",) if platform == "windows" else (".tar.gz", ".zip")
        name = next((base + ext for ext in extensions if base + ext in assets), None)
        if name is None:
            raise PackageError(f"Missing Release archive: {' or '.join(base + ext for ext in extensions)}")
        rows.append(
            {
                "platform": platform,
                "arch": arch,
                "runner": runner,
                "asset": name,
                "asset_id": assets[name]["id"],
                "checksums_id": assets["SHA256SUMS.txt"]["id"],
            }
        )
    return {"include": rows}


def digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def verify_archive(archive: Path, checksums: Path) -> str:
    matches = []
    for line in checksums.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64}) [ *](.+)", line)
        if match is None:
            raise PackageError("Malformed Release SHA256SUMS.txt.")
        if match[2] in (archive.name, "./" + archive.name):
            matches.append(match[1].lower())
    checksum = digest(archive)
    if matches != [checksum]:
        raise PackageError("Release archive checksum is missing, duplicated or incorrect.")
    return checksum


def _root_name(name: str) -> str:
    while name.startswith("./"):
        name = name[2:]
    return name


def extract_binary(archive: Path, output: Path) -> None:
    if output.exists() or output.is_symlink():
        raise PackageError("Extracted binary output already exists.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".extract-", dir=output.parent) as folder:
        staged = Path(folder) / output.name
        if zipfile.is_zipfile(archive):
            with zipfile.ZipFile(archive) as bundle:
                candidates = [entry for entry in bundle.infolist() if _root_name(entry.filename) == output.name]
                if (
                    len(candidates) != 1
                    or candidates[0].is_dir()
                    or candidates[0].external_attr & 0x10
                    or stat.S_IFMT(candidates[0].external_attr >> 16) not in (0, stat.S_IFREG)
                ):
                    raise PackageError(f"ZIP must contain exactly one regular root {output.name} file.")
                with bundle.open(candidates[0]) as source, staged.open("wb") as destination:
                    shutil.copyfileobj(source, destination)
        elif output.name == "aixcoding-cli.exe":
            raise PackageError("Expected a Windows offline ZIP archive.")
        else:
            with tarfile.open(archive, "r:*") as bundle:
                candidates = [entry for entry in bundle.getmembers() if _root_name(entry.name) == "aixcoding-cli"]
                if len(candidates) != 1 or not candidates[0].isfile():
                    raise PackageError("Tar must contain exactly one regular root aixcoding-cli file.")
                source = bundle.extractfile(candidates[0])
                if source is None:
                    raise PackageError("Cannot read the archived binary.")
                with source, staged.open("wb") as destination:
                    shutil.copyfileobj(source, destination)
        staged.chmod(0o755)
        os.replace(staged, output)


def prepare(args: argparse.Namespace) -> None:
    metadata = json.loads(args.release_json.read_text(encoding="utf-8"))
    rows = plan_release(metadata, args.tag)["include"]
    row = next(row for row in rows if row["platform"] == args.platform and row["arch"] == args.arch)
    if args.archive.name != row["asset"]:
        raise PackageError("Downloaded archive name does not match the selected Release asset.")
    checksum = verify_archive(args.archive, args.checksums)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.platform == "macos":
        extract_binary(args.archive, args.output_dir / "aixcoding-cli")
    elif args.platform == "windows":
        extract_binary(args.archive, args.output_dir / "aixcoding-cli.exe")
    provenance = {
        "release_tag": args.tag,
        "release_id": metadata["id"],
        "asset": row["asset"],
        "asset_id": row["asset_id"],
        "source_sha256": checksum,
        "tool_commit": args.tool_sha,
        "repository": args.repository,
    }
    (args.output_dir / "source.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    tag = sub.add_parser("check-tag")
    tag.add_argument("tag")
    plan = sub.add_parser("plan")
    plan.add_argument("--release-json", type=Path, required=True)
    plan.add_argument("--tag", required=True)
    plan.add_argument("--github-output", type=Path, required=True)
    stage = sub.add_parser("prepare")
    stage.add_argument("--release-json", type=Path, required=True)
    stage.add_argument("--tag", required=True)
    stage.add_argument("--platform", choices=("linux", "macos", "windows"), required=True)
    stage.add_argument("--arch", choices=("aarch64", "x86_64"), required=True)
    stage.add_argument("--archive", type=Path, required=True)
    stage.add_argument("--checksums", type=Path, required=True)
    stage.add_argument("--output-dir", type=Path, required=True)
    stage.add_argument("--tool-sha", required=True)
    stage.add_argument("--repository", required=True)
    args = parser.parse_args()
    try:
        if args.command == "check-tag":
            release_version(args.tag)
        elif args.command == "plan":
            matrix = plan_release(json.loads(args.release_json.read_text(encoding="utf-8")), args.tag)
            value = json.dumps(matrix, separators=(",", ":"))
            with args.github_output.open("a", encoding="utf-8") as output:
                output.write(f"matrix={value}\ntag={args.tag}\n")
        else:
            prepare(args)
    except (PackageError, OSError, ValueError, tarfile.TarError, zipfile.BadZipFile) as exc:
        sys.stderr.write(f"Release installer input failed: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
