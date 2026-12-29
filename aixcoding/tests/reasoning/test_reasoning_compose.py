# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Reasoning composition, state preservation and single-file rewrite tests.

Covers ``aixcoding/docs/batches/model-reasoning-effort/test-plan.md`` rows 2-6
for the pure contract (``reasoning.py``) and the catalog write path
(``catalog.py``).
"""

from __future__ import annotations

import logging
import os
import threading
from pathlib import Path
from typing import Any

import pytest

from chrys.app.aixcoding.acp import reasoning as acp_reasoning
from chrys.app.aixcoding.tui import think_actions
from chrys.service.aixcoding.models import catalog as catalog_module
from chrys.service.aixcoding.models.catalog import ModelCatalogError
from chrys.service.aixcoding.models.reasoning import (
    DEFAULT_REASONING_EFFORT_KEY,
    REASONING_EFFORTS_KEY,
    REASONING_STATE_KEY,
    STATE_DEFAULT,
    STATE_OFF,
    THINK_OFF_CHAT_OPTIONS,
    THINK_ON_CHAT_OPTIONS,
    ReasoningSpec,
    compose_chat_options,
    read_profile_reasoning,
    read_reasoning_file,
)
from chrys.service.profiles.models.loader import load_profile_from_yaml
from chrys.service.profiles.models.registry import ModelProfileRegistry
from chrys.service.profiles.reload import ProfileReload


def _payload(
    model: str = "deepseek-v4",
    *,
    reasoning: object = True,
    efforts: object = None,
    default: object = None,
) -> dict[str, Any]:
    completion: dict[str, Any] = {"reasoning": reasoning}
    if efforts is not None:
        completion["reasoningEffort"] = efforts
    if default is not None:
        completion["defaultReasoningEffort"] = default
    return {"models": [{"model": model, "title": model, "completionOptions": completion}]}


def _point_catalog(monkeypatch: pytest.MonkeyPatch, directory: Path) -> None:
    monkeypatch.setattr(catalog_module, "catalog_directory", lambda: directory)
    monkeypatch.setattr(catalog_module, "catalog_write_directory", lambda: directory)
    monkeypatch.setattr(catalog_module, "catalog_state_path", lambda: directory / catalog_module.STATE_FILENAME)


def test_off_composes_think_false() -> None:
    spec = ReasoningSpec(efforts=("low", "high"), default_effort="high")
    assert compose_chat_options(spec, STATE_OFF) == THINK_OFF_CHAT_OPTIONS == '{"extra_body":{"think":false}}'


def test_level_composes_think_true_and_effort() -> None:
    spec = ReasoningSpec(efforts=("low", "high"), default_effort="high")
    text = compose_chat_options(spec, "low")
    assert text == '{"extra_body":{"think":true},"reasoning_effort":"low"}'
    assert text.index("extra_body") < text.index("reasoning_effort"), "key order is part of the contract"


def test_default_state_is_byte_identical_to_today() -> None:
    spec = ReasoningSpec(efforts=("low", "high"), default_effort="high")
    assert compose_chat_options(spec, "") == THINK_ON_CHAT_OPTIONS == '{"extra_body":{"think":true}}'
    assert compose_chat_options(spec, STATE_DEFAULT) == THINK_ON_CHAT_OPTIONS


def test_empty_efforts_never_composes_effort() -> None:
    spec = ReasoningSpec()
    for state in ("", STATE_DEFAULT, "high", STATE_OFF):
        assert "reasoning_effort" not in compose_chat_options(spec, state)
    assert compose_chat_options(spec, "") == THINK_ON_CHAT_OPTIONS
    assert compose_chat_options(spec, STATE_OFF) == THINK_OFF_CHAT_OPTIONS


def test_reasoning_absent_profile_is_untouched(catalog_disk: Path) -> None:
    payload = {"models": [{"model": "plain", "completionOptions": {"maxTokens": 1000}}]}
    catalog = catalog_module.parse_catalog(payload)
    assert catalog.reasoning == ()
    catalog_module.apply_catalog(catalog)
    path = catalog_disk / "plain.yaml"
    text = path.read_text(encoding="utf-8")
    for key in (REASONING_EFFORTS_KEY, DEFAULT_REASONING_EFFORT_KEY, REASONING_STATE_KEY, "chat_options"):
        assert key not in text, f"{key} must not be written for a model without a reasoning flag"
    assert load_profile_from_yaml(path).chat_options == ""
    assert read_reasoning_file(path) is None
    assert read_profile_reasoning("plain", catalog_disk) is None
    with pytest.raises(ModelCatalogError):
        catalog_module.rewrite_profile_reasoning("plain", STATE_OFF)


def test_custom_profile_is_untouched(catalog_disk: Path) -> None:
    catalog_disk.mkdir()
    # Keep the directory "mixed" so the first-upgrade clear does not run.
    (catalog_disk / "_anchor.yaml").write_text(
        "id: _anchor\nname: Anchor\nprovider: openai\nmodel_id: anchor-m\nsynced_from_server: true\n",
        encoding="utf-8",
    )
    custom = catalog_disk / "mine.yaml"
    original = (
        "name: Mine\n"
        "provider: openai\n"
        "model_id: mine-m\n"
        'chat_options: \'{"extra_body":{"think":false}}\'\n'
        "reasoning_efforts: [low]\n"
    )
    custom.write_text(original, encoding="utf-8")
    catalog = catalog_module.parse_catalog(_payload(efforts=["low", "high"], default="high"))
    catalog_module.apply_catalog(catalog)
    assert custom.read_text(encoding="utf-8") == original, "a sync never touches an unmarked user file"
    assert read_reasoning_file(custom) is None, "a custom file gets no thinking entry even with the key present"
    with pytest.raises(ModelCatalogError):
        catalog_module.rewrite_profile_reasoning("mine", STATE_OFF)
    assert custom.read_text(encoding="utf-8") == original


def test_rewrite_matches_sync_written_file(catalog_disk: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    catalog = catalog_module.parse_catalog(_payload(efforts=["low", "high"], default="high"))
    dir_a = catalog_disk
    _point_catalog(monkeypatch, dir_a)
    catalog_module.apply_catalog(catalog)
    settings = catalog_module.rewrite_profile_reasoning("deepseek-v4", "high")
    assert settings.state == "high"
    rewritten = (dir_a / "deepseek-v4.yaml").read_bytes()

    dir_b = tmp_path / "models_b"
    dir_b.mkdir()
    # A server-owned file already carrying the same user state: the sync must
    # preserve it and recompose through the very same writer.
    (dir_b / "deepseek-v4.yaml").write_text(
        "synced_from_server: true\nreasoning_state: high\n",
        encoding="utf-8",
    )
    _point_catalog(monkeypatch, dir_b)
    catalog_module.apply_catalog(catalog)
    synced = (dir_b / "deepseek-v4.yaml").read_bytes()

    assert rewritten == synced, "rewrite and sync must produce byte-identical files for the same state"
    text = rewritten.decode("utf-8")
    assert f"{REASONING_STATE_KEY}: high" in text
    assert "reasoning_effort" in text
    reloaded = load_profile_from_yaml(dir_a / "deepseek-v4.yaml")
    assert reloaded.chat_options == '{"extra_body":{"think":true},"reasoning_effort":"high"}'


def test_rewrite_is_atomic_and_refuses_non_server_file(catalog_disk: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    catalog_disk.mkdir()
    custom = catalog_disk / "mine.yaml"
    original = "name: Mine\nprovider: openai\nmodel_id: mine-m\n"
    custom.write_text(original, encoding="utf-8")
    with pytest.raises(ModelCatalogError):
        catalog_module.rewrite_profile_reasoning("mine", STATE_OFF)
    assert custom.read_text(encoding="utf-8") == original

    with pytest.raises(ModelCatalogError):
        catalog_module.rewrite_profile_reasoning("missing", STATE_OFF)
    with pytest.raises(ModelCatalogError):
        catalog_module.rewrite_profile_reasoning("../escape", STATE_OFF)

    catalog = catalog_module.parse_catalog(_payload(efforts=["low", "high"], default="high"))
    catalog_module.apply_catalog(catalog)
    path = catalog_disk / "deepseek-v4.yaml"
    before = path.read_bytes()

    with pytest.raises(ModelCatalogError):
        catalog_module.rewrite_profile_reasoning("deepseek-v4", "turbo")
    assert path.read_bytes() == before, "an invalid state must not touch the file"

    real_replace = os.replace

    def _boom(_src: object, _dst: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(catalog_module.os, "replace", _boom)
    try:
        with pytest.raises(ModelCatalogError):
            catalog_module.rewrite_profile_reasoning("deepseek-v4", STATE_OFF)
    finally:
        monkeypatch.setattr(catalog_module.os, "replace", real_replace)
    assert path.read_bytes() == before, "a failed replace must leave the original file intact"
    assert not list(catalog_disk.glob(f"*{catalog_module.PROFILE_TMP_SUFFIX}")), "no half-written staging file remains"

    false_catalog = catalog_module.parse_catalog(_payload("plain", reasoning=False))
    catalog_module.apply_catalog(false_catalog)
    with pytest.raises(ModelCatalogError):
        catalog_module.rewrite_profile_reasoning("plain", STATE_OFF)


def test_profile_reload_scan_reads_rewritten_file(catalog_disk: Path) -> None:
    catalog = catalog_module.parse_catalog(_payload(efforts=["low", "high"], default="high"))
    catalog_module.apply_catalog(catalog)
    registry = ModelProfileRegistry()
    assert registry.load_profiles(catalog_disk) == 1
    assert registry.get("deepseek-v4").chat_options == THINK_ON_CHAT_OPTIONS

    catalog_module.rewrite_profile_reasoning("deepseek-v4", "high")
    reload = ProfileReload(None, registry)
    reload.scan()
    reload.normalize()
    reload.install()
    assert registry.get("deepseek-v4").chat_options == '{"extra_body":{"think":true},"reasoning_effort":"high"}'


def test_sync_keeps_state_across_file_name_case(catalog_disk: Path) -> None:
    """A rewrite asked for with another letter case must not cost the user its choice at the next sync.

    The catalog derives lower-case ids; a hand-named file or an ACP ``modelId``
    may carry another case. On a case-insensitive filesystem both name the same
    file, so the rewrite succeeds and leaves that case in the on-disk name.
    """
    catalog = catalog_module.parse_catalog(_payload(efforts=["low", "high"], default="high"))
    catalog_module.apply_catalog(catalog)
    if not (catalog_disk / "DEEPSEEK-V4.YAML").is_file():
        # Case-sensitive filesystem: the other case names no file, so the rewrite is refused.
        with pytest.raises(ModelCatalogError):
            catalog_module.rewrite_profile_reasoning("DeepSeek-V4", "high")
        return

    catalog_module.rewrite_profile_reasoning("DeepSeek-V4", "high")
    catalog_module.apply_catalog(catalog)

    path = catalog_disk / "deepseek-v4.yaml"
    assert load_profile_from_yaml(path).chat_options == '{"extra_body":{"think":true},"reasoning_effort":"high"}'
    assert f"{REASONING_STATE_KEY}: high" in path.read_text(encoding="utf-8")


def test_remembered_level_outside_new_efforts_falls_back(
    catalog_disk: Path, detail_capture: list[logging.LogRecord]
) -> None:
    catalog_v1 = catalog_module.parse_catalog(_payload(efforts=["low", "high"], default="high"))
    catalog_module.apply_catalog(catalog_v1)
    catalog_module.rewrite_profile_reasoning("deepseek-v4", "high")
    detail_capture.clear()

    catalog_v2 = catalog_module.parse_catalog(_payload(efforts=["low"], default="low"))
    catalog_module.apply_catalog(catalog_v2)

    path = catalog_disk / "deepseek-v4.yaml"
    settings = read_profile_reasoning("deepseek-v4", catalog_disk)
    assert settings is not None
    assert settings.spec.efforts == ("low",)
    assert settings.spec.default_effort == "low"
    assert settings.state == STATE_DEFAULT
    assert load_profile_from_yaml(path).chat_options == THINK_ON_CHAT_OPTIONS
    assert f"{REASONING_STATE_KEY}: default" in path.read_text(encoding="utf-8")
    assert any("不在档位数组内" in record.getMessage() for record in detail_capture)


@pytest.mark.parametrize("writer", ["sync", "rewrite"])
def test_model_file_writers_exclude_each_other(
    catalog_disk: Path, writer: str, detail_capture: list[logging.LogRecord]
) -> None:
    """A sync and a single-file rewrite never run at the same time.

    Both stage through ``<id>.yaml.tmp``: interleaved, a switch landing
    mid-sync either fails after saving (its staging file was replaced) or is
    overwritten by the state the sync scanned earlier. Whichever writer is
    second must wait for the first one's lock.
    """
    catalog = catalog_module.parse_catalog(_payload(efforts=["low", "high"], default="high"))
    catalog_module.apply_catalog(catalog)
    catalog_module.rewrite_profile_reasoning("deepseek-v4", "high")
    path = catalog_disk / "deepseek-v4.yaml"
    before = path.read_bytes()

    def _run() -> None:
        if writer == "sync":
            catalog_module.apply_catalog(catalog)
        else:
            catalog_module.rewrite_profile_reasoning("deepseek-v4", STATE_OFF)

    with catalog_module._profile_write_lock:
        worker = threading.Thread(target=_run)
        worker.start()
        worker.join(0.3)
        assert worker.is_alive(), f"{writer} must wait while another writer holds the lock"
        assert path.read_bytes() == before
    worker.join(5)
    assert not worker.is_alive()

    if writer == "sync":
        # A later sync keeps the state the earlier rewrite saved.
        settings = read_profile_reasoning("deepseek-v4", catalog_disk)
        assert settings is not None and settings.state == "high"
    else:
        settings = read_profile_reasoning("deepseek-v4", catalog_disk)
        assert settings is not None and settings.state == STATE_OFF
        assert load_profile_from_yaml(path).chat_options == THINK_OFF_CHAT_OPTIONS


def test_unreadable_model_file_degrades_with_a_detail_record(
    catalog_disk: Path, detail_capture: list[logging.LogRecord]
) -> None:
    """A file that cannot be parsed reads as "no thinking entry" and says so."""
    catalog_disk.mkdir()
    broken = catalog_disk / "broken.yaml"
    broken.write_text("synced_from_server: true\nreasoning_efforts: [unclosed\n", encoding="utf-8")

    assert read_reasoning_file(broken) is None
    assert any("无法读取" in record.getMessage() and str(broken) in record.getMessage() for record in detail_capture)


def test_directory_failure_degrades_with_a_detail_record(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, detail_capture: list[logging.LogRecord]
) -> None:
    """An unresolvable models directory is reported, not silently treated as "unsupported"."""

    def _unavailable() -> Path:
        raise RuntimeError("scope unavailable")

    monkeypatch.setattr(catalog_module, "catalog_directory", _unavailable)

    assert acp_reasoning.model_reasoning_payload("deepseek-v4") is None
    assert think_actions.model_label_suffix("deepseek-v4") == ""
    messages = [record.getMessage() for record in detail_capture]
    assert sum("models directory unavailable" in message for message in messages) == 1
    assert sum("模型目录不可用" in message for message in messages) == 1


def test_rewrite_fails_fast_while_a_publication_holds_the_directory_lock(
    catalog_disk: Path,
) -> None:
    """A busy models directory rejects the rewrite instead of racing the writer.

    Holding the very cross-process lock a concurrent catalog publication or
    profile deletion takes stands in for that other process: the rewrite must
    fail fast with the busy-directory error and leave the file untouched.
    """
    catalog_disk.mkdir()
    catalog = catalog_module.parse_catalog(_payload(efforts=["low", "high"], default="high"))
    catalog_module.apply_catalog(catalog)
    path = catalog_disk / "deepseek-v4.yaml"
    before = path.read_bytes()

    with catalog_module.model_directory_lock(catalog_disk), pytest.raises(ModelCatalogError, match="模型目录暂不可写"):
        catalog_module.rewrite_profile_reasoning("deepseek-v4", "high")
    assert path.read_bytes() == before, "a busy directory must not touch the file"
    assert not list(catalog_disk.glob(f"*{catalog_module.PROFILE_TMP_SUFFIX}")), "no staging file is left behind"
