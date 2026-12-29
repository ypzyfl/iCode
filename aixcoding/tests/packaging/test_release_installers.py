# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Validate release-only repackaging without building/installing local packages."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
TOOL = ROOT / "aixcoding/tools/release_installers.py"
WORKFLOW = ROOT / ".github/workflows/aixcoding-release-installers.yml"


def _tool():
    assert TOOL.is_file(), "Release verification helper is not implemented"
    spec = importlib.util.spec_from_file_location("release_installers", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _metadata(extension="tar.gz"):
    assets = [{"name": "SHA256SUMS.txt", "id": 100}]
    for platform in ("linux", "macos", "windows"):
        ext = "zip" if platform == "windows" else extension
        for arch in ("aarch64", "x86_64"):
            assets.append({"name": f"aixcoding-cli-{platform}-{arch}-v0.35.4-offline.{ext}", "id": len(assets) + 100})
    return {
        "id": 50,
        "tag_name": "v0.35.4",
        "draft": False,
        "prerelease": False,
        "published_at": "2026-12-01T00:00:00Z",
        "assets": assets,
    }


@pytest.mark.parametrize("extension", ["tar.gz", "zip"])
def test_only_formal_release_produces_six_native_jobs(extension):
    plan = _tool().plan_release(_metadata(extension), "v0.35.4")
    rows = plan["include"]
    assert len(rows) == 6
    assert {(r["platform"], r["arch"], r["runner"]) for r in rows} == {
        ("linux", "x86_64", "ubuntu-latest"),
        ("linux", "aarch64", "ubuntu-24.04-arm"),
        ("macos", "x86_64", "macos-15-large"),
        ("macos", "aarch64", "macos-15-xlarge"),
        ("windows", "x86_64", "windows-latest"),
        ("windows", "aarch64", "windows-11-arm"),
    }
    assert all(r["asset"].endswith(".zip" if r["platform"] == "windows" else extension) for r in rows)
    assert all(r["checksums_id"] == 100 for r in rows)


@pytest.mark.parametrize(
    "field,value",
    [
        ("draft", True),
        ("prerelease", True),
        ("published_at", None),
        ("tag_name", "v0.35.3"),
        ("id", True),
        ("assets", []),
    ],
)
def test_nonformal_or_incomplete_release_is_rejected(field, value):
    tool = _tool()
    metadata = _metadata()
    metadata[field] = value
    with pytest.raises(tool.PackageError):
        tool.plan_release(metadata, "v0.35.4")


@pytest.mark.parametrize("tag", ["test", "v0.35.4-dev-abcdef0", "v0.35.4-rc1", "0.35.4", "v0.35.4\n", "v01.2.3"])
def test_test_and_nonstandard_tags_are_rejected(tag):
    tool = _tool()
    with pytest.raises(tool.PackageError):
        tool.plan_release(_metadata(), tag)


def test_tar_preferred_without_falling_back_between_releases():
    tool = _tool()
    metadata = _metadata()
    metadata["assets"] += [
        {"name": a["name"].replace("tar.gz", "zip"), "id": a["id"] + 100}
        for a in metadata["assets"]
        if a["name"].endswith("tar.gz")
    ]
    assert all(
        row["asset"].endswith("tar.gz")
        for row in tool.plan_release(metadata, "v0.35.4")["include"]
        if row["platform"] != "windows"
    )
    metadata["assets"].append(metadata["assets"][1].copy())
    with pytest.raises(tool.PackageError):
        tool.plan_release(metadata, "v0.35.4")


@pytest.mark.parametrize("kind", ["tar.gz", "zip"])
def test_safe_extract_preserves_only_root_binary(tmp_path, kind):
    tool = _tool()
    source = tmp_path / ("source." + kind)
    payload = b"payload: never execute"
    if kind == "zip":
        with zipfile.ZipFile(source, "w") as archive:
            archive.writestr("./aixcoding-cli", payload)
            archive.writestr("../must-not-extract", b"ignored")
    else:
        with tarfile.open(source, "w:gz") as archive:
            entry = tarfile.TarInfo("./aixcoding-cli")
            entry.size = len(payload)
            archive.addfile(entry, io.BytesIO(payload))
    output = tmp_path / "stage/aixcoding-cli"
    tool.extract_binary(source, output)
    assert output.read_bytes() == payload
    assert not (tmp_path / "must-not-extract").exists()
    with pytest.raises(tool.PackageError):
        tool.extract_binary(source, output)


@pytest.mark.parametrize("kind", ["duplicate", "symlink", "fifo", "nested", "traversal"])
@pytest.mark.parametrize("extension", ["tar.gz", "zip"])
def test_invalid_root_members_are_rejected(tmp_path, kind, extension):
    tool = _tool()
    source = tmp_path / ("bad." + extension)
    name = {"nested": "nested/aixcoding-cli", "traversal": "../aixcoding-cli"}.get(kind, "aixcoding-cli")
    if extension == "zip":
        with zipfile.ZipFile(source, "w") as archive:
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = {"symlink": stat.S_IFLNK, "fifo": stat.S_IFIFO}.get(kind, stat.S_IFREG) << 16
            archive.writestr(entry, b"binary")
            if kind == "duplicate":
                archive.writestr("./aixcoding-cli", b"duplicate")
    else:
        with tarfile.open(source, "w:gz") as archive:
            entry = tarfile.TarInfo(name)
            entry.type = {"symlink": tarfile.SYMTYPE, "fifo": tarfile.FIFOTYPE}.get(kind, tarfile.REGTYPE)
            entry.size = 6 if entry.isfile() else 0
            entry.linkname = "elsewhere"
            archive.addfile(entry, io.BytesIO(b"binary") if entry.size else None)
            if kind == "duplicate":
                archive.addfile(entry, io.BytesIO(b"binary"))
    with pytest.raises(tool.PackageError):
        tool.extract_binary(source, tmp_path / "out/aixcoding-cli")
    assert not (tmp_path / "out/aixcoding-cli").exists()


@pytest.mark.parametrize("bad", ["", "wrong-hash", "duplicate", "wrong-name", "malformed"])
def test_exact_source_checksum_required(tmp_path, bad):
    tool = _tool()
    archive = tmp_path / "source.tar.gz"
    archive.write_bytes(b"test archive")
    checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
    text = f"{checksum}  {archive.name}\n"
    if bad == "wrong-hash":
        text = f"{'0' * 64}  {archive.name}\n"
    elif bad == "duplicate":
        text += text
    elif bad == "wrong-name":
        text = f"{checksum}  other.tar.gz\n"
    elif bad == "malformed":
        text = "not a checksum\n"
    sums = tmp_path / "SHA256SUMS.txt"
    sums.write_text(text, encoding="utf-8")
    if bad:
        with pytest.raises(tool.PackageError):
            tool.verify_archive(archive, sums)
    else:
        assert tool.verify_archive(archive, sums) == checksum


def test_plan_cli_exposes_only_validated_matrix(tmp_path):
    _tool()
    metadata = tmp_path / "release.json"
    metadata.write_text(json.dumps(_metadata()), encoding="utf-8")
    github = tmp_path / "github-output"
    result = subprocess.run(
        [
            sys.executable,
            str(TOOL),
            "plan",
            "--release-json",
            str(metadata),
            "--tag",
            "v0.35.4",
            "--github-output",
            str(github),
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    values = dict(line.split("=", 1) for line in github.read_text(encoding="utf-8").splitlines())
    assert len(json.loads(values["matrix"])["include"]) == 6 and values["tag"] == "v0.35.4"


def test_main_cd_stays_unchanged_and_separate_flow_is_read_only():
    main = (ROOT / ".github/workflows/cd.yml").read_text(encoding="utf-8")
    assert "build_deb.py" not in main and "build_macos_pkg.py" not in main
    assert "aixcoding-deb-" not in main and "aixcoding-pkg-" not in main
    assert WORKFLOW.is_file(), "Standalone release repackaging flow not implemented"
    text = WORKFLOW.read_text(encoding="utf-8")
    workflow = yaml.load(text, Loader=yaml.BaseLoader)
    assert set(workflow["on"]) == {"workflow_dispatch"}
    assert workflow["permissions"] == {"contents": "read"}
    assert "release_tag" in workflow["on"]["workflow_dispatch"]["inputs"]
    assert "gh release upload" not in text and "gh release create" not in text
    assert "contents: write" not in text and "pypi" not in text.lower()
    jobs = workflow["jobs"]
    assert jobs["package"]["needs"] == "resolve"
    assert jobs["package"]["runs-on"] == "${{ matrix.runner }}"
    steps = jobs["package"]["steps"]
    windows = _step("package", "Build and verify Windows Setup")
    assert windows["if"] == "matrix.platform == 'windows'" and windows["shell"] == "pwsh"
    assert "./staged/aixcoding-cli.exe" in windows["run"]
    assert windows["run"].index("windows-setup/build.ps1") < windows["run"].index("windows_setup/smoke.ps1")
    assert steps.index(windows) < steps.index(_step("package", "Upload validated installers"))
    script = "\n".join(s.get("run", "") for s in jobs["package"]["steps"])
    assert "releases/assets/" in script
    assert "prepare" in script and "--verify-install" in script
    assert 'sudo -n dpkg -i "$package"' in script
    assert "PYAPP_INSTALL_DIR_CHRYS" in script
    assert "--version" in script and "SHA256SUMS.txt" in script
    for step in jobs["package"]["steps"]:
        if "actions/upload-artifact@" in step.get("uses", ""):
            assert step["with"]["if-no-files-found"] == "error"


def _find_windows_bash(which=shutil.which):
    candidates = []
    git = which("git")
    if git:
        for parent in Path(git).resolve().parents:
            candidates.append(parent / "bin/bash.exe")
            candidates.append(parent / "usr/bin/bash.exe")
    bash = which("bash")
    if bash:
        bash_path = Path(bash).resolve()
        if not (bash_path.parent.name.lower() == "system32" and bash_path.parent.parent.name.lower() == "windows"):
            candidates.append(bash_path)
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    raise FileNotFoundError("Unable to locate Git Bash (bash.exe) on Windows")


def _shell(script, root, env):
    bash = _find_windows_bash() if os.name == "nt" else "bash"
    return subprocess.run(
        [bash, "-eo", "pipefail", "-c", script],
        cwd=root,
        env={**os.environ, **env},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _step(job, name):
    workflow = yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    return next(s for s in workflow["jobs"][job]["steps"] if s.get("name") == name)


def _copy_helper(root):
    (root / "aixcoding/tools").mkdir(parents=True)
    shutil.copyfile(TOOL, root / "aixcoding/tools/release_installers.py")
    return 'uv run --no-project --python "$(cat .python-version)" python'


@pytest.mark.parametrize("tag", ["v0.35.4", "v0.35.4-dev-abc1234"])
def test_actual_resolve_script_checks_tag_before_fetching_metadata(tmp_path, tag):
    invocation = _copy_helper(tmp_path)
    (tmp_path / "fixture.json").write_text(json.dumps(_metadata()), encoding="utf-8")
    step = _step("resolve", "Resolve formal Release")
    script = step["run"].replace(invocation, '"$TEST_PYTHON"')
    stub = "gh() { echo called >> gh-calls; cat fixture.json; }\n"
    result = _shell(
        stub + script,
        tmp_path,
        {
            "TEST_PYTHON": sys.executable,
            "RELEASE_TAG": tag,
            "GITHUB_REPOSITORY": "ypzyfl/iCode",
            "GITHUB_OUTPUT": str(tmp_path / "outputs"),
        },
    )
    if "dev" in tag:
        assert result.returncode != 0 and not (tmp_path / "gh-calls").exists()
    else:
        assert result.returncode == 0, result.stderr
        values = dict(line.split("=", 1) for line in (tmp_path / "outputs").read_text(encoding="utf-8").splitlines())
        assert len(json.loads(values["matrix"])["include"]) == 6


@pytest.mark.parametrize(
    "platform,arch", [(platform, arch) for platform in ("linux", "macos", "windows") for arch in ("aarch64", "x86_64")]
)
@pytest.mark.parametrize("bad_checksum", [False, True])
def test_actual_download_prepare_script_verifies_source_and_provenance(tmp_path, platform, arch, bad_checksum):
    tool = _tool()
    invocation = _copy_helper(tmp_path)
    metadata = _metadata("zip")
    row = next(
        row
        for row in tool.plan_release(metadata, "v0.35.4")["include"]
        if row["platform"] == platform and row["arch"] == arch
    )
    (tmp_path / "release.json").write_text(json.dumps(metadata), encoding="utf-8")
    fixture = tmp_path / "fixture.zip"
    binary = "aixcoding-cli.exe" if platform == "windows" else "aixcoding-cli"
    with zipfile.ZipFile(fixture, "w") as archive:
        archive.writestr(binary, b"do not execute: staged bytes")
    checksum = "0" * 64 if bad_checksum else hashlib.sha256(fixture.read_bytes()).hexdigest()
    (tmp_path / "fixture-sums").write_text(f"{checksum}  {row['asset']}\n", encoding="utf-8")
    stub = """gh() {
      for argument; do last="$argument"; done
      case "$last" in
        */"$ARCHIVE_ID") cat fixture.zip ;;
        */"$CHECKSUMS_ID") cat fixture-sums ;;
        *) return 1 ;;
      esac
    }
    """
    script = _step("package", "Download and verify source")["run"].replace(invocation, '"$TEST_PYTHON"')
    result = _shell(
        stub + script,
        tmp_path,
        {
            "TEST_PYTHON": sys.executable,
            "RELEASE_TAG": "v0.35.4",
            "SOURCE_PLATFORM": platform,
            "SOURCE_ARCH": arch,
            "SOURCE_ASSET": row["asset"],
            "ARCHIVE_ID": str(row["asset_id"]),
            "CHECKSUMS_ID": "100",
            "GITHUB_SHA": "a" * 40,
            "GITHUB_REPOSITORY": "ypzyfl/iCode",
        },
    )
    if bad_checksum:
        assert result.returncode != 0 and not (tmp_path / "staged/source.json").exists()
        return
    assert result.returncode == 0, result.stderr
    source = json.loads((tmp_path / "staged/source.json").read_text(encoding="utf-8"))
    assert source["asset_id"] == row["asset_id"] and source["release_id"] == 50
    assert source["source_sha256"] == checksum and source["tool_commit"] == "a" * 40
    assert source["release_tag"] == "v0.35.4"
    if platform in ("macos", "windows"):
        assert (tmp_path / "staged" / binary).read_bytes() == b"do not execute: staged bytes"
    else:
        assert not (tmp_path / "staged/aixcoding-cli").exists()


@pytest.mark.parametrize("arch,deb_arch", [("aarch64", "arm64"), ("x86_64", "amd64")])
@pytest.mark.parametrize("observed_version", ["0.35.4", "0.35.40", "0.35.4rc1", "0.35.4-dev-other", "AIxCoding 0.35.4"])
def test_actual_linux_probe_is_nonroot_for_both_commands_and_checks_exact_version(
    tmp_path, arch, deb_arch, observed_version
):
    # Only tiny shell fixtures run locally; dpkg/sudo are argv-recording boundaries.
    for name in ("first", "second"):
        script = tmp_path / name
        script.write_text(
            '#!/bin/sh\necho "$TEST_VERSION"\necho "$PYAPP_INSTALL_DIR_CHRYS" >> probes\n', encoding="utf-8"
        )
        script.chmod(0o755)
    run = _step("package", "Verify Linux installation offline")["run"]
    run = run.replace("/usr/bin/aixcoding-cli", "./first").replace("/usr/bin/aixcoding", "./second")
    stub = """dpkg-deb() {
      case "$1:$3" in
        --field:Architecture) echo "$DEB_ARCH" ;;
        --field:Version) echo 0.35.4 ;;
        --contents:*) return 0 ;;
        *) return 1 ;;
      esac
    }
    sudo() { printf '%s\\n' "$*" >> installs; }
    """
    result = _shell(
        stub + run,
        tmp_path,
        {
            "SOURCE_ARCH": arch,
            "DEB_ARCH": deb_arch,
            "RELEASE_TAG": "v0.35.4",
            "RUNNER_TEMP": str(tmp_path),
            "TEST_VERSION": observed_version,
        },
    )
    if observed_version != "0.35.4":
        assert result.returncode != 0
    else:
        assert result.returncode == 0, result.stdout + result.stderr
        probes = (tmp_path / "probes").read_text(encoding="utf-8").splitlines()
        assert [Path(probe) for probe in probes] == [tmp_path / "aixcoding-installer-runtime"] * 2
        assert (tmp_path / "installs").read_text(encoding="utf-8").splitlines() == [
            f"-n dpkg -i output/aixcoding-cli_0.35.4_{deb_arch}.deb"
        ] * 2


@pytest.mark.parametrize("member", ["aixcoding-cli", "nested/aixcoding-cli.exe", "../aixcoding-cli.exe"])
def test_windows_zip_requires_root_executable(tmp_path, member):
    tool = _tool()
    source = tmp_path / "source.zip"
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr(member, b"payload")
    with pytest.raises(tool.PackageError, match=r"regular root aixcoding-cli\.exe"):
        tool.extract_binary(source, tmp_path / "staged/aixcoding-cli.exe")


@pytest.mark.parametrize("metadata_value", [None, [], False, "invalid"])
def test_cli_rejects_nonobject_metadata_without_traceback(tmp_path, metadata_value):
    metadata = tmp_path / "release.json"
    metadata.write_text(json.dumps(metadata_value), encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable,
            str(TOOL),
            "plan",
            "--release-json",
            str(metadata),
            "--tag",
            "v0.35.4",
            "--github-output",
            str(tmp_path / "outputs"),
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "JSON object" in result.stderr and "Traceback" not in result.stderr
    assert not (tmp_path / "outputs").exists()


@pytest.mark.parametrize(
    "git_rel,bash_rel",
    [
        ("Git/cmd/git.exe", "Git/bin/bash.exe"),
        ("Git/ucrt64/bin/git.exe", "Git/bin/bash.exe"),
        ("Git/ucrt64/bin/git.exe", "Git/usr/bin/bash.exe"),
    ],
)
def test_find_windows_bash_handles_standard_and_ucrt64_git_layouts(tmp_path, git_rel, bash_rel):
    git_exe = tmp_path / git_rel
    bash_exe = tmp_path / bash_rel
    git_exe.parent.mkdir(parents=True)
    bash_exe.parent.mkdir(parents=True)
    git_exe.write_bytes(b"")
    bash_exe.write_bytes(b"")
    resolved = _find_windows_bash(which=lambda name: str(git_exe) if name == "git" else None)
    assert Path(resolved) == bash_exe.resolve()


def test_find_windows_bash_falls_back_to_path_and_skips_wsl_shim(tmp_path):
    custom_bash = tmp_path / "tools/bash.exe"
    custom_bash.parent.mkdir(parents=True)
    custom_bash.write_bytes(b"")
    resolved = _find_windows_bash(which=lambda name: str(custom_bash) if name == "bash" else None)
    assert Path(resolved) == custom_bash.resolve()

    wsl_bash = tmp_path / "Windows/System32/bash.exe"
    wsl_bash.parent.mkdir(parents=True)
    wsl_bash.write_bytes(b"")
    with pytest.raises(FileNotFoundError, match="Git Bash"):
        _find_windows_bash(which=lambda name: str(wsl_bash) if name == "bash" else None)
