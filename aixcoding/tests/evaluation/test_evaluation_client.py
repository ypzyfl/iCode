# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Submit-client tests: endpoint per environment, wire payload, verdicts and logging.

The HTTP client is an ``httpx.MockTransport``: no network, and the handler sees
the exact request (method, URL, headers, body) the product would send.

Design: aixcoding/docs/batches/user-evaluation/design.md §提交流程 / §日志
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Iterator
from typing import Any

import httpx
import pytest

import chrys.service.aixcoding.evaluation.client as client
from chrys.kernel.aixcoding.auth.types import AccountInfo, Environment
from chrys.service.aixcoding.evaluation.client import (
    COMMENT_MAX_LENGTH,
    EvaluationAnswers,
    SubmitOutcome,
    build_payload,
    evaluation_url,
    os_name,
    submit,
)

TOKEN = "secret-token-value"
ACCOUNT = AccountInfo(ehr="12345678", name="张三", dept_id="D-1", dept_name="示例部门")
ANSWERS = EvaluationAnswers(satisfaction_score=9, efficiency_score=8, hv_engagement=60, comment="  有帮助\n")
PAYLOAD = build_payload(ANSWERS, account=ACCOUNT, version="0.1.0")

WIRE_FIELDS = {
    "satisfactionScore",
    "efficiencyScore",
    "hvEngagement",
    "evaluationComment",
    "channel",
    "deptId",
    "deptName",
    "ehr",
    "osName",
    "version",
    "name",
}


def _client(handler: Any) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.parametrize(
    ("environment", "expected"),
    [
        (Environment.PROD, "http://82.187.34.98/csas/web/evaluation/add"),
        (Environment.DEV, "http://81.89.182.150/csas/web/evaluation/add"),
        (Environment.LOCAL, "http://localhost:7777/csas/web/evaluation/add"),
    ],
)
def test_url_per_environment(environment: Environment, expected: str) -> None:
    assert evaluation_url(environment, environ={}) == expected


def test_url_follows_the_login_origin_override() -> None:
    environ = {client.resolve_endpoints.__globals__["SERVER_URL_VARIABLE"]: "http://127.0.0.1:7779"}
    assert evaluation_url(Environment.PROD, environ=environ) == "http://127.0.0.1:7779/csas/web/evaluation/add"


@pytest.mark.parametrize(("platform", "expected"), [("win32", "windows"), ("darwin", "macos"), ("linux", "linux")])
def test_os_name(monkeypatch: pytest.MonkeyPatch, platform: str, expected: str) -> None:
    monkeypatch.setattr(sys, "platform", platform)
    assert os_name() == expected


def test_payload_carries_the_eleven_wire_fields() -> None:
    assert set(PAYLOAD) == WIRE_FIELDS
    assert PAYLOAD["evaluationComment"] == "有帮助"
    assert PAYLOAD["channel"] == "cli"
    assert PAYLOAD["ehr"] == "12345678"
    assert PAYLOAD["name"] == "张三"
    assert PAYLOAD["deptId"] == "D-1"
    assert PAYLOAD["deptName"] == "示例部门"
    assert PAYLOAD["version"] == "0.1.0"
    assert PAYLOAD["hvEngagement"] == 60


async def test_request_carries_headers_and_eleven_fields() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"success": True, "message": "success", "code": 200, "result": {}})

    outcome = await submit(TOKEN, PAYLOAD, url="http://mock/csas/web/evaluation/add", http=_client(handler))
    assert outcome is SubmitOutcome.SUCCESS
    (request,) = seen
    assert request.method == "POST"
    assert str(request.url) == "http://mock/csas/web/evaluation/add"
    assert request.headers["token"] == TOKEN
    assert request.headers["content-type"] == "application/json"
    assert set(request.read()) and set(__import__("json").loads(request.content)) == WIRE_FIELDS


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (httpx.Response(200, json={"success": True, "code": 200}), SubmitOutcome.SUCCESS),
        (httpx.Response(201, json={"success": True, "code": 200}), SubmitOutcome.SUCCESS),
        (httpx.Response(200, json={"success": False, "code": 200}), SubmitOutcome.FAILED),
        (httpx.Response(200, json={"success": True, "code": 500}), SubmitOutcome.FAILED),
        (httpx.Response(200, json={"message": "no envelope"}), SubmitOutcome.FAILED),
        (httpx.Response(500, json={"success": True, "code": 200}), SubmitOutcome.FAILED),
        (httpx.Response(401, json={"success": False}), SubmitOutcome.UNAUTHORIZED),
        (httpx.Response(403, json={"success": False}), SubmitOutcome.FAILED),
        (httpx.Response(200, text="<html>proxy</html>"), SubmitOutcome.FAILED),
    ],
)
async def test_success_requires_status_success_and_code(response: httpx.Response, expected: SubmitOutcome) -> None:
    outcome = await submit(TOKEN, PAYLOAD, url="http://mock/x", http=_client(lambda _request: response))
    assert outcome is expected


async def test_network_error_is_failure() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out")

    outcome = await submit(TOKEN, PAYLOAD, url="http://mock/x", http=_client(handler))
    assert outcome is SubmitOutcome.FAILED


class _Collector(logging.Handler):
    """Capture records straight off a logger: ``aixcoding.detail.*`` does not propagate to the root."""

    def __init__(self) -> None:
        super().__init__(level=1)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def detail_records() -> Iterator[list[logging.LogRecord]]:
    collector = _Collector()
    logger = logging.getLogger("aixcoding.detail.evaluation")
    previous_level = logger.level
    # The subtree's effective level is the sink's business; the test reads everything
    # (the detail records ride level 5, below DEBUG).
    logger.setLevel(1)
    logger.addHandler(collector)
    try:
        yield collector.records
    finally:
        logger.removeHandler(collector)
        logger.setLevel(previous_level)


async def test_request_and_response_logged_to_detail_only(
    caplog: pytest.LogCaptureFixture, detail_records: list[logging.LogRecord]
) -> None:
    caplog.set_level(logging.DEBUG, logger="aixcoding.evaluation")
    await submit(
        TOKEN, PAYLOAD, url="http://mock/csas/web/evaluation/add", http=_client(lambda _r: httpx.Response(500))
    )
    detail = [record.getMessage() for record in detail_records]
    main = [record.getMessage() for record in caplog.records]
    assert any("POST http://mock/csas/web/evaluation/add" in message for message in detail)
    assert any("HTTP 500" in message for message in detail)
    assert main == ["用户评价提交失败，可重试。"]


async def test_submit_result_is_double_written(
    caplog: pytest.LogCaptureFixture, detail_records: list[logging.LogRecord]
) -> None:
    caplog.set_level(logging.DEBUG, logger="aixcoding.evaluation")
    await submit(
        TOKEN,
        PAYLOAD,
        url="http://mock/x",
        http=_client(lambda _r: httpx.Response(200, json={"success": True, "code": 200})),
    )
    assert [record.getMessage() for record in caplog.records] == ["用户评价提交成功。"]
    assert [record.getMessage() for record in detail_records][-1] == "用户评价提交成功。"


async def test_logs_exclude_token_and_body(
    caplog: pytest.LogCaptureFixture, detail_records: list[logging.LogRecord]
) -> None:
    caplog.set_level(logging.DEBUG, logger="aixcoding.evaluation")
    answers = EvaluationAnswers(9, 8, 60, comment="隐私内容不得出现在日志里")
    payload = build_payload(answers, account=ACCOUNT, version="0.1.0")
    await submit(TOKEN, payload, url="http://mock/x", http=_client(lambda _r: httpx.Response(200, json={})))
    await submit(TOKEN, payload, url="http://mock/x", http=_client(lambda _r: httpx.Response(401)))
    messages = [record.getMessage() for record in caplog.records + detail_records]
    joined = "\n".join(messages)
    for secret in (TOKEN, "张三", "12345678", "示例部门", "隐私内容不得出现在日志里", "D-1"):
        assert secret not in joined
    assert any("共 12 字" in message for message in messages)


async def test_transport_failure_logs_the_exception_class_only(detail_records: list[logging.LogRecord]) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout(f"request to http://mock/x with token {TOKEN} failed")

    await submit(TOKEN, PAYLOAD, url="http://mock/x", http=_client(handler))
    joined = "\n".join(record.getMessage() for record in detail_records)
    assert "ConnectTimeout" in joined
    assert TOKEN not in joined


def test_comment_limit_constant() -> None:
    assert COMMENT_MAX_LENGTH == 500
