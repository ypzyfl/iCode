# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

from __future__ import annotations

import contextvars
import logging
from types import ModuleType, SimpleNamespace

import httpx
import pytest

from chrys.service.aixcoding.llm_call_interception import HttpChange, client_headers, set_http_policy
from chrys.service.aixcoding.llm_call_interception.hooks import build_http_hooks

# The telemetry context (which owns the desktop channel state) ships on a
# separate branch and is optional here. Channel tests install a stub module
# through the import seam (client_headers.importlib) instead of skipping, so
# every path is exercised deterministically on any tree.
_TELEMETRY_CONTEXT = "chrys.service.aixcoding.telemetry.context"


class _StubImportlib:
    """Stand-in for client_headers.importlib serving a fake telemetry module."""

    def __init__(self, module: object | None) -> None:
        self._module = module

    def import_module(self, name: str) -> object:
        if name == _TELEMETRY_CONTEXT and self._module is not None:
            return self._module
        raise ImportError(name, name=name)


class _ShapeDrift:
    """Telemetry-like module whose surface no longer matches the assumed shape."""

    def __getattr__(self, name: str) -> object:
        raise RuntimeError(f"telemetry context shape drift at {name!r}")


class _FakePlatform:
    """Stand-in for client_headers.stdlib_platform returning the stdlib's mixed-case names."""

    def __init__(self, system: str, machine: str) -> None:
        self._system = system
        self._machine = machine

    def system(self) -> str:
        return self._system

    def machine(self) -> str:
        return self._machine


def _install_telemetry_stub(
    monkeypatch: pytest.MonkeyPatch,
    *,
    prompt_type: str | None = None,
    closed: bool = False,
    detected_type: str | None = None,
) -> None:
    """Install a fake telemetry context exposing the surface current_channel() reads."""
    module = ModuleType(_TELEMETRY_CONTEXT)
    prompt: contextvars.ContextVar[SimpleNamespace | None] = contextvars.ContextVar("desktop_prompt", default=None)
    if prompt_type is not None:
        prompt.set(SimpleNamespace(channel=SimpleNamespace(type=prompt_type), closed=closed))
    module.desktop_prompt = prompt
    module.detect_channel = lambda: SimpleNamespace(type=detected_type)
    monkeypatch.setattr(client_headers, "importlib", _StubImportlib(module))


@pytest.mark.parametrize(
    ("system", "machine", "expected_os", "expected_arch"),
    [
        ("linux", "x86_64", "Linux", "x64"),
        ("linux", "aarch64", "Linux", "arm64"),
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


@pytest.mark.parametrize(
    ("system", "machine", "expected_os", "expected_arch"),
    [
        ("Darwin", "arm64", "MacOS", "arm64"),
        ("Windows", "AMD64", "Windows", "x64"),
        ("Windows", "ARM64", "Windows", "arm64"),
    ],
)
def test_platform_names_are_lowercased_before_mapping(
    monkeypatch: pytest.MonkeyPatch, system: str, machine: str, expected_os: str, expected_arch: str
) -> None:
    # Drives the real _platform_info(): the mapping rows above replace it, so they never reach the
    # lowering the mapping keys depend on ("Darwin" is not "darwin", "AMD64" is not "amd64").
    monkeypatch.setattr(client_headers, "stdlib_platform", _FakePlatform(system, machine))
    monkeypatch.setattr(client_headers, "current_channel", lambda: "cli")

    headers = client_headers.client_header_values()

    assert (headers["X-CSAS-OS"], headers["X-CSAS-Arch"]) == (expected_os, expected_arch)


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


def test_stamp_failure_leaves_a_trace_in_the_detail_log(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail() -> dict[str, str]:
        raise RuntimeError("platform unavailable")

    monkeypatch.setattr(client_headers, "client_header_values", fail)
    records: list[logging.LogRecord] = []

    class _Collect(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    # The handler sits on the module's own logger: whether the aixcoding.detail subtree reaches the
    # file sink is routing owned by diagnostics, not by this module.
    handler = _Collect()
    logger = client_headers.logger
    previous_level = logger.level
    logger.addHandler(handler)
    # setLevel, not a write to the level attribute: logging caches "is DEBUG enabled" per logger,
    # and an earlier test's call at the inherited level has already cached "no".
    logger.setLevel(logging.DEBUG)
    try:
        client_headers.stamp_client_headers(httpx.Request("POST", "https://llm.test/v1/chat/completions"))
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous_level)

    assert [(record.name, record.levelno, record.getMessage()) for record in records] == [
        ("aixcoding.detail.llm_call_interception", logging.DEBUG, "Failed to stamp CSAS client headers")
    ]
    assert records[0].exc_info is not None
    assert records[0].exc_info[0] is RuntimeError


def test_desktop_scope_uses_desktop_channel_and_engine_version(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client_headers, "__version__", "1.2.3")
    _install_telemetry_stub(monkeypatch, prompt_type="desktop")

    headers = client_headers.client_header_values()

    assert headers["X-CSAS-Channel"] == "desktop"
    assert headers["X-CSAS-Client-Version"] == "1.2.3"


@pytest.mark.parametrize("channel_type", ["desktop", "cli", "plugin", "web"])
def test_current_channel_accepts_all_supported_shapes(monkeypatch: pytest.MonkeyPatch, channel_type: str) -> None:
    _install_telemetry_stub(monkeypatch, prompt_type=channel_type)

    assert client_headers.current_channel() == channel_type


@pytest.mark.parametrize(
    ("prompt_type", "closed"),
    [("desktop", True), (None, False)],
    ids=["closed-prompt", "absent-prompt"],
)
def test_absent_or_closed_prompt_takes_the_detected_channel(
    monkeypatch: pytest.MonkeyPatch, prompt_type: str | None, closed: bool
) -> None:
    # Detection deliberately answers "plugin": the last-resort fallback is "cli" too, so a detected
    # "cli" could not tell "detection was consulted" from "the probe gave up".
    _install_telemetry_stub(monkeypatch, prompt_type=prompt_type, closed=closed, detected_type="plugin")

    assert client_headers.current_channel() == "plugin"


@pytest.mark.parametrize(
    ("prompt_type", "closed", "detected_type"),
    [("unknown", False, "plugin"), ("cli", True, "bogus")],
    ids=["invalid-prompt-type", "invalid-detected-type"],
)
def test_off_allowlist_channel_types_fall_back_to_cli(
    monkeypatch: pytest.MonkeyPatch, prompt_type: str, closed: bool, detected_type: str
) -> None:
    # A prompt that is present but off-allowlist never consults detection (it would say "plugin").
    _install_telemetry_stub(monkeypatch, prompt_type=prompt_type, closed=closed, detected_type=detected_type)

    assert client_headers.current_channel() == "cli"


def test_drifted_telemetry_shape_falls_back_to_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client_headers, "importlib", _StubImportlib(_ShapeDrift()))

    assert client_headers.current_channel() == "cli"


def test_missing_telemetry_falls_back_to_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client_headers, "importlib", _StubImportlib(None))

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
