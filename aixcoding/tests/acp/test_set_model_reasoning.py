# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""``session/set_model_reasoning``: validation, rewrite, reload and reply payload."""

from __future__ import annotations

import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from acp import RequestError

from chrys.app.acp.server import ChrysAcpServer
from chrys.app.acp.session_manager import AcpSessionError
from chrys.foundation.events.types import AgentRuntimeDetails, RuntimeModelDetails, UsageUpdate
from chrys.service.aixcoding.models import catalog as catalog_module
from chrys.service.aixcoding.models.reasoning import (
    THINK_OFF_CHAT_OPTIONS,
    THINK_ON_CHAT_OPTIONS,
    read_profile_reasoning,
)
from chrys.service.profiles.models.loader import load_profile_from_yaml


def _write_model(
    directory: Path,
    profile_id: str,
    *,
    efforts: list[str] | None = None,
    default: str = "",
    state: str = "",
    synced: bool = True,
) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    lines = [
        f"id: {profile_id}",
        f"name: {profile_id}",
        "provider: openai",
        f"model_id: {profile_id}",
    ]
    if synced:
        lines.append("synced_from_server: true")
    if efforts is not None:
        lines.append(f"reasoning_efforts: [{', '.join(efforts)}]")
    if default:
        lines.append(f"default_reasoning_effort: {default}")
    if state:
        lines.append(f"reasoning_state: '{state}'")
    path = directory / f"{profile_id}.yaml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _profile(profile_id: str) -> dict[str, Any]:
    return {"id": profile_id, "name": profile_id, "provider": "openai", "modelId": profile_id}


class _Client:
    def __init__(self) -> None:
        self.ext_notifications: list[tuple[str, dict[str, Any]]] = []

    async def ext_notification(self, method: str, params: dict[str, Any]) -> None:
        self.ext_notifications.append((method, params))


class _Manager:
    def __init__(self, current: str, profiles: list[dict[str, Any]]) -> None:
        self.current = current
        self.profiles = profiles
        self.reloads: list[str] = []
        self.reload_error: Exception | None = None
        self.pause_failed_sub_agents = False

    def get(self, session_id: Any) -> Any:
        if not isinstance(session_id, str):
            # The server hands already-resolved sessions back to get when the
            # isinstance(…, ManagedSession) shortcut applies; a real manager
            # never sees one, and this duck-typed stand-in mirrors that.
            return session_id
        if session_id != "s1":
            raise AcpSessionError(f"ACP session is not active: {session_id}")
        details = AgentRuntimeDetails(model=RuntimeModelDetails(profile_id=self.current, name=self.current))
        engine = SimpleNamespace(
            runtime_details=details,
            usage_publisher=SimpleNamespace(make_usage_event=lambda **_kwargs: UsageUpdate()),
        )
        return SimpleNamespace(session_id="s1", profile_name="Code", host=SimpleNamespace(engine=engine))

    async def reload_settings(self, session_id: str) -> None:
        if self.reload_error is not None:
            raise self.reload_error
        self.reloads.append(session_id)

    def list_model_profiles(self) -> list[dict[str, Any]]:
        return self.profiles


def _server(manager: _Manager) -> tuple[ChrysAcpServer, _Client]:
    client = _Client()
    server = ChrysAcpServer(manager, initial_vision=False)  # type: ignore[arg-type]
    server.on_connect(client)
    return server, client


@pytest.mark.anyio
async def test_set_rewrites_and_reloads_the_session(models_dir: Path) -> None:
    _write_model(models_dir, "deepseek-v4", efforts=["low", "medium", "high"], default="medium")
    manager = _Manager("deepseek-v4", [_profile("deepseek-v4")])
    server, client = _server(manager)
    path = models_dir / "deepseek-v4.yaml"

    result = await server.ext_method(
        "session/set_model_reasoning",
        {"sessionId": "s1", "think": True, "reasoningEffort": "high"},
    )

    assert result == {
        "sessionId": "s1",
        "modelId": "deepseek-v4",
        "reasoning": {
            "efforts": ["low", "medium", "high"],
            "defaultEffort": "medium",
            "think": True,
            "reasoningEffort": "high",
            "state": "high",
        },
    }
    assert manager.reloads == ["s1"]
    assert client.ext_notifications[0][0] == "chrys/runtime_update"
    assert client.ext_notifications[0][1]["sessionId"] == "s1"
    settings = read_profile_reasoning("deepseek-v4", models_dir)
    assert settings is not None and settings.state == "high"
    assert load_profile_from_yaml(path).chat_options == '{"extra_body":{"think":true},"reasoning_effort":"high"}'

    off = await server.ext_method("session/set_model_reasoning", {"sessionId": "s1", "think": False})
    assert off["reasoning"] == {
        "efforts": ["low", "medium", "high"],
        "defaultEffort": "medium",
        "think": False,
        "reasoningEffort": None,
        "state": "off",
    }
    assert load_profile_from_yaml(path).chat_options == THINK_OFF_CHAT_OPTIONS

    default = await server.ext_method("session/set_model_reasoning", {"sessionId": "s1", "think": True})
    assert default["reasoning"]["think"] is True
    assert default["reasoning"]["reasoningEffort"] == "medium"
    assert default["reasoning"]["state"] == "default"
    assert load_profile_from_yaml(path).chat_options == THINK_ON_CHAT_OPTIONS
    assert manager.reloads == ["s1", "s1", "s1"]


@pytest.mark.anyio
async def test_invalid_effort_is_invalid_params(models_dir: Path) -> None:
    _write_model(models_dir, "deepseek-v4", efforts=["low", "high"], default="high")
    _write_model(models_dir, "plain")
    manager = _Manager("deepseek-v4", [_profile("deepseek-v4"), _profile("plain")])
    server, client = _server(manager)
    path = models_dir / "deepseek-v4.yaml"
    before = path.read_bytes()

    with pytest.raises(RequestError) as excinfo:
        await server.ext_method(
            "session/set_model_reasoning",
            {"sessionId": "s1", "think": True, "reasoningEffort": "turbo"},
        )
    assert excinfo.value.code == -32602
    assert "turbo" in str(excinfo.value)

    for params in (
        {"sessionId": "s1", "think": False, "reasoningEffort": "high"},
        {"sessionId": "s1", "modelId": "plain", "think": True},
        {"sessionId": "s1", "think": "yes"},
        {"sessionId": "missing", "think": True},
    ):
        with pytest.raises(RequestError) as excinfo:
            await server.ext_method("session/set_model_reasoning", params)
        assert excinfo.value.code == -32602

    assert path.read_bytes() == before
    assert manager.reloads == []
    assert client.ext_notifications == []


@pytest.mark.anyio
async def test_other_model_rewrites_without_rebuild(models_dir: Path) -> None:
    _write_model(models_dir, "deepseek-v4", efforts=["low", "high"], default="high")
    qwen = _write_model(models_dir, "qwen-36", efforts=["low", "high"], default="low")
    manager = _Manager("deepseek-v4", [_profile("deepseek-v4"), _profile("qwen-36")])
    server, client = _server(manager)
    current_before = (models_dir / "deepseek-v4.yaml").read_bytes()

    result = await server.ext_method(
        "session/set_model_reasoning",
        {"sessionId": "s1", "modelId": "qwen-36", "think": True, "reasoningEffort": "high"},
    )

    assert result["modelId"] == "qwen-36"
    assert result["reasoning"]["reasoningEffort"] == "high"
    settings = read_profile_reasoning("qwen-36", models_dir)
    assert settings is not None and settings.state == "high"
    assert load_profile_from_yaml(qwen).chat_options == '{"extra_body":{"think":true},"reasoning_effort":"high"}'
    assert manager.reloads == []
    assert (models_dir / "deepseek-v4.yaml").read_bytes() == current_before
    assert [method for method, _payload in client.ext_notifications] == ["chrys/runtime_update"]


@pytest.mark.anyio
async def test_reload_timeout_keeps_saved_state(models_dir: Path) -> None:
    _write_model(models_dir, "deepseek-v4", efforts=["low", "high"], default="high")
    manager = _Manager("deepseek-v4", [_profile("deepseek-v4")])
    manager.reload_error = AcpSessionError("Timed out waiting for settings reload.")
    server, client = _server(manager)

    with pytest.raises(RequestError) as excinfo:
        await server.ext_method("session/set_model_reasoning", {"sessionId": "s1", "think": False})

    assert excinfo.value.code == -32602
    assert "Timed out" in str(excinfo.value)
    settings = read_profile_reasoning("deepseek-v4", models_dir)
    assert settings is not None and settings.state == "off"
    assert load_profile_from_yaml(models_dir / "deepseek-v4.yaml").chat_options == THINK_OFF_CHAT_OPTIONS
    assert client.ext_notifications == []


@pytest.mark.anyio
async def test_rewrite_runs_off_the_event_loop(models_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The rewrite takes the catalog's write lock and does file I/O: it must not run on the ACP event loop's thread."""
    _write_model(models_dir, "deepseek-v4", efforts=["low", "high"], default="high")
    manager = _Manager("deepseek-v4", [_profile("deepseek-v4")])
    server, _client = _server(manager)
    loop_thread = threading.current_thread()
    seen: list[threading.Thread] = []
    real_rewrite = catalog_module.rewrite_profile_reasoning

    def _recording(profile_id: str, state: str) -> Any:
        seen.append(threading.current_thread())
        return real_rewrite(profile_id, state)

    monkeypatch.setattr(catalog_module, "rewrite_profile_reasoning", _recording)

    result = await server.ext_method("session/set_model_reasoning", {"sessionId": "s1", "think": False})

    assert result["reasoning"]["state"] == "off"
    assert len(seen) == 1 and seen[0] is not loop_thread
    assert load_profile_from_yaml(models_dir / "deepseek-v4.yaml").chat_options == THINK_OFF_CHAT_OPTIONS
