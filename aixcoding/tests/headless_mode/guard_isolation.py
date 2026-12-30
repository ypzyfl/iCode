# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Test helper that isolates only the headless command guard.

Design: aixcoding/docs/batches/headless-mode-ban/design.md. Upstream CLI tests
that exercise the ``run`` route through the real entry point call this so the
guards stop refusing, while every other preflight handler stays active.
"""

from __future__ import annotations

import pytest


def isolate_headless_command_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    """Disable the headless guard in preflight and in the startup fallback, keeping other handlers."""
    from chrys.app.aixcoding import startup
    from chrys.app.aixcoding.startup import command_guard

    monkeypatch.setattr(
        startup,
        "_PREFLIGHT_HANDLERS",
        tuple(handler for handler in startup._PREFLIGHT_HANDLERS if handler is not command_guard.enforce_command_guard),
    )
    monkeypatch.setattr(startup, "enforce_command_guard", lambda _argv: None)
