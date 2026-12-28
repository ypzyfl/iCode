# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Disabled-headless refusal probe for ``scripts/check_wheel.py``.

Design: aixcoding/docs/batches/headless-mode-ban/design.md (signed off
2026-12-28). Stdlib only: the wheel check runs before anything is installed.
The caller supplies its own command runner (which checks exit codes), so this
helper owns the refusal contract without a ``subprocess`` call site of its own.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

DISABLED_COMMANDS = (
    ("run", "--help"),
    ("workflow", "run"),
    ("workflows", "run"),
    ("rsi", "eval"),
    ("rsi", "optimize"),
)
PROMPT = "无头模式已禁用。"


def _prompt_shown(stderr: str) -> bool:
    # On Windows a non-UTF-8 stderr renders the prompt with backslash escapes.
    return PROMPT in stderr or PROMPT.encode("unicode_escape").decode("ascii") in stderr


def probe_disabled_headless(
    run_command: Callable[..., subprocess.CompletedProcess[str]], icode: Path, command: str
) -> int:
    """Exit on a broken refusal; return how many disabled commands were probed."""
    for argv in DISABLED_COMMANDS:
        shown = " ".join((command, *argv))
        try:
            refused = run_command(icode, *argv)
        except subprocess.CalledProcessError as exc:
            # The runner checks exit codes; a refusal is the expected non-zero exit.
            refused = exc
        if refused.stdout is None or refused.stderr is None:
            # The runner decoded the output with another encoding than the command wrote
            # (a UTF-8-mode parent, a system-codepage child); the real refusal is unknown.
            sys.exit(
                f"{shown} output could not be decoded (the checker and the command used different encodings); "
                "rerun without PYTHONUTF8/PYTHONIOENCODING, or with both sides on one encoding"
            )
        if refused.returncode != 2:
            sys.exit(f"{shown} exited {refused.returncode}, expected 2")
        if refused.stdout:
            sys.exit(f"{shown} printed to stdout {refused.stdout!r}")
        if not _prompt_shown(refused.stderr):
            sys.exit(f"{shown} stderr lacks the disabled-headless prompt: {refused.stderr!r}")
    return len(DISABLED_COMMANDS)
