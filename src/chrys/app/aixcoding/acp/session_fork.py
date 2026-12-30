# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""ACP standard ``session/fork`` handler for Chrys.

Exposes Chrys's existing session-fork capability over the standard ACP
``session/fork`` request (``ForkSessionRequest`` / ``ForkSessionResponse``).
Supports both active sessions (reusing upstream ``SessionFork`` /
``on_session_fork`` under turn-admission fencing) and inactive saved sessions
(via public ``StateStore.fork_session`` + ``record_fork``), then activates the
forked session through ``AcpSessionManager.load_session``.

Design: aixcoding/docs/batches/acp-session-fork/design.md
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from acp import schema as acp_schema

from chrys.app.acp.bridge import with_chrys_metadata
from chrys.app.acp.errors import internal_error, invalid_params
from chrys.app.acp.session_manager import AcpSessionError, AcpSessionManager, ManagedSession
from chrys.foundation.events.types import Error, SessionFork, SessionForked, Warning
from chrys.foundation.models.session_surface import SessionSurface
from chrys.foundation.models.workspace import same_directory
from chrys.foundation.util.session_ids import same_session_id, session_short_id
from chrys.kernel.aixcoding.diagnostics.logging_support import DETAIL_LEVEL
from chrys.service.session.persistence import has_real_messages
from chrys.service.state.store import (
    SessionForkError,
    SessionMeta,
    SessionNotFoundError,
    StateStore,
    store_workspace_snapshot,
)
from chrys.service.trajectory.fork import record_fork
from chrys.service.workspaces.paths import resolve_workspace_directory

if TYPE_CHECKING:
    from acp.interfaces import Client

_detail_log = logging.getLogger("aixcoding.detail.acp")


class ForkServerHost(Protocol):
    """Surface of ``ChrysAcpServer`` needed to activate a forked session."""

    _manager: AcpSessionManager
    _client: Client | None

    async def _watch_session_titles(self, session: ManagedSession) -> None: ...
    async def _watch_nested_wait_cancellations(self, session: ManagedSession) -> None: ...
    async def _send_warning(self, session_id: str | None, warning: Warning) -> None: ...
    async def _send_runtime_update(self, session_id: str) -> None: ...
    async def _send_plan_update(self, session_id: str) -> None: ...
    async def _send_workspace_commands(self, session_id: str) -> None: ...
    def _session_mode_state(self, session_id: str) -> acp_schema.SessionModeState: ...
    def _session_model_state(self, session_id: str) -> acp_schema.SessionModelState: ...
    def _session_opened(self, session: ManagedSession) -> None: ...


def _resolve_absolute_cwd(cwd: str) -> str:
    """Validate and canonicalize an absolute working directory path."""
    raw = cwd.strip() if isinstance(cwd, str) else ""
    if not raw:
        raise AcpSessionError("Working directory (cwd) is required.")
    path = Path(raw).expanduser()
    if not path.is_absolute():
        raise AcpSessionError(f"Working directory must be an absolute path: {cwd}")
    try:
        resolved = path.resolve(strict=True)
    except OSError as exc:
        raise AcpSessionError(f"Working directory does not exist: {cwd}") from exc
    if not resolved.is_dir():
        raise AcpSessionError(f"Working directory is not a directory: {resolved}")
    return str(resolved)


def _validate_additional_directories(additional_directories: list[str] | None) -> None:
    """Validate ``additionalDirectories`` before writing any fork to disk."""
    if not additional_directories:
        return
    for raw in additional_directories:
        if not isinstance(raw, str) or not raw.strip():
            raise AcpSessionError("Additional directory paths must be non-empty absolute paths.")
        path = Path(raw.strip()).expanduser()
        if not path.is_absolute():
            raise AcpSessionError(f"Additional directory must be an absolute path: {raw}")


def _validate_mcp_servers(
    mcp_servers: list[acp_schema.HttpMcpServer | acp_schema.SseMcpServer | acp_schema.McpServerStdio] | None,
) -> None:
    """Validate ``mcpServers`` before writing any fork to disk (HTTP only)."""
    if not mcp_servers:
        return
    for server in mcp_servers:
        if not isinstance(server, acp_schema.HttpMcpServer):
            raise AcpSessionError("Only HTTP MCP servers are supported by Chrys ACP.")


def _cwd_matches(expected_cwd: str, requested_cwd: str) -> bool:
    if not expected_cwd:
        return False
    resolved_expected = resolve_workspace_directory(expected_cwd)
    if resolved_expected is None:
        return False
    return same_directory(resolved_expected, requested_cwd)


async def _resolve_saved_meta(state_store: StateStore, selector: str) -> SessionMeta:
    """Resolve *selector* (canonical id or unique short prefix) from persisted sessions."""
    needle = selector.strip()
    if not needle:
        raise AcpSessionError("sessionId is required.")
    direct = await state_store.load_session_meta(needle)
    if direct is not None and same_session_id(direct.session_id, needle):
        return direct
    sessions = [
        *(await state_store.list_sessions(kind="chat")),
        *(await state_store.list_sessions(kind="workflow")),
    ]
    exact = [meta for meta in sessions if meta.session_id == needle]
    if exact:
        return exact[0]
    lower = needle.casefold()
    prefix_matches = [
        meta
        for meta in sessions
        if same_session_id(meta.session_id, needle)
        or (len(lower) >= 8 and meta.session_id.casefold().startswith(lower))
        or session_short_id(meta.session_id).casefold() == lower
    ]
    if len(prefix_matches) == 1:
        return prefix_matches[0]
    if len(prefix_matches) > 1:
        raise AcpSessionError(f"Ambiguous session id: {selector}")
    raise AcpSessionError(f"Session not found: {selector}")


def _lookup_managed_session(manager: AcpSessionManager, selector: str) -> ManagedSession | None:
    """Find an active or closing managed session by canonical id or short id."""
    needle = selector.strip()
    sessions = manager._sessions
    direct = sessions.get(needle)
    if direct is not None:
        return direct
    matches = [
        session
        for session in sessions.values()
        if same_session_id(session.session_id, needle)
        or session_short_id(session.session_id).casefold() == needle.casefold()
    ]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise AcpSessionError(f"Ambiguous session id: {selector}")
    return None


def _assert_not_closing_or_deleting(manager: AcpSessionManager, session_id: str) -> None:
    managed = _lookup_managed_session(manager, session_id)
    if managed is not None and managed.closing:
        raise AcpSessionError(f"ACP session is closing: {managed.session_id}")
    if session_id in manager._delete_claims:
        raise AcpSessionError(f"ACP session is closing: {session_id}")


async def _fork_active_session(
    manager: AcpSessionManager,
    session: ManagedSession,
    resolved_cwd: str,
) -> tuple[str, str]:
    """Fork an active session through upstream ``SessionFork`` under turn fencing."""
    async with session.mutation_lock:
        if manager._sessions.get(session.session_id) is not session or session.closing:
            raise AcpSessionError(f"ACP session is closing: {session.session_id}")
        workspace = session.host.engine.workspace
        active_cwd = workspace.primary_cwd if workspace is not None and workspace.primary_cwd else session.cwd
        if not _cwd_matches(active_cwd, resolved_cwd):
            raise AcpSessionError(
                f"Session '{session_short_id(session.session_id)}' belongs to a different working directory."
            )
        if session.host.engine.execution_busy() or not session.reserve_turn():
            raise AcpSessionError("Cannot fork while a turn is running.")
        try:
            async with session.prompt_lock:
                forked_event: SessionForked | None = None
                fork_error: Error | None = None
                target_id = session.session_id

                async def _on_forked(event: SessionForked) -> None:
                    nonlocal forked_event
                    if event.session_id == target_id or event.parent_session_id == target_id:
                        forked_event = event

                async def _on_error(event: Error) -> None:
                    nonlocal fork_error
                    if event.session_id == target_id and (
                        event.code.startswith("session_fork_") or event.code == "workflow_active"
                    ):
                        fork_error = event

                bus = session.host.event_bus
                await bus.subscribe(SessionForked, _on_forked)
                await bus.subscribe(Error, _on_error)
                try:
                    await bus.publish(SessionFork(session_id=target_id))
                finally:
                    await bus.unsubscribe(SessionForked, _on_forked)
                    await bus.unsubscribe(Error, _on_error)

                if fork_error is not None:
                    raise AcpSessionError(fork_error.message)
                if forked_event is None or not forked_event.new_session_id:
                    raise AcpSessionError("Session fork returned no new session id.")
                parent_id = forked_event.parent_session_id or target_id
                return parent_id, forked_event.new_session_id
        finally:
            session.release_turn()


async def _fork_inactive_session(
    state_store: StateStore,
    meta: SessionMeta,
    resolved_cwd: str,
) -> tuple[str, str]:
    """Fork a saved inactive session on disk and write its trajectory prelude."""
    if meta.kind != "chat":
        raise AcpSessionError("Only Chat sessions can be forked. Start a new Workflow session instead.")

    snapshot = await asyncio.to_thread(store_workspace_snapshot, state_store)
    parent_workspace = snapshot.session_workspace(meta.session_id)
    expected_cwd = (
        parent_workspace.primary_cwd
        if parent_workspace is not None and parent_workspace.primary_cwd
        else meta.primary_cwd
    )
    if not _cwd_matches(expected_cwd, resolved_cwd):
        raise AcpSessionError(
            f"Session '{session_short_id(meta.session_id)}' belongs to a different working directory."
        )

    state = await state_store.load_session(meta.session_id)
    if state is None or not has_real_messages(state):
        raise AcpSessionError("Cannot fork an empty session.")

    try:
        new_session_id = await asyncio.to_thread(
            state_store.fork_session,
            meta.session_id,
            last_surface=SessionSurface.ACP,
        )
    except (SessionNotFoundError, SessionForkError) as exc:
        raise AcpSessionError(str(exc)) from exc

    try:
        await record_fork(
            fork_session_id=new_session_id,
            fork_session_dir=state_store.session_dir(new_session_id),
            fork_write_lock_path=None,
            origin_session_id=meta.session_id,
            forked_at_sequence=0,
            session_start_info=None,
        )
    except Exception:
        _detail_log.log(
            DETAIL_LEVEL,
            "Failed to record trajectory fork prelude for inactive session %s",
            new_session_id,
            exc_info=True,
        )

    workspace_registry = state_store.workspace_registry
    if parent_workspace is not None and workspace_registry is not None:
        try:
            await asyncio.to_thread(
                workspace_registry.set_session_workspace,
                new_session_id,
                parent_workspace.id,
                if_absent=True,
                try_lock=True,
            )
        except Exception:
            _detail_log.log(
                DETAIL_LEVEL,
                "Failed to copy workspace membership for forked session %s",
                new_session_id,
                exc_info=True,
            )

    return meta.session_id, new_session_id


async def handle_fork_session(
    server: ForkServerHost,
    *,
    cwd: str,
    session_id: str,
    additional_directories: list[str] | None = None,
    mcp_servers: list[acp_schema.HttpMcpServer | acp_schema.SseMcpServer | acp_schema.McpServerStdio] | None = None,
) -> acp_schema.ForkSessionResponse:
    """Execute standard ACP ``session/fork`` and activate the newly created session."""
    manager = server._manager
    try:
        resolved_cwd = await asyncio.to_thread(_resolve_absolute_cwd, cwd)
        _validate_additional_directories(additional_directories)
        _validate_mcp_servers(mcp_servers)
        selector = session_id.strip() if isinstance(session_id, str) else ""
        if not selector:
            raise AcpSessionError("sessionId is required.")

        managed = _lookup_managed_session(manager, selector)
        if managed is not None:
            if managed.closing:
                raise AcpSessionError(f"ACP session is closing: {managed.session_id}")
            parent_session_id, new_session_id = await _fork_active_session(manager, managed, resolved_cwd)
        else:
            async with contextlib.AsyncExitStack() as locks:
                await locks.enter_async_context(manager._saved_session_lock(selector))
                managed = _lookup_managed_session(manager, selector)
                if managed is not None:
                    if managed.closing:
                        raise AcpSessionError(f"ACP session is closing: {managed.session_id}")
                    parent_session_id, new_session_id = await _fork_active_session(manager, managed, resolved_cwd)
                else:
                    meta = await _resolve_saved_meta(manager.state_store, selector)
                    if session_short_id(meta.session_id).lower() != session_short_id(selector).lower():
                        await locks.enter_async_context(manager._saved_session_lock(meta.session_id))
                    _assert_not_closing_or_deleting(manager, meta.session_id)
                    active_canonical = manager._sessions.get(meta.session_id)
                    if active_canonical is not None:
                        parent_session_id, new_session_id = await _fork_active_session(
                            manager, active_canonical, resolved_cwd
                        )
                    else:
                        parent_session_id, new_session_id = await _fork_inactive_session(
                            manager.state_store, meta, resolved_cwd
                        )
    except AcpSessionError as exc:
        raise invalid_params({"details": str(exc)}) from exc

    warnings: list[Warning] = []
    try:
        result = await manager.load_session(
            cwd=resolved_cwd,
            session_id=new_session_id,
            additional_directories=additional_directories,
            mcp_servers=mcp_servers,
            warnings=warnings,
        )
    except Exception as exc:
        with contextlib.suppress(Exception):
            await manager.state_store.delete_session(new_session_id, allow_active=False)
        if server._client is not None:
            for warning in warnings:
                with contextlib.suppress(Exception):
                    await server._send_warning(warning.session_id or new_session_id, warning)
        if isinstance(exc, AcpSessionError):
            raise invalid_params({"details": str(exc)}) from exc
        raise internal_error({"details": str(exc)}) from exc

    session = result.session

    def check_active() -> None:
        if manager.get(session.session_id) is not session:
            raise AcpSessionError(f"ACP session is not active: {session.session_id}")

    try:
        if not result.reused_existing:
            check_active()
            await server._watch_session_titles(session)
            check_active()
            await server._watch_nested_wait_cancellations(session)
        if server._client is not None:
            for warning in warnings:
                check_active()
                await server._send_warning(session.session_id, warning)
            check_active()
            await server._send_runtime_update(session.session_id)
            check_active()
            await server._send_plan_update(session.session_id)
            check_active()
            await server._send_workspace_commands(session.session_id)
        check_active()
        response = acp_schema.ForkSessionResponse(
            sessionId=session.session_id,
            modes=server._session_mode_state(session.session_id),
            models=server._session_model_state(session.session_id),
            field_meta=with_chrys_metadata(None, {"parentSessionId": parent_session_id}),
        )
        server._session_opened(session)
        return response
    except BaseException as exc:
        if not result.reused_existing:
            with contextlib.suppress(Exception):
                await manager.close(session.session_id, expected=session)
        if isinstance(exc, AcpSessionError):
            raise invalid_params({"details": str(exc)}) from exc
        raise
