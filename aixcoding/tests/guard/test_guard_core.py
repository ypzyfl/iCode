# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Behaviour tests for rule-engine paths that need a real filesystem."""

from __future__ import annotations

import copy
import os
import subprocess
from pathlib import Path

import pytest

from chrys.kernel.aixcoding.guard.pack import _guard_core as guard


def _workspace_symlink(tmp_path: Path) -> tuple[Path, Path]:
    workspace = tmp_path / "workspace"
    outside = tmp_path / "outside"
    workspace.mkdir()
    outside.mkdir()
    link = workspace / "link"
    if os.name == "nt":
        # Directory symlinks need Developer Mode/admin; junctions do not and
        # exercise the same canonicalisation path.
        completed = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(outside)],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            check=False,
        )
        if completed.returncode != 0:
            pytest.skip(f"junction creation is unavailable: {completed.stderr or completed.stdout}")
    else:
        try:
            link.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            pytest.skip(f"directory symlinks are unavailable: {exc}")
    return workspace, link


def _restrict_write_scope(config: guard.GuardConfig | None = None) -> guard.GuardConfig:
    """Load the shipped rules with writes outside the workspace blocked.

    The factory default allows them, so an escape test has to turn the
    restriction on explicitly.
    """
    base = config or guard.load_config()
    data = copy.deepcopy(base.source)
    scope = dict(data["settings"].get("write_scope") or {})
    scope["allow_outside_workspace"] = False
    data["settings"] = {**data["settings"], "write_scope": scope}
    return guard.GuardConfig(data, path=base.path)


def _tool_call(
    kind: str,
    name: str,
    args: dict[str, object],
    cwd: Path,
    config: guard.GuardConfig | None = None,
) -> list[str]:
    payload = {
        "schema": 1,
        "event": "before_tool_call",
        "session_id": "guard-core",
        "profile": "Code",
        "cwd": str(cwd),
        "tool": {"name": name, "kind": kind, "call_id": "c1", "args": args},
    }
    return [hit.rule_id for hit in guard.evaluate_tool_call(config or guard.load_config(), payload)]


def test_workspace_symlink_cannot_escape_shell_write_scope(tmp_path: Path) -> None:
    workspace, _link = _workspace_symlink(tmp_path)
    config = _restrict_write_scope()

    ids = _tool_call("shell", "bash", {"command": "echo x > link/escaped.txt", "reason": ""}, workspace, config)

    assert "T-SHELL-05" in ids


def test_workspace_symlink_cannot_escape_filesystem_write_scope(tmp_path: Path) -> None:
    workspace, _link = _workspace_symlink(tmp_path)
    config = _restrict_write_scope()

    ids = _tool_call(
        "filesystem.write",
        "write_file",
        {"path": "link/escaped.txt", "content": "x"},
        workspace,
        config,
    )

    assert "T-FS-01" in ids


def test_workspace_symlink_glob_cannot_escape_delete_target(tmp_path: Path) -> None:
    # T-SHELL-01：rm 通配目标的静态前缀须按真实路径判定——link 指向工作区外时
    # `rm -rf link/*` 不得因词法判入工作区而放行（第二 AI 评审 F1）。
    workspace, _link = _workspace_symlink(tmp_path)

    ids = _tool_call("shell", "bash", {"command": "rm -rf link/*", "reason": ""}, workspace)

    assert "T-SHELL-01" in ids


def test_workspace_inside_glob_delete_target_still_allowed(tmp_path: Path) -> None:
    # 对照：真实工作区内目录的通配删除放行，锁住修复没有把通配一刀切回询问。
    (tmp_path / "build").mkdir()

    ids = _tool_call("shell", "bash", {"command": "rm -rf build/*", "reason": ""}, tmp_path)

    assert "T-SHELL-01" not in ids
