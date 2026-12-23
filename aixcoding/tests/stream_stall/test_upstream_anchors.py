# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Behaviour anchors for the stream-stall timeout wiring (DEVELOPMENT.md §5).

Each test calls the real upstream symbol that consumes the mapped timeout and
asserts the value survives; the upstream symbol itself is never mocked out.
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import create_autospec

import pytest

from chrys.foundation.events.bus import EventBus
from chrys.foundation.models.invocations import InvocationOrigin
from chrys.kernel import Agent, AgentSession, LoopRecorder
from chrys.kernel.aixcoding import stream_stall
from chrys.kernel.aixcoding.stream_stall import effective_stall_timeout
from chrys.kernel.loop import StallExhaustedAction
from chrys.orchestration.engine.run.bindings import TurnBindings
from chrys.orchestration.invoker.attempts import WireRecipe
from chrys.orchestration.invoker.resources import Conversation
from chrys.orchestration.sub_agents.kernel_policy import KernelSubAgentPolicy
from chrys.orchestration.sub_agents.shell import SubAgentToolShell
from chrys.service.agent_middleware import ApprovalMiddleware, AskUserMiddleware
from chrys.service.agent_middleware.injection import InjectionMiddleware
from chrys.service.llm.clients import create_client
from chrys.service.llm.one_shot import get_final_response
from chrys.service.profiles.models.schema import ModelProfile


@pytest.fixture(autouse=True)
def _clear_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(stream_stall.ENV_OVERRIDE, raising=False)


def _profile(**overrides: object) -> ModelProfile:
    values: dict[str, object] = {
        "id": "p",
        "name": "p",
        "provider": "openai",
        "model_id": "test-model",
        "api_key": "sk-test",
        "base_url": "https://provider.example/v1",
        "http_max_retries": 0,
    }
    values.update(overrides)
    return ModelProfile(**values)  # type: ignore[arg-type]


def _wire_recipe(stall_timeout: float) -> WireRecipe:
    async def _sleep(_seconds: int) -> bool:
        return True

    async def _publish(_message: str, _attempt: int, _maximum: int, _delay: int, _exc: BaseException) -> None:
        return None

    return WireRecipe(
        max_retries=1,
        stall_timeout_seconds=stall_timeout,
        stall_max_retries=1,
        stall_exhausted_action=StallExhaustedAction.RAISE,
        backoff_schedule=(0,),
        interrupted=lambda: False,
        interruptible_sleep=_sleep,
        publish_retry=_publish,
        prepare_retry=None,
        hosted_commits_in_flight=None,
        answer_shown=None,
    )


def _turn_bindings(stall_timeout: float) -> TurnBindings:
    return TurnBindings(
        conversation=Conversation(),
        agent=create_autospec(Agent, instance=True),
        session=AgentSession(),
        event_bus=EventBus(),
        approval_middleware=create_autospec(ApprovalMiddleware, instance=True),
        ask_user_middleware=create_autospec(AskUserMiddleware, instance=True),
        injection_middleware=InjectionMiddleware(),
        stream_attempt_timeout=stall_timeout,
    )


def _sub_agent_policy(stall_timeout: float) -> KernelSubAgentPolicy:
    shell = SubAgentToolShell(
        origin=InvocationOrigin("sub_agent", "s-1", "inv-1", None),
        tool_name="Explore",
        agent_name="Explore",
        event_bus=EventBus(),
    )
    agent = create_autospec(Agent, instance=True)
    agent.client = SimpleNamespace(STORES_BY_DEFAULT=False, FORCES_STATELESS=False)
    return KernelSubAgentPolicy(
        shell=shell,
        conversation=Conversation(),
        agent=agent,
        session=AgentSession(),
        loop_recorder=LoopRecorder(),
        prompt="do the thing",
        run_kwargs={},
        stream_attempt_timeout=stall_timeout,
    )


def test_model_profile_default_is_still_300() -> None:
    assert _profile().http_read_timeout == 300.0
    assert effective_stall_timeout(_profile().http_read_timeout) == 600.0


async def test_client_read_timeout_is_600_for_default_profile() -> None:
    profile = _profile()
    stack = await create_client(profile)
    try:
        timeout = stack.inner.inner.sdk_client._client.timeout
        assert timeout.read == 600.0
        assert timeout.write == profile.http_read_timeout
        assert timeout.pool == profile.http_read_timeout
        assert timeout.connect == profile.http_connect_timeout
    finally:
        await stack.aclose()


async def test_env_override_reaches_client_read_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(stream_stall.ENV_OVERRIDE, "777")
    profile = _profile()
    stack = await create_client(profile)
    try:
        timeout = stack.inner.inner.sdk_client._client.timeout
        assert timeout.read == 777.0
        assert timeout.write == profile.http_read_timeout
        assert timeout.pool == profile.http_read_timeout
    finally:
        await stack.aclose()


async def test_non_streaming_side_call_ignores_timeout_and_relies_on_client_read() -> None:
    """``get_final_response(stream=False)`` drops its ``timeout`` argument (one_shot.py:82-83).

    Non-streaming side calls therefore have no software timeout of their own: the only
    bound is the client's HTTP ``read`` timeout, which is remapped with the main path.
    """

    seen: list[bool] = []

    class _FakeClient:
        async def get_response(self, messages, *, stream, options=None, **kwargs):
            seen.append(stream)
            return SimpleNamespace(text="ok")

    response = await get_final_response(_FakeClient(), [], stream=False, timeout=1e-9)
    assert response.text == "ok"
    assert seen == [False]

    profile = _profile(stream=False)
    stack = await create_client(profile)
    try:
        assert stack.inner.inner.sdk_client._client.timeout.read == 600.0
    finally:
        await stack.aclose()


async def test_explicit_read_timeout_is_preserved() -> None:
    profile = _profile(http_read_timeout=120.0)
    stack = await create_client(profile)
    try:
        assert stack.inner.inner.sdk_client._client.timeout.read == 120.0
    finally:
        await stack.aclose()


def test_turn_bindings_keeps_mapped_timeout() -> None:
    bindings = _turn_bindings(effective_stall_timeout(300.0))
    assert bindings._stream_attempt_timeout == 600.0
    assert bindings._attempts._stream_timeout() == 600.0
    assert bindings._build_wire_retry_policy().stall_timeout_seconds == 600.0


def test_sub_agent_policy_keeps_mapped_timeout() -> None:
    policy = _sub_agent_policy(effective_stall_timeout(300.0))
    assert policy._stream_attempt_timeout == 600.0
    assert policy._attempts._stream_timeout() == 600.0


def test_wire_recipe_keeps_mapped_timeout() -> None:
    built = _wire_recipe(effective_stall_timeout(300.0)).build()
    assert built.stall_timeout_seconds == 600.0
