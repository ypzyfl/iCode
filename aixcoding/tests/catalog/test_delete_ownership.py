# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Check current file ownership and default model selection when deleting profiles."""

from __future__ import annotations

from pathlib import Path

import pytest
from textual.app import App
from textual.widgets import Button

from chrys.app.acp.session_manager import AcpSessionError, AcpSessionManager
from chrys.app.tui.i18n import LocaleController
from chrys.app.tui.screens.models import screen as model_screen
from chrys.app.tui.screens.models.screen import ModelConfigScreen
from chrys.app.tui.theme import TuiVariableDefaultsMixin
from chrys.foundation.config.settings import Settings
from chrys.foundation.config.settings_store import LoadedSettings
from chrys.foundation.config.spec import SettingOrigin, Source
from chrys.kernel.aixcoding import model_paths
from chrys.service.aixcoding.models import catalog
from chrys.service.approval.policy import ApprovalMode
from chrys.service.profiles.agents.registry import AgentProfileRegistry
from chrys.service.profiles.agents.schema import AgentProfile
from chrys.service.profiles.models import env_bridge
from chrys.service.profiles.models.registry import ModelProfileRegistry
from chrys.service.profiles.models.schema import ModelProfile, is_model_profile_selectable


def _catalog(*ids: str) -> catalog.ModelCatalog:
    return catalog.ModelCatalog(items=tuple(ModelProfile(id=i, name=i, model_id=i) for i in ids), version="1")


def _manager(registry: ModelProfileRegistry, root: Path) -> AcpSessionManager:
    agents = AgentProfileRegistry()
    agents.register(AgentProfile(name="Code"))
    return AcpSessionManager(
        loaded_settings=LoadedSettings(settings=Settings(), provenance={}),
        profile_name="Code",
        approval_mode=ApprovalMode.MANUAL,
        process_cwd=str(root),
        agent_registry=agents,
        model_registry=registry,
    )


@pytest.fixture
def directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    models = tmp_path / "models"
    monkeypatch.setattr(model_paths, "write_model_profiles_dir", lambda: models)
    monkeypatch.setattr(model_paths, "read_model_profiles_dir", lambda: models)
    monkeypatch.setattr(env_bridge, "get_active_profile_id", lambda: "")
    catalog.apply_catalog(_catalog("server"))
    return models


@pytest.fixture
def registry(directory: Path) -> ModelProfileRegistry:
    (directory / "mine.yaml").write_text("name: Mine\nmodel_id: local\n", encoding="utf-8")
    (directory / "z-alias.yaml").write_text("id: mine\nname: Alias\nmodel_id: local\n", encoding="utf-8")
    models = ModelProfileRegistry()
    models.load_profiles(directory)
    runtime = catalog._SyncRuntime(models, lambda _: None, timeout=1)
    current = _catalog("server")
    runtime._publish(current, catalog.apply_catalog(current))
    assert models.source_paths("mine") == [directory / "mine.yaml", directory / "z-alias.yaml"]
    return models


def _files(directory: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in directory.glob("*.y*ml")}


class _ModelApp(TuiVariableDefaultsMixin, App[None]):
    def __init__(self) -> None:
        self.locale_controller = LocaleController(Settings(locale="en"))
        super().__init__()


@pytest.mark.parametrize(
    ("default", "active", "remaining", "expected_settings", "expected_runtime"),
    [
        ("mine", "mine", "server", ["server"], ["server"]),
        ("mine", "Mine", "server", ["server"], ["server"]),
        ("mine", "server", "server", ["server"], []),
        ("mine", "mine", "users", ["user-a"], ["user-a"]),
        ("mine", "mine", "hollow", ["server"], ["server"]),
        ("mine", "mine", "none-selectable", [""], [None]),
        ("missing", "mine", "server", [], ["server"]),
        ("server", "mine", "users", [], ["server"]),
    ],
)
async def test_f4_delete_uses_selectable_native_defaults(
    directory: Path,
    registry: ModelProfileRegistry,
    monkeypatch: pytest.MonkeyPatch,
    default: str,
    active: str,
    remaining: str,
    expected_settings: list[str],
    expected_runtime: list[str | None],
) -> None:
    plugin = ModelProfile(id="pack@v1:model/plugin", name="Plugin", model_id="plugin")
    registry.managed[plugin.id] = plugin
    if remaining == "users":
        registry.register(ModelProfile(id="user-z", name="Z", model_id="z"))
        registry.register(ModelProfile(id="user-a", name="A", model_id="a"))
    if remaining in ("hollow", "none-selectable"):
        registry.register(ModelProfile(id="blank", name="Blank"))
    if remaining == "none-selectable":
        registry.remove("server")
    settings: list[str] = []
    runtime: list[str | None] = []

    def record_pointer(value: str | None, *, origin: SettingOrigin) -> None:
        assert origin.layer == Source.PROCESS_RUNTIME
        runtime.append(value)

    monkeypatch.setattr(env_bridge, "get_active_profile_id", lambda: active)
    monkeypatch.setattr(env_bridge, "set_global_default_profile_id", settings.append)
    monkeypatch.setattr(env_bridge, "get_global_default_profile_id", lambda: settings[-1] if settings else default)
    monkeypatch.setattr(model_screen, "set_model_pointer", record_pointer)
    server = (directory / "server.yaml").read_bytes()

    app = _ModelApp()
    async with app.run_test(size=(120, 40)) as pilot:
        screen = ModelConfigScreen(registry, global_default_profile_id=default)
        await app.push_screen(screen)
        await pilot.pause()
        assert not screen.query_one("#mc-delete", Button).disabled
        await screen._do_delete("mine")
        assert settings == expected_settings
        assert runtime == expected_runtime
        assert screen._global_default_profile_id == (settings[-1] if settings else default)
        assert screen._cancel_result() == "deleted"
        assert registry.get("mine") is None
        assert registry.get(plugin.id) is plugin
        assert (directory / "server.yaml").read_bytes() == server
        editable = screen._listed_profiles()
        assert editable and all(p.id not in ("server", plugin.id) for p in editable)
        if remaining == "server":
            assert len(editable) == 1 and not is_model_profile_selectable(editable[0])


@pytest.mark.parametrize("surface", ["acp", "f4"])
@pytest.mark.parametrize("change", ["takeover", "other-id", "marked", "broken", "invalid", "directory"])
async def test_refuse_the_whole_batch_when_one_source_changes(
    directory: Path, registry: ModelProfileRegistry, surface: str, change: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    alias = directory / "z-alias.yaml"
    if change == "takeover":
        # A second client has committed to disk but this registry has not received the new snapshot.
        catalog.apply_catalog(_catalog("server", "z-alias"))
        assert catalog.is_server_owned_profile_id("z-alias")
    elif change == "other-id":
        alias.write_text("id: other\nname: Another user profile\n", encoding="utf-8")
    elif change == "marked":
        alias.write_text("id: mine\nname: Managed\nsynced_from_server: true\n", encoding="utf-8")
    elif change == "broken":
        alias.write_text("id: mine\nname: [broken", encoding="utf-8")
    elif change == "invalid":
        alias.write_text("id: mine\napi_key: secret\n", encoding="utf-8")
    else:
        other = directory.parent / "other"
        other.mkdir()
        monkeypatch.setattr(model_paths, "write_model_profiles_dir", lambda: other)

    before = _files(directory)
    revision = registry.revision
    try:
        if surface == "acp":
            with pytest.raises(AcpSessionError, match=r"(?i)reload"):
                _manager(registry, directory.parent).delete_model_profile("mine")
        else:
            screen = ModelConfigScreen(registry, global_default_profile_id="server")
            with pytest.raises(catalog.ModelCatalogError, match="/reload"):
                await screen._do_delete("mine")
    finally:
        assert _files(directory) == before
        assert registry.revision == revision
        assert registry.get("mine") is not None


@pytest.mark.parametrize("surface", ["acp", "f4"])
@pytest.mark.parametrize("added", ["canonical", "alias"])
async def test_unregistered_source_refuses_entire_delete(directory: Path, surface: str, added: str) -> None:
    (directory / "old.yml").write_text("id: mine\nname: Original\nmodel_id: orig\n", encoding="utf-8")
    first, second = ModelProfileRegistry(), ModelProfileRegistry()
    for models in (first, second):
        models.load_profiles(directory)
    if added == "canonical":
        _manager(second, directory.parent).write_model_profile({"id": "mine", "name": "Edit", "model_id": "new"})
    else:
        (directory / "late.yml").write_text("id: mine\nname: Late\nmodel_id: new\n", encoding="utf-8")
    before = _files(directory)
    revision = first.revision
    if surface == "acp":
        with pytest.raises(AcpSessionError, match=r"(?i)reload"):
            _manager(first, directory.parent).delete_model_profile("mine")
    else:
        screen = ModelConfigScreen(first, global_default_profile_id="mine")
        with pytest.raises(catalog.ModelCatalogError, match="/reload"):
            await screen._do_delete("mine")
        assert screen._global_default_profile_id == "mine"
    assert _files(directory) == before
    assert first.revision == revision
    assert first.get("mine") is not None
    fresh = ModelProfileRegistry()
    fresh.load_profiles(directory)
    assert _manager(fresh, directory.parent).delete_model_profile("mine")["deleted"]
    assert _files(directory) == {"server.yaml": before["server.yaml"]}


def test_canonical_fallback_cannot_delete_another_id(directory: Path) -> None:
    models = ModelProfileRegistry()
    models.register(ModelProfile(id="mine", name="Mine"))
    path = directory / "mine.yaml"
    path.write_text("id: other\nname: Other\n", encoding="utf-8")
    before = _files(directory)
    with pytest.raises(AcpSessionError, match=r"(?i)reload"):
        _manager(models, directory.parent).delete_model_profile("mine")
    assert _files(directory) == before
    assert models.get("mine") is not None


def test_implicit_id_uses_the_stored_filename_case(directory: Path) -> None:
    models = ModelProfileRegistry()
    models.register(ModelProfile(id="mine", name="Mine"))
    other = directory / "Mine.yaml"
    other.write_text("name: Other\n", encoding="utf-8")
    before = _files(directory)
    manager = _manager(models, directory.parent)
    if (directory / "mine.yaml").exists():
        # On a caseless volume the stale spelling resolves to someone else's implicit id.
        with pytest.raises(AcpSessionError, match=r"(?i)reload"):
            manager.delete_model_profile("mine")
        assert models.get("mine") is not None
    else:
        assert manager.delete_model_profile("mine") == {"id": "mine", "deleted": False}
    assert _files(directory) == before


def test_a_non_regular_source_blocks_deleting_the_other_files(directory: Path, registry: ModelProfileRegistry) -> None:
    alias = directory / "z-alias.yaml"
    alias.unlink()
    alias.mkdir()
    canonical = directory / "mine.yaml"
    before = canonical.read_bytes()
    with pytest.raises(AcpSessionError):
        _manager(registry, directory.parent).delete_model_profile("mine")
    assert canonical.read_bytes() == before
    assert alias.is_dir()
    assert registry.get("mine") is not None


@pytest.mark.parametrize("missing", [False, True])
def test_owned_sources_and_absent_files_keep_upstream_delete_semantics(
    directory: Path, registry: ModelProfileRegistry, missing: bool
) -> None:
    (directory / "z-alias.yaml").unlink()
    if missing:
        (directory / "mine.yaml").unlink()
    server = (directory / "server.yaml").read_bytes()
    result = _manager(registry, directory.parent).delete_model_profile("mine")
    assert result == {"id": "mine", "deleted": not missing}
    assert _files(directory) == {"server.yaml": server}
    assert registry.get("mine") is None


def test_delete_cannot_enter_during_catalog_publication(
    directory: Path, registry: ModelProfileRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    manager = _manager(registry, directory.parent)
    original_write = catalog._write_profile
    before = _files(directory)

    def delete_during_write(path: Path, profile: ModelProfile) -> None:
        if profile.id == "z-alias":
            # Re-enter during staging. The directory lock must be bounded on contention.
            with pytest.raises(AcpSessionError):
                manager.delete_model_profile("mine")
            assert _files(directory) == before
        original_write(path, profile)

    monkeypatch.setattr(catalog, "_write_profile", delete_during_write)
    catalog.apply_catalog(_catalog("server", "z-alias"))
    assert catalog.is_server_owned_profile_id("z-alias")
    assert (directory / "mine.yaml").read_bytes() == before["mine.yaml"]


def test_delayed_catalog_snapshot_cannot_restore_a_completed_delete(
    directory: Path, registry: ModelProfileRegistry
) -> None:
    runtime = catalog._SyncRuntime(registry, lambda _: None, timeout=1)
    remote = _catalog("server", "new-server")
    result = catalog.apply_catalog(remote)
    # The poll has finished writing files but has yet to publish its snapshot.
    assert _manager(registry, directory.parent).delete_model_profile("mine")["deleted"] is True
    runtime._publish(remote, result)

    assert registry.get("mine") is None
    assert registry.source_paths("mine") == []
    assert set(registry.list_ids()) == {"server", "new-server"}
    assert set(_files(directory)) == {"server.yaml", "new-server.yaml"}


@pytest.mark.parametrize("with_users", [False, True])
def test_delayed_snapshot_cannot_replace_a_different_model_directory(
    directory: Path, monkeypatch: pytest.MonkeyPatch, with_users: bool
) -> None:
    if with_users:
        (directory / "mine.yaml").write_text("name: Mine\n", encoding="utf-8")
    remote = _catalog("server", "from-previous-directory")
    result = catalog.apply_catalog(remote)
    other = directory.parent / "switched"
    monkeypatch.setattr(model_paths, "write_model_profiles_dir", lambda: other)
    monkeypatch.setattr(model_paths, "read_model_profiles_dir", lambda: other)
    active = ModelProfileRegistry()
    active.register(ModelProfile(id="current", name="Current"))
    published = []
    runtime = catalog._SyncRuntime(active, published.append, timeout=1)
    runtime._publish(remote, result)

    assert active.list_ids() == ["current"]
    assert published == []
