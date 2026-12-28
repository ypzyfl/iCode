# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Plugin bindings authorize one endpoint and key, including when it shares a gateway host."""

from __future__ import annotations

import inspect
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from aixcoding.tests.llm_call_interception.support import ANTHROPIC_REPLY, OPENAI_REPLY, RESPONSES_REPLY

from chrys.foundation.util.chrys_headers import MODEL_ID_HEADER, REQUEST_ATTEMPT_ID_HEADER, RequestRole
from chrys.foundation.util.header_charset import model_id_header_value
from chrys.kernel import ChatClientException, Message
from chrys.kernel.aixcoding import auth
from chrys.service.aixcoding.gateway_status import OutbandGatewayObserver
from chrys.service.aixcoding.llm_call_interception import HttpChange, credential_policy, interceptor
from chrys.service.llm import clients
from chrys.service.plugins import runtime
from chrys.service.profiles.models.options import effective_chat_options
from chrys.service.profiles.models.schema import BoundModelProfile, ModelProfile


@pytest.fixture
def binding(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> BoundModelProfile:
    monkeypatch.setattr(runtime, "get_platform", lambda: SimpleNamespace(config_dir=tmp_path))
    monkeypatch.setenv("MODEL_BINDING_TEST_KEY", "plugin-key")
    monkeypatch.setattr(auth, "login_token_header_value", lambda: "login-secret")
    monkeypatch.setattr(credential_policy, "_internal_hosts", lambda: frozenset({"shared.invalid"}))
    # Installing a policy wraps the factory globally. Restore both after each case.
    monkeypatch.setattr(clients, "_build_profile_http_client", inspect.unwrap(clients._build_profile_http_client))
    monkeypatch.setattr(interceptor, "_policy", None)
    return BoundModelProfile(
        id="demo/tools:model/review",
        name="Review",
        model_id="model-test",
        base_url="https://external.invalid/v1",
        binding="review",
        key_env="MODEL_BINDING_TEST_KEY",
        authorization=runtime.credential_stamp(("MODEL_BINDING_TEST_KEY",)),
        http_max_retries=0,
    )


@pytest.mark.parametrize(
    ("provider", "style", "reply"),
    [
        ("openai", "chat_completions", OPENAI_REPLY),
        ("openai", "responses", RESPONSES_REPLY),
        ("anthropic", "chat_completions", ANTHROPIC_REPLY),
    ],
)
@pytest.mark.parametrize("policy", [False, True])
async def test_plugin_sends_only_the_bound_credential(
    binding: BoundModelProfile, monkeypatch: pytest.MonkeyPatch, provider: str, style: str, reply: dict, policy: bool
) -> None:
    attempts: list[httpx.Request] = []

    async def send(_transport, request: httpx.Request) -> httpx.Response:
        attempts.append(request)
        return httpx.Response(200, json=reply)

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
    if policy:
        interceptor.set_http_policy(OutbandGatewayObserver())
    binding.provider = provider
    binding.api_style = style
    async with clients.scoped_client(binding, request_role=RequestRole.MAIN_AGENT) as stack:
        await stack.inner.inner.get_response([Message("user", ["hello"])], options={})

    assert len(attempts) == 1
    headers = attempts[0].headers
    assert headers[REQUEST_ATTEMPT_ID_HEADER]
    if provider == "anthropic":
        assert headers["x-api-key"] == "plugin-key"
    else:
        assert headers["authorization"] == "Bearer plugin-key"
    assert "token" not in headers


async def test_plugin_retries_do_not_read_login_or_reintroduce_token(
    binding: BoundModelProfile, monkeypatch: pytest.MonkeyPatch
) -> None:
    attempts: list[httpx.Request] = []
    seen_by_policy: list[str | None] = []

    async def replace_headers(_context, headers: httpx.Headers, _body: bytes) -> HttpChange:
        seen_by_policy.append(headers.get("token"))
        headers["TOKEN"] = "injected-by-policy"
        return HttpChange(headers=headers)

    async def send(_transport, request: httpx.Request) -> httpx.Response:
        attempts.append(request)
        if len(attempts) == 1:
            return httpx.Response(503, headers={"retry-after-ms": "1"})
        return httpx.Response(200, json=OPENAI_REPLY)

    def forbidden_login_read() -> str:
        pytest.fail("Plugin requests must not access the login token")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
    monkeypatch.setattr(auth, "login_token_header_value", forbidden_login_read)
    interceptor.set_http_policy(SimpleNamespace(before_request=replace_headers))
    binding.base_url = "https://shared.invalid/v1"
    binding.http_max_retries = 1
    binding.http_headers = '{"ToKeN":"stale"}'
    async with clients.scoped_client(binding, request_role=RequestRole.SUB_AGENT) as stack:
        await stack.inner.inner.get_response([Message("user", ["hello"])], options={})

    assert len(attempts) == 2
    assert seen_by_policy == [None, None]
    assert len({request.headers[REQUEST_ATTEMPT_ID_HEADER] for request in attempts}) == 2
    for request in attempts:
        assert "token" not in request.headers
        assert request.headers["authorization"] == "Bearer plugin-key"


@pytest.fixture
def interrupted_queue(monkeypatch: pytest.MonkeyPatch) -> list[httpx.Request]:
    attempts: list[httpx.Request] = []

    async def send(_transport, request: httpx.Request) -> httpx.Response:
        attempts.append(request)
        if request.url.path.endswith("/cancel"):
            return httpx.Response(204)
        # Malformed data interrupts the stream while the gateway still reports a queue position.
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=b'event:queue_status\ndata:{"position":2,"queueSize":5}\n\ndata: {oops\n\n',
        )

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
    return attempts


@pytest.mark.parametrize("managed", [True, False])
@pytest.mark.parametrize("logged_in", [True, False])
@pytest.mark.parametrize("policy", [True, False])
async def test_only_native_models_can_cancel_on_a_shared_gateway(
    binding: BoundModelProfile,
    monkeypatch: pytest.MonkeyPatch,
    interrupted_queue: list[httpx.Request],
    managed: bool,
    logged_in: bool,
    policy: bool,
) -> None:
    attempts = interrupted_queue
    if not logged_in:
        monkeypatch.setattr(auth, "login_token_header_value", lambda: "")
    if policy:
        interceptor.set_http_policy(OutbandGatewayObserver())
    binding.base_url = "https://shared.invalid/v1"
    profile = (
        binding
        if managed
        else ModelProfile(
            id="local", name="Local", model_id="model-test", base_url=binding.base_url, api_key="native-key"
        )
    )
    async with clients.scoped_client(profile, request_role=RequestRole.MAIN_AGENT) as stack:
        stream = stack.inner.inner._open_stream(messages=[Message("user", ["hello"])], options={})
        with pytest.raises(ChatClientException, match="invalid stream event JSON"):
            async for _ in stream:
                pass

    assert attempts[0].url.path == "/v1/chat/completions"
    if managed:
        assert len(attempts) == 1
        assert "token" not in attempts[0].headers
    else:
        assert len(attempts) == 2
        assert attempts[1].url.path == "/api/v3/chat/completions/cancel"
        if policy:
            assert attempts[0].headers["token"] == attempts[1].headers["token"] == "native-key"
        elif logged_in:
            assert attempts[0].headers["token"] == attempts[1].headers["token"] == "login-secret"
        else:
            assert "token" not in attempts[0].headers
            assert attempts[1].headers["token"] == "native-key"
        assert json.loads(attempts[1].content)["request_id"] == attempts[0].headers[REQUEST_ATTEMPT_ID_HEADER]


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({}, "configured"),
        ({"model": "per-call"}, "per-call"),
        ({"extra_body": {"model": "effective"}}, "effective"),
        ({"model": "per-call", "extra_body": {"model": "路由/甲"}}, "路由/甲"),
    ],
)
async def test_cancel_matches_the_actual_model_and_attempt(
    binding: BoundModelProfile,
    interrupted_queue: list[httpx.Request],
    options: dict[str, object],
    expected: str,
) -> None:
    profile = ModelProfile(
        id="local",
        name="Local",
        model_id="configured",
        base_url=binding.base_url,
        api_key="native-key",
        chat_options=json.dumps(options),
    )
    async with clients.scoped_client(profile, request_role=RequestRole.MAIN_AGENT) as stack:
        stream = stack.inner.inner._open_stream(
            messages=[Message("user", ["hello"])], options=effective_chat_options(profile) or {}
        )
        with pytest.raises(ChatClientException, match="invalid stream event JSON"):
            async for _ in stream:
                pass
    sent, cancel = interrupted_queue
    assert json.loads(sent.content)["model"] == expected
    assert sent.headers[MODEL_ID_HEADER] == model_id_header_value(expected)
    assert cancel.url.path == "/api/v3/chat/completions/cancel"
    assert json.loads(cancel.content) == {"model": expected, "request_id": sent.headers[REQUEST_ATTEMPT_ID_HEADER]}
