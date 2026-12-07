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


async def test_unknown_err_code_at_408_is_not_retryable() -> None:
    """An unknown errCode riding 408 conservatively never auto-retries (owner ruling 2026-12-02).

    408 covers both the gateway's six retryable timeout codes and terminal
    queue rejections such as ``QUEUE_TIMEOUT``; an unknown errCode cannot tell
    them apart, so the fallback kind (``request_rejected``, a final kind) must
    keep the classifier from retrying it.
    """
    from chrys.foundation.errors import classify_error, is_retryable
    from chrys.foundation.errors.kinds import ErrorKind
    from chrys.service.aixcoding.gateway_status import translate_gateway_failure

    translated = translate_gateway_failure(_gateway_error({"code": 408, "err_code": "FUTURE_TIMEOUT", "message": "m"}))
    assert translated is not None
    assert translated.kind is ErrorKind.REQUEST_REJECTED
    assert translated.retryable is False

    # The classifier — the real retry lane's judge — agrees with the table.
    verdict = classify_error(translated)
    assert verdict.kind is ErrorKind.REQUEST_REJECTED
    assert is_retryable(translated) is False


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


# --- out-of-band HTTP observer (gateway_status.outband) ---


def _observer_context() -> Any:
    import httpx

    from chrys.service.aixcoding.llm_call_interception import HttpCallContext

    request = httpx.Request("POST", "http://llm.test/v1/chat/completions")
    return HttpCallContext.from_request(request, provider="csas-gateway", model="chat-m")


async def test_outband_json_result_body_is_logged(detail_records: list[Any]) -> None:
    """A contract-B 4xx body (JsonResult with success=false) reaches the detail log."""
    import httpx

    from chrys.service.aixcoding.gateway_status import OutbandGatewayObserver

    body = httpx.Response(422, json={"success": False, "code": 422, "message": "模型不能为空"}).content
    observer = OutbandGatewayObserver()
    assert await observer.before_response_body(_observer_context(), 422, httpx.Headers(), body) is None

    logged = [record.getMessage() for record in detail_records if "网关带外错误" in record.getMessage()]
    assert len(logged) == 1
    assert "status=422" in logged[0]
    assert "errCode=None" in logged[0]  # contract B never carries an errCode
    assert "traceId=None" in logged[0]
    assert "模型不能为空" in logged[0]
    assert "provider=csas-gateway" in logged[0]


async def test_outband_error_contract_body_is_logged(detail_records: list[Any]) -> None:
    """A contract-A 4xx body with a known errCode logs the errCode and the traceId."""
    import httpx

    from chrys.service.aixcoding.gateway_status import OutbandGatewayObserver

    body = httpx.Response(
        429,
        json={"error": {"code": "QUEUE_FULL", "message": "模型排队已满，请稍后重试", "traceId": "trace-full-9"}},
    ).content
    observer = OutbandGatewayObserver()
    assert await observer.before_response_body(_observer_context(), 429, httpx.Headers(), body) is None

    logged = [record.getMessage() for record in detail_records if "网关带外错误" in record.getMessage()]
    assert len(logged) == 1
    assert "status=429" in logged[0]
    assert "errCode=QUEUE_FULL" in logged[0]
    assert "traceId=trace-full-9" in logged[0]
    assert "模型排队已满" in logged[0]


async def test_outband_foreign_error_body_is_not_logged(detail_records: list[Any]) -> None:
    """Another provider's error envelope (an unknown string code) stays unlogged."""
    import httpx

    from chrys.service.aixcoding.gateway_status import OutbandGatewayObserver

    body = httpx.Response(
        401,
        json={"error": {"code": "invalid_api_key", "message": "Incorrect API key", "type": "invalid_request_error"}},
    ).content
    observer = OutbandGatewayObserver()
    assert await observer.before_response_body(_observer_context(), 401, httpx.Headers(), body) is None

    assert not [record for record in detail_records if "网关带外错误" in record.getMessage()]


async def test_outband_success_and_non_json_bodies_are_not_logged(detail_records: list[Any]) -> None:
    """A 2xx answer and a non-JSON body never reach the log, whatever they carry."""
    import httpx

    from chrys.service.aixcoding.gateway_status import OutbandGatewayObserver

    observer = OutbandGatewayObserver()
    contradictory = httpx.Response(200, json={"success": False, "code": 422, "message": "矛盾体"}).content
    assert await observer.before_response_body(_observer_context(), 200, httpx.Headers(), contradictory) is None
    assert (
        await observer.before_response_body(_observer_context(), 502, httpx.Headers(), b"<html>bad gateway</html>")
        is None
    )

    assert not [record for record in detail_records if "网关带外错误" in record.getMessage()]


async def test_outband_observer_never_changes_a_response() -> None:
    """Both declared callbacks return None: the framework keeps the body and the stream."""
    import httpx

    from chrys.service.aixcoding.gateway_status import OutbandGatewayObserver

    observer = OutbandGatewayObserver()
    body = httpx.Response(422, json={"success": False, "code": 422, "message": "x"}).content
    assert await observer.before_response_body(_observer_context(), 422, httpx.Headers(), body) is None
    assert await observer.before_sse_event(_observer_context(), 200, httpx.Headers(), b"event:x\ndata:y\n\n") is None


def test_install_outband_observer_registers_the_policy() -> None:
    """The startup task's install call puts the observer in the policy slot, twice over."""
    from chrys.service.aixcoding.gateway_status import OutbandGatewayObserver, install_outband_observer
    from chrys.service.aixcoding.llm_call_interception import get_http_policy, set_http_policy

    try:
        install_outband_observer()
        assert isinstance(get_http_policy(), OutbandGatewayObserver)
        install_outband_observer()  # re-registration replaces, never breaks
        assert isinstance(get_http_policy(), OutbandGatewayObserver)
    finally:
        set_http_policy(None)
    assert get_http_policy() is None


async def test_outband_observer_runs_through_the_framework(detail_records: list[Any]) -> None:
    """Registered as the policy, the observer logs a contract-B failure for real."""
    import httpx

    from chrys.service.aixcoding.gateway_status import OutbandGatewayObserver
    from chrys.service.aixcoding.llm_call_interception import set_http_policy
    from chrys.service.aixcoding.llm_call_interception.hooks import build_http_hooks

    async def handler(request: Any) -> Any:
        return httpx.Response(422, json={"success": False, "code": 422, "message": "模型不能为空"})

    try:
        set_http_policy(OutbandGatewayObserver())
        hooks = build_http_hooks(provider="csas-gateway", model="chat-m")
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler), event_hooks=hooks) as client:
            response = await client.post("http://llm.test/v1/chat/completions", json={"model": "m"})
        assert response.status_code == 422
        assert response.json()["message"] == "模型不能为空"  # observation left the body intact
    finally:
        set_http_policy(None)

    logged = [record.getMessage() for record in detail_records if "网关带外错误" in record.getMessage()]
    assert len(logged) == 1
    assert "status=422" in logged[0]


async def test_outband_observer_leaves_streams_untouched(detail_records: list[Any]) -> None:
    """A stream passes through the observer byte-for-byte, with no mismatch noise."""
    import httpx

    from chrys.service.aixcoding.gateway_status import OutbandGatewayObserver
    from chrys.service.aixcoding.llm_call_interception import set_http_policy
    from chrys.service.aixcoding.llm_call_interception.hooks import build_http_hooks

    sse = (
        "event:stream_error\n"
        'data:  {"error":{"code":502,"err_code":"STREAM_DATA_ERROR","message":"上游流式响应异常"}}\n\n'
    ).encode()

    async def handler(request: Any) -> Any:
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=sse)

    try:
        set_http_policy(OutbandGatewayObserver())
        hooks = build_http_hooks(provider="csas-gateway", model="chat-m")
        async with (
            httpx.AsyncClient(transport=httpx.MockTransport(handler), event_hooks=hooks) as client,
            client.stream("POST", "http://llm.test/v1/chat/completions") as response,
        ):
            chunks = [chunk async for chunk in response.aiter_bytes()]
    finally:
        set_http_policy(None)

    assert b"STREAM_DATA_ERROR" in b"".join(chunks)  # the stream arrives intact
    assert not [record for record in detail_records if "mismatch" in record.getMessage()]
