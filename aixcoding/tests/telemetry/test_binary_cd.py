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
    data = yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    steps = data["jobs"]["build-binaries"]["steps"]
    package = next((step for step in steps if step.get("id") == "resource-package"), None)
    assert package is not None, "Package on the native runner before artifact transport"
    script = package["run"].split("<<'PYCODE'\n", 1)[1].rsplit("\nPYCODE", 1)[0]
    name = "aixcoding-cli.exe" if platform == "windows" else "aixcoding-cli"
    binary = tmp_path / name
    binary.write_bytes(b"#!/bin/sh\nprintf fixture\n")
    binary.chmod(0o755)
    facts = {"host_version": "0.35.2", "adapter_version": "0.1.0a3", "host_sources_unchanged": True}
    (tmp_path / "chrys-telemetry-offline-dist.tar.gz.json").write_text(json.dumps(facts), encoding="utf-8")
    (tmp_path / "telemetry-wheel").mkdir()
    (tmp_path / "telemetry-wheel/provenance.json").write_text(json.dumps({"commit": "b" * 40}), encoding="utf-8")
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
    manifest = json.loads((assets / (artifact + "-build-manifest.json")).read_text(encoding="utf-8"))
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
    wheel_dir = tmp_path / "artifacts/wheel"
    wheel_dir.mkdir(parents=True)
    (wheel_dir / "icode_tui-0.41.0-py3-none-any.whl").write_bytes(b"wheel fixture")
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
    collected = subprocess.run(
        [bash, "-e", "-c", collector],
        cwd=tmp_path,
        env={**os.environ, "BUILD_SHA": "a" * 40, "ADAPTER_RELEASE": "v1.0.0rc2"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert collected.returncode == 0, collected.stderr
    delivered = tmp_path / "release"
    assert (delivered / archive.name).read_bytes() == archive.read_bytes()
    assert (delivered / "icode_tui-0.41.0-py3-none-any.whl").read_bytes() == b"wheel fixture"
    assert (delivered / "telemetry-provenance.json").is_file()
    build_info = (delivered / "BUILD_INFO.md").read_text(encoding="utf-8")
    assert "Adapter release: v1.0.0rc2" in build_info
    assert f"Commit: {'a' * 40}" in build_info
    sums = (delivered / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    assert sums
    for line in sums:
        checksum, marked_name = line.split(" ", 1)
        assert marked_name[:1] in {" ", "*"}, repr(line)
        filename = marked_name[1:]
        assert hashlib.sha256((delivered / filename).read_bytes()).hexdigest() == checksum


_PLATFORM_CHOICE_OPTIONS = [
    "all",
    "linux",
    "macos",
    "windows",
    "linux-x86_64",
    "linux-aarch64",
    "macos-aarch64",
    "macos-x86_64",
    "windows-x86_64",
    "windows-aarch64",
]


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


def test_workflow_dispatch_inputs_use_single_platform_choice():
    data = yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    inputs = data["on"]["workflow_dispatch"]["inputs"]
    assert len(inputs) <= 10, f"GitHub Actions allows at most 10 workflow_dispatch inputs, got {len(inputs)}"
    assert "adapter_manifest_sha256" not in inputs
    assert inputs["adapter_release"]["default"] == "v1.0.0rc2"
    assert inputs["release_mode"]["type"] == "choice"
    assert inputs["release_mode"]["default"] == "test"
    assert inputs["release_mode"]["options"] == ["test", "update-release", "create-release"]
    assert inputs["skip_ci"]["type"] == "boolean"
    assert inputs["skip_ci"]["default"] == "false"
    spec = inputs["platform"]
    assert spec["type"] == "choice"
    assert spec["default"] == "all"
    assert spec["options"] == _PLATFORM_CHOICE_OPTIONS


def test_skip_ci_downstream_jobs_declare_explicit_conditions():
    data = yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    jobs = data["jobs"]
    for job_name in (
        "build-wheel",
        "compute-matrix",
        "build-binaries",
        "collect-telemetry-assets",
        "release",
        "verify-release-gate",
    ):
        condition = jobs[job_name].get("if", "")
        assert "!cancelled()" in condition, f"{job_name} must declare an explicit !cancelled() condition for skip_ci"


@pytest.mark.parametrize(
    ("selection", "expected_ci_platform", "expected_targets"),
    [
        (
            "all",
            "all",
            [
                "x86_64-unknown-linux-musl",
                "aarch64-unknown-linux-musl",
                "aarch64-apple-darwin",
                "x86_64-apple-darwin",
                "x86_64-pc-windows-msvc",
                "aarch64-pc-windows-msvc",
            ],
        ),
        (
            "linux",
            "linux",
            ["x86_64-unknown-linux-musl", "aarch64-unknown-linux-musl"],
        ),
        (
            "macos",
            "macos",
            ["aarch64-apple-darwin", "x86_64-apple-darwin"],
        ),
        (
            "windows",
            "windows",
            ["x86_64-pc-windows-msvc", "aarch64-pc-windows-msvc"],
        ),
        ("linux-x86_64", "linux", ["x86_64-unknown-linux-musl"]),
        ("linux-aarch64", "linux", ["aarch64-unknown-linux-musl"]),
        ("macos-aarch64", "macos", ["aarch64-apple-darwin"]),
        ("macos-x86_64", "macos", ["x86_64-apple-darwin"]),
        ("windows-x86_64", "windows", ["x86_64-pc-windows-msvc"]),
        ("windows-aarch64", "windows", ["aarch64-pc-windows-msvc"]),
    ],
)
def test_platform_choice_derives_ci_platform_and_matrix(tmp_path, selection, expected_ci_platform, expected_targets):
    data = yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    select_step = next(step for step in data["jobs"]["resolve-source"]["steps"] if step.get("id") == "select-targets")
    filter_step = next(step for step in data["jobs"]["compute-matrix"]["steps"] if step.get("id") == "filter")
    env = {**os.environ, "TARGET_SELECTION": selection}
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
    assert all("key" not in item for item in matrix["include"])
    assert int(outputs["expected_count"]) == len(expected_targets)


def test_platform_choice_rejects_unknown_value(tmp_path):
    data = yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    select_step = next(step for step in data["jobs"]["resolve-source"]["steps"] if step.get("id") == "select-targets")
    filter_step = next(step for step in data["jobs"]["compute-matrix"]["steps"] if step.get("id") == "filter")
    env = {**os.environ, "TARGET_SELECTION": "solaris-sparc", "GITHUB_OUTPUT": str(tmp_path / "out")}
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
        assert "Unsupported platform target: solaris-sparc" in result.stdout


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


def test_workflow_stays_aligned_with_upstream_cd_and_ci_contracts():
    workflows_dir = WORKFLOW.parent
    telemetry_cd = yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    upstream_cd = yaml.load((workflows_dir / "cd.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    upstream_ci = yaml.load((workflows_dir / "ci.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)

    # Reusable CI call must only pass inputs declared by ci.yml and enable large macOS runners
    # per ADR-otel-cd-release-parity--release-and-ci-policy.
    allowed_ci_inputs = set(upstream_ci["on"]["workflow_call"]["inputs"])
    ci_with = telemetry_cd["jobs"]["ci"].get("with", {})
    assert set(ci_with) <= allowed_ci_inputs
    assert ci_with.get("use_large_macos") == "true"
    assert telemetry_cd["jobs"]["release"]["permissions"] == {"contents": "write"}
    assert "verify-release-gate" in telemetry_cd["jobs"]

    # macOS release runners and Windows ARM64 vcpkg pin must match cd.yml.
    filter_run = next(s["run"] for s in telemetry_cd["jobs"]["compute-matrix"]["steps"] if s.get("id") == "filter")
    assert '"key":"macos-aarch64","target":"aarch64-apple-darwin","os":"macos-15-xlarge"' in filter_run
    assert '"key":"macos-x86_64","target":"x86_64-apple-darwin","os":"macos-15-large"' in filter_run
    assert (
        telemetry_cd["jobs"]["build-binaries"]["env"]["WINDOWS_ARM_VCPKG_COMMIT"]
        == upstream_cd["jobs"]["build-binaries"]["env"]["WINDOWS_ARM_VCPKG_COMMIT"]
    )

    # setup-uv version must match cd.yml across all jobs.
    def _uv_versions(doc: dict) -> set[str]:
        versions: set[str] = set()
        for job in doc["jobs"].values():
            for step in job.get("steps", []):
                uses = step.get("uses", "")
                if uses.startswith("astral-sh/setup-uv@"):
                    versions.add(step["with"]["version"])
        return versions

    assert _uv_versions(telemetry_cd) == _uv_versions(upstream_cd)

    # Windows on Arm source-build prep must match cd.yml verbatim (including cryptography wheel skip).
    def _win_arm_prep(doc: dict) -> str:
        step = next(
            s
            for s in doc["jobs"]["build-binaries"]["steps"]
            if s.get("name") == "Prepare source builds (Windows on Arm)"
        )
        return step["run"]

    assert _win_arm_prep(telemetry_cd) == _win_arm_prep(upstream_cd)
