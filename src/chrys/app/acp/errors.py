# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""ACP error responses and failure reports that say what failed.

The SDK's factories name only the JSON-RPC error class ("Internal error",
"Invalid params"), and most clients show nothing but that message. The
factories here keep the class's code and put the cause in the message, while
``data`` keeps the structured detail. Every failure report also carries the
classifier's verdict in the same four fields (:func:`failure_fields`), so a
client can act on a failure without parsing its text.
"""

from __future__ import annotations

from typing import Any

from acp import RequestError

from chrys.app.acp.json_values import json_text, to_json_object
from chrys.foundation.errors.display import hint_ref, with_display_hint
from chrys.foundation.errors.kinds import ErrorKind
from chrys.foundation.events.types import Error
from chrys.foundation.i18n import MessageRef
from chrys.foundation.i18n.formatting import format_message
from chrys.foundation.models.failures import FailureFacts

INTERNAL_ERROR_CODE = -32603
INVALID_PARAMS_CODE = -32602
_INTERNAL_ERROR = "Internal error"
_INVALID_PARAMS = "Invalid params"
# A JSON-RPC message is one short sentence; ``data`` keeps the whole text.
_MAX_MESSAGE_CHARS = 500


def one_line(text: str) -> str:
    """*text* with every line break folded to a space, so a cut cannot swallow the rest.

    ``details`` for a YAML error quotes the offending source line, so the text really
    is multiline.  A JSON-RPC ``message`` is one line and is printed as one, so the
    break has to go before the 500-character cut: cutting at a break would drop the
    explanation that follows it.  ``splitlines()`` draws the same boundaries
    :func:`summary` splits on, so a break it would have honoured cannot survive here.
    """
    return " ".join(text.splitlines())


def summary(text: str) -> str:
    """The first non-blank line of *text*, cut to a length a one-line message can show; empty for blank text.

    The text is made JSON-safe before the cut, so a cut never leaves half a surrogate pair.
    """
    line = next((line.strip() for line in json_text(text).splitlines() if line.strip()), "")
    if len(line) <= _MAX_MESSAGE_CHARS:
        return line
    return line[: _MAX_MESSAGE_CHARS - 1].rstrip() + "…"


def fits_message(text: str) -> bool:
    """Whether *text* survives the one-line cut whole, so a caller can send no shorter wording.

    Measured through the same two steps :func:`summary` cuts with — the JSON-safe
    text first, then the folded lines — because those are the boundaries the wire
    message is made of.  A caller that keeps a full sentence only while this holds
    can rely on ``message`` being exactly that sentence; past it, the cut would
    spend the budget on whatever the sentence happens to start with.
    """
    return len(one_line(json_text(text))) <= _MAX_MESSAGE_CHARS


def _detailed(code: int, generic: str, data: dict[str, Any]) -> RequestError:
    """A JSON-RPC error whose message is ``data["message"]`` if given, else ``data["details"]``.

    ``details`` holds the whole text and can exceed what a one-line message may
    show, so a caller that has a deliberately shorter wording passes it as
    ``message``.  That key is a hint for this function only: it never reaches
    the client in ``data``, and *data* itself is left unmodified.
    """
    payload = dict(data)
    explicit = payload.pop("message", None)
    details = payload.get("details")
    if isinstance(explicit, str):
        text = summary(one_line(explicit))
    elif isinstance(details, str):
        text = summary(one_line(details))
    else:
        text = ""
    return RequestError(code, text or generic, to_json_object(payload))


def internal_error(data: dict[str, Any]) -> RequestError:
    """-32603, whose message is ``data["message"]``, else ``data["details"]``, when it has one."""
    return _detailed(INTERNAL_ERROR_CODE, _INTERNAL_ERROR, data)


def invalid_params(data: dict[str, Any]) -> RequestError:
    """-32602, whose message is ``data["message"]``, else ``data["details"]``, when it has one."""
    return _detailed(INVALID_PARAMS_CODE, _INVALID_PARAMS, data)


def english_hint(
    display_message: MessageRef | None, display_hint: MessageRef | None, kind: ErrorKind | None = None
) -> str | None:
    """What a classified failure means and what to do about it, in English as ACP output stays.

    AIxCoding gateway status v2: the message may already be the model service's
    own wording, which says what failed but not what it means — the kind
    template keeps the hint saying the latter.
    """
    if display_message is None:
        return None
    # AIxCoding gateway status v2: the hint keeps the verdict template behind the service's own wording (src/chrys/service/aixcoding/gateway_status)
    message = format_message(hint_ref(display_message, kind))
    return with_display_hint(message, format_message(display_hint) if display_hint is not None else None)


def failure_fields(
    facts: FailureFacts | None,
    display_message: MessageRef | None = None,
    display_hint: MessageRef | None = None,
    *,
    with_retryable: bool = True,
) -> dict[str, Any]:
    """The classifier's verdict as ACP reports it: ``kind``, ``retryable``, ``statusCode`` and ``hint``.

    Every field is present and null when the failure was not classified (one
    of Chrys's own checks, whose ``code`` and ``message`` say it all). A retry
    notice leaves ``retryable`` out: it is being retried whatever the verdict
    (a context overflow is resent once after compacting).

    AIxCoding gateway status: a gateway-sourced failure also carries the
    desktop wire contract's ``httpStatus`` (the unified numeric status),
    ``providerCode`` (the gateway's string errCode) and ``requestId`` (its
    traceId), each omitted when unknown — the desktop reads them as-is. The
    fields are gateway-scoped: only a failure the gateway adapter translated
    (whose carrier always names an errCode) emits them, so another provider's
    HTTP status never shows up here.
    """
    fields: dict[str, Any] = {
        "kind": str(facts.kind) if facts is not None else None,
        "retryable": facts.retryable if facts is not None else None,
        "statusCode": facts.status_code if facts is not None else None,
        "hint": english_hint(display_message, display_hint, facts.kind) if facts is not None else None,
    }
    # AIxCoding gateway status: emit desktop contract fields (src/chrys/service/aixcoding/gateway_status)
    # Opened by either code so a scene with only an 8-digit code still reports
    # it; every field inside keeps its own presence rule, so an old client sees
    # exactly what it saw before (``providerCode`` included).
    if facts is not None and (facts.err_code or facts.unified_code):
        if isinstance(facts.status_code, int) and 100 <= facts.status_code < 600:
            fields["httpStatus"] = facts.status_code
        if facts.err_code and len(facts.err_code) <= 64:
            fields["providerCode"] = facts.err_code
        # The 8-digit code rides beside providerCode, same presence rule.
        if facts.unified_code and len(facts.unified_code) <= 16:
            fields["errorCode"] = facts.unified_code
        if isinstance(facts.trace_id, str) and 0 < len(facts.trace_id) <= 128:
            # Same rule as the errCode: overlong values are dropped, never
            # truncated into an id the desktop cannot correlate.
            fields["requestId"] = facts.trace_id
    if not with_retryable:
        del fields["retryable"]
    return fields


def turn_failed(error: Error, extra: dict[str, Any]) -> RequestError:
    """The error a prompt or retry answers when its turn failed: the cause as message, the verdict in ``data``."""
    data = {
        "code": error.code,
        "message": error.message,
        **failure_fields(error.facts, error.display_message, error.display_hint),
        **extra,
    }
    return RequestError(
        INTERNAL_ERROR_CODE, summary(error.message) or json_text(error.code) or _INTERNAL_ERROR, to_json_object(data)
    )
