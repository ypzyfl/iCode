# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""HTTP client for the AIxCoding user-evaluation endpoint.

One ``POST`` + ``application/json`` call to ``/csas/web/evaluation/add`` on the
host the login service lives on (same environment tier, same origin override),
authenticated by the login token in a ``token`` header. The outcome is one of
three verdicts:

``SUCCESS``
    HTTP 2xx and the envelope says ``success: true`` / ``code: 200``.
``UNAUTHORIZED``
    HTTP 401 -- the login no longer holds.
``FAILED``
    Anything else: other status codes, an envelope that does not report
    success, a transport error, a timeout, a non-JSON body.

Logging follows the layering rule (DEVELOPMENT.md §9): the request line, the
response status and transport failures go to the file-only detail volume; the
result is a user-facing event and is double-written. The ``token`` header, the
request body (the answers plus name, ehr and department) and the response body
never reach a log record.

Design: aixcoding/docs/batches/user-evaluation/design.md
"""

from __future__ import annotations

import logging
import sys
import time
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

import httpx

from chrys.kernel.aixcoding.auth.environments import resolve_endpoints
from chrys.kernel.aixcoding.auth.types import AccountInfo, Environment

if TYPE_CHECKING:
    from collections.abc import Mapping

# AIxCoding logging (DEVELOPMENT.md §9): the submit result is a user-facing
# event (double-written); request/response trace is detail-only.
_log = logging.getLogger("aixcoding.evaluation")
_detail_log = logging.getLogger("aixcoding.detail.evaluation")
_DETAIL_LEVEL = 5  # mirrors diagnostics.logging_support (session.py precedent)

CHANNEL = "cli"
EVALUATION_PATH = "/csas/web/evaluation/add"
REQUEST_TIMEOUT_SECONDS = 10.0
COMMENT_MAX_LENGTH = 500


class SubmitOutcome(StrEnum):
    """How a submission ended."""

    SUCCESS = "success"
    UNAUTHORIZED = "unauthorized"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class EvaluationAnswers:
    """The four fields the user fills in."""

    satisfaction_score: int
    efficiency_score: int
    hv_engagement: int
    comment: str = ""


def os_name() -> str:
    """The operating system as the endpoint spells it."""
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    if sys.platform.startswith("linux"):
        return "linux"
    return "unknown"


def evaluation_url(
    environment: Environment | None = None,
    environ: Mapping[str, str] | None = None,
) -> str:
    """The submit endpoint: the login service's origin plus the fixed path.

    Local resolves to the bundled mock, which mounts the same path on :7777.
    """
    auth_url, _data_url = resolve_endpoints(environment, environ)
    parts = urlsplit(auth_url)
    return f"{parts.scheme}://{parts.netloc}{EVALUATION_PATH}"


def build_payload(answers: EvaluationAnswers, *, account: AccountInfo, version: str) -> dict[str, Any]:
    """The eleven wire fields (requirements 2.1/2.2: four answers plus channel, department id,
    department name, employee number, OS, version and name); the comment is trimmed, never padded."""
    return {
        "satisfactionScore": answers.satisfaction_score,
        "efficiencyScore": answers.efficiency_score,
        "hvEngagement": answers.hv_engagement,
        "evaluationComment": answers.comment.strip(),
        "channel": CHANNEL,
        "deptId": account.dept_id,
        "deptName": account.dept_name,
        "ehr": account.ehr,
        "osName": os_name(),
        "version": version,
        "name": account.name,
    }


async def submit(
    token: str,
    payload: dict[str, Any],
    *,
    url: str | None = None,
    http: httpx.AsyncClient | None = None,
) -> SubmitOutcome:
    """Post ``payload`` and classify the answer; never raises."""
    endpoint = url or evaluation_url()
    started = time.monotonic()
    comment = payload.get("evaluationComment")
    filled = f"评价补充已填写，共 {len(str(comment))} 字" if comment else "评价补充未填写"
    _detail_log.log(
        _DETAIL_LEVEL,
        "用户评价提交请求：POST %s（%s，超时 %.0f 秒）。",
        endpoint,
        filled,
        REQUEST_TIMEOUT_SECONDS,
    )
    if http is not None:
        response = await _post(http, endpoint, token, payload)
    else:
        # ``trust_env=False`` as the auth client: the endpoint is an intranet
        # service a proxy cannot reach, and a proxy's error page would read
        # as a server failure.
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS, trust_env=False) as client:
            response = await _post(client, endpoint, token, payload)
    if response is None:
        _record(SubmitOutcome.FAILED, "用户评价提交失败（未收到响应），可重试。")
        return SubmitOutcome.FAILED
    body: Any = None
    try:
        body = response.json()
    except ValueError:
        body = None
    success = isinstance(body, dict) and body.get("success") is True and body.get("code") == 200
    _detail_log.log(
        _DETAIL_LEVEL,
        "用户评价提交响应：HTTP %d，success=%s，code=%s，耗时 %.2f 秒。",
        response.status_code,
        body.get("success") if isinstance(body, dict) else None,
        body.get("code") if isinstance(body, dict) else None,
        time.monotonic() - started,
    )
    if response.status_code == httpx.codes.UNAUTHORIZED:
        outcome = SubmitOutcome.UNAUTHORIZED
    elif 200 <= response.status_code < 300 and success:
        outcome = SubmitOutcome.SUCCESS
    else:
        outcome = SubmitOutcome.FAILED
    _record(outcome, None)
    return outcome


async def _post(
    client: httpx.AsyncClient,
    endpoint: str,
    token: str,
    payload: dict[str, Any],
) -> httpx.Response | None:
    try:
        return await client.post(
            endpoint,
            json=payload,
            headers={"Content-Type": "application/json", "token": token},
        )
    except httpx.HTTPError as exc:
        # The exception class only: its message can carry the request headers.
        _detail_log.log(_DETAIL_LEVEL, "用户评价提交请求失败：%s。", type(exc).__name__)
        return None


def _record(outcome: SubmitOutcome, failure_note: str | None) -> None:
    """Double-write the result onto both volumes (user-facing event)."""
    message = {
        SubmitOutcome.SUCCESS: "用户评价提交成功。",
        SubmitOutcome.UNAUTHORIZED: "登录已失效，用户评价未提交，请重新登录。",
        SubmitOutcome.FAILED: failure_note or "用户评价提交失败，可重试。",
    }[outcome]
    _log.info("%s", message)
    _detail_log.log(_DETAIL_LEVEL, "%s", message)
