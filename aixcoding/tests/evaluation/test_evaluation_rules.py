# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Popup-rule tests: conditions, suppression lengths and the silent-failure paths.

Design: aixcoding/docs/batches/user-evaluation/design.md §弹出条件 / §抑制规则
"""

from __future__ import annotations

from pathlib import Path

import pytest

from chrys.service.aixcoding.evaluation import rules
from chrys.service.aixcoding.evaluation.rules import (
    MIN_COMPLETED_TURNS,
    REMIND_LATER_SUPPRESSION_SECONDS,
    SHOW_SUPPRESSION_SECONDS,
    check_popup,
    decide_popup,
    mark_popup_closed,
    mark_submitted,
    note_completed_turn,
)
from chrys.service.aixcoding.evaluation.state import EvaluationState, read_state, write_state

DAY = 24 * 60 * 60
NOW = 1_800_000_000.0


def _ready_state(**overrides: float | int) -> EvaluationState:
    """A device that checked before, finished enough turns and is not suppressed."""
    return EvaluationState(**{"first_check_at": NOW - DAY, "suppress_until": 0, "completed_turns": 5, **overrides})


def _write(tmp_path: Path, state: EvaluationState) -> None:
    assert write_state(tmp_path, state)


def test_first_check_only_records_time(tmp_path: Path) -> None:
    assert check_popup(tmp_path, logged_in=True, now=NOW) is False
    stored = read_state(tmp_path)
    assert stored.first_check_at == NOW
    assert stored.suppress_until == 0
    assert stored.completed_turns == 0


def test_counter_starts_at_zero(tmp_path: Path) -> None:
    check_popup(tmp_path, logged_in=True, now=NOW)
    assert read_state(tmp_path).completed_turns == 0


def test_minimum_completed_turns_matches_requirement() -> None:
    """A4/A5 require five completed turns before the popup can first appear."""
    assert MIN_COMPLETED_TURNS == 5


def test_show_needs_every_condition(tmp_path: Path) -> None:
    cases = {
        "logged out": {"logged_in": False, "state": _ready_state()},
        "too few turns": {"logged_in": True, "state": _ready_state(completed_turns=4)},
        "suppressed": {"logged_in": True, "state": _ready_state(suppress_until=NOW + 1)},
        "already showing": {"logged_in": True, "state": _ready_state(), "showing": True},
    }
    for label, case in cases.items():
        assert (
            decide_popup(
                case["state"], logged_in=case["logged_in"], showing=case.get("showing", False), now=NOW
            ).outcome
            == rules.NOT_ELIGIBLE
        ), label


def test_show_arms_three_day_suppression(tmp_path: Path) -> None:
    _write(tmp_path, _ready_state())
    assert check_popup(tmp_path, logged_in=True, now=NOW) is True
    assert read_state(tmp_path).suppress_until == NOW + SHOW_SUPPRESSION_SECONDS == NOW + 3 * DAY


def test_turns_count_when_logged_out_but_no_popup(tmp_path: Path) -> None:
    _write(tmp_path, _ready_state())
    assert note_completed_turn(tmp_path) is True
    assert read_state(tmp_path).completed_turns == 6
    assert check_popup(tmp_path, logged_in=False, now=NOW) is False
    assert read_state(tmp_path).suppress_until == 0


def test_shows_again_after_suppression_expires(tmp_path: Path) -> None:
    _write(tmp_path, _ready_state(suppress_until=NOW - 1))
    assert check_popup(tmp_path, logged_in=True, now=NOW) is True


def test_dont_remind_extends_suppression_to_fourteen_days(tmp_path: Path) -> None:
    _write(tmp_path, _ready_state(suppress_until=NOW + 3 * DAY))
    assert mark_popup_closed(tmp_path, dont_remind=True, now=NOW + 60) is True
    assert read_state(tmp_path).suppress_until == NOW + 60 + REMIND_LATER_SUPPRESSION_SECONDS == NOW + 60 + 14 * DAY


def test_plain_close_keeps_the_three_day_suppression(tmp_path: Path) -> None:
    _write(tmp_path, _ready_state(suppress_until=NOW + 3 * DAY))
    assert mark_popup_closed(tmp_path, dont_remind=False, now=NOW + 60) is True
    assert read_state(tmp_path).suppress_until == NOW + 3 * DAY


def test_submit_success_suppresses_fourteen_days(tmp_path: Path) -> None:
    _write(tmp_path, _ready_state())
    assert mark_submitted(tmp_path, now=NOW) is True
    assert read_state(tmp_path).suppress_until == NOW + 14 * DAY


def test_dont_remind_never_shortens_a_longer_suppression(tmp_path: Path) -> None:
    _write(tmp_path, _ready_state(suppress_until=NOW + 20 * DAY))
    mark_popup_closed(tmp_path, dont_remind=True, now=NOW)
    assert read_state(tmp_path).suppress_until == NOW + 20 * DAY


def test_state_write_failure_means_no_popup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write(tmp_path, _ready_state())
    monkeypatch.setattr(rules, "write_state", lambda *_args, **_kwargs: False)
    assert check_popup(tmp_path, logged_in=True, now=NOW) is False
    assert note_completed_turn(tmp_path) is False


def test_unwritable_state_means_no_popup(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("", encoding="utf-8")
    assert check_popup(blocker / "state", logged_in=True, now=NOW) is False
