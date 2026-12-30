# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Behavior-anchoring tests for ACP standard ``session/fork``."""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import AsyncGenerator
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from acp import RequestError
from acp import schema as acp_schema
from acp.agent.router import build_agent_router
from acp.interfaces import Agent, Client

from chrys.app.acp.server import ChrysAcpServer
from chrys.app.acp.session_manager import AcpSessionError, AcpSessionManager, ManagedLoadResult
from chrys.foundation.config.settings_store import load_settings
from chrys.foundation.events.bus import EventBus
from chrys.foundation.events.types import (
    AgentRuntimeDetails,
    Error,
    RuntimeModelDetails,
    SessionFork,
    SessionForked,
    UsageUpdate,
)
from chrys.foundation.models.session_surface import SessionSurface
from chrys.foundation.models.workflow_session import WorkflowIdentity, WorkspaceSnapshot
from chrys.foundation.util.session_ids import SESSION_SHORT_ID_LEN, session_short_id
from chrys.kernel import Message
from chrys.service.approval.policy import ApprovalMode
from chrys.service.state.store import JsonFileStateStore, WorkflowSessionState
from chrys.service.workspaces.registry import WorkspaceRegistry


class _FakeClient:
    def __init__(self, *, fail_on_ext_notification: str | None = None) -> None:
        self.ext_notifications: list[tuple[str, dict[str, Any]]] = []
        self.session_updates: list[tuple[str, Any]] = []
        self._fail_on_ext_notification = fail_on_ext_notification

    async def ext_notification(self, method: str, params: dict[str, Any]) -> None:
        if self._fail_on_ext_notification == method:
            raise RuntimeError(f"simulated client failure on {method}")
        self.ext_notifications.append((method, params))

    async def session_update(self, session_id: str, update: Any, **_kwargs: Any) -> None:
        self.session_updates.append((session_id, update))


@dataclass
class _FakeManagedSession:
    session_id: str
    cwd: str
    profile_name: str
    host: Any
    mutation_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    prompt_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    _turns_reserved: int = 0
    closing: bool = False
    hook_confirmations: Any = None
    answer_message_ids: dict[str, tuple[str, ...]] = field(default_factory=dict)

    @property
    def turns_reserved(self) -> bool:
        return self._turns_reserved > 0

    def reserve_turn(self) -> bool:
        if self._turns_reserved:
            return False
        self._turns_reserved += 1
        return True

    def release_turn(self) -> None:
        self._turns_reserved = max(0, self._turns_reserved - 1)


def _make_fake_host(
    session_id: str,
    cwd: str,
    bus: EventBus,
    *,
    busy: bool = False,
) -> Any:
    details = AgentRuntimeDetails(
        model=RuntimeModelDetails(profile_id="m1", name="Model One"),
    )
    engine = SimpleNamespace(
        workspace=SimpleNamespace(primary_cwd=cwd, reference_dirs=(), id="", name=""),
        runtime_details=details,
        approval_mode=ApprovalMode.MANUAL,
        current_profile_snapshot=lambda: SimpleNamespace(to_profile="Code"),
        usage_publisher=SimpleNamespace(make_usage_event=lambda **_kwargs: UsageUpdate()),
        execution_busy=lambda: busy,
        available_rollback_turns=lambda: [1],
        tool_kind_for_name=lambda _name: "other",
        todo_tracker=None,
        session=SimpleNamespace(workspace_cwd=lambda: cwd),
        recovered_from_sidecar=False,
    )
    return SimpleNamespace(
        session_id=session_id,
        event_bus=bus,
        engine=engine,
        approval_mode=ApprovalMode.MANUAL,
        runtime_snapshot=lambda: SimpleNamespace(
            profile="Code",
            model="Model One",
            model_provider="openai",
            model_id="m1",
            context_tokens=0,
            max_context_tokens=1000,
            tool_names=(),
            skill_names=(),
            sub_agent_tool_names=(),
            memory_files=(),
            runtime_details=details,
        ),
        todo_items=list,
    )


class _FakeManager:
    """Real ``JsonFileStateStore`` backed manager for ACP session fork tests."""

    def __init__(self, state_store: JsonFileStateStore) -> None:
        self._state_store = state_store
        self._sessions: dict[str, _FakeManagedSession] = {}
        self._delete_claims: set[str] = set()
        self._saved_session_locks: dict[str, asyncio.Lock] = {}
        self.mutating_sessions: list[str] = []
        self.closed_sessions: list[str] = []
        self.pause_failed_sub_agents = False

    @property
    def state_store(self) -> JsonFileStateStore:
        return self._state_store

    def _saved_session_lock(self, session_id: str) -> asyncio.Lock:
        key = session_short_id(session_id.strip()).lower()
        return self._saved_session_locks.setdefault(key, asyncio.Lock())

    @contextlib.asynccontextmanager
    async def _mutating_session(self, session: _FakeManagedSession) -> AsyncGenerator[None]:
        async with session.mutation_lock:
            if self._sessions.get(session.session_id) is not session or session.closing:
                raise AcpSessionError(f"ACP session is not active: {session.session_id}")
            self.mutating_sessions.append(session.session_id)
            yield

    def _resolve_active_session(self, session_id: str) -> _FakeManagedSession | None:
        raw = (session_id or "").strip()
        if not raw:
            raise AcpSessionError("session_id is required.")
        direct = self._sessions.get(raw)
        if direct is not None:
            if direct.closing:
                raise AcpSessionError(f"ACP session is closing: {direct.session_id}")
            return direct
        normalized = raw.replace("-", "").lower()
        if len(normalized) <= SESSION_SHORT_ID_LEN:
            matches = [s for s in self._sessions.values() if session_short_id(s.session_id).lower() == normalized]
        else:
            matches = [
                s
                for s in self._sessions.values()
                if s.session_id == raw or s.session_id.replace("-", "").lower() == normalized
            ]
        if len(matches) == 1:
            if matches[0].closing:
                raise AcpSessionError(f"ACP session is closing: {matches[0].session_id}")
            return matches[0]
        if len(matches) > 1:
            raise AcpSessionError(f"Session id '{raw}' is ambiguous.")
        return None

    async def _resolve_session_meta(self, session_id: str) -> tuple[str, Any]:
        raw = (session_id or "").strip()
        if not raw:
            raise AcpSessionError("session_id is required.")
        sessions = await self._state_store.list_sessions(kind="chat")
        normalized = raw.replace("-", "").lower()
        if len(normalized) <= SESSION_SHORT_ID_LEN:
            matches = [m for m in sessions if session_short_id(m.session_id).lower() == normalized]
        else:
            matches = [
                m for m in sessions if m.session_id == raw or m.session_id.replace("-", "").lower() == normalized
            ]
        if len(matches) == 1:
            return matches[0].session_id, matches[0]
        if len(matches) > 1:
            raise AcpSessionError(f"Session id '{raw}' is ambiguous.")
        raise AcpSessionError(f"Session not found: {raw}")

    async def register_active(
        self,
        session_id: str,
        cwd: str,
        *,
        bus: EventBus | None = None,
        busy: bool = False,
        closing: bool = False,
        wire_real_fork_handler: bool = True,
        fork_error_override: Error | None = None,
    ) -> _FakeManagedSession:
        event_bus = bus or EventBus()
        host = _make_fake_host(session_id, cwd, event_bus, busy=busy)
        managed = _FakeManagedSession(
            session_id=session_id,
            cwd=cwd,
            profile_name="Code",
            host=host,
            closing=closing,
        )
        self._sessions[session_id] = managed
        if wire_real_fork_handler:
            store = self._state_store

            async def _on_session_fork(event: SessionFork) -> None:
                _ = event
                if fork_error_override is not None:
                    await event_bus.publish(fork_error_override)
                    return
                state = await store.load_session(session_id)
                if state is None or not state.get("messages"):
                    await event_bus.publish(
                        Error(
                            code="session_fork_empty",
                            message="Cannot fork an empty session.",
                            session_id=session_id,
                        )
                    )
                    return
                new_id = await asyncio.to_thread(
                    store.fork_session,
                    session_id,
                    last_surface=SessionSurface.ACP,
                )
                await event_bus.publish(
                    SessionForked(
                        session_id=session_id,
                        parent_session_id=session_id,
                        new_session_id=new_id,
                    )
                )

            await event_bus.subscribe(SessionFork, _on_session_fork)
        return managed

    def get(self, session_id: Any) -> _FakeManagedSession:
        if not isinstance(session_id, str):
            return session_id
        session = self._sessions.get(session_id)
        if session is None or session.closing:
            raise AcpSessionError(f"ACP session is not active: {session_id}")
        return session

    async def load_session(
        self,
        *,
        cwd: str | None,
        session_id: str,
        additional_directories: list[str] | None = None,
        mcp_servers: Any = None,
        warnings: list[Any] | None = None,
    ) -> ManagedLoadResult:
        _ = additional_directories, mcp_servers, warnings
        existing = self._sessions.get(session_id)
        if existing is not None and not existing.closing:
            return ManagedLoadResult(session=cast(Any, existing), reused_existing=True)
        meta = await self._state_store.load_session_meta(session_id)
        if meta is None:
            raise AcpSessionError(f"Session not found: {session_id}")
        resolved_cwd = cwd or meta.primary_cwd
        managed = _FakeManagedSession(
            session_id=meta.session_id,
            cwd=resolved_cwd,
            profile_name=meta.agent_profile or "Code",
            host=_make_fake_host(meta.session_id, resolved_cwd, EventBus()),
        )
        self._sessions[meta.session_id] = managed
        return ManagedLoadResult(session=cast(Any, managed), reused_existing=False)

    async def close(self, session_id: str, *, expected: Any = None) -> None:
        current = self._sessions.get(session_id)
        if current is None:
            return
        if expected is not None and current is not expected:
            return
        current.closing = True
        self._sessions.pop(session_id, None)
        self.closed_sessions.append(session_id)

    def list_model_profiles(self) -> list[dict[str, Any]]:
        return [{"id": "m1", "name": "Model One", "provider": "openai", "modelId": "m1"}]


async def _seed_chat_session(
    store: JsonFileStateStore,
    session_id: str,
    cwd: Path | None,
    *,
    with_messages: bool = True,
) -> None:
    messages: list[Message] = (
        [
            Message(role="user", contents=["Hello from parent"]),
            Message(role="assistant", contents=["Hi there!"]),
        ]
        if with_messages
        else []
    )
    await store.save_session(
        session_id,
        {"messages": messages},
        agent_profile="Code",
        primary_cwd=str(cwd.resolve()) if cwd is not None else "",
        title="Parent chat",
        last_surface=SessionSurface.ACP,
    )


def _build_server(
    store: JsonFileStateStore,
    *,
    fail_on_ext_notification: str | None = None,
) -> tuple[ChrysAcpServer, _FakeManager, _FakeClient]:
    manager = _FakeManager(store)
    client = _FakeClient(fail_on_ext_notification=fail_on_ext_notification)
    server = ChrysAcpServer(cast(Any, manager), initial_vision=False)
    server.on_connect(cast(Client, client))
    return server, manager, client


@pytest.mark.anyio
async def test_initialize_advertises_session_fork_capability(tmp_path: Path) -> None:
    store = JsonFileStateStore(tmp_path / "sessions")
    server, _manager, _client = _build_server(store)

    response = await server.initialize(protocol_version=1)

    assert response.agent_capabilities is not None
    assert response.agent_capabilities.session_capabilities is not None
    assert response.agent_capabilities.session_capabilities.fork is not None


@pytest.mark.anyio
async def test_router_dispatches_standard_session_fork(tmp_path: Path) -> None:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    store = JsonFileStateStore(tmp_path / "sessions")
    parent_id = "11111111-1111-1111-1111-111111111111"
    await _seed_chat_session(store, parent_id, workspace)
    server, manager, _client = _build_server(store)

    router = build_agent_router(cast(Agent, server), use_unstable_protocol=True)
    payload = await router("session/fork", {"cwd": str(workspace), "sessionId": parent_id}, False)

    assert isinstance(payload, acp_schema.ForkSessionResponse)
    forked_id = payload.session_id
    assert forked_id != parent_id
    assert payload.field_meta == {"chrys": {"parentSessionId": parent_id}}
    assert manager.get(forked_id).session_id == forked_id


@pytest.mark.anyio
async def test_fork_active_session_succeeds_and_activates_copy(tmp_path: Path) -> None:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    store = JsonFileStateStore(tmp_path / "sessions")
    parent_id = "22222222-2222-2222-2222-222222222222"
    await _seed_chat_session(store, parent_id, workspace)
    server, manager, client = _build_server(store)
    await manager.register_active(parent_id, str(workspace.resolve()))

    response = await server.fork_session(cwd=str(workspace), session_id=parent_id)

    assert response.session_id != parent_id
    assert response.field_meta == {"chrys": {"parentSessionId": parent_id}}
    assert response.modes is not None
    assert response.models is not None
    assert manager.mutating_sessions == [parent_id]
    assert manager.get(parent_id).session_id == parent_id
    assert manager.get(response.session_id).session_id == response.session_id
    forked_state = await store.load_session(response.session_id)
    assert forked_state is not None
    assert len(forked_state["messages"]) == 2
    assert any(
        method == "chrys/runtime_update" and params.get("sessionId") == response.session_id
        for method, params in client.ext_notifications
    )


@pytest.mark.anyio
async def test_fork_inactive_session_succeeds_and_writes_prelude(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from chrys.foundation import platform as platform_mod

    config_dir = (tmp_path / "config").resolve()
    config_dir.mkdir()
    real_platform = replace(platform_mod.get_platform(), config_dir=config_dir, data_dir=config_dir)
    monkeypatch.setattr(platform_mod, "get_platform", lambda: real_platform)
    workspace = tmp_path / "repo"
    workspace.mkdir()
    store = JsonFileStateStore(tmp_path / "sessions")
    parent_id = "33333333-3333-3333-3333-333333333333"
    await _seed_chat_session(store, parent_id, workspace)
    server, manager, _client = _build_server(store)

    response = await server.fork_session(cwd=str(workspace), session_id="333333333333")

    assert response.session_id != parent_id
    assert response.field_meta == {"chrys": {"parentSessionId": parent_id}}
    assert manager.get(response.session_id).session_id == response.session_id
    trajectory_dir = store.session_dir(response.session_id) / "trajectory"
    jsonl_files = list(trajectory_dir.glob("*.jsonl")) if trajectory_dir.is_dir() else []
    assert jsonl_files, "expected trajectory prelude jsonl in forked session"
    records = [json.loads(line) for line in jsonl_files[0].read_text(encoding="utf-8").splitlines() if line.strip()]
    assert any(
        rec.get("event_type") == "session.forked" and rec.get("payload", {}).get("origin_session_id") == parent_id
        for rec in records
    )


@pytest.mark.anyio
async def test_fork_inactive_session_inherits_workspace_membership(tmp_path: Path) -> None:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    registry = WorkspaceRegistry(tmp_path / "workspaces.json")
    ws = registry.create("TeamRepo", str(workspace.resolve()))
    store = JsonFileStateStore(tmp_path / "sessions", workspace_registry=registry)
    parent_id = "34343434-3434-3434-3434-343434343434"
    await _seed_chat_session(store, parent_id, workspace)
    registry.set_session_workspace(parent_id, ws.id)
    server, _manager, _client = _build_server(store)

    response = await server.fork_session(cwd=str(workspace), session_id=parent_id)

    forked_ws = registry.snapshot().session_workspace(response.session_id)
    assert forked_ws is not None
    assert forked_ws.id == ws.id


@pytest.mark.anyio
async def test_forked_session_supports_subsequent_load_replay(tmp_path: Path) -> None:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    store = JsonFileStateStore(tmp_path / "sessions")
    parent_id = "44444444-4444-4444-4444-444444444444"
    await _seed_chat_session(store, parent_id, workspace)
    server, _manager, client = _build_server(store)

    forked = await server.fork_session(cwd=str(workspace), session_id=parent_id)
    pre_load_message_updates = [
        u
        for sid, u in client.session_updates
        if sid == forked.session_id
        and getattr(u, "session_update", "") in {"user_message_chunk", "agent_message_chunk"}
    ]
    assert pre_load_message_updates == []

    load_resp = await server.load_session(session_id=forked.session_id, cwd=str(workspace))
    assert load_resp.modes is not None
    post_load_message_updates = [
        u
        for sid, u in client.session_updates
        if sid == forked.session_id
        and getattr(u, "session_update", "") in {"user_message_chunk", "agent_message_chunk"}
    ]
    assert len(post_load_message_updates) >= 2


@pytest.mark.anyio
async def test_fork_rejects_active_turn(tmp_path: Path) -> None:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    store = JsonFileStateStore(tmp_path / "sessions")
    parent_id = "55555555-5555-5555-5555-555555555555"
    await _seed_chat_session(store, parent_id, workspace)
    server, manager, _client = _build_server(store)
    await manager.register_active(parent_id, str(workspace.resolve()), busy=True)

    with pytest.raises(RequestError) as exc_info:
        await server.fork_session(cwd=str(workspace), session_id=parent_id)

    assert exc_info.value.code == -32602
    assert "running" in str(exc_info.value).lower()


@pytest.mark.anyio
async def test_fork_surfaces_workflow_active_error(tmp_path: Path) -> None:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    store = JsonFileStateStore(tmp_path / "sessions")
    parent_id = "56565656-5656-5656-5656-565656565656"
    await _seed_chat_session(store, parent_id, workspace)
    server, manager, _client = _build_server(store)
    await manager.register_active(
        parent_id,
        str(workspace.resolve()),
        fork_error_override=Error(
            code="workflow_active",
            message="Cannot fork while a workflow run is active.",
            session_id=parent_id,
        ),
    )

    with pytest.raises(RequestError) as exc_info:
        await server.fork_session(cwd=str(workspace), session_id=parent_id)

    assert exc_info.value.code == -32602
    assert "workflow run is active" in str(exc_info.value).lower()


@pytest.mark.anyio
async def test_fork_rejects_closing_and_deleting_session(tmp_path: Path) -> None:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    store = JsonFileStateStore(tmp_path / "sessions")
    closing_id = "57575757-5757-5757-5757-575757575757"
    deleting_id = "58585858-5858-5858-5858-585858585858"
    await _seed_chat_session(store, closing_id, workspace)
    await _seed_chat_session(store, deleting_id, workspace)
    server, manager, _client = _build_server(store)
    await manager.register_active(closing_id, str(workspace.resolve()), closing=True)
    manager._delete_claims.add(deleting_id)

    for sid in (closing_id, deleting_id):
        with pytest.raises(RequestError) as exc_info:
            await server.fork_session(cwd=str(workspace), session_id=sid)
        assert exc_info.value.code == -32602
        assert "closing" in str(exc_info.value).lower()

    saved = await store.list_sessions(kind="chat")
    assert {meta.session_id for meta in saved} == {closing_id, deleting_id}


@pytest.mark.anyio
async def test_fork_rejects_empty_session(tmp_path: Path) -> None:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    store = JsonFileStateStore(tmp_path / "sessions")
    empty_inactive = "66666666-6666-6666-6666-666666666666"
    empty_active = "77777777-7777-7777-7777-777777777777"
    await _seed_chat_session(store, empty_inactive, workspace, with_messages=False)
    await _seed_chat_session(store, empty_active, workspace, with_messages=False)
    server, manager, _client = _build_server(store)
    await manager.register_active(empty_active, str(workspace.resolve()))

    for sid in (empty_inactive, empty_active):
        with pytest.raises(RequestError) as exc_info:
            await server.fork_session(cwd=str(workspace), session_id=sid)
        assert exc_info.value.code == -32602
        assert "empty" in str(exc_info.value).lower()


@pytest.mark.anyio
async def test_fork_rejects_workflow_session(tmp_path: Path) -> None:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    store = JsonFileStateStore(tmp_path / "sessions")
    wf_id = "88888888-8888-8888-8888-888888888888"
    await store.save_workflow_session(
        wf_id,
        WorkflowSessionState(
            identity=WorkflowIdentity(
                workflow_id="demo",
                canonical_path=str(workspace / "demo.py"),
                source_kind="builtin",
            ),
            workspace=WorkspaceSnapshot(primary_cwd=str(workspace.resolve())),
        ),
        title="Workflow run",
    )
    server, _manager, _client = _build_server(store)

    with pytest.raises(RequestError) as exc_info:
        await server.fork_session(cwd=str(workspace), session_id=wf_id)

    assert exc_info.value.code == -32602
    assert "chat" in str(exc_info.value).lower()


@pytest.mark.anyio
async def test_fork_rejects_invalid_additional_dirs_and_stdio_mcp_before_writing(tmp_path: Path) -> None:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    store = JsonFileStateStore(tmp_path / "sessions")
    parent_id = "91919191-9191-9191-9191-919191919191"
    await _seed_chat_session(store, parent_id, workspace)
    server, _manager, _client = _build_server(store)

    with pytest.raises(RequestError) as dir_exc:
        await server.fork_session(cwd=str(workspace), session_id=parent_id, additional_directories=["relative/dir"])
    assert dir_exc.value.code == -32602

    stdio_server = acp_schema.McpServerStdio(name="local", command="echo", args=[], env=[])
    with pytest.raises(RequestError) as mcp_exc:
        await server.fork_session(cwd=str(workspace), session_id=parent_id, mcp_servers=[stdio_server])
    assert mcp_exc.value.code == -32602

    saved = await store.list_sessions(kind="chat")
    assert [meta.session_id for meta in saved] == [parent_id]


@pytest.mark.anyio
async def test_fork_rejects_legacy_empty_primary_cwd_before_writing(tmp_path: Path) -> None:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    store = JsonFileStateStore(tmp_path / "sessions")
    parent_id = "92929292-9292-9292-9292-929292929292"
    await _seed_chat_session(store, parent_id, None)
    server, _manager, _client = _build_server(store)

    with pytest.raises(RequestError) as exc_info:
        await server.fork_session(cwd=str(workspace), session_id=parent_id)
    assert exc_info.value.code == -32602

    saved = await store.list_sessions(kind="chat")
    assert [meta.session_id for meta in saved] == [parent_id]


@pytest.mark.anyio
async def test_fork_rejects_missing_or_mismatched_cwd(tmp_path: Path) -> None:
    workspace_a = tmp_path / "repo_a"
    workspace_b = tmp_path / "repo_b"
    workspace_a.mkdir()
    workspace_b.mkdir()
    store = JsonFileStateStore(tmp_path / "sessions")
    parent_id = "99999999-9999-9999-9999-999999999999"
    await _seed_chat_session(store, parent_id, workspace_a)
    server, _manager, _client = _build_server(store)

    with pytest.raises(RequestError) as rel_exc:
        await server.fork_session(cwd="relative/path", session_id=parent_id)
    assert rel_exc.value.code == -32602

    with pytest.raises(RequestError) as missing_exc:
        await server.fork_session(cwd=str(workspace_a), session_id="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
    assert missing_exc.value.code == -32602

    with pytest.raises(RequestError) as mismatch_exc:
        await server.fork_session(cwd=str(workspace_b), session_id=parent_id)
    assert mismatch_exc.value.code == -32602

    saved = await store.list_sessions(kind="chat")
    assert [meta.session_id for meta in saved] == [parent_id]


@pytest.mark.anyio
async def test_fork_closes_new_session_if_post_open_send_fails(tmp_path: Path) -> None:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    store = JsonFileStateStore(tmp_path / "sessions")
    parent_id = "abababab-abab-abab-abab-abababababab"
    await _seed_chat_session(store, parent_id, workspace)
    server, manager, _client = _build_server(store, fail_on_ext_notification="chrys/runtime_update")

    with pytest.raises(RuntimeError, match="simulated client failure"):
        await server.fork_session(cwd=str(workspace), session_id=parent_id)

    assert len(manager.closed_sessions) == 1
    assert manager.closed_sessions[0] != parent_id
    with pytest.raises(AcpSessionError):
        manager.get(manager.closed_sessions[0])


@pytest.mark.anyio
async def test_fork_with_real_acp_session_manager_rejects_deleting_and_missing(tmp_path: Path) -> None:
    """Behavior anchor against real ``AcpSessionManager`` internals and locks."""
    workspace = tmp_path / "repo"
    workspace.mkdir()
    store = JsonFileStateStore(tmp_path / "sessions")
    parent_id = "cdcdcdcd-cdcd-cdcd-cdcd-cdcdcdcdcdcd"
    await _seed_chat_session(store, parent_id, workspace)
    manager = AcpSessionManager(
        loaded_settings=load_settings(),
        profile_name="Code",
        approval_mode=ApprovalMode.MANUAL,
        process_cwd=str(workspace.resolve()),
        state_store=store,
    )
    server = ChrysAcpServer(manager, initial_vision=False)
    server.on_connect(cast(Client, _FakeClient()))

    # Claiming deletion on real AcpSessionManager must block fork without touching disk.
    manager._delete_claims[parent_id] = cast(Any, object())
    try:
        with pytest.raises(RequestError) as exc_info:
            await server.fork_session(cwd=str(workspace), session_id=parent_id)
        assert exc_info.value.code == -32602
        assert "closing" in str(exc_info.value).lower()
    finally:
        manager._delete_claims.pop(parent_id, None)

    saved = await store.list_sessions(kind="chat")
    assert [meta.session_id for meta in saved] == [parent_id]
