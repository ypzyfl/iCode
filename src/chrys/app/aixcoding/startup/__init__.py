# ruff: noqa: T201, RUF001
# (stderr notes are the observable-degradation channel, DEVELOPMENT.md §9;
#  Chinese messages use full-width punctuation -- file-level so a ruff format
#  reflow cannot strand a line-level noqa, PR #141 CI fix)
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Startup aggregation entry for AIxCoding customizations.

``app/aixcoding`` is the host-seam package: app is the only tier that can
aggregate startup tasks from every lower tier without a ceiling.
``chrys.app.cli.app:main`` is the sole caller; new tasks are appended to
``_TASKS`` instead of re-wiring upstream.

Each task is idempotent and fail-safe on its own. This entry adds per-task
containment so adding a task cannot break CLI startup. Before the tasks run,
the headless command guard (``command_guard.enforce_command_guard``) sits
outside that containment as a fallback (batches/headless-mode-ban).

The package also exposes the generic pre-sandbox startup hook
``aixcoding_preflight(argv)``. Upstream calls it from
``chrys.app.cli.app:main()`` before ``_enable_sandbox()``, so checks that must
run before the sandbox are registered in ``_PREFLIGHT_HANDLERS`` instead of
wiring new upstream edits. Handlers receive ``sys.argv[1:]``, must stay pure
(no threads, files, or environment changes, because the sandbox still has to
confine a clean process), and stop startup by raising ``SystemExit`` through
a handler; unexpected exceptions propagate rather than being swallowed.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable, Sequence

from .command_guard import enforce_command_guard
from .tasks import _configure_environment, _ensure_file_sink, _install_gateway_outband_observer

# AIxCoding logging (batches/logging-coverage): a failed startup task is a
# user-facing degrade -- stderr stays (the sink task itself may be the one
# that failed), the same Chinese message double-writes onto the aixcoding
# tree (ADR-0017, DEVELOPMENT.md §9); without a sink the WARNING rides
# stdlib lastResort to stderr. Chinese messages ride the file-level RUF001
# exemption at the top (batches/logging-coverage R13, PR #141 CI fix).
_log = logging.getLogger("aixcoding.startup")
_detail_log = logging.getLogger("aixcoding.detail.startup")
_DETAIL_LEVEL = 5  # mirrors diagnostics.logging_support (session.py precedent)

# Startup tasks in order; each must stay idempotent + individually fail-safe.
_TASKS = (_configure_environment, _ensure_file_sink, _install_gateway_outband_observer)

# Pre-sandbox startup checks, called with sys.argv[1:] in order before
# _enable_sandbox(); each must be pure (no threads, files, or environment
# changes) and signal a refusal by raising SystemExit.
_PREFLIGHT_HANDLERS: tuple[Callable[[Sequence[str]], None], ...] = (enforce_command_guard,)


def aixcoding_preflight(argv: Sequence[str]) -> None:
    """Run every pre-sandbox startup check in order.

    Exceptions are not swallowed: a failing check must not silently let a
    rejected command through (handlers stop startup with ``SystemExit``).
    """
    for handler in _PREFLIGHT_HANDLERS:
        handler(argv)


def aixcoding_startup() -> None:
    """Enforce the command guard, then run every customization startup task."""
    enforce_command_guard(sys.argv[1:])
    for task in _TASKS:
        try:
            task()
        except Exception as exc:
            # The exception NAME only on both channels: the str of an OSError
            # carries the absolute path with the username -- the public channel
            # stays path-free; the full traceback rides detail's exc_info
            # (PR #141 review C1).
            message = f"启动任务 {task.__name__} 失败（{type(exc).__name__}）；已跳过。"
            print(f"aixcoding.startup: {message}", file=sys.stderr)
            _log.warning("%s", message)
            _detail_log.log(_DETAIL_LEVEL, "%s", message, exc_info=True)
