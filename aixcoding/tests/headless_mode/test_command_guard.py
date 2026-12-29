# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Unit tests for the headless command guard.

Design: aixcoding/docs/batches/headless-mode-ban/design.md (signed off
2026-12-28). Covers the exact disabled/preserved command boundaries and the
stderr + exit-code contract of ``enforce_command_guard``.
"""

from __future__ import annotations

import pytest

from chrys.app.aixcoding.startup.command_guard import blocked_command, enforce_command_guard


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["run"], "run"),
        (["run", "hello", "-a", "Code"], "run"),
        (["run", "--help"], "run"),
        (["workflow", "run", "demo-workflow"], "workflow run"),
        (["workflows", "run", "demo-workflow", "--input", "x"], "workflow run"),
        (["workflow", "--", "run", "demo-workflow"], "workflow run"),
        (["workflows", "--", "run", "demo-workflow"], "workflow run"),
        (["--sandbox", "workflow", "--", "run", "demo-workflow"], "workflow run"),
        (["rsi", "eval", "--agent", "Code"], "rsi eval"),
        (["rsi", "optimize", "task-123"], "rsi optimize"),
        (["--sandbox", "run", "hi"], "run"),
        (["--no-sandbox", "run", "hi"], "run"),
        (["--sandbox", "workflow", "run", "demo-workflow"], "workflow run"),
        (["--sandbox", "workflows", "run", "demo-workflow"], "workflow run"),
        (["--no-sandbox", "workflow", "run", "demo-workflow"], "workflow run"),
        (["--sandbox", "rsi", "eval", "--agent", "Code"], "rsi eval"),
        (["--sandbox", "rsi", "optimize", "task-123"], "rsi optimize"),
        (["--sandbox-on-unavailable=refuse", "--sandbox", "run", "hi"], "run"),
        (["--sandbox-on-unavailable", "warn", "--sandbox", "run", "hi"], "run"),
        (["run", "--sandbox"], "run"),
    ],
)
def test_blocked_command_matches_disabled_headless_entrypoints(argv: list[str], expected: str) -> None:
    assert blocked_command(argv) == expected


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["--help"],
        ["-h"],
        ["--version"],
        ["-v"],
        ["acp", "--agent", "Code", "--approval", "manual"],
        ["serve"],
        ["__tui_subprocess__"],
        ["workflow"],
        ["workflow", "list", "--json"],
        ["workflow", "validate", "demo-workflow.py"],
        ["workflow", "--help"],
        ["workflows", "list", "--json"],
        ["workflows", "validate", "demo-workflow.py"],
        ["workflow", "--", "validate", "demo-workflow.py"],
        ["workflow", "--", "list", "--json"],
        ["workflow", "--", "run-something"],
        ["workflow", "--"],
        ["rsi"],
        ["rsi", "--help"],
        ["rsi", "start", "task-123"],
        ["rsi", "list", "--json"],
        ["rsi", "dataset", "validate", "dataset.json"],
        ["rsi", "eval-something"],
        ["agent", "list"],
        ["model", "list"],
        ["run-something"],
        ["tui"],
        ["unknown-command"],
        ["--sandbox", "workflow", "list", "--json"],
        ["--sandbox", "acp", "--agent", "Code"],
        ["--sandbox-on-unavailable=warn", "--no-sandbox", "rsi", "start", "task-1"],
        ["--", "run"],
    ],
)
def test_blocked_command_allows_preserved_commands(argv: list[str]) -> None:
    assert blocked_command(argv) is None


def test_enforce_command_guard_exits_two_with_stderr_prompt(capsys) -> None:
    with pytest.raises(SystemExit) as exc_info:
        enforce_command_guard(["rsi", "optimize", "task-123"])

    assert exc_info.value.code == 2
    err = capsys.readouterr().err
    assert err == "无头模式已禁用。\n"


def test_enforce_command_guard_passes_through_preserved_argv(capsys) -> None:
    enforce_command_guard(["workflow", "list", "--json"])

    assert capsys.readouterr().err == ""
