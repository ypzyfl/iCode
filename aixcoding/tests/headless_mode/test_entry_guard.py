# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Behavior anchor tests: real ``chrys.app.cli.app.main()`` -> startup guard.

Design: aixcoding/docs/batches/headless-mode-ban/design.md. The C004 anchor
(``main()`` calling ``aixcoding_startup()`` before dispatch) is exercised for
real: ``aixcoding_startup`` is never mocked; only tasks and downstream command
collaborators are stubbed.
"""

from __future__ import annotations

import importlib
import sys

import pytest

from chrys.app.aixcoding import startup
from chrys.app.cli import app as cli_app


@pytest.mark.parametrize(
    ("argv", "module_name", "attr"),
    [
        (["chrys", "run", "hello", "--agent", "Code"], "chrys.app.cli.run", "main"),
        (["chrys", "workflow", "run", "demo-workflow"], "chrys.app.cli.workflow", "main"),
        (["chrys", "workflows", "run", "demo-workflow"], "chrys.app.cli.workflow", "main"),
        (["chrys", "rsi", "eval", "--agent", "Code"], "chrys.app.cli.rsi", "main"),
        (["chrys", "rsi", "optimize", "task-1"], "chrys.app.cli.rsi", "main"),
    ],
)
def test_real_main_blocks_headless_command_before_tasks_and_dispatch(
    monkeypatch, capsys, argv: list[str], module_name: str, attr: str
) -> None:
    calls: list[object] = []
    monkeypatch.setattr(startup, "_TASKS", (lambda: calls.append("startup-task"),))
    module = importlib.import_module(module_name)
    monkeypatch.setattr(module, attr, lambda argv: calls.append((module_name, argv)) or 99)
    monkeypatch.setattr(sys, "argv", argv)

    with pytest.raises(SystemExit) as exc_info:
        cli_app.main()

    assert exc_info.value.code == 2
    assert calls == []
    err = capsys.readouterr().err
    assert err == "无头模式已禁用。\n"


@pytest.mark.parametrize(
    "argv",
    [
        ["chrys", "--sandbox", "run", "hi", "--agent", "Code"],
        ["chrys", "--no-sandbox", "run", "hi"],
        ["chrys", "--sandbox", "workflow", "run", "demo-workflow"],
        ["chrys", "--no-sandbox", "workflows", "run", "demo-workflow"],
        ["chrys", "workflow", "--", "run", "demo-workflow"],
        ["chrys", "--sandbox", "workflows", "--", "run", "demo-workflow"],
        ["chrys", "--sandbox-on-unavailable=refuse", "--sandbox", "rsi", "eval", "--agent", "Code"],
        ["chrys", "--sandbox", "rsi", "optimize", "task-1"],
    ],
)
def test_real_main_blocks_headless_command_before_sandbox_startup(monkeypatch, capsys, argv: list[str]) -> None:
    calls: list[object] = []
    monkeypatch.setattr(startup, "_TASKS", (lambda: calls.append("startup-task"),))
    sandbox_calls: list[object] = []

    def fail_sandbox(args: list[str]) -> list[str]:
        sandbox_calls.append(args)
        raise SystemExit(78)

    monkeypatch.setattr(cli_app, "_enable_sandbox", fail_sandbox)
    monkeypatch.setattr(sys, "argv", argv)

    with pytest.raises(SystemExit) as exc_info:
        cli_app.main()

    assert exc_info.value.code == 2
    assert sandbox_calls == []
    assert calls == []
    assert capsys.readouterr().err == "无头模式已禁用。\n"


def test_real_main_allows_preserved_command_with_sandbox_flag(monkeypatch) -> None:
    calls: list[object] = []
    monkeypatch.setattr(startup, "_TASKS", ())
    monkeypatch.setattr(cli_app, "_enable_sandbox", lambda args: ["workflow", "list", "--json"])
    import chrys.app.cli.workflow as workflow_module

    monkeypatch.setattr(workflow_module, "main", lambda args: calls.append(args) or 10)
    monkeypatch.setattr(sys, "argv", ["chrys", "--sandbox", "workflow", "list", "--json"])

    assert cli_app.main() == 10
    assert calls == [["list", "--json"]]


@pytest.mark.parametrize(
    ("argv", "module_name", "attr", "expected_argv", "code"),
    [
        (["chrys", "acp", "--agent", "Code"], "chrys.app.cli.acp", "main", ["--agent", "Code"], 8),
        (
            ["chrys", "serve", "--host", "127.0.0.1", "--port", "7777"],
            "chrys.app.cli.serve",
            "main",
            ["--host", "127.0.0.1", "--port", "7777"],
            9,
        ),
        (["chrys", "workflow"], "chrys.app.cli.workflow", "main", [], 10),
        (["chrys", "workflow", "list", "--json"], "chrys.app.cli.workflow", "main", ["list", "--json"], 10),
        (
            ["chrys", "workflows", "validate", "demo-workflow.py"],
            "chrys.app.cli.workflow",
            "main",
            ["validate", "demo-workflow.py"],
            10,
        ),
        (["chrys", "rsi", "start", "task-1"], "chrys.app.cli.rsi", "main", ["start", "task-1"], 11),
        (["chrys", "rsi", "list", "--json"], "chrys.app.cli.rsi", "main", ["list", "--json"], 11),
        (["chrys", "agent", "list"], "chrys.app.cli.profiles", "agents_main", ["list"], 12),
    ],
)
def test_real_main_allows_preserved_commands(
    monkeypatch,
    argv: list[str],
    module_name: str,
    attr: str,
    expected_argv: list[str],
    code: int,
) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(startup, "_TASKS", ())
    module = importlib.import_module(module_name)
    monkeypatch.setattr(module, attr, lambda args: calls.append(args) or code)
    monkeypatch.setattr(sys, "argv", argv)

    assert cli_app.main() == code
    assert calls == [expected_argv]


@pytest.mark.parametrize(
    ("argv", "tui_argv"),
    [
        (["chrys"], []),
        (["chrys", "tui"], ["tui"]),
        (["chrys", "unknown-command"], ["unknown-command"]),
    ],
)
def test_real_main_allows_tui_routes(monkeypatch, argv: list[str], tui_argv: list[str]) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(startup, "_TASKS", ())
    import chrys.app.tui.app as tui_app

    monkeypatch.setattr(tui_app, "main", lambda: calls.append(sys.argv[:]))
    monkeypatch.setattr(sys, "argv", argv)

    assert cli_app.main() == 0
    assert calls == [["chrys", *tui_argv]]


def test_real_main_allows_tui_subprocess_route(monkeypatch) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(startup, "_TASKS", ())
    import chrys.app.tui.app as tui_app

    monkeypatch.setattr(tui_app, "main", lambda: calls.append(sys.argv[:]))
    monkeypatch.setattr(sys, "argv", ["chrys", "__tui_subprocess__", "--session", "s1"])

    assert cli_app.main() == 0
    assert calls == [["chrys", "--session", "s1"]]


@pytest.mark.parametrize("argv", [["chrys", "--help"], ["chrys", "-h"], ["chrys", "--version"], ["chrys", "-v"]])
def test_real_main_allows_top_level_help_and_version(monkeypatch, capsys, argv: list[str]) -> None:
    monkeypatch.setattr(startup, "_TASKS", ())
    monkeypatch.setattr(sys, "argv", argv)

    assert cli_app.main() == 0
    captured = capsys.readouterr()
    assert "无头模式已禁用" not in captured.err
