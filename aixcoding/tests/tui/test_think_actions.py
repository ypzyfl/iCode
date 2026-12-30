# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""/think action behavior: option rows, validation, busy guards and the rewrite flow."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from chrys.app.aixcoding.tui import think_actions
from chrys.service.aixcoding.models import catalog as catalog_module
from chrys.service.aixcoding.models.catalog import ModelCatalogError
from chrys.service.aixcoding.models.reasoning import (
    THINK_OFF_CHAT_OPTIONS,
    THINK_ON_CHAT_OPTIONS,
    ReasoningSpec,
    read_profile_reasoning,
)
from chrys.service.profiles.models.loader import load_profile_from_yaml
from chrys.service.profiles.models.schema import ModelProfile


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


def _host(
    profile_id: str = "deepseek-v4",
    *,
    confirmed: bool = True,
    running: bool = False,
    loading: bool = False,
    busy: bool = False,
) -> SimpleNamespace:
    events: list[str] = []
    notifications: list[tuple[str, str]] = []
    markup_flags: list[bool] = []

    def notify(message: str, *, severity: str = "information", markup: bool = True) -> None:
        notifications.append((message, severity))
        markup_flags.append(markup)

    host = SimpleNamespace(
        _state=SimpleNamespace(
            run=SimpleNamespace(agent_running=running, agent_loading=loading),
            runtime=SimpleNamespace(
                details=SimpleNamespace(model=SimpleNamespace(profile_id=profile_id)),
                details_confirmed=confirmed,
            ),
        ),
        _services=SimpleNamespace(active_model_profile_id=profile_id, execution_busy=lambda: busy),
        notify=notify,
        _refresh_model_indicator=lambda: events.append("refresh"),
        _start_manual_reload=lambda: events.append("reload"),
    )
    host.events = events
    host.notifications = notifications
    host.markup_flags = markup_flags
    return host


def _labels(options: list[tuple[str, Any]]) -> dict[str, str]:
    return {value: label.plain for value, label in options}


def test_options_for_two_or_more_levels(models_dir: Path) -> None:
    _write_model(models_dir, "deepseek-v4", efforts=["low", "medium", "high"], default="medium")
    host = _host()

    options = think_actions.think_options(host)
    assert [value for value, _label in options] == ["off", "low", "medium", "high"]
    labels = _labels(options)
    assert labels["off"].startswith("  ") and labels["medium"].startswith("● medium")
    assert think_actions.current_think(host) == "medium"

    catalog_module.rewrite_profile_reasoning("deepseek-v4", "default")
    assert think_actions.current_think(host) == "medium"
    assert _labels(think_actions.think_options(host))["medium"].startswith("● medium")

    catalog_module.rewrite_profile_reasoning("deepseek-v4", "high")
    assert think_actions.current_think(host) == "high"
    assert _labels(think_actions.think_options(host))["high"].startswith("● high")

    catalog_module.rewrite_profile_reasoning("deepseek-v4", "off")
    assert think_actions.current_think(host) == "off"
    assert _labels(think_actions.think_options(host))["off"] == "● 关闭"


def test_options_without_named_default_keep_default_row(models_dir: Path) -> None:
    _write_model(models_dir, "deepseek-v4", efforts=["low", "high"])
    host = _host()

    options = think_actions.think_options(host)
    assert [value for value, _label in options] == ["off", "default", "low", "high"]
    assert _labels(options)["default"].startswith("● 默认")
    assert think_actions.current_think(host) == "default"


def test_options_for_at_most_one_level(models_dir: Path) -> None:
    _write_model(models_dir, "qwen-36", efforts=[])
    host = _host("qwen-36")

    options = think_actions.think_options(host)
    assert [value for value, _label in options] == ["off", "on"]
    assert _labels(options)["on"] == "● 开启"
    assert think_actions.current_think(host) == "on"

    _write_model(models_dir, "qwen-single", efforts=["low"], default="low", state="off")
    single = _host("qwen-single")
    assert [value for value, _label in think_actions.think_options(single)] == ["off", "on"]
    assert _labels(think_actions.think_options(single))["off"] == "● 关闭"
    assert think_actions.current_think(single) == "off"


def test_non_thinking_model_is_rejected(models_dir: Path) -> None:
    plain = _write_model(models_dir, "plain")
    original = plain.read_text(encoding="utf-8")
    host = _host("plain")

    assert think_actions.think_options(host) == []
    assert think_actions.current_think(host) == ""

    think_actions.set_think(host, "off")
    assert host.notifications == [("当前模型不支持思考设置", "warning")]
    assert host.events == []
    assert plain.read_text(encoding="utf-8") == original

    _write_model(models_dir, "mine", efforts=["low"], synced=False)
    custom = _host("mine")
    assert think_actions.think_options(custom) == []
    think_actions.set_think(custom, "off")
    assert custom.notifications == [("当前模型不支持思考设置", "warning")]


def test_invalid_argument_warns(models_dir: Path) -> None:
    path = _write_model(models_dir, "deepseek-v4", efforts=["low", "high"], default="high")
    original = path.read_text(encoding="utf-8")
    host = _host()

    think_actions.set_think(host, "turbo")
    think_actions.set_think(host, "   ")
    think_actions.set_think(host, "default")
    assert host.notifications == [
        ("用法：/think <off|low|high>", "warning"),
        ("用法：/think <off|low|high>", "warning"),
        ("用法：/think <off|low|high>", "warning"),
    ]
    assert host.events == []
    assert path.read_text(encoding="utf-8") == original


@pytest.mark.parametrize(
    ("running", "loading", "busy"),
    [(True, False, False), (False, True, False), (False, False, True)],
)
def test_busy_screen_refuses_to_change(models_dir: Path, running: bool, loading: bool, busy: bool) -> None:
    path = _write_model(models_dir, "deepseek-v4", efforts=["low", "high"], default="high")
    original = path.read_text(encoding="utf-8")
    host = _host(running=running, loading=loading, busy=busy)

    think_actions.set_think(host, "off")

    assert host.notifications == [("回合运行中，暂时无法切换思考状态", "warning")]
    assert host.events == []
    assert path.read_text(encoding="utf-8") == original


def test_unconfirmed_runtime_asks_to_wait(models_dir: Path) -> None:
    path = _write_model(models_dir, "deepseek-v4", efforts=["low", "high"], default="high")
    original = path.read_text(encoding="utf-8")
    host = _host(confirmed=False)

    think_actions.set_think(host, "off")

    assert host.notifications == [("模型尚未就绪，请稍后再试", "warning")]
    assert host.events == []
    assert path.read_text(encoding="utf-8") == original


def test_set_rewrites_file_refreshes_and_reloads(models_dir: Path) -> None:
    _write_model(models_dir, "deepseek-v4", efforts=["low", "high"], default="high")
    host = _host()

    think_actions.set_think(host, "off")
    assert host.notifications == [("已切换思考状态：关闭", "information")]
    assert host.events == ["refresh", "reload"]
    settings = read_profile_reasoning("deepseek-v4", models_dir)
    assert settings is not None and settings.state == "off"
    path = models_dir / "deepseek-v4.yaml"
    assert load_profile_from_yaml(path).chat_options == THINK_OFF_CHAT_OPTIONS

    think_actions.set_think(host, "high")
    assert host.notifications[-1] == ("已切换思考状态：high", "information")
    assert load_profile_from_yaml(path).chat_options == '{"extra_body":{"think":true},"reasoning_effort":"high"}'

    _write_model(models_dir, "deepseek-nodefault", efforts=["low", "high"])
    nodefault = _host("deepseek-nodefault")
    think_actions.set_think(nodefault, "default")
    assert nodefault.notifications[-1] == ("已切换思考状态：默认", "information")
    assert load_profile_from_yaml(models_dir / "deepseek-nodefault.yaml").chat_options == THINK_ON_CHAT_OPTIONS

    _write_model(models_dir, "qwen-36", efforts=[])
    qwen = _host("qwen-36")
    think_actions.set_think(qwen, "on")
    assert qwen.notifications == [("已切换思考状态：开启", "information")]
    qwen_settings = read_profile_reasoning("qwen-36", models_dir)
    assert qwen_settings is not None and qwen_settings.state == "default"
    assert load_profile_from_yaml(models_dir / "qwen-36.yaml").chat_options == THINK_ON_CHAT_OPTIONS


def test_rewrite_failure_warns_without_refresh_or_reload(models_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write_model(models_dir, "deepseek-v4", efforts=["low", "high"], default="high")
    host = _host()

    def _boom(_profile_id: str, _state: str) -> None:
        raise ModelCatalogError("模型配置写入失败：磁盘已满")

    monkeypatch.setattr(catalog_module, "rewrite_profile_reasoning", _boom)
    think_actions.set_think(host, "off")

    assert host.notifications == [("设置思考状态失败：模型配置写入失败：磁盘已满", "warning")]
    assert host.markup_flags == [False]
    assert host.events == []


def test_toasts_with_dynamic_text_disable_markup(models_dir: Path) -> None:
    """A level name and an error text reach the toast as plain text, never as Textual markup."""
    models_dir.mkdir(parents=True)
    # The real writer quotes what YAML needs; a hand-written flow list could not carry "a[b]".
    catalog_module._write_profile(
        models_dir / "deepseek-v4.yaml",
        ModelProfile(id="deepseek-v4", name="deepseek-v4", model_id="deepseek-v4"),
        ReasoningSpec(efforts=("low", "a[b]"), default_effort="low"),
    )
    host = _host()

    think_actions.set_think(host, "turbo")
    think_actions.set_think(host, "a[b]")

    assert host.notifications == [
        ("用法：/think <off|low|a[b]>", "warning"),
        ("已切换思考状态：a[b]", "information"),
    ]
    assert host.markup_flags == [False, False]
    assert host.events == ["refresh", "reload"]
    path = models_dir / "deepseek-v4.yaml"
    assert load_profile_from_yaml(path).chat_options == '{"extra_body":{"think":true},"reasoning_effort":"a[b]"}'


def test_unexpected_rewrite_error_is_reported_not_raised(models_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A non-catalog exception from the write phase is reported: leaving the action would exit the TUI."""
    path = _write_model(models_dir, "deepseek-v4", efforts=["low", "high"], default="high")
    before = path.read_bytes()
    host = _host()

    def _surprise(_profile_id: str, _state: str) -> None:
        raise RuntimeError("scope unavailable")

    monkeypatch.setattr(catalog_module, "rewrite_profile_reasoning", _surprise)
    think_actions.set_think(host, "off")

    assert host.notifications == [("设置思考状态失败：scope unavailable", "warning")]
    assert host.markup_flags == [False]
    assert host.events == []
    assert path.read_bytes() == before

    def _nameless(_profile_id: str, _state: str) -> None:
        raise KeyError()

    monkeypatch.setattr(catalog_module, "rewrite_profile_reasoning", _nameless)
    think_actions.set_think(host, "off")

    assert host.notifications[-1] == ("设置思考状态失败：KeyError", "warning"), (
        "an exception without a message names its type"
    )
