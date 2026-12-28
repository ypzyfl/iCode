# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Check native macOS runners in the CD build matrix."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_cd_uses_native_larger_macos_runners():
    workflow = yaml.load((REPO_ROOT / ".github/workflows/cd.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    jobs = workflow["jobs"]
    script = next(step["run"] for step in jobs["compute-matrix"]["steps"] if step.get("id") == "filter")
    targets = json.loads(script.split("all_targets='", 1)[1].split("'", 1)[0])
    assert len(targets) == 6
    assert {(row["target"], row["os"], row["platform"], row["artifact"]) for row in targets} == {
        ("x86_64-unknown-linux-musl", "ubuntu-latest", "linux", "aixcoding-cli-linux-x86_64"),
        ("aarch64-unknown-linux-musl", "ubuntu-24.04-arm", "linux", "aixcoding-cli-linux-aarch64"),
        ("aarch64-apple-darwin", "macos-15-xlarge", "macos", "aixcoding-cli-macos-aarch64"),
        ("x86_64-apple-darwin", "macos-15-large", "macos", "aixcoding-cli-macos-x86_64"),
        ("x86_64-pc-windows-msvc", "windows-latest", "windows", "aixcoding-cli-windows-x86_64.exe"),
        ("aarch64-pc-windows-msvc", "windows-11-arm", "windows", "aixcoding-cli-windows-aarch64.exe"),
    }
    assert 'if [ "$platform" = "all" ]; then' in script
    assert 'filtered="$all_targets"' in script
    assert r"select(.platform == \"$platform\")" in script
    assert jobs["compute-matrix"]["outputs"]["matrix"] == "${{ steps.filter.outputs.matrix }}"
    assert jobs["build-binaries"]["strategy"]["matrix"] == "${{ fromJSON(needs.compute-matrix.outputs.matrix) }}"
    assert jobs["build-binaries"]["runs-on"] == "${{ matrix.os }}"
