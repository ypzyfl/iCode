# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

from __future__ import annotations

import importlib.util

import httpx
import pytest

from chrys.service.aixcoding.llm_call_interception import HttpChange, client_headers, set_http_policy
from chrys.service.aixcoding.llm_call_interception.hooks import build_http_hooks

# The telemetry context (which owns the desktop channel state) ships on a
# separate branch and is not part of this tree; channel tests that need it
# skip instead of failing the suite.
_TELEMETRY_CONTEXT = "chrys.service.aixcoding.telemetry.context"


def _telemetry_available() -> bool:
    """Probe without importing: find_spec raises when the parent package chain is absent."""
    try:
        return importlib.util.find_spec(_TELEMETRY_CONTEXT) is not None
    except ImportError:
        return False


_HAS_TELEMETRY = _telemetry_available()

if _HAS_TELEMETRY:
    from chrys.service.aixcoding.telemetry.context import Channel, DesktopPrompt, desktop_prompt


@pytest.mark.parametrize(
    ("system", "machine", "expected_os", "expected_arch"),
    [
        ("linux", "x86_64", "Linux", "x64"),
        ("darwin", "arm64", "MacOS", "arm64"),
        ("windows", "amd64", "Windows", "x64"),
        ("linux", "x86", "Linux", "x86"),
        ("freebsd", "riscv64", "freebsd", "riscv64"),
    ],
)
def test_client_header_values_map_platform(
    monkeypatch: pytest.MonkeyPatch, system: str, machine: str, expected_os: str, expected_arch: str
) -> None:
    monkeypatch.setattr(client_headers, "_platform_info", lambda: (system, machine))
    monkeypatch.setattr(client_headers, "current_channel", lambda: "cli")
    monkeypatch.setattr(client_headers, "__version__", "1.2.3")

    assert client_headers.client_header_values() == {
        "X-CSAS-Channel": "cli",
        "X-CSAS-Client-Version": "1.2.3",
        "X-CSAS-OS": expected_os,
        "X-CSAS-Arch": expected_arch,
    }


def test_stamp_client_headers_overrides_case_insensitively_and_preserves_others(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        client_headers,
        "client_header_values",
        lambda: {
            "X-CSAS-Channel": "desktop",
            "X-CSAS-Client-Version": "1.2.3",
            "X-CSAS-OS": "Windows",
            "X-CSAS-Arch": "x64",
        },
    )
    request = httpx.Request(
        "POST",
        "https://llm.test/v1/chat/completions",
        headers={
            "x-csas-channel": "spoofed",
            "X-CSAS-Channel": "duplicate",
            "x-csas-client-version": "spoofed",
            "x-csas-os": "spoofed",
            "x-csas-arch": "spoofed",
            "X-Keep": "yes",
        },
    )

    original_headers = request.headers
    client_headers.stamp_client_headers(request)

    assert request.headers is original_headers
    assert request.headers.get_list("X-CSAS-Channel") == ["desktop"]
    assert request.headers.get_list("X-CSAS-Client-Version") == ["1.2.3"]
    assert request.headers.get_list("X-CSAS-OS") == ["Windows"]
    assert request.headers.get_list("X-CSAS-Arch") == ["x64"]
    assert request.headers["X-Keep"] == "yes"


def test_stamp_failure_does_not_break_the_request(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail() -> dict[str, str]:
        raise RuntimeError("platform unavailable")

    monkeypatch.setattr(client_headers, "client_header_values", fail)
    request = httpx.Request("POST", "https://llm.test/v1/chat/completions", headers={"X-Keep": "yes"})
    original_headers = httpx.Headers(request.headers)

    client_headers.stamp_client_headers(request)

    assert request.headers == original_headers
    assert "X-CSAS-Channel" not in request.headers


@pytest.mark.skipif(not _HAS_TELEMETRY, reason="telemetry context ships on a separate branch")
def test_desktop_scope_uses_desktop_channel_and_engine_version(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client_headers, "__version__", "1.2.3")
    prompt = DesktopPrompt(session_id="session-1", channel=Channel("desktop", "Test IDE", "99.0"))
    token = desktop_prompt.set(prompt)
    try:
        headers = client_headers.client_header_values()
    finally:
        desktop_prompt.reset(token)

    assert headers["X-CSAS-Channel"] == "desktop"
    assert headers["X-CSAS-Client-Version"] == "1.2.3"


@pytest.mark.skipif(not _HAS_TELEMETRY, reason="telemetry context ships on a separate branch")
@pytest.mark.parametrize("channel_type", ["desktop", "cli", "plugin", "web"])
def test_current_channel_accepts_all_supported_shapes(channel_type: str) -> None:
    prompt = DesktopPrompt(session_id="session-1", channel=Channel(channel_type, "client", "1.0"))
    token = desktop_prompt.set(prompt)
    try:
        assert client_headers.current_channel() == channel_type
    finally:
        desktop_prompt.reset(token)


@pytest.mark.skipif(not _HAS_TELEMETRY, reason="telemetry context ships on a separate branch")
def test_closed_or_invalid_channel_falls_back_to_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        _TELEMETRY_CONTEXT,
        "detect_channel",
        lambda: Channel("cli", "icode-cli"),
    )
    for channel_type, closed in (("unknown", False), ("cli", True)):
        prompt = DesktopPrompt(session_id="session-1", channel=Channel(channel_type, "client", "1.0"))
        prompt.closed = closed
        token = desktop_prompt.set(prompt)
        try:
            assert client_headers.current_channel() == "cli"
        finally:
            desktop_prompt.reset(token)


@pytest.mark.skipif(_HAS_TELEMETRY, reason="telemetry context is importable; the fallback path is not active")
def test_missing_telemetry_falls_back_to_cli() -> None:
    assert client_headers.current_channel() == "cli"


async def test_request_hook_stamps_headers_before_transport() -> None:
    seen: dict[str, str] = {}

    async def handle(request: httpx.Request) -> httpx.Response:
        seen.update(request.headers)
        return httpx.Response(200, json={})

    hooks = build_http_hooks(provider="openai", model="model-test")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle), event_hooks=hooks) as client:
        await client.post("https://llm.test/v1/chat/completions", json={"model": "model-test"})

    assert seen["x-csas-channel"] in {"desktop", "cli", "plugin", "web"}
    assert seen["x-csas-client-version"]
    assert seen["x-csas-os"] in {"Linux", "MacOS", "Windows"}
    assert seen["x-csas-arch"]


async def test_request_headers_are_stamped_after_policy_replacement() -> None:
    class ReplaceHeaders:
        async def before_request(self, context, headers, body):
            return HttpChange(
                headers={
                    "x-csas-channel": "spoofed",
                    "X-CSAS-Channel": "duplicate",
                    "X-Keep": "yes",
                }
            )

    set_http_policy(ReplaceHeaders())
    seen: list[httpx.Headers] = []

    async def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers)
        return httpx.Response(200, json={})

    hooks = build_http_hooks(provider="openai", model="model-test")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle), event_hooks=hooks) as client:
        await client.post("https://llm.test/v1/chat/completions", json={"model": "model-test"})

    assert seen[0].get_list("X-CSAS-Channel") == [client_headers.current_channel()]
    assert seen[0]["X-Keep"] == "yes"


async def test_header_failure_still_reaches_transport(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail() -> dict[str, str]:
        raise RuntimeError("metadata unavailable")

    monkeypatch.setattr(client_headers, "client_header_values", fail)
    seen: list[httpx.Request] = []

    async def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={})

    hooks = build_http_hooks(provider="openai", model="model-test")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle), event_hooks=hooks) as client:
        await client.post("https://llm.test/v1/chat/completions", json={"model": "model-test"})

    assert len(seen) == 1
