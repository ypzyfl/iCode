# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Behavior anchors for the 8-digit gateway codes (llm-status-code-v2).

Every assertion drives production code: the real code table, the real
translator, the real out-of-band observer, the real carrier and the real
``failure_fields``. Only the *inputs* are constructed (a bare exception carrying
the body/headers the SDK would have), because the SDK's own raise path is already
anchored by the v1 test file.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest

from chrys.app.acp.errors import failure_fields
from chrys.foundation.models.failures import FailureFacts
from chrys.service.aixcoding.gateway_status import attach_outband_failure, read, translate_gateway_failure
from chrys.service.aixcoding.gateway_status.codes import is_gateway_code, unified_code_of, verdict_for
from chrys.service.aixcoding.gateway_status.outband import OutbandGatewayObserver, header_code


class _Bare(Exception):
    """A provider-shaped failure: the SDK exception's fields, nothing else."""

    def __init__(self, body: Any = None, *, status: int | None = None, headers: Any = None) -> None:
        super().__init__("gateway said no")
        if body is not None:
            self.body = body
        if status is not None:
            self.status_code = status
        if headers is not None:
            self.response = httpx.Response(status or 500, headers=headers, request=httpx.Request("POST", "http://x/"))


class _Context:
    """The HTTP policy's call context, with only the fields the observer logs."""

    provider = "openai"
    model = "m"
    request_attempt_id = "attempt-1"


# --- T1/T2/T3: the code table -------------------------------------------------


@pytest.mark.parametrize(
    ("code", "legacy", "status", "kind", "retryable"),
    [
        ("S00QA001", "INVALID_REQUEST", 422, "request_rejected", False),
        ("S00QA004", "INVALID_MODEL", 404, "request_rejected", False),
        ("S00QB001", "UPSTREAM_TIMEOUT", 408, "request_rejected", True),
        ("S00QB002", "UPSTREAM_ERROR", 502, "server_error", True),
        ("S00QB007", "CLIENT_STOP", 418, "request_rejected", False),
        ("S00QB008", "NETWORK_ERROR", 499, "connection_lost", False),
        ("S00QB012", "", 429, "rate_limited", True),
        ("S00QP001", "MODEL_PERMISSION_DENIED", 403, "auth_failed", False),
        ("S00QQ001", "QUEUE_FULL", 429, "rate_limited", True),
        ("S00QQ002", "QUEUE_TIMEOUT", 408, "request_rejected", False),
        ("S00QQ003", "QUEUE_DUPLICATE", 409, "request_rejected", False),
        ("S00QQ005", "QUEUE_CONTINUATION_ERROR", 502, "server_error", True),
        ("S00QQ008", "INVALID_REQUEST", 400, "request_rejected", False),
    ],
)
def test_unified_codes_map_to_legacy_verdicts(code: str, legacy: str, status: int, kind: str, retryable: bool) -> None:
    verdict = verdict_for(code, None)
    assert verdict.unified_code == code
    assert verdict.err_code == legacy
    assert verdict.status == status
    assert str(verdict.kind) == kind
    assert verdict.retryable is retryable


def test_shared_legacy_name_keeps_first_reverse_mapping() -> None:
    assert unified_code_of("INVALID_REQUEST") == "S00QA001"


def test_transparent_prefixes() -> None:
    um = verdict_for("S00UM1001", None)
    assert (um.status, str(um.kind), um.retryable, um.err_code) == (502, "server_error", True, "STREAM_DATA_ERROR")
    un_timeout = verdict_for("S00UN504", None)
    assert (un_timeout.status, str(un_timeout.kind), un_timeout.err_code) == (
        408,
        "request_rejected",
        "STREAM_GATEWAY_TIMEOUT",
    )
    un_error = verdict_for("S00UN502", None)
    assert (un_error.status, str(un_error.kind), un_error.err_code) == (502, "server_error", "STREAM_DATA_ERROR")


def test_unknown_unified_code_degrades_to_status() -> None:
    verdict = verdict_for("S00QA099", 403)
    assert verdict.unified_code == "S00QA099"
    assert verdict.err_code == ""
    assert verdict.status == 403
    assert str(verdict.kind) == "auth_failed"
    assert verdict.retryable is False


def test_unknown_in_band_code_is_preserved_and_logged(detail_records: list[Any]) -> None:
    translated = translate_gateway_failure(
        _Bare({"code": 403, "error_code": "S00QA099", "message": "future gateway failure"})
    )

    assert translated is not None
    carrier = read(translated)
    assert carrier is not None
    assert (carrier.unified_code, carrier.err_code, carrier.status) == ("S00QA099", "", 403)
    assert any("网关未知状态码：code=S00QA099 status=403" in record.getMessage() for record in detail_records)


# --- T4/T5: in-band translation ----------------------------------------------


@pytest.mark.parametrize("field", ["error_code", "err_code"])
def test_frame_field_spellings(field: str) -> None:
    body = {"code": 429, field: "S00QQ001", "message": "模型排队已满，请稍后重试"}
    translated = translate_gateway_failure(_Bare(body))
    assert translated is not None
    assert translated.kind is not None
    assert translated.retryable is True
    carrier = read(translated)
    assert carrier is not None
    assert (carrier.err_code, carrier.unified_code, carrier.status) == ("QUEUE_FULL", "S00QQ001", 429)


@pytest.mark.parametrize(
    ("body", "legacy", "kind", "retryable"),
    [
        ({"code": "QUEUE_FULL", "message": "满"}, "QUEUE_FULL", "rate_limited", True),
        ({"err_code": "QUEUE_TIMEOUT", "message": "超时"}, "QUEUE_TIMEOUT", "request_rejected", False),
        (
            {"code": 403, "err_code": "MODEL_PERMISSION_DENIED", "message": "无权限"},
            "MODEL_PERMISSION_DENIED",
            "auth_failed",
            False,
        ),
    ],
)
def test_legacy_frame_shapes_unchanged(body: dict[str, Any], legacy: str, kind: str, retryable: bool) -> None:
    translated = translate_gateway_failure(_Bare(body))
    assert translated is not None
    assert translated.code == legacy
    assert str(translated.kind) == kind
    assert translated.retryable is retryable
    carrier = read(translated)
    assert carrier is not None
    assert carrier.err_code == legacy


def test_numeric_code_alone_is_not_a_gateway_failure() -> None:
    assert translate_gateway_failure(_Bare({"code": 429, "message": "slow down"})) is None


def test_llm_code_is_not_a_gateway_field() -> None:
    # Settled with the other clients on 2026-12-08: the 8-digit codes ride
    # ``error_code``; the spec's stray ``llm_code`` heading is not a field.
    assert translate_gateway_failure(_Bare({"code": 502, "llm_code": "S00UM1001"})) is None


# --- T6: out-of-band observation ---------------------------------------------


@pytest.mark.parametrize("header", ["x-csas-status-code", "x-csas-staus-code"])
def test_outband_reads_status_header(header: str) -> None:
    body = json.dumps({"success": False, "code": 429, "message": "模型排队已满，请稍后重试"}).encode()
    observer = OutbandGatewayObserver()
    asyncio.run(observer.before_response_body(_Context(), 500, httpx.Headers({header: "S00QQ001"}), body))
    assert header_code(httpx.Headers({header: "S00QQ001"})) == "S00QQ001"
    assert header_code(httpx.Headers({})) is None


def test_outband_reads_contract_a_code(detail_records: list[Any]) -> None:
    body = json.dumps({"error": {"code": "S00QQ001", "message": "满", "traceId": "t-1"}}).encode()
    observer = OutbandGatewayObserver()
    # Observation only: no exception, no change — the call must simply not raise.
    asyncio.run(observer.before_response_body(_Context(), 429, httpx.Headers({}), body))

    assert any(
        "网关带外错误" in record.getMessage()
        and "code=S00QQ001" in record.getMessage()
        and "errCode=QUEUE_FULL" in record.getMessage()
        for record in detail_records
    )


def test_outband_logs_unknown_contract_a_code(detail_records: list[Any]) -> None:
    body = json.dumps({"error": {"code": "S00QQ099", "message": "future", "traceId": "t-2"}}).encode()
    observer = OutbandGatewayObserver()

    asyncio.run(observer.before_response_body(_Context(), 429, httpx.Headers({}), body))

    assert any(
        "网关带外错误" in record.getMessage() and "code=S00QQ099" in record.getMessage() for record in detail_records
    )


# --- T7/T8: the carrier on an out-of-band failure -----------------------------


def test_outband_attach_from_exception() -> None:
    exc = _Bare(
        {"success": False, "code": 429, "error": {"code": "QUEUE_FULL", "traceId": "t-9"}},
        status=429,
        headers={"x-csas-status-code": "S00QQ001"},
    )
    attach_outband_failure(exc)
    carrier = read(exc)
    assert carrier is not None
    assert (carrier.status, carrier.err_code, carrier.unified_code, carrier.trace_id) == (
        429,
        "QUEUE_FULL",
        "S00QQ001",
        "t-9",
    )


def test_outband_attach_maps_legacy_code_to_unified(detail_records: list[Any]) -> None:
    """A legacy-only contract-A body still reaches ACP and the log with its known 8-digit counterpart."""
    exc = _Bare(
        {"success": False, "code": 429, "error": {"code": "QUEUE_FULL", "traceId": "t-9"}},
        status=429,
    )
    attach_outband_failure(exc)
    carrier = read(exc)
    assert carrier is not None
    assert (carrier.err_code, carrier.unified_code) == ("QUEUE_FULL", "S00QQ001")
    assert any(
        "code=S00QQ001" in record.getMessage() and "errCode=QUEUE_FULL" in record.getMessage()
        for record in detail_records
    )


def test_outband_attach_preserves_and_logs_unknown_code(detail_records: list[Any]) -> None:
    exc = _Bare(
        {"error": {"code": "S00QQ099", "message": "future", "traceId": "t-10"}},
        status=429,
    )

    attach_outband_failure(exc)

    carrier = read(exc)
    assert carrier is not None
    assert (carrier.unified_code, carrier.err_code, carrier.status, carrier.trace_id) == (
        "S00QQ099",
        "",
        429,
        "t-10",
    )
    assert any("网关未知状态码：code=S00QQ099 status=429" in record.getMessage() for record in detail_records)


def test_attach_does_not_overwrite() -> None:
    exc = _Bare({"error": {"code": "S00QQ001"}}, status=429, headers={"x-csas-status-code": "S00QB012"})
    attach_outband_failure(exc)
    first = read(exc)
    attach_outband_failure(exc)
    assert read(exc) == first


def test_attach_ignores_non_gateway_failures() -> None:
    exc = _Bare({"error": {"code": "invalid_request_error"}}, status=400)
    attach_outband_failure(exc)
    assert read(exc) is None


# --- T14/T15: the ACP fields -------------------------------------------------


def test_error_code_added_beside_provider_code() -> None:
    facts = FailureFacts(
        kind=verdict_for("S00QQ001", None).kind,  # type: ignore[arg-type]
        retryable=True,
        status_code=429,
        err_code="QUEUE_FULL",
        trace_id="t-1",
        unified_code="S00QQ001",
    )
    fields = failure_fields(facts, None, None)
    assert fields["providerCode"] == "QUEUE_FULL"
    assert fields["errorCode"] == "S00QQ001"
    assert fields["httpStatus"] == 429
    assert fields["requestId"] == "t-1"


def test_qq008_keeps_legacy_provider_code() -> None:
    verdict = verdict_for("S00QQ008", None)
    facts = FailureFacts(
        kind=verdict.kind,  # type: ignore[arg-type]
        retryable=verdict.retryable,
        status_code=verdict.status,
        err_code=verdict.err_code,
        unified_code=verdict.unified_code,
    )

    fields = failure_fields(facts, None, None)

    assert fields["providerCode"] == "INVALID_REQUEST"
    assert fields["errorCode"] == "S00QQ008"
    assert fields["httpStatus"] == 400


def test_unknown_unified_code_is_not_a_legacy_provider_code() -> None:
    verdict = verdict_for("S00QQ099", 429)
    facts = FailureFacts(
        kind=verdict.kind,  # type: ignore[arg-type]
        retryable=verdict.retryable,
        status_code=verdict.status,
        err_code=verdict.err_code,
        unified_code=verdict.unified_code,
    )

    fields = failure_fields(facts, None, None)

    assert fields["errorCode"] == "S00QQ099"
    assert "providerCode" not in fields


def test_error_code_absent_without_carrier() -> None:
    facts = FailureFacts(kind=verdict_for("QUEUE_TIMEOUT", None).kind, retryable=False, status_code=408)  # type: ignore[arg-type]
    fields = failure_fields(facts, None, None)
    assert "errorCode" not in fields
    assert "providerCode" not in fields


def test_unified_only_scene_still_reports_code() -> None:
    # S00QB012 (QPS throttling) has no legacy errCode: providerCode stays absent,
    # errorCode must still reach the wire.
    facts = FailureFacts(
        kind=verdict_for("S00QB012", None).kind,  # type: ignore[arg-type]
        retryable=True,
        status_code=429,
        unified_code="S00QB012",
    )
    fields = failure_fields(facts, None, None)
    assert fields["errorCode"] == "S00QB012"
    assert "providerCode" not in fields


def test_is_gateway_code_covers_both_vocabularies() -> None:
    assert is_gateway_code("QUEUE_FULL")
    assert is_gateway_code("S00QQ001")
    assert is_gateway_code("S00QQ099")
    assert is_gateway_code("S00UM1001")
    assert not is_gateway_code("rate_limit_exceeded")
