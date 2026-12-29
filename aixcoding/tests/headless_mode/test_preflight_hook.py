# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Tests for the generic pre-sandbox startup hook.

Design: aixcoding/docs/batches/headless-mode-ban/design.md. The hook is the
single upstream seam before ``_enable_sandbox()``; the headless command guard
is one handler registered in it.
"""

from __future__ import annotations

import sys

import pytest

from chrys.app.aixcoding import startup
from chrys.app.aixcoding.startup import command_guard
from chrys.app.cli import app as cli_app


def test_preflight_handlers_start_with_headless_guard() -> None:
    assert startup._PREFLIGHT_HANDLERS
    assert startup._PREFLIGHT_HANDLERS[0] is command_guard.enforce_command_guard


def test_preflight_runs_handlers_in_order_with_same_argv(monkeypatch) -> None:
    calls: list[tuple[str, list[str]]] = []
    monkeypatch.setattr(
        startup,
        "_PREFLIGHT_HANDLERS",
        (lambda argv: calls.append(("first", list(argv))), lambda argv: calls.append(("second", list(argv)))),
    )

    startup.aixcoding_preflight(["run", "hi"])

    assert calls == [("first", ["run", "hi"]), ("second", ["run", "hi"])]


def test_preflight_stops_at_system_exit(monkeypatch) -> None:
    calls: list[str] = []

    def refuse(argv):
        raise SystemExit(2)

    monkeypatch.setattr(
        startup,
        "_PREFLIGHT_HANDLERS",
        (lambda argv: calls.append("first"), refuse, lambda argv: calls.append("never")),
    )

    with pytest.raises(SystemExit) as exc_info:
        startup.aixcoding_preflight(["run", "hi"])

    assert exc_info.value.code == 2
    assert calls == ["first"]


def test_preflight_does_not_swallow_unexpected_errors(monkeypatch) -> None:
    def broken(argv):
        raise RuntimeError("check failed")

    monkeypatch.setattr(startup, "_PREFLIGHT_HANDLERS", (broken,))

    with pytest.raises(RuntimeError, match="check failed"):
        startup.aixcoding_preflight([])


def test_real_main_calls_preflight_before_sandbox(monkeypatch) -> None:
    order: list[str] = []
    monkeypatch.setattr(sys, "argv", ["chrys", "workflow", "list"])

    def preflight(argv):
        order.append("preflight")

    def sandbox(argv):
        order.append("sandbox")
        raise SystemExit(78)

    monkeypatch.setattr(startup, "_PREFLIGHT_HANDLERS", (preflight,))
    monkeypatch.setattr(cli_app, "_enable_sandbox", sandbox)

    with pytest.raises(SystemExit) as exc_info:
        cli_app.main()

    assert exc_info.value.code == 78
    assert order == ["preflight", "sandbox"]


def test_guard_isolation_keeps_other_preflight_handlers(monkeypatch) -> None:
    from aixcoding.tests.headless_mode.guard_isolation import isolate_headless_command_guard

    def other(argv):
        return None

    monkeypatch.setattr(startup, "_PREFLIGHT_HANDLERS", (command_guard.enforce_command_guard, other))

    isolate_headless_command_guard(monkeypatch)

    assert (other,) == startup._PREFLIGHT_HANDLERS
    assert startup.enforce_command_guard(["run", "hi"]) is None
