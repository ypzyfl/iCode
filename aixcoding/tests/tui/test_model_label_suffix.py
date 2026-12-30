# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Model-indicator reasoning suffix: label, tooltip and cache invalidation."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from chrys.app.aixcoding.tui import think_actions
from chrys.app.tui.screens.main.model_indicator import compute_model_indicator_state
from chrys.foundation.events.types import RuntimeModelDetails
from chrys.foundation.i18n import Localizer
from chrys.service.aixcoding.models import catalog as catalog_module

_EN = Localizer("en")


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
        "name: DeepSeek V4",
        "provider: deepseek-openai",
        "api_style: chat_completions",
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


def _details(profile_id: str, *, source: str = "active", name: str = "DeepSeek V4") -> RuntimeModelDetails:
    return RuntimeModelDetails(
        profile_id=profile_id,
        name=name,
        provider="deepseek-openai",
        api_style="chat_completions",
        model_id="deepseek-v4",
        max_context_tokens=200_000,
        selection_source=cast(Any, source),
    )


@pytest.mark.parametrize(
    ("efforts", "default", "state", "suffix", "tooltip_line"),
    [
        (["low", "medium", "high"], "medium", "off", " · 关闭", "思考：关闭 — 运行 /think 切换"),
        (
            ["low", "medium", "high"],
            "medium",
            "high",
            " · high",
            "思考：开启（档位：high） — 运行 /think 切换",
        ),
        (
            ["low", "medium", "high"],
            "medium",
            "default",
            " · medium",
            "思考：开启（档位：medium） — 运行 /think 切换",
        ),
        (
            ["low", "medium", "high"],
            "medium",
            "",
            " · medium",
            "思考：开启（档位：medium） — 运行 /think 切换",
        ),
        (["low", "medium", "high"], "", "", " · 思考", "思考：开启 — 运行 /think 切换"),
        ([], "", "", " · 思考", "思考：开启 — 运行 /think 切换"),
        (["low"], "", "default", " · 思考", "思考：开启 — 运行 /think 切换"),
    ],
)
def test_label_suffix_per_state(
    models_dir: Path,
    efforts: list[str],
    default: str,
    state: str,
    suffix: str,
    tooltip_line: str,
) -> None:
    _write_model(models_dir, "deepseek-v4", efforts=efforts, default=default, state=state)

    indicator = compute_model_indicator_state(_details("deepseek-v4"), True, "Code", _EN)

    assert indicator.mode == "select"
    assert indicator.visible is True
    assert indicator.label == f"DeepSeek V4{suffix}"
    assert indicator.tooltip.splitlines()[-1] == tooltip_line


def test_locked_label_carries_suffix_and_full_tooltip(models_dir: Path) -> None:
    _write_model(models_dir, "deepseek-v4", efforts=["low", "high"], default="high", state="high")

    indicator = compute_model_indicator_state(_details("deepseek-v4", source="agent"), True, "Code", _EN)

    assert indicator.mode == "locked"
    assert indicator.label == "DeepSeek V4 · high"
    lines = indicator.tooltip.splitlines()
    assert "思考：开启（档位：high） — 运行 /think 切换" in lines
    assert any("Code" in line for line in lines)


def test_non_thinking_model_has_no_suffix(models_dir: Path) -> None:
    _write_model(models_dir, "plain")
    _write_model(models_dir, "mine", efforts=["low"], synced=False)

    for profile_id in ("plain", "mine", "ghost"):
        indicator = compute_model_indicator_state(_details(profile_id), True, "Code", _EN)

        assert indicator.label == "DeepSeek V4"
        assert "思考：" not in indicator.tooltip
        assert think_actions.model_label_suffix(profile_id) == ""
        assert think_actions.model_reasoning_tooltip_line(profile_id) == ""


def test_tooltip_carries_full_text(models_dir: Path) -> None:
    _write_model(models_dir, "deepseek-v4", efforts=["low", "high"], default="high", state="high")

    indicator = compute_model_indicator_state(_details("deepseek-v4", name="DeepSeek V4.1 Flash"), True, "Code", _EN)

    assert indicator.label == "DeepSeek V4.1 Flash · high"
    assert indicator.tooltip.splitlines()[-1] == "思考：开启（档位：high） — 运行 /think 切换"


def test_suffix_cache_refreshes_after_rewrite(models_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write_model(models_dir, "deepseek-v4", efforts=["low", "medium", "high"], default="medium")
    assert think_actions.model_label_suffix("deepseek-v4") == " · medium"

    reads = 0
    real_read = think_actions.read_profile_reasoning

    def _counting_read(profile_id: str, directory: Path) -> Any:
        nonlocal reads
        reads += 1
        return real_read(profile_id, directory)

    monkeypatch.setattr(think_actions, "read_profile_reasoning", _counting_read)
    assert think_actions.model_label_suffix("deepseek-v4") == " · medium"
    assert reads == 0, "unchanged file fingerprint must be served from the process cache"

    catalog_module.rewrite_profile_reasoning("deepseek-v4", "off")
    assert think_actions.model_label_suffix("deepseek-v4") == " · 关闭"
    assert reads == 1
