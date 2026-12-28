# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""ACP model reasoning passthrough: model-row ``_meta`` and the set method.

``session/new`` / ``session/load`` advertise per-model reasoning declarations
and state as ``models.availableModels[i]._meta.chrys.reasoning`` (non-thinking
models carry no such key).  ``session/set_model_reasoning`` validates the
requested state against the model's declared levels, rewrites that model's
YAML through the same catalog writer the TUI uses (``reasoning_state`` plus
the recomposed ``chat_options``), reloads the session when the target model is
the session's current one, and returns the applied state.  The wire literals
stay in ``app/acp/server.py``; this package owns the payload and the flow.

Design: aixcoding/docs/batches/model-reasoning-effort/design.md
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

from chrys.app.acp.errors import invalid_params
from chrys.kernel.aixcoding.diagnostics.logging_support import DETAIL_LEVEL
from chrys.service.aixcoding.models import catalog
from chrys.service.aixcoding.models.reasoning import (
    STATE_DEFAULT,
    STATE_OFF,
    ReasoningSettings,
    read_profile_reasoning,
)

if TYPE_CHECKING:
    from chrys.app.acp.session_manager import AcpSessionManager

_detail_log = logging.getLogger("aixcoding.detail.acp")


def reasoning_payload(settings: ReasoningSettings) -> dict[str, Any]:
    """The wire shape shared by ``_meta.chrys.reasoning`` and the method reply.

    ``state`` is what the user chose (``off`` | ``default`` | a declared
    level); ``reasoningEffort`` is the level in effect while thinking is on.
    They differ exactly when the user is on ``default`` and the server
    declares a default level, which is how a client tells "default" from an
    explicit selection of that same level.
    """
    payload: dict[str, Any] = {"efforts": list(settings.spec.efforts)}
    if settings.spec.default_effort:
        payload["defaultEffort"] = settings.spec.default_effort
    payload["think"] = settings.think
    payload["reasoningEffort"] = settings.effective_effort or None
    payload["state"] = settings.state or STATE_DEFAULT
    return payload


def model_reasoning_payload(profile_id: str) -> dict[str, Any] | None:
    """Current reasoning state of *profile_id*; ``None`` for non-thinking models."""
    settings = _read_settings(profile_id)
    if settings is None:
        return None
    return reasoning_payload(settings)


def model_info_meta(profile_id: str) -> dict[str, Any] | None:
    """``ModelInfo._meta`` for *profile_id*; ``None`` keeps the key off the wire."""
    payload = model_reasoning_payload(profile_id)
    if payload is None:
        return None
    return {"chrys": {"reasoning": payload}}


async def apply_model_reasoning(
    manager: AcpSessionManager,
    session_id: str,
    *,
    model_id: str | None,
    think: bool,
    reasoning_effort: str | None,
) -> dict[str, Any]:
    """Validate, rewrite the model YAML and reload the session when it runs that model."""
    session = manager.get(session_id)
    current = session.host.engine.runtime_details.model.profile_id
    target = model_id or current
    settings = _read_settings(target)
    if settings is None:
        raise invalid_params({"details": f"Model profile {target!r} does not support reasoning settings."})
    effort = (reasoning_effort or "").strip()
    if not think:
        if effort:
            raise invalid_params({"details": "reasoningEffort requires think=true."})
        state = STATE_OFF
    elif effort:
        if effort not in settings.spec.efforts:
            raise invalid_params({"details": f"reasoningEffort {effort!r} is not supported by model {target!r}."})
        state = effort
    else:
        state = STATE_DEFAULT
    # The rewrite takes the catalog's module-level write lock and does file
    # I/O; inline, a catalog sync holding that lock would stall the whole ACP
    # event loop (every other session with it), as ``settings/options`` notes.
    saved = await asyncio.to_thread(catalog.rewrite_profile_reasoning, target, state)
    if target == current:
        await manager.reload_settings(session_id)
    return {"sessionId": session_id, "modelId": target, "reasoning": reasoning_payload(saved)}


def _read_settings(profile_id: str) -> ReasoningSettings | None:
    if not profile_id or not catalog.SAFE_PROFILE_ID.match(profile_id):
        return None
    try:
        directory = catalog.catalog_directory()
    except Exception:
        # Degrade to "no thinking entry", but leave a trace: without it the
        # row would just lack _meta with nothing to say why.
        _detail_log.log(
            DETAIL_LEVEL,
            "Reading the reasoning state of model %s failed: models directory unavailable; treated as non-thinking.",
            profile_id,
            exc_info=True,
        )
        return None
    return read_profile_reasoning(profile_id, directory)
