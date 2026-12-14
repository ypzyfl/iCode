# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Tests for ``chrys run`` result output rendering."""

from __future__ import annotations

import io

import pytest

from chrys.app.cli import run as run_cli
from chrys.orchestration.session_host import HeadlessRunResult


class _Stdout(io.StringIO):
    def __init__(self, *, tty: bool) -> None:
        super().__init__()
        self._tty = tty

    def isatty(self) -> bool:
        return self._tty


@pytest.mark.parametrize("tty", [True, False])
def test_write_result_neutralizes_terminal_controls_but_keeps_layout(
    monkeypatch: pytest.MonkeyPatch, tty: bool
) -> None:
    stdout = _Stdout(tty=tty)
    monkeypatch.setattr(run_cli.sys, "stdout", stdout)
    text = "all:\n\tgo build\r\n\x1b]52;c;cGF5bG9hZA==\x07done\rspoof"

    run_cli._write_result(HeadlessRunResult(text=text, session_id="s"), as_json=False, duration=0.0)

    if tty:
        assert stdout.getvalue() == "all:\n\tgo build\n�]52;c;cGF5bG9hZA==�done\nspoof\n"
    else:
        # Redirected output is data for another program: byte-for-byte.
        assert stdout.getvalue() == text + "\n"
