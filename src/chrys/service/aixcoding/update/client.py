# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Release-check client for the AIxCoding auto-update flow.

One background GET against the frozen ``releases/check`` contract
(``aixcoding/mock/update/`` freezes the wire protocol): four required query
params (strict mode — unknown/missing/invalid is a 400 the client simply
treats as a failed check), a v2 manifest on 200, ``204``/``304`` for "no
applicable release", and the version comparison entirely server-side.  The
client maps the params, parses ``version``/``artifact.url``/``forceUpgrade``
out of a 200 body, and never raises -- a failed check logs a public WARNING
(the user wants to know) and returns None.  Since design revision 32 every
check also writes two visible INFO lines (the request URL, then the status
and candidate); headers and response bodies stay on the detail volume.
An unbuildable query stays detail-only, so the flow never disturbs startup.

The base URL resolves the way the model catalog's does
(``catalog.py::catalog_base_url``): the shared ``[update].base_url`` from
``aixcoding.toml`` wins, otherwise the deployment tier table below — keyed
by the same shared environment auth and the catalog use, with dev/prod on
auth's own hosts (one deployment, one pair of tiers; see the drift test).
The update install path is the manifest's own ``artifact.url`` (design
revision 21): the flow downloads the package to a local dir and the wrapper
installs from it -- the old mirror-script command channel is retired, and
since ``artifact.url`` comes from the same server that answered the check,
it follows the base automatically -- no separately derived mirror root.

Design: aixcoding/docs/batches/auto-update/design.md
"""

from __future__ import annotations

import asyncio
import logging
import re
import sys
from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import urlencode, urlsplit

import httpx

from chrys import __version__
from chrys.foundation.platform import get_platform
from chrys.service.aixcoding.config import load_config

# AIxCoding logging (batches/logging-coverage): the update domain rides the
# aixcoding tree -- the main channel carries user-facing events (check
# failures are something the user wants to know and can report), detail
# carries the wire/technical trace (ADR-0017, DEVELOPMENT.md §9).
_log = logging.getLogger("aixcoding.update")
_detail_log = logging.getLogger("aixcoding.detail.update")
_DETAIL_LEVEL = 5  # mirrors diagnostics.logging_support (session.py precedent)

RELEASE_CHECK_URL_PATH = "api/v2/releases/check"
_TIMEOUT_SECONDS = 15.0

# clientType: the TUI is the CLI-shaped client (the desktop app is "desktop").
# Revision 33 split the channel: releases that ship the native-installer flow
# identify as "cli_v2" so the server can keep answering the old "cli" callers
# with the legacy archive package — the two client generations never share a
# package shape.
_CLIENT_TYPE = "cli_v2"

# The artifact spellings accepted per local platform / architecture (tolerant
# aliases: a missing or unknown field never blocks a check, a KNOWN mismatch
# does — it would mean the server handed out a package for another machine).
_ARTIFACT_PLATFORMS = {
    "win32": frozenset({"windows", "win64", "win32"}),
    "darwin": frozenset({"macos", "darwin", "osx"}),
    "linux": frozenset({"linux"}),
}
_ARTIFACT_ARCHITECTURES = {
    "arm64": frozenset({"arm64", "aarch64"}),
    "x64": frozenset({"x64", "amd64", "x86_64"}),
}

#: Every accepted spelling of a KNOWN platform/architecture, mapped back to its
#: canonical name.  The two tables above are the source of truth; these are what
#: ``_artifact_mismatch`` reads, so "known but not mine" is the only blocking
#: case and an unrecognized spelling (e.g. a newer server's ``solaris``) passes
#: (design revision 34(7), peer review F1).
_PLATFORM_OF_SPELLING = {
    spelling: platform for platform, spellings in _ARTIFACT_PLATFORMS.items() for spelling in spellings
}
_ARCHITECTURE_OF_SPELLING = {
    spelling: architecture for architecture, spellings in _ARTIFACT_ARCHITECTURES.items() for spelling in spellings
}

# platform domain: sys.platform values the contract accepts (win64 folded
# into win32; the word size rides on architecture).  Outside it (e.g.
# freebsd) the check is skipped.
_PLATFORMS = ("win32", "darwin", "linux")

# Architecture mapping: the platform info's internal name for x64 is
# ``amd64``; x86 rides along as x64 (the server answers 204 on a mismatch).
_ARCH_MAP = {"arm64": "arm64", "amd64": "x64", "x86": "x64"}

# currentVersion is strictly validated: 1-64 chars, MAJOR.MINOR.PATCH[-PRERELEASE].
# Dev builds (-dev-<sha>) are legal and sent as-is; anything else skips the check.
_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$")
_VERSION_MIN_LENGTH, _VERSION_MAX_LENGTH = 1, 64

# Truncation for response bodies in debug logs: enough for failure triage
# (proxy error pages included) without flooding the log.
_BODY_LOG_LIMIT = 2000

#: Release-check base per deployment tier, keyed by the shared environment
#: the same way the model catalog keys its ``_CATALOG_BASES`` — dev and prod
#: are auth's own hosts (``kernel/aixcoding/auth/environments.py``) under
#: the ``/csas`` prefix.  Like ``catalog.py``, ``local`` is the loopback mock
#: served straight off the origin with no prefix (``aixcoding/mock/update/``,
#: port 7778 — not auth's 7777): the deployment prefix belongs to the real
#: hosts, not to the frozen ``api/v2/releases/check`` path.
_TIER_BASES: dict[str, str] = {
    "local": "http://127.0.0.1:7778",
    "dev": "http://81.89.182.150/csas",
    "prod": "http://82.187.34.98/csas",
}
DEFAULT_ENVIRONMENT = "prod"


@dataclass(frozen=True, slots=True)
class AppUpdate:
    """One successful check: the candidate version, its package URL, and the force flag.

    ``artifact.sha256`` is NOT part of the frozen contract: the real backend's
    200 answer carries no digest (owner ruling, 2026-12-04 — design revision
    24), so the client reads version + URL only and the download has no
    content verification step.
    """

    version: str
    download_url: str
    force_upgrade: bool = False


class CheckOutcome(StrEnum):
    """What one release check produced (design revision 35, peer review B1).

    The old ``AppUpdate | None`` collapsed "the server has nothing for this
    machine" (204/304) with "the check failed", so the flow could not tell a
    fresh verdict from a stale cache and kept re-offering the cached candidate.
    ``SKIPPED`` is a fourth case of its own: the query could not be built, no
    request was sent, and neither the wire nor the cache may drive a dialog.
    """

    CANDIDATE = "candidate"
    """200 with a version/artifact that passed validation."""

    NO_UPDATE = "no_update"
    """204/304: current, no package for this platform, or a gray-release miss."""

    FAILED = "failed"
    """Network/status/parse/answer validation failed -- the cached verdict may stand in."""

    SKIPPED = "skipped"
    """The query could not be built (platform/architecture/version outside the contract)."""


@dataclass(frozen=True, slots=True)
class CheckResult:
    """One check's outcome; ``update`` is set exactly when ``outcome`` is ``CANDIDATE``."""

    outcome: CheckOutcome
    update: AppUpdate | None = None


def resolve_check_base() -> str:
    """The shared TOML base, falling back to the deployment tier (catalog-shaped)."""
    config = load_config()
    if config.update.base_url:
        return config.update.base_url
    return _TIER_BASES.get(config.environment, _TIER_BASES[DEFAULT_ENVIRONMENT])


def check_url() -> str:
    """The full release-check endpoint — never empty while a tier exists."""
    return f"{resolve_check_base().rstrip('/')}/{RELEASE_CHECK_URL_PATH}"


def _is_strict_semver(version: str) -> bool:
    return _VERSION_MIN_LENGTH <= len(version) <= _VERSION_MAX_LENGTH and _SEMVER_RE.fullmatch(version) is not None


def _is_http_url(value: str) -> bool:
    """True for an absolute http(s) URL with a host.

    The downloaded artifact is executed, so any other scheme (``file:``,
    ``data:``, ...) is rejected outright.  Peer review P2 (design revision
    23): the response side is as strict as the request side — an answer that
    fails these checks is skipped exactly like a parse failure.
    """
    split = urlsplit(value)
    return split.scheme.lower() in {"http", "https"} and bool(split.netloc)


def build_query_params(current_version: str = __version__) -> dict[str, str] | None:
    """The four required query params, or None when a value cannot be mapped."""
    if sys.platform not in _PLATFORMS:
        return None
    arch = _ARCH_MAP.get(get_platform().arch)
    if arch is None:
        return None
    if not _is_strict_semver(current_version):
        return None
    return {
        "clientType": _CLIENT_TYPE,
        "platform": sys.platform,
        "architecture": arch,
        "currentVersion": current_version,
    }


def _request_headers() -> dict[str, str]:
    """Header hook: the contract asks for no auth; a token header lands here only."""
    return {}


def _body_preview(response: httpx.Response) -> str:
    """Response body preview for failure logs, truncated past the budget."""
    text = response.text if response.content else ""
    if len(text) > _BODY_LOG_LIMIT:
        text = f"{text[:_BODY_LOG_LIMIT]}...(truncated, total {len(text)} chars)"
    return text


def _expected_artifact() -> tuple[str, str] | None:
    """``(platform, architecture)`` this client needs, or None when out of contract."""
    architecture = _ARCH_MAP.get(get_platform().arch)
    if sys.platform not in _PLATFORMS or architecture is None:
        return None
    return sys.platform, architecture


def _artifact_mismatch(artifact: dict[str, object]) -> str | None:
    """Why the advertised artifact is for another machine, or None when it fits.

    A missing or unrecognized value is accepted (older servers may omit it, and
    the server already filters by platform); only a KNOWN mismatch blocks — that
    is the "macOS arm64 handed an x64 .pkg" case the client must refuse rather
    than launch.
    """
    expected = _expected_artifact()
    if expected is None:
        return None
    want_platform, want_architecture = expected
    platform = artifact.get("platform")
    if isinstance(platform, str):
        known_platform = _PLATFORM_OF_SPELLING.get(platform.strip().lower())
        if known_platform is not None and known_platform != want_platform:
            return f"artifact.platform={platform!r} 与本地 {want_platform!r} 不符"
    architecture = artifact.get("architecture")
    if isinstance(architecture, str):
        known_architecture = _ARCHITECTURE_OF_SPELLING.get(architecture.strip().lower())
        if known_architecture is not None and known_architecture != want_architecture:
            return f"artifact.architecture={architecture!r} 与本地 {want_architecture!r} 不符"
    return None


def _parse_response(response: httpx.Response) -> CheckResult:
    """200 takes version + artifact.url (+forceUpgrade); 204/304 are NO_UPDATE;
    everything else is a FAILED check (design revision 35 / peer review B1).

    The answer side is validated as strictly as the request side (peer review
    P2, design revision 23): ``version`` must be strict SemVer and the URL an
    absolute http(s) one.  ``version`` becomes a path component
    (``<config_dir>/updates/<version>/``), so an unchecked value — e.g. one
    starting with ``/``, which makes pathlib discard the prefix — would turn a
    compromised plaintext answer into an out-of-tree write/delete primitive.
    """
    if response.status_code == 200:
        try:
            payload = response.json()
            version = payload["version"]
            download_url = payload["artifact"]["url"]
        except Exception as exc:
            _log.warning("自动更新检查失败，本次跳过。")
            _detail_log.log(_DETAIL_LEVEL, "自动更新检查失败，本次跳过。")
            _detail_log.log(
                _DETAIL_LEVEL,
                "更新检查响应解析失败：%s: %s（body=%s）",
                type(exc).__name__,
                exc,
                _body_preview(response),
            )
            return CheckResult(CheckOutcome.FAILED)
        artifact = payload["artifact"]
        mismatch = _artifact_mismatch(artifact) if isinstance(artifact, dict) else None
        if (
            isinstance(version, str)
            and _is_strict_semver(version)
            and isinstance(download_url, str)
            and _is_http_url(download_url)
            and mismatch is None
        ):
            return CheckResult(
                CheckOutcome.CANDIDATE,
                AppUpdate(
                    version=version,
                    download_url=download_url,
                    force_upgrade=payload.get("forceUpgrade") is True,
                ),
            )
        if mismatch is not None:
            _log.warning("自动更新检查失败，本次跳过。")
            _detail_log.log(_DETAIL_LEVEL, "自动更新检查失败，本次跳过。")
            _detail_log.log(
                _DETAIL_LEVEL,
                "更新检查应答的 artifact 与本机不符：%s（artifact=%r，body=%s）",
                mismatch,
                artifact,
                _body_preview(response),
            )
            return CheckResult(CheckOutcome.FAILED)
        _log.warning("自动更新检查失败，本次跳过。")
        _detail_log.log(_DETAIL_LEVEL, "自动更新检查失败，本次跳过。")
        _detail_log.log(
            _DETAIL_LEVEL,
            "更新检查应答的 version/artifact.url 不合法（version=%r，url=%r，body=%s）",
            version,
            download_url,
            _body_preview(response),
        )
        return CheckResult(CheckOutcome.FAILED)
    if response.status_code in (204, 304):
        # current / platform mismatch / gray-release miss / ETag fallback: the
        # server has nothing for this machine, which is NOT a failed check.
        return CheckResult(CheckOutcome.NO_UPDATE)
    _log.warning("自动更新检查失败，本次跳过。")
    _detail_log.log(_DETAIL_LEVEL, "自动更新检查失败，本次跳过。")
    _detail_log.log(
        _DETAIL_LEVEL, "更新检查响应状态异常：HTTP %s（body=%s）", response.status_code, _body_preview(response)
    )
    return CheckResult(CheckOutcome.FAILED)


async def check_for_update(
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    current_version: str = __version__,
) -> CheckResult:
    """One GET, reported as a three-way outcome; never raises.

    ``CANDIDATE`` (200 + valid manifest), ``NO_UPDATE`` (204/304), ``FAILED``
    (network/status/parse/answer validation) and ``SKIPPED`` (query outside the
    contract, no request sent).  The caller needs the distinction: only a
    NO_UPDATE answer may retire a cached candidate, and only a FAILED one may
    fall back to it (design revision 35, peer review B1).

    - ``trust_env=False`` like the other aixcoding clients: the intranet
      endpoint is reached directly, untouched by local proxy variables;
    - no ``If-None-Match``: every start is a new process, nothing persists an etag.
    """
    params = build_query_params(current_version)
    if params is None:
        # Not a check failure: this machine's platform/arch/version shape is
        # outside the contract, so the check never runs -- detail only.  It is
        # also not a verdict: the cache must not drive a dialog either.
        _detail_log.log(_DETAIL_LEVEL, "更新检查查询参数不可构造（平台/架构/版本不匹配），本次不检查。")
        return CheckResult(CheckOutcome.SKIPPED)
    url = check_url()
    try:
        # asyncio.timeout bounds httpx's per-phase timeouts (connect/read/
        # write/pool, each 15s) with one total ceiling.
        async with asyncio.timeout(_TIMEOUT_SECONDS):
            async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS, trust_env=False, transport=transport) as client:
                request = client.build_request("GET", url, params=params, headers=_request_headers())
                # One visible line per check (design revision 32): the operator
                # asked to see every request without turning on DETAIL logging.
                # Headers and the full body stay on the detail volume.
                _log.info("更新检查请求：GET %s", request.url)
                _detail_log.log(
                    _DETAIL_LEVEL,
                    "更新检查请求：GET %s\n  url: %s\n  headers: %s\n  timeout: %gs",
                    request.method,
                    request.url,
                    dict(request.headers),
                    _TIMEOUT_SECONDS,
                )
                response = await client.send(request)
    except httpx.TimeoutException, TimeoutError:
        _log.warning("自动更新检查失败，本次跳过。")
        _detail_log.log(_DETAIL_LEVEL, "自动更新检查失败，本次跳过。")
        _detail_log.log(
            _DETAIL_LEVEL, "更新检查请求超时（%.0f 秒）：GET %s?%s", _TIMEOUT_SECONDS, url, urlencode(params)
        )
        return CheckResult(CheckOutcome.FAILED)
    except Exception as exc:
        _log.warning("自动更新检查失败，本次跳过。")
        _detail_log.log(_DETAIL_LEVEL, "自动更新检查失败，本次跳过。")
        _detail_log.log(
            _DETAIL_LEVEL,
            "更新检查请求失败：%s: %s（GET %s?%s）",
            type(exc).__name__,
            exc,
            url,
            urlencode(params),
        )
        return CheckResult(CheckOutcome.FAILED)
    _detail_log.log(
        _DETAIL_LEVEL,
        "更新检查收到响应\n  status: %s\n  body: %s",
        response.status_code,
        _body_preview(response),
    )
    result = _parse_response(response)
    # The visible half of the same line (design revision 32).  Failure statuses
    # already raise the user-facing warning inside ``_parse_response``, so this
    # only names the outcome when nothing else would show it.
    if result.update is not None:
        _log.info(
            "更新检查响应：HTTP %s，候选版本 %s（当前 %s）",
            response.status_code,
            result.update.version,
            current_version,
        )
    elif result.outcome is CheckOutcome.NO_UPDATE:
        _log.info("更新检查响应：HTTP %s（服务端无更新）", response.status_code)
    return result
