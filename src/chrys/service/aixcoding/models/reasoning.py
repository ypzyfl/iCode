# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Reasoning declarations and user state in server-owned model YAML files.

The server's dispatch payload declares, per model, the reasoning levels it
accepts (``completionOptions.reasoningEffort``) and its default level
(``completionOptions.defaultReasoningEffort``).  The catalog sync writes those
declarations as top-level custom keys (``reasoning_efforts`` /
``default_reasoning_effort``) next to the existing ``synced_from_server``
marker; the user's choice lives in the same file as ``reasoning_state``
(``off`` | ``default`` | ``<level>``, absent while the user has not chosen).

This module owns the pure contract shared by the catalog writer, the TUI and
the ACP surface: level/state normalization, the ``chat_options`` composition
rule (compact JSON, key order ``extra_body`` -> ``reasoning_effort``), and
read-side helpers for the model YAML.  The upstream loader ignores these keys
and only sees the composed ``chat_options`` string, so the request chain needs
no upstream change.

Design: aixcoding/docs/batches/model-reasoning-effort/design.md
ADR: aixcoding/docs/standards/adr/model-reasoning-effort--sync-composed-chat-options.md
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from chrys.foundation.text.encoding import decode_bytes
from chrys.service.profiles.file_scan import read_profile_mapping

_detail_log = logging.getLogger("aixcoding.detail.reasoning")
_DETAIL_LEVEL = 5  # mirrors diagnostics.logging_support.DETAIL_LEVEL (ADR-0017)

#: Marker injected by the catalog sync; only a literal ``True`` marks a file
#: as server-owned (same value as ``catalog._SYNCED_FROM_SERVER_KEY``).
SYNCED_FROM_SERVER_KEY = "synced_from_server"

#: Top-level YAML keys injected into server-owned model profiles.
REASONING_EFFORTS_KEY = "reasoning_efforts"
DEFAULT_REASONING_EFFORT_KEY = "default_reasoning_effort"
REASONING_STATE_KEY = "reasoning_state"

#: Canonical user states; every other valid state is one of the declared efforts.
STATE_OFF = "off"
STATE_DEFAULT = "default"

#: Level names the client cannot record: they collide with the canonical
#: states and with the TUI's internal "on" choice, so a level carrying one
#: could never be selected unambiguously (``off`` would compose ``think:false``).
RESERVED_LEVEL_NAMES = frozenset({STATE_OFF, STATE_DEFAULT, "on"})

#: Composed ``chat_options`` values (compact JSON, matching the profile YAML).
THINK_ON_CHAT_OPTIONS = '{"extra_body":{"think":true}}'
THINK_OFF_CHAT_OPTIONS = '{"extra_body":{"think":false}}'


@dataclass(frozen=True)
class ReasoningSpec:
    """Server-declared reasoning levels of one thinking model.

    Only models whose ``completionOptions.reasoning`` is literal ``true`` carry
    a spec; literal ``false`` models get a fixed ``think:false`` and models
    with a missing / non-boolean flag stay untouched.  An empty ``efforts``
    tuple is still a thinking model (the TUI offers off/on only).
    """

    efforts: tuple[str, ...] = ()
    default_effort: str = ""

    def allows(self, state: object) -> bool:
        """Whether *state* is a valid explicit selection for this spec."""
        return isinstance(state, str) and (state in (STATE_OFF, STATE_DEFAULT) or state in self.efforts)


@dataclass(frozen=True)
class ReasoningSettings:
    """A model's declared spec plus its canonical user state."""

    spec: ReasoningSpec
    #: ``""`` (never chosen) | ``off`` | ``default`` | one of ``spec.efforts``.
    state: str = ""

    @property
    def think(self) -> bool:
        """Whether thinking is on (everything except an explicit ``off``)."""
        return self.state != STATE_OFF

    @property
    def effort(self) -> str:
        """The explicitly selected effort, or ``""`` when none is selected."""
        if self.state in ("", STATE_OFF, STATE_DEFAULT):
            return ""
        return self.state

    @property
    def effective_effort(self) -> str:
        """The effort the server applies while thinking is on."""
        if not self.think:
            return ""
        return self.effort or self.spec.default_effort


def _context(context: str) -> str:
    return context or "模型配置"


def normalize_efforts(raw: object, *, context: str = "") -> tuple[str, ...]:
    """Normalize a declared level array: non-empty strings, deduped, order kept.

    Malformed entries are dropped with a detail record; so are names in
    :data:`RESERVED_LEVEL_NAMES`; a non-array value yields an empty tuple and
    a detail record.
    """
    if raw is None:
        return ()
    label = _context(context)
    if not isinstance(raw, list | tuple):
        _detail_log.log(_DETAIL_LEVEL, "%s：思考档位声明不是数组，已丢弃。", label)
        return ()
    efforts: list[str] = []
    seen: set[str] = set()
    for value in raw:
        if not isinstance(value, str) or not value.strip():
            _detail_log.log(_DETAIL_LEVEL, "%s：思考档位 %r 不是非空字符串，已丢弃。", label, value)
            continue
        effort = value.strip()
        if effort in RESERVED_LEVEL_NAMES:
            _detail_log.log(_DETAIL_LEVEL, "%s：思考档位 %r 与保留字冲突，已丢弃。", label, effort)
            continue
        if effort in seen:
            continue
        seen.add(effort)
        efforts.append(effort)
    return tuple(efforts)


def normalize_default_effort(raw: object, efforts: tuple[str, ...], *, context: str = "") -> str:
    """Normalize the declared default level; drop it when outside *efforts*."""
    if raw is None:
        return ""
    label = _context(context)
    if not isinstance(raw, str):
        _detail_log.log(_DETAIL_LEVEL, "%s：默认思考档位 %r 不是字符串，已丢弃。", label, raw)
        return ""
    value = raw.strip()
    if not value:
        return ""
    if value not in efforts:
        _detail_log.log(_DETAIL_LEVEL, "%s：默认思考档位 %r 不在档位数组内，已丢弃。", label, value)
        return ""
    return value


def normalize_spec(efforts: object, default_effort: object, *, context: str = "") -> ReasoningSpec:
    """Build a :class:`ReasoningSpec` from raw payload fields."""
    normalized = normalize_efforts(efforts, context=context)
    default = normalize_default_effort(default_effort, normalized, context=context)
    return ReasoningSpec(efforts=normalized, default_effort=default)


def resolve_state(raw: object, spec: ReasoningSpec) -> str:
    """Canonicalize a raw ``reasoning_state`` value without logging.

    Absent / empty stays ``""`` (unselected); an invalid or stale value falls
    back to ``default``.  YAML reads a bare ``off`` as boolean false, so
    ``False`` is accepted as ``off`` (the loader does the same for
    ``thinking_block_binding``).
    """
    if raw is None or raw == "":
        return ""
    if raw is False:
        return STATE_OFF
    if not isinstance(raw, str):
        return STATE_DEFAULT
    value = raw.strip()
    if value in (STATE_OFF, STATE_DEFAULT) or value in spec.efforts:
        return value
    return STATE_DEFAULT


def normalize_state(raw: object, spec: ReasoningSpec, *, context: str = "") -> str:
    """Canonicalize a raw state and record invalid or stale values in detail."""
    if raw is None or raw == "":
        return ""
    if raw is False:
        return STATE_OFF
    if not isinstance(raw, str):
        _detail_log.log(
            _DETAIL_LEVEL,
            "%s：reasoning_state 的值 %r 无效，回落为默认。",
            _context(context),
            raw,
        )
        return STATE_DEFAULT
    value = raw.strip()
    if value in (STATE_OFF, STATE_DEFAULT) or value in spec.efforts:
        return value
    _detail_log.log(
        _DETAIL_LEVEL,
        "%s：reasoning_state 的档位 %r 不在档位数组内，回落为默认。",
        _context(context),
        raw,
    )
    return STATE_DEFAULT


def compose_chat_options(spec: ReasoningSpec, state: object) -> str:
    """Compose the ``chat_options`` JSON string for *spec* and *state*.

    ``off`` -> ``{"extra_body":{"think":false}}``; a level in ``spec.efforts``
    -> ``{"extra_body":{"think":true},"reasoning_effort":"<level>"}``; unset,
    ``default`` or anything else -> ``{"extra_body":{"think":true}}`` (byte
    identical to the pre-batch value).
    """
    resolved = resolve_state(state, spec)
    if resolved == STATE_OFF:
        return THINK_OFF_CHAT_OPTIONS
    if resolved not in ("", STATE_DEFAULT):
        return json.dumps(
            {"extra_body": {"think": True}, "reasoning_effort": resolved},
            separators=(",", ":"),
            ensure_ascii=False,
        )
    return THINK_ON_CHAT_OPTIONS


def spec_from_mapping(mapping: dict[str, Any], *, context: str = "") -> ReasoningSpec | None:
    """Read the declared spec from a model YAML mapping.

    Returns ``None`` when the file carries no reasoning declaration (custom
    profile, non-thinking model, or a missing / malformed ``reasoning_efforts``
    key): those models get no thinking entry.
    """
    if REASONING_EFFORTS_KEY not in mapping:
        return None
    raw_efforts = mapping.get(REASONING_EFFORTS_KEY)
    if not isinstance(raw_efforts, list):
        _detail_log.log(
            _DETAIL_LEVEL,
            "%s：%s 不是数组，按无思考声明处理。",
            _context(context),
            REASONING_EFFORTS_KEY,
        )
        return None
    efforts = normalize_efforts(raw_efforts, context=context)
    default = normalize_default_effort(mapping.get(DEFAULT_REASONING_EFFORT_KEY), efforts, context=context)
    return ReasoningSpec(efforts=efforts, default_effort=default)


def read_reasoning_file(path: Path) -> ReasoningSettings | None:
    """Read spec + state from one model YAML; ``None`` for non-thinking/custom files."""
    try:
        text = decode_bytes(path.read_bytes(), errors="strict")
        mapping = read_profile_mapping(text)
    except Exception:
        # Degrades to "no thinking entry" (the caller shows "unsupported");
        # recorded so a corrupt or unreadable file is traceable.
        _detail_log.log(_DETAIL_LEVEL, "模型配置 %s 无法读取，按无思考声明处理。", path, exc_info=True)
        return None
    if mapping.get(SYNCED_FROM_SERVER_KEY) is not True:
        return None
    spec = spec_from_mapping(mapping, context=f"模型配置 {path}")
    if spec is None:
        return None
    state = normalize_state(mapping.get(REASONING_STATE_KEY), spec, context=f"模型配置 {path}")
    return ReasoningSettings(spec=spec, state=state)


def read_profile_reasoning(profile_id: str, directory: Path) -> ReasoningSettings | None:
    """Read the reasoning settings of ``<directory>/<profile_id>.yaml``."""
    return read_reasoning_file(directory / f"{profile_id}.yaml")
