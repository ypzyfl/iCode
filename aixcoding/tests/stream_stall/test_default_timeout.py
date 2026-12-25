# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Behaviour anchors for the 630s default read timeout (DEVELOPMENT.md §5).

The default lives in one place — ``ModelProfile.http_read_timeout`` in
``schema.py``; the YAML loader and the TUI form fall back to it instead of
carrying their own literal. These tests call the real upstream symbols that
consume the timeout and assert 630s survives down to the watchdog and the
HTTP client, while an explicit profile value is preserved.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import create_autospec

import pytest

from chrys.app.tui.screens.models.screen import ModelConfigScreen
from chrys.foundation.events.bus import EventBus
from chrys.kernel import Agent, AgentSession
from chrys.orchestration.engine.run.bindings import TurnBindings
from chrys.orchestration.invoker.resources import Conversation
from chrys.service.agent_middleware import ApprovalMiddleware, AskUserMiddleware
from chrys.service.agent_middleware.injection import InjectionMiddleware
from chrys.service.llm.clients import create_client
from chrys.service.profiles.models.loader import load_profile_from_yaml
from chrys.service.profiles.models.schema import ModelProfile
from chrys.service.profiles.models.serializer import profile_to_dict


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


def test_model_profile_default_read_timeout_is_630() -> None:
    assert ModelProfile(id="p", name="p").http_read_timeout == 630.0
    assert _profile().http_read_timeout == 630.0


def test_loader_defaults_to_the_schema_default(tmp_path: Path) -> None:
    path = tmp_path / "default.yaml"
    path.write_text("name: Default\n", encoding="utf-8")
    profile = load_profile_from_yaml(path)
    assert profile.http_read_timeout == ModelProfile.http_read_timeout == 630.0


def test_loader_keeps_an_explicit_read_timeout(tmp_path: Path) -> None:
    path = tmp_path / "slow.yaml"
    path.write_text("name: Slow\nhttp_read_timeout: 120.0\n", encoding="utf-8")
    assert load_profile_from_yaml(path).http_read_timeout == 120.0


def test_serializer_omits_only_the_new_default() -> None:
    assert "http_read_timeout" not in profile_to_dict(ModelProfile(id="p", name="p"))
    assert profile_to_dict(_profile(http_read_timeout=300.0))["http_read_timeout"] == 300.0


async def test_client_read_timeout_follows_the_profile_default() -> None:
    profile = _profile()
    stack = await create_client(profile)
    try:
        timeout = stack.inner.inner.sdk_client._client.timeout
        assert timeout.read == 630.0
        assert timeout.write == 630.0
        assert timeout.pool == 630.0
        assert timeout.connect == profile.http_connect_timeout
    finally:
        await stack.aclose()


async def test_client_keeps_an_explicit_read_timeout() -> None:
    profile = _profile(http_read_timeout=120.0)
    stack = await create_client(profile)
    try:
        timeout = stack.inner.inner.sdk_client._client.timeout
        assert timeout.read == 120.0
        assert timeout.write == 120.0
        assert timeout.pool == 120.0
    finally:
        await stack.aclose()


def test_tui_blank_read_timeout_falls_back_to_schema_default(monkeypatch: pytest.MonkeyPatch) -> None:
    """An emptied TUI timeout field must resolve to the schema default, not a literal 300."""
    values: dict[str, object] = {
        "#mc-provider": "openai",
        "#mc-api-style": "chat_completions",
        "#mc-name": "Stub",
        "#mc-model": "m",
        "#mc-max-tokens": "200000",
        "#mc-max-output-tokens": "32000",
        "#mc-base-url": "",
        "#mc-api-key": "",
        "#mc-connect-timeout": "10.0",
        "#mc-read-timeout": "",
        "#mc-max-retries": "2",
        "#mc-skip-tls": False,
        "#mc-bypass-proxy": False,
        "#mc-stream": True,
        "#mc-vision": False,
    }
    screen = object.__new__(ModelConfigScreen)
    screen._selected_profile_id = "stub"
    screen._registry = SimpleNamespace(get=lambda _id: None)
    screen._read_kv_list = lambda *_a: []
    monkeypatch.setattr(screen, "query_one", lambda selector, *_a: SimpleNamespace(value=values[selector]))

    assert screen._build_profile_from_form().http_read_timeout == 630.0


def test_turn_bindings_carry_the_profile_default_to_both_watchdogs() -> None:
    bindings = TurnBindings(
        conversation=Conversation(),
        agent=create_autospec(Agent, instance=True),
        session=AgentSession(),
        event_bus=EventBus(),
        approval_middleware=create_autospec(ApprovalMiddleware, instance=True),
        ask_user_middleware=create_autospec(AskUserMiddleware, instance=True),
        injection_middleware=InjectionMiddleware(),
        stream_attempt_timeout=_profile().http_read_timeout,
    )
    assert bindings._stream_attempt_timeout == 630.0
    assert bindings._attempts._stream_timeout() == 630.0
    assert bindings._build_wire_retry_policy().stall_timeout_seconds == 630.0
