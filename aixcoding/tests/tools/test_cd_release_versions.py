# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Check CD's matrix and gates, and run its version and release-asset scripts."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]


def _run(script: str, cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [shutil.which("bash") or "bash", "-eo", "pipefail", "-c", script],
        cwd=cwd,
        env={**os.environ, **env},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result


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


def test_cd_keeps_ci_on_by_default_and_requires_successful_build_dependencies():
    workflow = yaml.load((REPO_ROOT / ".github/workflows/cd.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    skip_ci = workflow["on"]["workflow_dispatch"]["inputs"]["skip_ci"]
    assert skip_ci["type"] == "boolean"
    assert skip_ci["default"] == "false"
    jobs = workflow["jobs"]
    assert jobs["ci"]["needs"] == "resolve-build"
    assert jobs["ci"]["if"] == "${{ inputs.skip_ci != true }}"
    assert jobs["ci"]["uses"] == "./.github/workflows/ci.yml"
    assert jobs["build-wheel"]["needs"] == ["resolve-build", "ci"]
    assert jobs["build-wheel"]["if"] == (
        "${{ !cancelled() && needs.resolve-build.result == 'success' "
        "&& (needs.ci.result == 'success' || needs.ci.result == 'skipped') }}"
    )
    assert jobs["compute-matrix"]["needs"] == "build-wheel"
    assert jobs["compute-matrix"]["if"] == "${{ !cancelled() && needs.build-wheel.result == 'success' }}"
    assert jobs["build-binaries"]["needs"] == ["resolve-build", "compute-matrix"]
    assert jobs["build-binaries"]["if"] == (
        "${{ !cancelled() && needs.resolve-build.result == 'success' && needs.compute-matrix.result == 'success' }}"
    )
    assert jobs["release"]["needs"] == ["resolve-build", "build-wheel", "build-binaries"]
    assert jobs["release"]["if"] == (
        "${{ !cancelled() && needs.resolve-build.outputs.tag != '' "
        "&& needs.resolve-build.result == 'success' && needs.build-wheel.result == 'success' "
        "&& needs.build-binaries.result == 'success' }}"
    )
    gate = jobs["verify-release-gate"]
    assert gate["needs"] == jobs["release"]["needs"]
    assert gate["if"] == "${{ !cancelled() && needs.resolve-build.outputs.mode == 'test' }}"
    checks = next(step["run"] for step in gate["steps"] if step["name"] == "Assert the release gate would open")
    for dependency in gate["needs"]:
        assert 'test "${{ needs.' + dependency + '.result }}" = "success"' in checks


def test_cd_enables_larger_macos_ci_runners_without_changing_regular_ci_defaults():
    workflows = REPO_ROOT / ".github/workflows"
    cd = yaml.load((workflows / "cd.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    ci = yaml.load((workflows / "ci.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    bridge = yaml.load((workflows / "aixcoding-upstream-ci.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    assert cd["jobs"]["ci"]["uses"] == "./.github/workflows/ci.yml"
    assert cd["jobs"]["ci"]["with"]["use_large_macos_runner"] == "true"
    runner_input = ci["on"]["workflow_call"]["inputs"]["use_large_macos_runner"]
    assert runner_input["type"] == "boolean"
    assert runner_input["default"] == "false"
    assert bridge["jobs"]["ci"]["uses"] == "./.github/workflows/ci.yml"
    assert "use_large_macos_runner" not in bridge["jobs"]["ci"].get("with", {})

    jobs = ci["jobs"]
    assert jobs["test_macos"]["runs-on"] == (
        "${{ inputs.use_large_macos_runner == true && 'macos-15-xlarge' || 'macos-latest' }}"
    )
    assert {shard["label"] for shard in jobs["test_macos"]["strategy"]["matrix"]["include"]} == {
        "macos/core",
        "macos/1/tui",
        "macos/2/tui",
        "macos/3/tui",
    }
    assert jobs["wheel_install"]["runs-on"] == (
        "${{ inputs.use_large_macos_runner == true && matrix.label == 'macos' && 'macos-15-xlarge' || matrix.os }}"
    )
    assert jobs["wheel_install"]["strategy"]["matrix"]["include"] == [
        {"label": "macos", "os": "macos-latest"},
        {"label": "windows", "os": "windows-latest"},
    ]


@pytest.mark.parametrize(
    ("mode", "version", "ref", "release_tag", "expected_version"),
    [
        ("update-release", "0.35.2", "main_aixcoding_cli_0.35.2", "v0.35.2", "0.35.2"),
        ("create-release", "0.36.0", "main_aixcoding_cli_0.36.0", "v0.36.0", "0.36.0"),
        ("update-release", "1.2.3", "main_aixcoding_cli_1.2.3_final", "v1.2.3", "1.2.3"),
        ("test", "0.35.2", "main_aixcoding_cli_0.35.2", "", "0.35.2-dev-e69d83a"),
        ("test", "0.35.2", "", "", "0.35.2-dev-e69d83a"),
        ("upstream-tag", "0.35.2", "v0.35.2", "v0.35.2", "0.35.2"),
    ],
)
def test_binary_versions_match_collected_release_assets(tmp_path, mode, version, ref, release_tag, expected_version):
    workflow = yaml.load((REPO_ROOT / ".github/workflows/cd.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    jobs = workflow["jobs"]
    steps = {step.get("name"): step for step in jobs["build-binaries"]["steps"]}
    assert steps["Determine version"]["env"]["RELEASE_TAG"] == "${{ needs.resolve-build.outputs.tag }}"
    environment_file = tmp_path / "environment"
    output_file = tmp_path / "outputs"
    wheel_name = f"icode_tui-{version}-py3-none-any.whl"
    wheel = tmp_path / "wheel"
    wheel.mkdir()
    (wheel / wheel_name).write_bytes(b"fixture wheel")
    env = {
        "GITHUB_ENV": str(environment_file),
        "GITHUB_OUTPUT": str(output_file),
        "GITHUB_REF": f"refs/tags/{ref}" if mode == "upstream-tag" else "refs/heads/version-branch",
        "GITHUB_REF_NAME": ref if mode == "upstream-tag" else "version-branch",
        "GITHUB_SHA": "e69d83ab005b342bd80054f7d1a195fa09d4fed4",
        "RELEASE_TAG": release_tag,
    }
    script = steps["Determine version"]["run"].replace("${{ inputs.ref || '' }}", ref)
    _run(script, tmp_path, env)
    actual = dict(line.split("=", 1) for line in environment_file.read_text(encoding="utf-8").splitlines())
    assert actual["PROJECT_VERSION"] == expected_version
    env.update(actual)

    artifacts = tmp_path / "artifacts"
    wheel_artifact = artifacts / "wheel"
    wheel_artifact.mkdir(parents=True)
    (wheel_artifact / wheel_name).write_bytes(b"fixture wheel")
    expected_assets = {wheel_name, "SHA256SUMS.txt"}
    for system in ("linux", "macos", "windows"):
        for arch in ("x86_64", "aarch64"):
            base = f"aixcoding-cli-{system}-{arch}"
            if system == "windows":
                base += ".exe"
            script = steps["Determine binary and artifact names"]["run"]
            script = script.replace("${{ matrix.artifact }}", base).replace("${{ matrix.installer }}", "offline")
            output_file.write_text("", encoding="utf-8")
            _run(script, tmp_path, env)
            names = dict(line.split("=", 1) for line in output_file.read_text(encoding="utf-8").splitlines())
            artifact = artifacts / names["artifact"]
            artifact.mkdir()
            (artifact / names["binary"]).write_bytes(b"fixture binary")
            extension = "zip" if system == "windows" else "tar.gz"
            expected_assets.add(f"aixcoding-cli-{system}-{arch}-v{expected_version}-offline.{extension}")

    if mode == "test":
        assert not release_tag
        assert "-dev-" in expected_version
        return

    env.update(
        RELEASE_MODE=mode,
        TAG=release_tag,
        BUILD_SHA=env["GITHUB_SHA"],
        GITHUB_SERVER_URL="https://github.com",
        GITHUB_REPOSITORY="ypzyfl/iCode",
        GITHUB_RUN_ID="44217008983",
        GITHUB_RUN_ATTEMPT="1",
    )
    collect = next(step for step in jobs["release"]["steps"] if step.get("name") == "Collect release assets")
    _run(collect["run"], tmp_path, env)
    if mode != "upstream-tag":
        expected_assets.add("BUILD_INFO.md")
    assert {path.name for path in (tmp_path / "release").iterdir()} == expected_assets
    _run("sha256sum -c SHA256SUMS.txt", tmp_path / "release", env)
