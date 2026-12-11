# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Behavior anchors for "the service's own wording beats the template" (v2).

``describe_error`` is called for real: what a user reads is exactly what this
file asserts. The failures are real ``ProviderResponseError`` instances of the
kind the in-band adapter raises for both the gateway and other providers, so no
anchor is mocked.
"""

from __future__ import annotations

import pytest

from chrys.foundation.errors.display import describe_error
from chrys.foundation.errors.kinds import ErrorKind
from chrys.foundation.errors.provider import ProviderResponseError
from chrys.foundation.i18n.formatting import format_message
from chrys.service.aixcoding.gateway_status import read


def _failure(message: str, code: str = "rate_limit_exceeded") -> ProviderResponseError:
    return ProviderResponseError(code, message, kind=ErrorKind.RATE_LIMITED, retryable=True)


def _text(exc: BaseException) -> str:
    description = describe_error(exc)
    assert description is not None
    return format_message(description.message)


def test_gateway_message_beats_template() -> None:
    exc = _failure("模型排队已满，请稍后重试", code="QUEUE_FULL")
    assert _text(exc) == "模型排队已满，请稍后重试"


def test_provider_message_beats_template() -> None:
    exc = _failure("Rate limit reached for requests")
    # Nothing gateway-specific involved: the rule is about the wording, not the vendor.
    assert read(exc) is None
    assert _text(exc) == "Rate limit reached for requests"


def test_no_message_falls_back_to_template() -> None:
    exc = _failure("   ")
    assert _text(exc) == "The model service is rate limiting requests."


def test_retry_notice_uses_provider_text() -> None:
    exc = _failure("模型排队已满，请稍后重试", code="QUEUE_FULL")
    description = describe_error(exc, retry_notice=True)
    assert description is not None
    assert format_message(description.message) == "模型排队已满，请稍后重试"


def test_long_provider_text_is_capped() -> None:
    long_text = "x" * 700
    text = _text(_failure(long_text))
    assert len(text) == 501
    assert text.endswith("…")
    assert text.startswith("x" * 500)


def test_multiline_provider_text_folds_to_one_line() -> None:
    # The display message is a single-line surface: a newline would be replaced
    # by U+FFFD there and the terminal card would repeat the raw text.
    exc = _failure("模型排队已满，\n请稍后重试")
    text = _text(exc)
    assert text == "模型排队已满， 请稍后重试"
    assert "\n" not in text
    assert "\ufffd" not in text


@pytest.mark.parametrize("kind", [ErrorKind.SERVER_ERROR, ErrorKind.AUTH_FAILED, ErrorKind.OVERLOADED])
def test_rule_is_not_tied_to_one_kind(kind: ErrorKind) -> None:
    exc = ProviderResponseError("boom", f"上游报错：{kind}", kind=kind, retryable=False)
    assert _text(exc) == f"上游报错：{kind}"


@pytest.mark.parametrize(
    ("kind", "template"),
    [
        (ErrorKind.CONTEXT_OVERFLOW, "context window"),
        (ErrorKind.CONTENT_FILTERED, "content filter"),
        (ErrorKind.STREAM_TRUNCATED, "cut off"),
    ],
)
def test_templates_that_carry_guidance_keep_their_wording(kind: ErrorKind, template: str) -> None:
    # These three templates say something the service's own wording cannot
    # (owner ruling 2026-12-08): the window to set, a localized filter reason,
    # and what iCode did to the stream.
    exc = ProviderResponseError("provider says", "provider text", kind=kind, retryable=False)
    text = _text(exc)
    assert template in text.lower()
    assert "provider text" not in text
