# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Behavior anchors for the gateway unified status-code adaptation (llm-status-code-adaptation).

The stream case drives the production client over ``httpx.MockTransport`` so
the SDK's own SSE decoding raises the gateway's ``stream_error`` frame for
real; everything else calls the real ``failure_facts`` / ``failure_fields`` /
payload reader. Nothing mocks an anchor: the SDK's error-frame raise, the
facts builder and the ACP field assembly are exactly where this
customization's risk lives.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest

CHUNK = (
    'data: {"id":"chatcmpl-1","object":"chat.completion.chunk","created":1,"model":"m",'
    '"choices":[{"index":0,"delta":{"content":"hi"},"finish_reason":null}]}'
)
STREAM_ERROR = (
    "event:stream_error\n"
    'data:  {"id":"chatcmpl-1","object":"chat.completion.chunk","created":1735300000,"model":"m",'
    '"choices":[{"index":0,"delta":{},"finish_reason":"stop"}],'
    '"error":{"code":502,"err_code":"STREAM_DATA_ERROR","message":"上游流式响应异常","detail":"upstream boom"}}'
)
QUEUE_REJECTED = (
    "event:queue_rejected\n"
    'data:  {"error":{"code":"QUEUE_FULL","message":"模型排队已满，请稍后重试","traceId":"trace-full-1"}}'
)


def _sse(*frames: str) -> bytes:
    return "".join(f"{frame}\n\n" for frame in frames).encode()


async def _client(body: bytes) -> Any:
    import httpx

    from chrys.service.llm.chat_completions.client import ChatCompletionsClient
    from chrys.service.llm.clients import _build_openai_sdk_client

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=body)

    sdk = _build_openai_sdk_client(
        api_key="test-key",
        base_url="http://llm.test/v1",
        timeout=5.0,
        max_retries=0,
        default_headers=None,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    return ChatCompletionsClient(model="m", sdk_client=sdk)


async def _updates(client: Any) -> list[Any]:
    from chrys.kernel import Message

    stream = client._open_stream(messages=[Message("user", ["hi"])], options={})
    return [update async for update in stream]


def _gateway_error(body: dict[str, Any]) -> BaseException:
    """A bare ``APIError`` shaped like the one the SDK raises from an in-band error frame."""
    import httpx
    from openai import APIError

    return APIError(
        body.get("message") if isinstance(body.get("message"), str) else "gateway failure",
        request=httpx.Request("POST", "http://llm.test/v1/chat/completions"),
        body=body,
    )


async def _failing(exc: BaseException) -> AsyncIterator[Any]:
    raise exc
    yield  # pragma: no cover - an async generator needs a yield to be one


async def test_stream_error_frame_translates_to_explicit_kind() -> None:
    """The unified ``stream_error`` frame ends the stream as a typed provider failure."""
    from chrys.foundation.errors import ProviderResponseError
    from chrys.foundation.errors.kinds import ErrorKind
    from chrys.service.aixcoding.gateway_status import read

    client = await _client(_sse(CHUNK, STREAM_ERROR, "data:  [DONE]"))
    try:
        with pytest.raises(ProviderResponseError) as caught:
            await _updates(client)
    finally:
        await client.aclose()

    translated = caught.value
    assert translated.code == "STREAM_DATA_ERROR"
    assert translated.provider_message == "上游流式响应异常"
    assert translated.retryable is True
    assert translated.kind is ErrorKind.SERVER_ERROR
    assert translated.__cause__ is not None
    # The message the turn shows carries the gateway's own Chinese copy.
    assert "上游流式响应异常" in str(translated)
    carrier = read(translated)
    assert carrier is not None
    assert carrier.status == 502
    assert carrier.err_code == "STREAM_DATA_ERROR"


def test_gateway_failure_is_logged_with_status_and_trace(
    detail_records: list[Any],
) -> None:
    """The file-only detail channel records status, errCode and traceId for audit."""
    from chrys.service.aixcoding.gateway_status import translate_gateway_failure

    error = translate_gateway_failure(
        _gateway_error(
            {"code": 502, "err_code": "STREAM_DATA_ERROR", "message": "上游流式响应异常", "traceId": "trace-9"}
        )
    )
    assert error is not None

    messages = [record.getMessage() for record in detail_records]
    assert any(
        "网关统一状态码失败" in message and "status=502" in message and "errCode=STREAM_DATA_ERROR" in message
        for message in messages
    )
    assert any("traceId=trace-9" in message for message in messages)


async def test_permission_denied_maps_to_auth_failed() -> None:
    """A 403 errCode is an auth failure no retry fixes, with the unified status attached."""
    from chrys.foundation.errors import ProviderResponseError, is_retryable
    from chrys.foundation.errors.kinds import ErrorKind
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    error = _gateway_error({"code": "MODEL_PERMISSION_DENIED", "message": "您没有该模型的访问权限"})
    with pytest.raises(ProviderResponseError) as caught:
        async for _ in guard_queue_frames(_failing(error)):
            pass

    translated = caught.value
    assert translated.kind is ErrorKind.AUTH_FAILED
    assert translated.retryable is False
    assert is_retryable(translated) is False
    assert translated.provider_message == "您没有该模型的访问权限"


async def test_unknown_err_code_falls_back_to_status_kind() -> None:
    """An errCode the spec adds later degrades to its numeric status's coarse kind."""
    from chrys.foundation.errors.kinds import ErrorKind
    from chrys.service.aixcoding.gateway_status import translate_gateway_failure

    duplicate = translate_gateway_failure(_gateway_error({"code": 409, "err_code": "FUTURE_CODE", "message": "m"}))
    assert duplicate is not None
    assert duplicate.kind is ErrorKind.REQUEST_REJECTED
    assert duplicate.retryable is False

    upstream = translate_gateway_failure(_gateway_error({"code": 502, "err_code": "OTHER_FUTURE", "message": "m"}))
    assert upstream is not None
    assert upstream.kind is ErrorKind.SERVER_ERROR
    assert upstream.retryable is True


async def test_queue_rejection_frame_carries_the_unified_code() -> None:
    """The queue rejection shape (string code, traceId) translates with its trace attached."""
    from chrys.service.aixcoding.gateway_status import read, translate_gateway_failure

    error = translate_gateway_failure(
        _gateway_error({"code": "QUEUE_FULL", "message": "模型排队已满，请稍后重试", "traceId": "trace-full-1"})
    )
    assert error is not None
    assert error.code == "QUEUE_FULL"
    assert error.retryable is True
    carrier = read(error)
    assert carrier is not None
    assert carrier.status == 429
    assert carrier.trace_id == "trace-full-1"


def test_failure_facts_carry_gateway_fields() -> None:
    """The classifier's facts surface the unified status, errCode and traceId."""
    from chrys.foundation.errors import failure_facts
    from chrys.service.aixcoding.gateway_status import translate_gateway_failure

    error = translate_gateway_failure(
        _gateway_error(
            {"code": 502, "err_code": "STREAM_DATA_ERROR", "message": "上游流式响应异常", "traceId": "trace-9"}
        )
    )
    assert error is not None

    facts = failure_facts(error)
    assert facts is not None
    assert facts.status_code == 502
    assert facts.err_code == "STREAM_DATA_ERROR"
    assert facts.trace_id == "trace-9"


def test_failure_facts_without_a_carrier_stay_none() -> None:
    """A failure that is not the gateway's keeps today's shape: no new fields."""
    import httpx
    from openai import APIError

    from chrys.foundation.errors import failure_facts

    error = APIError(
        "bad key",
        request=httpx.Request("POST", "http://llm.test/v1/chat/completions"),
        body={"code": "invalid_api_key", "message": "Incorrect API key"},
    )
    facts = failure_facts(error)
    assert facts is not None
    assert facts.status_code is None
    assert facts.err_code is None
    assert facts.trace_id is None


def test_failure_facts_survive_a_malformed_carrier() -> None:
    """A garbage carrier degrades to today's shape instead of breaking the classifier."""
    from chrys.foundation.errors import ProviderResponseError, failure_facts

    error = ProviderResponseError("X", "boom", retryable=True)
    error.aixcoding_gateway_failure = object()
    facts = failure_facts(error)
    assert facts is not None
    assert facts.status_code is None
    assert facts.err_code is None
    assert facts.trace_id is None


def test_failure_fields_omit_contract_fields_without_gateway_origin() -> None:
    """A plain provider failure (no gateway carrier) never emits the three contract fields."""
    from chrys.app.acp.errors import failure_fields
    from chrys.foundation.errors.kinds import ErrorKind
    from chrys.foundation.models.failures import FailureFacts

    # Another provider's own 429: the same numbers, but not the gateway's.
    facts = FailureFacts(kind=ErrorKind.RATE_LIMITED, retryable=True, status_code=429)
    fields = failure_fields(facts)
    assert "httpStatus" not in fields
    assert "providerCode" not in fields
    assert "requestId" not in fields
    assert fields["statusCode"] == 429  # the legacy display field keeps its value

    # An overlong errCode is dropped rather than truncated into a fake id.
    long_code = "X" * 65
    facts = FailureFacts(kind=ErrorKind.SERVER_ERROR, retryable=True, status_code=502, err_code=long_code)
    fields = failure_fields(facts)
    assert "providerCode" not in fields
    assert "httpStatus" in fields  # still gateway-sourced: the numeric status goes out


def test_failure_fields_emit_desktop_contract() -> None:
    """The ACP failure report carries the desktop wire contract's three fields."""
    from chrys.app.acp.errors import failure_fields
    from chrys.foundation.errors.kinds import ErrorKind
    from chrys.foundation.models.failures import FailureFacts

    facts = FailureFacts(kind=ErrorKind.SERVER_ERROR, retryable=True, status_code=502, err_code="STREAM_DATA_ERROR")
    fields = failure_fields(facts)
    assert fields["httpStatus"] == 502
    assert fields["providerCode"] == "STREAM_DATA_ERROR"
    assert "requestId" not in fields  # no traceId named: the field is omitted, not null
    assert fields["kind"] == "server_error"
    assert fields["retryable"] is True
    assert fields["statusCode"] == 502

    traced = FailureFacts(
        kind=ErrorKind.AUTH_FAILED,
        retryable=False,
        status_code=403,
        err_code="MODEL_PERMISSION_DENIED",
        trace_id="trace-1",
    )
    fields = failure_fields(traced)
    assert fields["httpStatus"] == 403
    assert fields["providerCode"] == "MODEL_PERMISSION_DENIED"
    assert fields["requestId"] == "trace-1"

    unclassified = failure_fields(None)
    assert "httpStatus" not in unclassified
    assert "providerCode" not in unclassified
    assert "requestId" not in unclassified


def test_jsonresult_payload_reads_top_level_message() -> None:
    """The non-stream JsonResult contract B body reads through the public envelope rules."""
    from chrys.foundation.errors import ProviderResponseError

    error = ProviderResponseError.from_body(
        {"success": False, "code": 429, "message": "模型排队已满，请稍后重试"},
        fallback_code="unknown",
        fallback_message="请求失败",
    )
    assert error.code == "429"
    assert error.provider_message == "模型排队已满，请稍后重试"


def test_non_gateway_numeric_body_is_not_translated() -> None:
    """A numeric-only in-band body (another provider's shape) never reads as the gateway's."""
    from chrys.service.aixcoding.gateway_status import translate_gateway_failure

    assert translate_gateway_failure(_gateway_error({"code": 502, "message": "boom"})) is None
    assert translate_gateway_failure(_gateway_error({"code": "invalid_api_key", "message": "no"})) is None
    assert translate_gateway_failure(_gateway_error({"err_code": ""})) is None
    assert translate_gateway_failure(_gateway_error({"message": "no code at all"})) is None


def test_out_of_range_status_with_an_err_code_stays_unknown() -> None:
    """An errCode-marked body whose numeric status is out of the HTTP range stays an unknown, transient failure."""
    from chrys.foundation.errors.kinds import ErrorKind
    from chrys.service.aixcoding.gateway_status import read, translate_gateway_failure

    error = translate_gateway_failure(_gateway_error({"code": 42, "err_code": "ODD", "message": "m"}))
    assert error is not None
    # kind=None on the verdict lands as the classifier's UNKNOWN once stored.
    assert error.kind is ErrorKind.UNKNOWN
    assert error.retryable is True
    carrier = read(error)
    assert carrier is not None
    assert carrier.status is None
