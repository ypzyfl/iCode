# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Reject disabled headless execution commands at CLI startup.

Design: ``aixcoding/docs/batches/headless-mode-ban/design.md`` (ADR r4).
Registered as a handler in ``aixcoding_preflight`` so it runs
before sandbox startup, any startup task or CLI dispatch: blocked commands
never reach argument parsing, config loading, or an Agent session.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

_WORKFLOW_COMMANDS = frozenset({"workflow", "workflows"})
_DISABLED_RSI_SUBCOMMANDS = frozenset({"eval", "optimize"})

_BLOCKED_MESSAGE = "无头模式已禁用。"


def _strip_sandbox_flags(argv: Sequence[str]) -> list[str]:
    """Drop upstream startup sandbox switches, matching ``parse_flags`` without importing it."""
    rest = _strip_before_separator(argv)
    if len(rest) > 2 and rest[0] in _WORKFLOW_COMMANDS and rest[1] == "--" and rest[2] == "run":
        # Upstream accepts ``workflow -- run`` like ``workflow run`` and drops that separator
        # before dispatching (cli/app.py::_enable_sandbox); the guard must see the same command.
        joined = list(argv)
        joined.remove("--")
        rest = _strip_before_separator(joined)
    return rest


def _strip_before_separator(argv: Sequence[str]) -> list[str]:
    rest: list[str] = []
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg == "--":
            # Like upstream ``parse_flags``: keep the separator and everything after it.
            rest.extend(argv[index:])
            break
        if arg in ("--sandbox", "--no-sandbox"):
            index += 1
        elif arg == "--sandbox-on-unavailable":
            index += 2
        elif arg.startswith("--sandbox-on-unavailable="):
            index += 1
        else:
            rest.append(arg)
            index += 1
    return rest


def blocked_command(argv: Sequence[str]) -> str | None:
    """Return the display name of a disabled headless command, or ``None``."""
    argv = _strip_sandbox_flags(argv)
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
