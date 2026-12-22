"""Exercise the CD packaging code across the artifact transport boundary."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest
import yaml

WORKFLOW = Path(__file__).resolve().parents[3] / ".github/workflows/aixcoding-otel-business-telemetry-cd.yml"


@pytest.mark.parametrize("platform", ["linux", "macos", "windows"])
@pytest.mark.parametrize("checksum_mode", ["native", "binary"])
def test_resource_package_preserves_binary_and_build_facts(tmp_path, platform, checksum_mode):
    data = yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)
    steps = data["jobs"]["build-binaries"]["steps"]
    package = next((step for step in steps if step.get("id") == "resource-package"), None)
    assert package is not None, "Package on the native runner before artifact transport"
    script = package["run"].split("<<'PYCODE'\n", 1)[1].rsplit("\nPYCODE", 1)[0]
    name = "aixcoding-cli.exe" if platform == "windows" else "aixcoding-cli"
    binary = tmp_path / name
    binary.write_bytes(b"#!/bin/sh\nprintf fixture\n")
    binary.chmod(0o755)
    facts = {"host_version": "0.35.2", "adapter_version": "0.1.0a3", "host_sources_unchanged": True}
    (tmp_path / "chrys-telemetry-offline-dist.tar.gz.json").write_text(json.dumps(facts))
    (tmp_path / "telemetry-wheel").mkdir()
    (tmp_path / "telemetry-wheel/provenance.json").write_text(json.dumps({"commit": "b" * 40}))
    artifact = f"aixcoding-cli-{platform}-fixture-offline"
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=tmp_path,
        env={
            **os.environ,
            "BINARY_NAME": name,
            "ARTIFACT_NAME": artifact,
            "BUILD_PLATFORM": platform,
            "BUILD_TARGET": f"fixture-{platform}",
            "HOST_COMMIT": "a" * 40,
            "GITHUB_OUTPUT": str(tmp_path / "outputs"),
        },
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assets = tmp_path / "release-assets"
    extension = ".zip" if platform == "windows" else ".tar.gz"
    archive = assets / (artifact + extension)
    # Actions normalizes loose files to 0644. The inner binary must survive it.
    archive.chmod(0o644)
    downloaded = tmp_path / "downloaded"
    downloaded.mkdir()
    if platform == "windows":
        with zipfile.ZipFile(archive) as bundle:
            assert bundle.namelist() == [name]
            bundle.extractall(downloaded)
    else:
        with tarfile.open(archive) as bundle:
            assert bundle.getnames() == [name]
            bundle.extractall(downloaded, filter="data")
        if os.name != "nt":
            assert (downloaded / name).stat().st_mode & 0o111
            probe = subprocess.run([str(downloaded / name)], capture_output=True, check=True)
            assert probe.stdout == b"fixture"
    assert (downloaded / name).read_bytes() == binary.read_bytes()
    assert (tmp_path / "package-smoke" / name).read_bytes() == binary.read_bytes()
    manifest = json.loads((assets / (artifact + "-build-manifest.json")).read_text())
    assert manifest["host_commit"] == "a" * 40
    assert manifest["adapter"]["commit"] == "b" * 40
    assert manifest["host_version"] == "0.35.2"
    assert manifest["resource_sha256"] == hashlib.sha256(archive.read_bytes()).hexdigest()
    assert manifest["binary_sha256"] == hashlib.sha256(binary.read_bytes()).hexdigest()

    # Run the real collector after simulating download of the packaged artifact.
    artifact_dir = tmp_path / "artifacts" / artifact
    shutil.copytree(assets, artifact_dir)
    for asset in artifact_dir.iterdir():
        asset.chmod(0o644)
    shutil.copytree(tmp_path / "telemetry-wheel", tmp_path / "artifacts/telemetry-wheel")
    collector = data["jobs"]["collect-telemetry-assets"]["steps"][1]["run"]
    # Exercise the binary marker emitted by sha256sum on Windows, also on Unix CI.
    if checksum_mode == "binary":
        collector = collector.replace("sha256sum *", "sha256sum --binary *")
    bash = "bash"
    if os.name == "nt":
        git = shutil.which("git")
        assert git is not None, "Git for Windows is required by the workflow collector"
        bash = str(Path(git).resolve().parents[1] / "bin/bash.exe")
        assert Path(bash).is_file(), "Use Git Bash explicitly, avoiding the Windows WSL launcher"
    collected = subprocess.run([bash, "-e", "-c", collector], cwd=tmp_path, capture_output=True, text=True, check=False)
    assert collected.returncode == 0, collected.stderr
    delivered = tmp_path / "release"
    assert (delivered / archive.name).read_bytes() == archive.read_bytes()
    assert (delivered / "telemetry-provenance.json").is_file()
    sums = (delivered / "SHA256SUMS.txt").read_text().splitlines()
    assert sums
    for line in sums:
        checksum, marked_name = line.split(" ", 1)
        assert marked_name[:1] in {" ", "*"}, repr(line)
        filename = marked_name[1:]
        assert hashlib.sha256((delivered / filename).read_bytes()).hexdigest() == checksum


_TARGET_INPUTS = (
    ("build_linux_x86_64", "BUILD_LINUX_X86_64", "x86_64-unknown-linux-musl"),
    ("build_linux_aarch64", "BUILD_LINUX_AARCH64", "aarch64-unknown-linux-musl"),
    ("build_macos_aarch64", "BUILD_MACOS_AARCH64", "aarch64-apple-darwin"),
    ("build_macos_x86_64", "BUILD_MACOS_X86_64", "x86_64-apple-darwin"),
    ("build_windows_x86_64", "BUILD_WINDOWS_X86_64", "x86_64-pc-windows-msvc"),
    ("build_windows_aarch64", "BUILD_WINDOWS_AARCH64", "aarch64-pc-windows-msvc"),
)


def _bash_executable() -> str:
    if os.name != "nt":
        return "bash"
    git = shutil.which("git")
    assert git is not None, "Git for Windows is required by the workflow scripts"
    bash = str(Path(git).resolve().parents[1] / "bin/bash.exe")
    assert Path(bash).is_file(), "Use Git Bash explicitly, avoiding the Windows WSL launcher"
    return bash


def _parse_github_output(path: Path) -> dict[str, str]:
    outputs: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            outputs[key] = value
    return outputs


def test_workflow_dispatch_inputs_use_six_default_true_checkboxes():
    data = yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    inputs = data["on"]["workflow_dispatch"]["inputs"]
    assert len(inputs) <= 10, f"GitHub Actions allows at most 10 workflow_dispatch inputs, got {len(inputs)}"
    assert "platform" not in inputs
    assert "adapter_manifest_sha256" not in inputs
    assert "adapter_release" in inputs
    for input_name, _, _ in _TARGET_INPUTS:
        spec = inputs[input_name]
        assert spec["type"] == "boolean"
        assert spec["default"] == "true"


@pytest.mark.parametrize(
    ("enabled_envs", "expected_ci_platform", "expected_targets"),
    [
        (
            {env_name for _, env_name, _ in _TARGET_INPUTS},
            "all",
            [target for _, _, target in _TARGET_INPUTS],
        ),
        (
            {"BUILD_LINUX_X86_64"},
            "linux",
            ["x86_64-unknown-linux-musl"],
        ),
        (
            {"BUILD_MACOS_AARCH64", "BUILD_MACOS_X86_64"},
            "macos",
            ["aarch64-apple-darwin", "x86_64-apple-darwin"],
        ),
        (
            {"BUILD_WINDOWS_AARCH64"},
            "windows",
            ["aarch64-pc-windows-msvc"],
        ),
        (
            {"BUILD_LINUX_X86_64", "BUILD_WINDOWS_X86_64"},
            "all",
            ["x86_64-unknown-linux-musl", "x86_64-pc-windows-msvc"],
        ),
    ],
)
def test_target_checkboxes_derive_ci_platform_and_matrix(
    tmp_path, enabled_envs, expected_ci_platform, expected_targets
):
    data = yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    select_step = next(step for step in data["jobs"]["resolve-source"]["steps"] if step.get("id") == "select-targets")
    filter_step = next(step for step in data["jobs"]["compute-matrix"]["steps"] if step.get("id") == "filter")
    env = {
        **os.environ,
        **{env_name: ("true" if env_name in enabled_envs else "false") for _, env_name, _ in _TARGET_INPUTS},
    }
    bash = _bash_executable()

    select_out = tmp_path / "select.out"
    res_select = subprocess.run(
        [bash, "-e", "-o", "pipefail", "-c", select_step["run"]],
        env={**env, "GITHUB_OUTPUT": str(select_out)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_select.returncode == 0, res_select.stderr + res_select.stdout
    assert _parse_github_output(select_out)["ci_platform"] == expected_ci_platform

    if shutil.which("jq") is None:
        pytest.skip("jq is required to run compute-matrix filter script")
    filter_out = tmp_path / "filter.out"
    res_filter = subprocess.run(
        [bash, "-e", "-o", "pipefail", "-c", filter_step["run"]],
        env={**env, "GITHUB_OUTPUT": str(filter_out)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_filter.returncode == 0, res_filter.stderr + res_filter.stdout
    outputs = _parse_github_output(filter_out)
    matrix = json.loads(outputs["matrix"])
    assert matrix["target"] == expected_targets
    assert [item["target"] for item in matrix["include"]] == expected_targets
    assert int(outputs["expected_count"]) == len(expected_targets)


def test_target_checkboxes_reject_empty_selection(tmp_path):
    data = yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    select_step = next(step for step in data["jobs"]["resolve-source"]["steps"] if step.get("id") == "select-targets")
    filter_step = next(step for step in data["jobs"]["compute-matrix"]["steps"] if step.get("id") == "filter")
    env = {
        **os.environ,
        **{env_name: "false" for _, env_name, _ in _TARGET_INPUTS},
        "GITHUB_OUTPUT": str(tmp_path / "out"),
    }
    bash = _bash_executable()
    for step in (select_step, filter_step):
        result = subprocess.run(
            [bash, "-e", "-o", "pipefail", "-c", step["run"]],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode != 0
        assert "At least one build target checkbox must be selected." in result.stdout


def test_collector_enforces_expected_package_count(tmp_path):
    data = yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    collector = data["jobs"]["collect-telemetry-assets"]["steps"][1]["run"]
    (tmp_path / "artifacts/aixcoding-cli-linux-x86_64-offline").mkdir(parents=True)
    (tmp_path / "artifacts/aixcoding-cli-linux-x86_64-offline/pkg.tar.gz").write_bytes(b"pkg")
    (tmp_path / "artifacts/telemetry-wheel").mkdir(parents=True)
    (tmp_path / "artifacts/telemetry-wheel/provenance.json").write_text("{}", encoding="utf-8")
    bash = _bash_executable()

    mismatch = subprocess.run(
        [bash, "-e", "-o", "pipefail", "-c", collector],
        cwd=tmp_path,
        env={**os.environ, "EXPECTED_PACKAGE_COUNT": "2"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert mismatch.returncode != 0
    assert "Expected 2 binary package(s), collected 1." in mismatch.stdout
