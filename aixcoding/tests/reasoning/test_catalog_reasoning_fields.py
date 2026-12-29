# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Catalog translation, write-out and composition tests for reasoning fields.

Covers ``aixcoding/docs/batches/model-reasoning-effort/test-plan.md`` rows 1,
5, 6 and 13 for the catalog sync path.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest

from chrys.service.aixcoding.models import catalog as catalog_module
from chrys.service.aixcoding.models.reasoning import (
    DEFAULT_REASONING_EFFORT_KEY,
    REASONING_EFFORTS_KEY,
    REASONING_STATE_KEY,
    THINK_OFF_CHAT_OPTIONS,
    THINK_ON_CHAT_OPTIONS,
    ReasoningSpec,
    read_profile_reasoning,
)
from chrys.service.profiles.file_scan import read_profile_mapping
from chrys.service.profiles.models.loader import load_profile_from_yaml
from chrys.service.profiles.models.registry import ModelProfileRegistry


def _payload(
    model: str = "deepseek-v4",
    *,
    reasoning: object = True,
    efforts: object = None,
    default: object = None,
    include_reasoning: bool = True,
) -> dict[str, Any]:
    completion: dict[str, Any] = {}
    if include_reasoning:
        completion["reasoning"] = reasoning
    if efforts is not None:
        completion["reasoningEffort"] = efforts
    if default is not None:
        completion["defaultReasoningEffort"] = default
    return {"models": [{"model": model, "title": model, "completionOptions": completion}]}


def test_translation_normalizes_efforts_and_default() -> None:
    payload = _payload(efforts=[" high ", "low", "high", "low", "xhigh"], default="high")
    item = catalog_module.translate_models_payload(payload)["items"][0]
    assert item["chat_options"] == THINK_ON_CHAT_OPTIONS
    for key in (REASONING_EFFORTS_KEY, DEFAULT_REASONING_EFFORT_KEY, REASONING_STATE_KEY):
        assert key not in item, "declarations ride along as a bypass field, never inside items"

    catalog = catalog_module.parse_catalog(payload)
    spec = catalog.reasoning_for("deepseek-v4")
    assert spec == ReasoningSpec(efforts=("high", "low", "xhigh"), default_effort="high")


def test_malformed_efforts_are_dropped_with_detail_log(detail_capture: list[logging.LogRecord]) -> None:
    catalog = catalog_module.parse_catalog(_payload(efforts=["high", "", "  ", 3, None, "low", "high"]))
    assert catalog.reasoning_for("deepseek-v4") == ReasoningSpec(efforts=("high", "low"), default_effort="")
    messages = [record.getMessage() for record in detail_capture]
    assert sum("不是非空字符串" in message for message in messages) == 4
    assert any("None" in message for message in messages)

    detail_capture.clear()
    catalog = catalog_module.parse_catalog(_payload(efforts="high"))
    assert catalog.reasoning_for("deepseek-v4") == ReasoningSpec()
    assert any("不是数组" in record.getMessage() for record in detail_capture)


def test_default_outside_efforts_is_dropped(detail_capture: list[logging.LogRecord]) -> None:
    catalog = catalog_module.parse_catalog(_payload(efforts=["low"], default="high"))
    assert catalog.reasoning_for("deepseek-v4") == ReasoningSpec(efforts=("low",), default_effort="")
    assert any(
        "默认思考档位" in record.getMessage() and "不在档位数组内" in record.getMessage() for record in detail_capture
    )

    detail_capture.clear()
    catalog = catalog_module.parse_catalog(_payload(efforts=[], default="high"))
    assert catalog.reasoning_for("deepseek-v4") == ReasoningSpec()
    assert any("默认思考档位" in record.getMessage() for record in detail_capture)

    detail_capture.clear()
    catalog = catalog_module.parse_catalog(_payload(efforts=["low"], default=3))
    assert catalog.reasoning_for("deepseek-v4") == ReasoningSpec(efforts=("low",), default_effort="")
    assert any("不是字符串" in record.getMessage() for record in detail_capture)


def test_reserved_level_names_are_dropped_with_detail_log(
    catalog_disk: Path, detail_capture: list[logging.LogRecord]
) -> None:
    """``off`` / ``default`` / ``on`` are the client's own state names: a level carrying one could never be selected."""
    catalog = catalog_module.parse_catalog(_payload(efforts=["off", "low", "default", "high", "on"], default="default"))
    assert catalog.reasoning_for("deepseek-v4") == ReasoningSpec(efforts=("low", "high"), default_effort="")
    messages = [record.getMessage() for record in detail_capture]
    assert sum("与保留字冲突" in message for message in messages) == 3
    assert any("默认思考档位" in message and "不在档位数组内" in message for message in messages)

    catalog_module.apply_catalog(catalog)
    text = (catalog_disk / "deepseek-v4.yaml").read_text(encoding="utf-8")
    assert read_profile_mapping(text)[REASONING_EFFORTS_KEY] == ["low", "high"]
    assert DEFAULT_REASONING_EFFORT_KEY not in text


def test_apply_catalog_writes_reasoning_keys_and_reload_keeps_them(catalog_disk: Path) -> None:
    catalog = catalog_module.parse_catalog(_payload(efforts=["low", "high"], default="high"))
    catalog_module.apply_catalog(catalog)
    path = catalog_disk / "deepseek-v4.yaml"
    text = path.read_text(encoding="utf-8")
    assert "reasoning_efforts:" in text
    assert "default_reasoning_effort: high" in text
    assert "synced_from_server: true" in text
    assert REASONING_STATE_KEY not in text, "no user selection yet writes no reasoning_state"
    mapping = read_profile_mapping(text)
    assert mapping[REASONING_EFFORTS_KEY] == ["low", "high"]
    assert mapping[DEFAULT_REASONING_EFFORT_KEY] == "high"

    loaded = load_profile_from_yaml(path)
    assert loaded.chat_options == THINK_ON_CHAT_OPTIONS
    assert not hasattr(loaded, REASONING_EFFORTS_KEY), "the upstream loader ignores the custom keys"
    settings = read_profile_reasoning("deepseek-v4", catalog_disk)
    assert settings is not None
    assert settings.spec == ReasoningSpec(efforts=("low", "high"), default_effort="high")
    assert settings.state == ""


def test_compose_failure_falls_back_and_sync_still_succeeds(
    catalog_disk: Path,
    monkeypatch: pytest.MonkeyPatch,
    detail_capture: list[logging.LogRecord],
) -> None:
    catalog = catalog_module.parse_catalog(_payload(efforts=["low", "high"], default="high"))

    def _explode(_spec: ReasoningSpec, _state: object) -> str:
        raise RuntimeError("boom")

    monkeypatch.setattr(catalog_module, "compose_chat_options", _explode)
    result = catalog_module.apply_catalog(catalog)

    assert result.composed_items[0].chat_options == THINK_ON_CHAT_OPTIONS
    path = catalog_disk / "deepseek-v4.yaml"
    assert load_profile_from_yaml(path).chat_options == THINK_ON_CHAT_OPTIONS
    assert REASONING_STATE_KEY not in path.read_text(encoding="utf-8")
    assert any("合成失败" in record.getMessage() for record in detail_capture)


def test_sync_preserves_reasoning_state_and_recomposes(catalog_disk: Path) -> None:
    catalog_v1 = catalog_module.parse_catalog(_payload(efforts=["low", "high"], default="high"))
    catalog_module.apply_catalog(catalog_v1)
    catalog_module.rewrite_profile_reasoning("deepseek-v4", "off")

    path = catalog_disk / "deepseek-v4.yaml"
    catalog_module.apply_catalog(catalog_v1)
    mapping = read_profile_mapping(path.read_text(encoding="utf-8"))
    assert mapping[REASONING_STATE_KEY] == "off"
    assert "reasoning_state: 'off'" in path.read_text(encoding="utf-8")
    assert load_profile_from_yaml(path).chat_options == THINK_OFF_CHAT_OPTIONS

    catalog_v2 = catalog_module.parse_catalog(_payload(efforts=["low", "high", "xhigh"], default="xhigh"))
    catalog_module.apply_catalog(catalog_v2)
    text = path.read_text(encoding="utf-8")
    assert read_profile_mapping(text)[REASONING_STATE_KEY] == "off"
    assert "default_reasoning_effort: xhigh" in text
    assert load_profile_from_yaml(path).chat_options == THINK_OFF_CHAT_OPTIONS

    catalog_module.rewrite_profile_reasoning("deepseek-v4", "high")
    catalog_module.apply_catalog(catalog_v2)
    assert read_profile_mapping(path.read_text(encoding="utf-8"))[REASONING_STATE_KEY] == "high"
    assert load_profile_from_yaml(path).chat_options == '{"extra_body":{"think":true},"reasoning_effort":"high"}'


def test_publish_installs_composed_snapshot(catalog_disk: Path) -> None:
    catalog = catalog_module.parse_catalog(_payload(efforts=["low", "high"], default="high"))
    catalog_module.apply_catalog(catalog)
    catalog_module.rewrite_profile_reasoning("deepseek-v4", "off")
    result = catalog_module.apply_catalog(catalog)

    assert result.composed_items[0].chat_options == THINK_OFF_CHAT_OPTIONS
    registry = ModelProfileRegistry()
    runtime = catalog_module._SyncRuntime(registry, lambda _result: None, timeout=1.0)
    runtime._publish(catalog, result)

    installed = registry.get("deepseek-v4")
    assert installed is not None
    disk = load_profile_from_yaml(catalog_disk / "deepseek-v4.yaml")
    assert installed.chat_options == disk.chat_options == THINK_OFF_CHAT_OPTIONS


def test_reasoning_false_composes_think_false(catalog_disk: Path) -> None:
    catalog = catalog_module.parse_catalog(_payload("plain", reasoning=False))
    assert catalog.reasoning == ()
    assert catalog.items[0].chat_options == THINK_OFF_CHAT_OPTIONS

    catalog_module.apply_catalog(catalog)
    path = catalog_disk / "plain.yaml"
    text = path.read_text(encoding="utf-8")
    assert "chat_options:" in text
    assert REASONING_EFFORTS_KEY not in text
    assert DEFAULT_REASONING_EFFORT_KEY not in text
    assert REASONING_STATE_KEY not in text
    assert load_profile_from_yaml(path).chat_options == THINK_OFF_CHAT_OPTIONS
    assert read_profile_reasoning("plain", catalog_disk) is None


@pytest.mark.parametrize(
    "completion",
    [
        {},
        {"reasoning": None},
        {"reasoning": "true"},
        {"reasoning": 1},
        {"reasoning": []},
        {"reasoning": {}},
    ],
)
def test_missing_or_non_boolean_reasoning_writes_no_chat_options(
    catalog_disk: Path, completion: dict[str, Any]
) -> None:
    payload = {"models": [{"model": "plain", "completionOptions": completion}]}
    catalog = catalog_module.parse_catalog(payload)
    assert catalog.reasoning == ()
    assert catalog.items[0].chat_options == ""

    catalog_module.apply_catalog(catalog)
    text = (catalog_disk / "plain.yaml").read_text(encoding="utf-8")
    assert "chat_options" not in text
    assert REASONING_EFFORTS_KEY not in text
    assert REASONING_STATE_KEY not in text


def test_version_fingerprint_tracks_declaration_not_state(catalog_disk: Path) -> None:
    payload_a = _payload(efforts=["low", "high"], default="high")
    payload_b = _payload(efforts=["low"], default="low")
    catalog_a = catalog_module.parse_catalog(payload_a)
    catalog_b = catalog_module.parse_catalog(payload_b)
    assert catalog_a.version != catalog_b.version, "the declaration is part of the catalog version"

    catalog_module.apply_catalog(catalog_a)
    catalog_module.rewrite_profile_reasoning("deepseek-v4", "high")
    assert catalog_module.parse_catalog(payload_a).version == catalog_a.version, "user state never enters the version"


def test_compose_failure_injected_before_parse_never_fails_the_sync(
    catalog_disk: Path,
    monkeypatch: pytest.MonkeyPatch,
    detail_capture: list[logging.LogRecord],
) -> None:
    """Parsing composes nothing: a composition failure degrades per model, on write.

    The injection lands before ``parse_catalog``. The test above patched only
    after parsing, so the first composition went unguarded (peer review of the
    PR): one broken composition must cost one model its reasoning state, never
    the catalog its other models.
    """

    def _explode(_spec: ReasoningSpec, _state: object) -> str:
        raise RuntimeError("boom")

    monkeypatch.setattr(catalog_module, "compose_chat_options", _explode)
    payload = {
        "models": [
            {
                "model": "deepseek-v4",
                "title": "DeepSeek V4",
                "completionOptions": {
                    "reasoning": True,
                    "reasoningEffort": ["low", "high"],
                    "defaultReasoningEffort": "high",
                },
            },
            {"model": "plain", "title": "Plain"},
        ]
    }
    item = catalog_module.translate_models_payload(payload)["items"][0]
    assert item["chat_options"] == THINK_ON_CHAT_OPTIONS, "the parse stage carries the plain thinking switch"

    catalog = catalog_module.parse_catalog(payload)
    result = catalog_module.apply_catalog(catalog)

    thinking = next(profile for profile in result.composed_items if profile.id == "deepseek-v4")
    plain = next(profile for profile in result.composed_items if profile.id == "plain")
    assert thinking.chat_options == THINK_ON_CHAT_OPTIONS, "the failing model keeps the pre-batch value"
    assert plain.chat_options == "", "the other model is untouched by its neighbour's failure"
    assert load_profile_from_yaml(catalog_disk / "deepseek-v4.yaml").chat_options == THINK_ON_CHAT_OPTIONS
    assert REASONING_STATE_KEY not in (catalog_disk / "deepseek-v4.yaml").read_text(encoding="utf-8")
    assert (catalog_disk / "plain.yaml").is_file()
    assert any("合成失败" in record.getMessage() for record in detail_capture)
