# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""ACP model rows carry ``_meta.chrys.reasoning`` for thinking models only."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from chrys.app.acp.server import ChrysAcpServer
from chrys.foundation.events.types import AgentRuntimeDetails, RuntimeModelDetails, UsageUpdate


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


class _Manager:
    def __init__(self, current: str, profiles: list[dict[str, Any]]) -> None:
        self.current = current
        self.profiles = profiles

    def get(self, session_id: str) -> SimpleNamespace:
        details = AgentRuntimeDetails(model=RuntimeModelDetails(profile_id=self.current, name=self.current))
        engine = SimpleNamespace(
            runtime_details=details,
            usage_publisher=SimpleNamespace(make_usage_event=lambda **_kwargs: UsageUpdate()),
        )
        return SimpleNamespace(session_id=session_id, profile_name="Code", host=SimpleNamespace(engine=engine))

    def list_model_profiles(self) -> list[dict[str, Any]]:
        return self.profiles


def _server(manager: _Manager) -> ChrysAcpServer:
    return ChrysAcpServer(manager, initial_vision=False)  # type: ignore[arg-type]


def test_meta_carries_efforts_default_and_state(models_dir: Path) -> None:
    _write_model(models_dir, "deepseek-v4", efforts=["low", "medium", "high"], default="high", state="high")
    _write_model(models_dir, "deepseek-off", efforts=["low", "high"], default="high", state="off")
    _write_model(models_dir, "deepseek-default", efforts=["low", "high"], default="high", state="default")
    _write_model(models_dir, "qwen-36", efforts=[])
    manager = _Manager(
        "deepseek-v4",
        [
            _profile("deepseek-v4"),
            _profile("deepseek-off"),
            _profile("deepseek-default"),
            _profile("qwen-36"),
        ],
    )

    state = _server(manager)._session_model_state("s1")

    rows = {model.model_id: model for model in state.available_models}
    assert rows["deepseek-v4"].field_meta == {
        "chrys": {
            "reasoning": {
                "efforts": ["low", "medium", "high"],
                "defaultEffort": "high",
                "think": True,
                "reasoningEffort": "high",
                "state": "high",
            }
        }
    }
    assert rows["deepseek-off"].field_meta == {
        "chrys": {
            "reasoning": {
                "efforts": ["low", "high"],
                "defaultEffort": "high",
                "think": False,
                "reasoningEffort": None,
                "state": "off",
            }
        }
    }
    assert rows["qwen-36"].field_meta == {
        "chrys": {"reasoning": {"efforts": [], "think": True, "reasoningEffort": None, "state": "default"}}
    }
    # Same level in effect, different user choice: only ``state`` tells them apart.
    on_default = rows["deepseek-default"].field_meta["chrys"]["reasoning"]
    on_explicit = rows["deepseek-v4"].field_meta["chrys"]["reasoning"]
    assert on_default["reasoningEffort"] == on_explicit["reasoningEffort"] == "high"
    assert (on_default["state"], on_explicit["state"]) == ("default", "high")

    wire = state.model_dump(by_alias=True, exclude_none=True)
    assert wire["availableModels"][0]["_meta"]["chrys"]["reasoning"]["reasoningEffort"] == "high"


def test_non_thinking_model_has_no_meta(models_dir: Path) -> None:
    _write_model(models_dir, "plain")
    _write_model(models_dir, "mine", efforts=["low"], synced=False)
    manager = _Manager("plain", [_profile("plain"), _profile("mine"), _profile("ghost")])

    state = _server(manager)._session_model_state("s1")

    rows = {model.model_id: model for model in state.available_models}
    for profile_id in ("plain", "mine", "ghost"):
        assert rows[profile_id].field_meta is None
    wire = state.model_dump(by_alias=True, exclude_none=True)
    for row in wire["availableModels"]:
        assert "_meta" not in row


@pytest.mark.anyio
async def test_initialize_declares_the_set_reasoning_method() -> None:
    manager = _Manager("deepseek-v4", [_profile("deepseek-v4")])
    server = _server(manager)

    response = await server.initialize(protocol_version=1, client_capabilities=None, client_info=None)

    methods = response.agent_capabilities.field_meta["chrys"]["methods"]
    assert "session/set_model_reasoning" in methods
