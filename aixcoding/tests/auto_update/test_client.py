# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Contract tests for the release-check client, driven by the real update mock.

The mock (``aixcoding/mock/update/server.py``) freezes the wire contract, so
these run a true loopback server on an ephemeral port and assert the client
against every contract branch: the strict-mode 400s, 200/204/304, the
malformed-response drills, the ``forceUpgrade`` flag, and the tier/base_url
resolution (with the drift pin against auth's tier table).

Design: aixcoding/docs/batches/auto-update/design.md §3.1, §10
"""

from __future__ import annotations

import logging
import sys
import threading
import time
from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from aixcoding.mock.update.server import MockUpdateConfig, create_server

from chrys.service.aixcoding.update import client as client_module
from chrys.service.aixcoding.update.client import (
    CheckOutcome,
    CheckResult,
    build_query_params,
    check_for_update,
    check_url,
    resolve_check_base,
)

CURRENT = "0.35.1"


@pytest.fixture
def mock_factory() -> Iterator[Callable[..., Any]]:
    """Start mocks on demand (port 0, background thread) and reap them all."""
    servers: list[Any] = []

    def _factory(**kwargs: Any) -> Any:
        config = kwargs.pop("config", None) or MockUpdateConfig(**kwargs)
        server = create_server(config, port=0)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        servers.append(server)
        return server

    yield _factory
    for server in servers:
        server.shutdown()
        server.server_close()


def _point_at(monkeypatch: pytest.MonkeyPatch, base_url: str) -> None:
    """Stub the config snapshot so the client resolves to the mock's base."""
    cfg = SimpleNamespace(environment="local", update=SimpleNamespace(base_url=base_url))
    monkeypatch.setattr(client_module, "load_config", lambda: cfg)


async def _check(monkeypatch: pytest.MonkeyPatch, server: Any) -> CheckResult:
    _point_at(monkeypatch, server.mock_config.base_url)
    return await check_for_update(current_version=CURRENT)


async def test_update_mode_returns_manifest(monkeypatch: pytest.MonkeyPatch, mock_factory: Callable[..., Any]) -> None:
    server = mock_factory(version="0.36.0")
    result = await _check(monkeypatch, server)

    assert result.outcome is CheckOutcome.CANDIDATE
    found = result.update
    assert found is not None
    assert found.version == "0.36.0"
    assert found.download_url == server.mock_config.artifact_url_for(sys.platform)
    assert found.force_upgrade is False


async def test_every_check_logs_its_request_and_the_candidate(
    monkeypatch: pytest.MonkeyPatch, mock_factory: Callable[..., Any], caplog: pytest.LogCaptureFixture
) -> None:
    """Revision 32: the request and the outcome are visible without DETAIL logging."""
    server = mock_factory(version="0.36.0")

    with caplog.at_level(logging.INFO, logger="aixcoding.update"):
        result = await _check(monkeypatch, server)

    assert result.outcome is CheckOutcome.CANDIDATE
    messages = [record.getMessage() for record in caplog.records if record.name == "aixcoding.update"]
    assert any("更新检查请求：GET" in message and "releases/check" in message for message in messages), (
        "the request line names the endpoint and its query"
    )
    assert any("更新检查响应：HTTP 200" in message and "0.36.0" in message for message in messages), (
        "the result line names the candidate version"
    )


async def test_no_update_outcome_is_logged(
    monkeypatch: pytest.MonkeyPatch, mock_factory: Callable[..., Any], caplog: pytest.LogCaptureFixture
) -> None:
    """204 is not a failure, but the operator still sees that the check ran."""
    server = mock_factory(mode="no_update")

    with caplog.at_level(logging.INFO, logger="aixcoding.update"):
        result = await _check(monkeypatch, server)

    assert result.outcome is CheckOutcome.NO_UPDATE, "204 is a verdict, not a failed check"
    assert result.update is None
    messages = [record.getMessage() for record in caplog.records if record.name == "aixcoding.update"]
    assert any("HTTP 204" in message for message in messages)


async def test_force_upgrade_flag_is_consumed(
    monkeypatch: pytest.MonkeyPatch, mock_factory: Callable[..., Any]
) -> None:
    server = mock_factory(version="0.36.0", force_upgrade=True)

    result = await _check(monkeypatch, server)

    assert result.update is not None and result.update.force_upgrade is True


@pytest.mark.parametrize(
    ("kwargs", "outcome"),
    [
        # "No update" is a verdict of its own, never a failed check (design
        # revision 35, peer review B1): the mock compares versions server-side,
        # so the same/older candidate drills answer 204.
        pytest.param({"mode": "no_update"}, CheckOutcome.NO_UPDATE, id="no-update-mode"),
        pytest.param({"version": CURRENT}, CheckOutcome.NO_UPDATE, id="same-version"),
        pytest.param({"version": "0.1.0"}, CheckOutcome.NO_UPDATE, id="older-candidate"),
        pytest.param({"mode": "error"}, CheckOutcome.FAILED, id="server-error"),
        pytest.param({"mode": "garbage"}, CheckOutcome.FAILED, id="garbage-body"),
        pytest.param({"version": "0.36.0", "drop_fields": ["version"]}, CheckOutcome.FAILED, id="missing-version"),
        pytest.param(
            {"version": "0.36.0", "drop_fields": ["artifact.url"]}, CheckOutcome.FAILED, id="missing-artifact-url"
        ),
        pytest.param(
            {"version": "0.36.0", "raw_body": '{"version": "0.36.0", "arti'}, CheckOutcome.FAILED, id="truncated-body"
        ),
        # Peer review P2 (revision 23): the answer side is as strict as the
        # request side — a version becomes a path component, so anything but
        # strict SemVer (e.g. an absolute path, whose leading "/" makes
        # pathlib discard the updates/ prefix) is rejected, and the artifact
        # URL must be http(s) because its download gets executed.
        pytest.param(
            {
                "version": "0.36.0",
                "raw_body": '{"version": "/Users/victim/Documents", "artifact": {"url": "http://m/x.tar.gz"}}',
            },
            CheckOutcome.FAILED,
            id="absolute-path-version",
        ),
        pytest.param(
            {
                "version": "0.36.0",
                "raw_body": '{"version": "../../etc", "artifact": {"url": "http://m/x.tar.gz"}}',
            },
            CheckOutcome.FAILED,
            id="traversal-version",
        ),
        pytest.param(
            {
                "version": "0.36.0",
                "raw_body": '{"version": "0.36.0", "artifact": {"url": "file:///etc/passwd"}}',
            },
            CheckOutcome.FAILED,
            id="non-http-artifact-url",
        ),
    ],
)
async def test_silent_branches_report_their_outcome(
    monkeypatch: pytest.MonkeyPatch, mock_factory: Callable[..., Any], kwargs: dict[str, Any], outcome: CheckOutcome
) -> None:
    server = mock_factory(**kwargs)

    result = await _check(monkeypatch, server)

    assert result.outcome is outcome
    assert (result.update is not None) is (outcome is CheckOutcome.CANDIDATE)


async def test_artifact_for_another_platform_is_refused(
    monkeypatch: pytest.MonkeyPatch, mock_factory: Callable[..., Any]
) -> None:
    """A macOS arm64 client handed a package for another OS must not launch it."""
    foreign = "macos" if sys.platform != "darwin" else "linux"
    server = mock_factory(
        version="0.36.0",
        raw_body=('{"version": "0.36.0", "artifact": {"url": "http://m/x.pkg", "platform": "' + foreign + '"}}'),
    )

    result = await _check(monkeypatch, server)

    assert result.outcome is CheckOutcome.FAILED, "a known platform mismatch is a silent skip"


async def test_artifact_for_another_architecture_is_refused(
    monkeypatch: pytest.MonkeyPatch, mock_factory: Callable[..., Any]
) -> None:
    expected = client_module._expected_artifact()
    assert expected is not None, "the test host must be inside the contract"
    _platform, architecture = expected
    foreign = "x64" if architecture == "arm64" else "arm64"
    server = mock_factory(
        version="0.36.0",
        raw_body=('{"version": "0.36.0", "artifact": {"url": "http://m/x.pkg", "architecture": "' + foreign + '"}}'),
    )

    assert (await _check(monkeypatch, server)).outcome is CheckOutcome.FAILED


async def test_artifact_without_platform_fields_is_accepted(
    monkeypatch: pytest.MonkeyPatch, mock_factory: Callable[..., Any]
) -> None:
    """An older server may omit artifact.platform/architecture — no known mismatch."""
    server = mock_factory(version="0.36.0")

    assert (await _check(monkeypatch, server)).outcome is CheckOutcome.CANDIDATE, (
        "the mock mirrors the local platform/architecture"
    )


@pytest.mark.parametrize(
    "artifact_fragment",
    [
        pytest.param('"platform": "solaris"', id="unknown-platform"),
        pytest.param('"architecture": "riscv64"', id="unknown-architecture"),
    ],
)
async def test_artifact_with_an_unknown_spelling_is_accepted(
    monkeypatch: pytest.MonkeyPatch, mock_factory: Callable[..., Any], artifact_fragment: str
) -> None:
    """Only a KNOWN mismatch blocks (design revision 34(7), peer review F1).

    The client used to read the spelling whitelist as "anything else is another
    machine", so a newer server's value (``solaris`` here) silently skipped an
    update it had just offered.  Open-ended tolerance is the ruled behavior.
    """
    server = mock_factory(
        version="0.36.0",
        raw_body='{"version": "0.36.0", "artifact": {"url": "http://m/x.zip", ' + artifact_fragment + "}}",
    )

    result = await _check(monkeypatch, server)

    assert result.outcome is CheckOutcome.CANDIDATE
    assert result.update is not None and result.update.version == "0.36.0"


async def test_invalid_current_version_makes_no_request(
    monkeypatch: pytest.MonkeyPatch, mock_factory: Callable[..., Any]
) -> None:
    server = mock_factory(version="0.36.0")
    _point_at(monkeypatch, server.mock_config.base_url)

    assert (await check_for_update(current_version="not-semver")).outcome is CheckOutcome.SKIPPED
    assert server.mock_state.requests() == [], "an unbuildable query must not reach the wire"


async def test_query_params_reach_the_wire(monkeypatch: pytest.MonkeyPatch, mock_factory: Callable[..., Any]) -> None:
    server = mock_factory(version="0.36.0")

    await _check(monkeypatch, server)

    (request,) = server.mock_state.requests()
    query = request["query"]
    assert query["clientType"] == "cli_v2", "revision 33: the native-installer generation identifies itself"
    assert query["currentVersion"] == CURRENT
    assert query["platform"] and query["architecture"], "the platform/arch mapping must fill both"


async def test_total_timeout_bounds_a_slow_answer(
    monkeypatch: pytest.MonkeyPatch, mock_factory: Callable[..., Any]
) -> None:
    server = mock_factory(version="0.36.0", slow_ms=4000)
    _point_at(monkeypatch, server.mock_config.base_url)
    monkeypatch.setattr(client_module, "_TIMEOUT_SECONDS", 0.3)

    started = time.monotonic()
    assert (await check_for_update(current_version=CURRENT)).outcome is CheckOutcome.FAILED
    assert time.monotonic() - started < 2.0, "the 15s budget must be cut short by the test override"


@pytest.mark.parametrize(
    ("environment", "expected"),
    [
        pytest.param("local", "http://127.0.0.1:7778", id="local-mock"),
        pytest.param("dev", "http://81.89.182.150/csas", id="dev"),
        pytest.param("prod", "http://82.187.34.98/csas", id="prod"),
        pytest.param("unknown", "http://82.187.34.98/csas", id="unknown-falls-back-to-prod"),
    ],
)
def test_tier_bases(monkeypatch: pytest.MonkeyPatch, environment: str, expected: str) -> None:
    cfg = SimpleNamespace(environment=environment, update=SimpleNamespace(base_url=""))
    monkeypatch.setattr(client_module, "load_config", lambda: cfg)

    assert resolve_check_base() == expected
    assert check_url() == f"{expected}/api/v2/releases/check"


def test_explicit_base_url_wins_over_the_tier(monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = SimpleNamespace(environment="prod", update=SimpleNamespace(base_url="http://10.0.0.9/csas"))
    monkeypatch.setattr(client_module, "load_config", lambda: cfg)

    assert resolve_check_base() == "http://10.0.0.9/csas"


def test_tier_hosts_match_auth() -> None:
    """Drift pin: dev/prod release-check bases share auth's tier hosts (design §2)."""
    from urllib.parse import urlsplit

    from chrys.kernel.aixcoding.auth.environments import _BASE_PATHS
    from chrys.kernel.aixcoding.auth.types import Environment

    assert urlsplit(client_module._TIER_BASES["prod"]).netloc == urlsplit(_BASE_PATHS[Environment.PROD][0]).netloc
    assert urlsplit(client_module._TIER_BASES["dev"]).netloc == urlsplit(_BASE_PATHS[Environment.DEV][0]).netloc


def test_build_query_params_rejects_unmappable_version() -> None:
    assert build_query_params("v1.2") is None
    assert build_query_params("1.2.3.4") is None
    assert build_query_params("") is None

    params = build_query_params("0.35.1-dev-abc123")
    assert params is not None and params["currentVersion"] == "0.35.1-dev-abc123"
