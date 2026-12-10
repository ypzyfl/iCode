# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""AIxCoding user-evaluation popup: state, popup rules and the submit client.

Design: aixcoding/docs/batches/user-evaluation/design.md
"""

from chrys.service.aixcoding.evaluation.client import (
    COMMENT_MAX_LENGTH,
    EvaluationAnswers,
    SubmitOutcome,
    build_payload,
    evaluation_url,
    os_name,
    submit,
)
from chrys.service.aixcoding.evaluation.rules import (
    check_popup,
    decide_popup,
    mark_popup_closed,
    mark_submitted,
    note_completed_turn,
)
from chrys.service.aixcoding.evaluation.state import (
    EvaluationState,
    read_state,
    state_path,
    write_state,
)

__all__ = [
    "COMMENT_MAX_LENGTH",
    "EvaluationAnswers",
    "EvaluationState",
    "SubmitOutcome",
    "build_payload",
    "check_popup",
    "decide_popup",
    "evaluation_url",
    "mark_popup_closed",
    "mark_submitted",
    "note_completed_turn",
    "os_name",
    "read_state",
    "state_path",
    "submit",
    "write_state",
]
