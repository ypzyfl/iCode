# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Contract tests for the wheel probe's disabled-headless assertions.

Design: aixcoding/docs/batches/headless-mode-ban/design.md (signed off
2026-12-28). ``scripts/check_wheel.py`` verifies ``run --help`` through the
fork-owned ``aixcoding/tools/check_wheel_guard.py`` refusal probe instead of
the regular help probe, and never silently skips it. The probe's own exit
paths are exercised with a fake runner, including output that the runner
could not decode (``stderr is None``).
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
from pathlib import Path
from types import ModuleType

import pytest
from aixcoding.tools.check_wheel_guard import DISABLED_COMMANDS, PROMPT, probe_disabled_headless

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "scripts" / "check_wheel.py"
ICODE = Path("/tools/bin/aixcoding-cli")
COMMAND = "aixcoding-cli"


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


def _refused(
    returncode: int = 2, stdout: str | None = "", stderr: str | None = PROMPT + "\n"
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=[COMMAND], returncode=returncode, stdout=stdout, stderr=stderr)


def test_probe_accepts_every_well_formed_refusal() -> None:
    seen: list[tuple[str, ...]] = []

    def run_command(icode: Path, *argv: str) -> subprocess.CompletedProcess[str]:
        seen.append(argv)
        return _refused()

    assert probe_disabled_headless(run_command, ICODE, COMMAND) == len(DISABLED_COMMANDS)
    assert seen == list(DISABLED_COMMANDS)


def test_probe_accepts_a_refusal_raised_by_a_checking_runner() -> None:
    def run_command(icode: Path, *argv: str) -> subprocess.CompletedProcess[str]:
        raise subprocess.CalledProcessError(2, [str(icode), *argv], output="", stderr=PROMPT + "\n")

    assert probe_disabled_headless(run_command, ICODE, COMMAND) == len(DISABLED_COMMANDS)


def test_probe_accepts_the_backslash_escaped_prompt_of_a_non_utf8_stderr() -> None:
    escaped = PROMPT.encode("unicode_escape").decode("ascii")

    def run_command(icode: Path, *argv: str) -> subprocess.CompletedProcess[str]:
        return _refused(stderr=escaped + "\n")

    assert probe_disabled_headless(run_command, ICODE, COMMAND) == len(DISABLED_COMMANDS)


@pytest.mark.parametrize(
    ("result", "message"),
    [
        (_refused(returncode=1), "exited 1, expected 2"),
        (_refused(stdout="usage: ..."), "printed to stdout"),
        (_refused(stderr="something else\n"), "lacks the disabled-headless prompt"),
        (_refused(stderr=None), "output could not be decoded"),
        (_refused(stdout=None, stderr=None), "output could not be decoded"),
    ],
)
def test_probe_rejects_broken_refusals(result: subprocess.CompletedProcess[str], message: str) -> None:
    def run_command(icode: Path, *argv: str) -> subprocess.CompletedProcess[str]:
        return result

    with pytest.raises(SystemExit, match=re.escape(message)):
        probe_disabled_headless(run_command, ICODE, COMMAND)
