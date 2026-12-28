# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Contract tests for the wheel probe's disabled-headless assertions.

Design: aixcoding/docs/batches/headless-mode-ban/design.md (signed off
2026-12-28). ``scripts/check_wheel.py`` verifies ``run --help`` through the
fork-owned ``aixcoding/tools/check_wheel_guard.py`` refusal probe instead of
the regular help probe, and never silently skips it.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

from aixcoding.tools.check_wheel_guard import DISABLED_COMMANDS, PROMPT

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "scripts" / "check_wheel.py"


def _load_check_wheel() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_wheel_for_contract", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_help_probe_drops_run_and_defers_to_fork_helper() -> None:
    module = _load_check_wheel()
    assert ("run",) not in module.HELP_COMMANDS
    text = SCRIPT.read_text(encoding="utf-8")
    assert "check_wheel_guard" in text
    assert "probe_disabled_headless" in text


def test_disabled_probe_contract_and_prompt() -> None:
    assert DISABLED_COMMANDS == (
        ("run", "--help"),
        ("workflow", "run"),
        ("workflows", "run"),
        ("rsi", "eval"),
        ("rsi", "optimize"),
    )
    assert PROMPT == "无头模式已禁用。"
