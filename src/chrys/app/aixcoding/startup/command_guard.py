# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Reject disabled headless execution commands at CLI startup.

Design: ``aixcoding/docs/batches/headless-mode-ban/design.md`` (signed off
2026-12-28). Run before any startup task or CLI dispatch so blocked commands
never reach argument parsing, config loading, or an Agent session.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

_WORKFLOW_COMMANDS = frozenset({"workflow", "workflows"})
_DISABLED_RSI_SUBCOMMANDS = frozenset({"eval", "optimize"})

_BLOCKED_MESSAGE = "无头模式已禁用。"


def blocked_command(argv: Sequence[str]) -> str | None:
    """Return the display name of a disabled headless command, or ``None``."""
    if not argv:
        return None
    command = argv[0]
    if command == "run":
        return "run"
    if command in _WORKFLOW_COMMANDS and len(argv) > 1 and argv[1] == "run":
        return "workflow run"
    if command == "rsi" and len(argv) > 1 and argv[1] in _DISABLED_RSI_SUBCOMMANDS:
        return f"rsi {argv[1]}"
    return None


def enforce_command_guard(argv: Sequence[str]) -> None:
    """Exit with code 2 and a stderr prompt when *argv* targets a disabled command."""
    if blocked_command(argv) is None:
        return
    sys.stderr.write(_BLOCKED_MESSAGE + "\n")
    raise SystemExit(2)
