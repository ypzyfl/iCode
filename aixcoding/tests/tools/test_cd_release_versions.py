# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Check CD's matrix and gates, and run its version and release-asset scripts."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]


def _run(script: str, cwd: Path, env: dict[str, str], *, success: bool = True) -> subprocess.CompletedProcess[str]:
    bash = shutil.which("bash") or "bash"
    if sys.platform == "win32":
        git_bash = Path(shutil.which("git") or "git").resolve().parents[1] / "bin/bash.exe"
        if git_bash.exists():
            bash = str(git_bash)
        # Git for Windows supplies tar and sha256sum but may lack Info-ZIP.
        script = (
            """export PATH="/usr/bin:$PATH"
if ! command -v zip >/dev/null; then
  zip() { "$TEST_PYTHON" -m zipfile -c "$2" "$3"; }
fi
"""
            + script
        )
    result = subprocess.run(
        [bash, "-eo", "pipefail", "-c", script],
        cwd=cwd,
        env={**os.environ, "TEST_PYTHON": Path(sys.executable).as_posix(), **env},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert (result.returncode == 0) == success, result.stdout + result.stderr
    return result


def test_cd_uses_native_larger_macos_runners():
    workflow = _workflow()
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
    workflow = _workflow()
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
        "&& (needs.ci.result == 'success' || (inputs.skip_ci == true && needs.ci.result == 'skipped')) }}"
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
    workflow = _workflow()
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
        "GITHUB_ENV": environment_file.as_posix(),
        "GITHUB_OUTPUT": output_file.as_posix(),
        "GITHUB_REF": f"refs/tags/{ref}" if mode == "upstream-tag" else "refs/heads/version-branch",
        "GITHUB_REF_NAME": ref if mode == "upstream-tag" else "version-branch",
        "GITHUB_SHA": "e69d83ab005b342bd80054f7d1a195fa09d4fed4",
        "RELEASE_TAG": release_tag,
    }
    env["BUILD_REF"] = ref
    script = steps["Determine version"]["run"]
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


def _workflow(name="cd.yml"):
    return yaml.load((REPO_ROOT / ".github/workflows" / name).read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


def test_only_main_cd_requests_large_macos_for_shared_ci():
    shared = _workflow("ci.yml")
    assert "pull_request" in shared["on"]
    option = shared["on"]["workflow_call"]["inputs"]["use_large_macos"]
    assert option["type"] == "boolean"
    assert option["default"] == "false"
    assert option.get("required", "false") == "false"

    for name in ("cd.yml", "aixcoding-otel-business-telemetry-cd.yml"):
        workflow = _workflow(name)
        assert "use_large_macos" not in workflow["on"]["workflow_dispatch"]["inputs"]
        caller = workflow["jobs"]["ci"]
        assert caller["uses"] == "./.github/workflows/ci.yml"
        assert caller["with"]["use_large_macos"] == "true"

    upstream_bridge = _workflow("aixcoding-upstream-ci.yml")["jobs"]["ci"]
    assert upstream_bridge["uses"] == "./.github/workflows/ci.yml"
    assert "use_large_macos" not in upstream_bridge.get("with", {})

    jobs = shared["jobs"]
    for job, labels in (("test_macos", {"macos/1/tui", "macos/2/tui"}), ("test_macos_core", {"macos/core"})):
        assert {row["label"] for row in jobs[job]["strategy"]["matrix"]["include"]} == labels
        assert jobs[job]["runs-on"] == "${{ inputs.use_large_macos == true && 'macos-15-xlarge' || 'macos-latest' }}"


def test_dispatch_and_build_sources():
    workflow = _workflow()
    inputs = workflow["on"]["workflow_dispatch"]["inputs"]
    assert {k: v["default"] for k, v in inputs.items()} == {
        "ref": "",
        "release_mode": "test",
        "platform": "all",
        "skip_ci": "false",
    }
    assert inputs["release_mode"]["options"] == ["test", "update-release", "create-release"]
    assert inputs["platform"]["options"] == ["all", "windows", "macos", "linux"]
    jobs = workflow["jobs"]
    ref = "${{ needs.resolve-build.outputs.ref }}"
    assert jobs["ci"]["with"]["build_ref"] == ref
    for job in ("build-wheel", "build-binaries"):
        steps = jobs[job]["steps"]
        assert next(s for s in steps if "actions/checkout@" in s.get("uses", ""))["with"]["ref"] == ref
        assert next(s for s in steps if "setup-uv@" in s.get("uses", ""))["with"]["version"] == "0.13.17"
    assert jobs["resolve-build"]["outputs"]["mode"] == "${{ steps.resolve.outputs.mode }}"
    steps = {s.get("name"): s for s in jobs["build-binaries"]["steps"]}
    assert steps["Determine version"]["env"]["BUILD_REF"] == "${{ inputs.ref }}"
    assert "cp311-abi3-win_arm64" in steps["Prepare source builds (Windows on Arm)"]["run"]


@pytest.mark.parametrize(
    ("mode", "branch", "ref", "platform", "expected"),
    [
        ("test", "feat/example", "", "macos", "sha"),
        ("test", "feat/example", "custom", "all", "custom"),
        ("test", "feat/example", "v1.0.0", "all", "v1.0.0"),
        ("create-release", "main_aixcoding_cli_0.41.0", "", "all", "sha"),
        ("update-release", "main_aixcoding_cli_0.41.0_final", "main_aixcoding_cli_0.41.0_final", "all", "sha"),
        ("create-release", "feat/example", "", "all", None),
        ("create-release", "main_aixcoding_cli_0.41.0", "main", "all", None),
        ("update-release", "main_aixcoding_cli_0.41.0", "", "macos", None),
        ("bad", "feat/example", "", "all", None),
        ("test", "feat/example", "bad\nref", "all", None),
    ],
)
def test_resolve_build(tmp_path, mode, branch, ref, platform, expected):
    step = _workflow()["jobs"]["resolve-build"]["steps"][0]
    output = tmp_path / "outputs"
    env = {
        "GITHUB_OUTPUT": output.as_posix(),
        "GITHUB_SHA": "sha",
        "GITHUB_REPOSITORY": "ypzyfl/iCode",
        "GITHUB_REF_TYPE": "branch",
        "GITHUB_REF_NAME": branch,
        "RELEASE_MODE": mode,
        "BUILD_REF": ref,
        "BUILD_PLATFORM": platform,
    }
    _run(step["run"], tmp_path, env, success=expected is not None)
    if expected is None:
        return
    actual = dict(line.split("=", 1) for line in output.read_text(encoding="utf-8").splitlines())
    assert actual["ref"] == expected
    assert actual["mode"] == mode
    assert actual.get("tag", "") == ("" if mode == "test" else "v0.41.0")
    if mode != "test":
        _run(step["run"], tmp_path, {**env, "GITHUB_REPOSITORY": "other/repo"}, success=False)


@pytest.mark.parametrize(
    ("mode", "status", "tag_status", "drafts", "valid", "success"),
    [
        ("create-release", "404", "404", "", "false", True),
        ("create-release", "404", "200", "", "false", False),
        ("create-release", "404", "404", "123", "false", False),
        ("create-release", "403", "404", "", "false", False),
        ("update-release", "200", "", "", "true", True),
        ("update-release", "200", "", "", "false", False),
        ("update-release", "404", "", "", "true", False),
    ],
)
def test_release_destination(tmp_path, mode, status, tag_status, drafts, valid, success):
    jobs = _workflow()["jobs"]
    check = jobs["resolve-build"]["steps"][1]["run"]
    steps = {s.get("name"): s for s in jobs["release"]["steps"]}
    assert steps["Recheck release destination"]["run"] == check
    assert ".draft == false" in check and ".immutable == false" in check and ".tag_name == $tag" in check
    stubs = """
curl() { if [[ "${!#}" == */git/ref/* ]]; then echo "$TAG_STATUS"; else echo "$STATUS"; fi; }
gh() { echo "$DRAFTS"; }
jq() { [[ "$VALID" == true ]]; }
"""
    env = {
        "TAG": "v0.41.0",
        "RELEASE_MODE": mode,
        "STATUS": status,
        "TAG_STATUS": tag_status,
        "DRAFTS": drafts,
        "VALID": valid,
        "GITHUB_API_URL": "https://example.invalid",
        "TMPDIR": tmp_path.as_posix(),
    }
    _run(stubs + check, tmp_path, env, success=success)


def test_release_backup_and_write_order(tmp_path):
    steps = {s.get("name"): s for s in _workflow()["jobs"]["release"]["steps"]}
    backup = "Download current release assets for recovery"
    save = "Save previous release assets"
    update = "Update existing release assets"
    create = "Create new release and tag"
    assert list(steps).index(backup) < list(steps).index(save) < list(steps).index(update)
    assert steps[save]["with"]["if-no-files-found"] == "error"
    assert steps[update]["if"] == steps[backup]["if"] == "needs.resolve-build.outputs.mode == 'update-release'"
    assert steps[create]["if"] == "needs.resolve-build.outputs.mode == 'create-release'"
    env = {
        "TAG": "v0.41.0",
        "BUILD_SHA": "abc123",
        "GITHUB_REPOSITORY": "example/repo",
        "GITHUB_OUTPUT": (tmp_path / "output").as_posix(),
    }
    fail = 'gh() { if [[ "$2" == view ]]; then echo 1; else return 1; fi; }\n'
    _run(fail + steps[backup]["run"], tmp_path, env, success=False)
    assert not (tmp_path / "output").exists()
    (tmp_path / "release").mkdir()
    for asset in ("wheel.whl", "SHA256SUMS.txt"):
        (tmp_path / "release" / asset).touch()
    stub = 'gh() { echo "$*" >> calls; }\n'
    _run(stub + steps[update]["run"], tmp_path, env)
    _run(stub + steps[create]["run"], tmp_path, env)
    calls = (tmp_path / "calls").read_text(encoding="utf-8").splitlines()
    assert len(calls) == 4
    assert calls[0].endswith("--clobber release/wheel.whl")
    assert calls[1].endswith("--clobber release/SHA256SUMS.txt")
    assert "ref=refs/tags/v0.41.0" in calls[2] and "sha=abc123" in calls[2]
    assert calls[3].startswith("release create v0.41.0 ")


def test_release_rejects_inconsistent_version_or_incomplete_archives(tmp_path):
    jobs = _workflow()["jobs"]
    wheel = next(s for s in jobs["build-wheel"]["steps"] if s.get("id") == "release-version")
    assert wheel["if"] == "needs.resolve-build.outputs.tag != ''"
    name = "icode_tui-0.41.0-py3-none-any.whl"
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / name).touch()
    env = {"TAG": "v0.41.0", "GITHUB_REF": "refs/heads/main_aixcoding_cli_0.41.0", "RELEASE_MODE": "create-release"}
    _run(wheel["run"], tmp_path, env)
    mismatch = _run(wheel["run"], tmp_path, {**env, "TAG": "v0.38.3"}, success=False)
    assert "release the tag v0.41.0" in mismatch.stdout

    artifact = tmp_path / "artifacts" / "wheel"
    artifact.mkdir(parents=True)
    (artifact / name).touch()
    collect = next(s for s in jobs["release"]["steps"] if s.get("name") == "Collect release assets")
    missing = _run(collect["run"], tmp_path, env, success=False)
    assert "Missing asset: release/aixcoding-cli-linux-x86_64-v0.41.0-offline.tar.gz" in missing.stdout


def test_test_mode_diagnoses_failed_builds_without_publishing(tmp_path):
    gate = _workflow()["jobs"]["verify-release-gate"]
    assert "permissions" not in gate
    check = next(s["run"] for s in gate["steps"] if s["name"] == "Assert the release gate would open")
    for failed in (None, *gate["needs"]):
        script = check
        for dependency in gate["needs"]:
            status = "failure" if failed == dependency else "success"
            script = script.replace("${{ needs." + dependency + ".result }}", status)
        _run(script, tmp_path, {}, success=failed is None)
