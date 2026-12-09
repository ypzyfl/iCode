# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""The popup rules for the AIxCoding user-evaluation feature.

Pure decisions live in :func:`decide_popup`; the ``check_*`` / ``mark_*``
functions pair them with the state file and never raise. Every failure means
"no popup": a check that cannot read or write its state stays silent and
leaves the rest of the application untouched.

Design: aixcoding/docs/batches/user-evaluation/design.md
"""

from __future__ import annotations

import time
from dataclasses import dataclass, replace
from pathlib import Path

from .state import EvaluationState, read_state, write_state

MIN_COMPLETED_TURNS = 5
SHOW_SUPPRESSION_SECONDS = 3 * 24 * 60 * 60
REMIND_LATER_SUPPRESSION_SECONDS = 14 * 24 * 60 * 60

#: Whether the popup should show, and why it did not.
SHOW = "show"
FIRST_CHECK = "first_check"
NOT_ELIGIBLE = "not_eligible"


@dataclass(frozen=True, slots=True)
class PopupDecision:
    """The verdict of one condition check plus the state to persist."""

    outcome: str
    state: EvaluationState


def decide_popup(
    state: EvaluationState,
    *,
    logged_in: bool,
    showing: bool,
    now: float,
) -> PopupDecision:
    """Apply the popup conditions in order; ``SHOW`` arms the 3-day suppression.

    The first check on a device only records its time. Afterwards a popup
    needs a login, ``MIN_COMPLETED_TURNS`` completed turns, no active
    suppression and no popup already on screen.
    """
    if state.first_check_at <= 0:
        return PopupDecision(FIRST_CHECK, replace(state, first_check_at=now))
    if not logged_in or showing or state.completed_turns < MIN_COMPLETED_TURNS or now < state.suppress_until:
        return PopupDecision(NOT_ELIGIBLE, state)
    return PopupDecision(SHOW, replace(state, suppress_until=now + SHOW_SUPPRESSION_SECONDS))


def note_completed_turn(config_dir: Path) -> bool:
    """Count one normally completed turn; False when it could not be persisted.

    Turns count whether or not a user is logged in (the tally is per device);
    the popup itself additionally requires a login.
    """
    state = read_state(config_dir)
    return write_state(config_dir, replace(state, completed_turns=state.completed_turns + 1))


def check_popup(
    config_dir: Path,
    *,
    logged_in: bool,
    showing: bool = False,
    now: float | None = None,
) -> bool:
    """Run one condition check; True only when the popup should show now.

    The suppression a showing popup starts is written *before* the caller
    displays anything, so an application that quits right after the popup
    appears still honours the 3-day pause.
    """
    stamp = time.time() if now is None else now
    state = read_state(config_dir)
    decision = decide_popup(state, logged_in=logged_in, showing=showing, now=stamp)
    if decision.outcome in (FIRST_CHECK, NOT_ELIGIBLE):
        if decision.state != state:
            write_state(config_dir, decision.state)
        return False
    # SHOW: the suppression must be on disk before the popup appears.
    return write_state(config_dir, decision.state)


def mark_popup_closed(config_dir: Path, *, dont_remind: bool, now: float | None = None) -> bool:
    """Record the popup's dismissal; "don't remind" extends the pause to 14 days.

    Without the checkbox the 3-day suppression started at display time stays
    as it is. Returns whether the state was written (or needed no change).
    """
    stamp = time.time() if now is None else now
    state = read_state(config_dir)
    if not dont_remind:
        return True
    until = stamp + REMIND_LATER_SUPPRESSION_SECONDS
    return write_state(config_dir, replace(state, suppress_until=max(state.suppress_until, until)))


def mark_submitted(config_dir: Path, *, now: float | None = None) -> bool:
    """Record a successful submission: 14 days without a popup, checkbox or not."""
    stamp = time.time() if now is None else now
    state = read_state(config_dir)
    return write_state(config_dir, replace(state, suppress_until=stamp + REMIND_LATER_SUPPRESSION_SECONDS))
