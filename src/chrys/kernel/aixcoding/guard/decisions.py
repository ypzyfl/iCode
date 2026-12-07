# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""The guard's decision ledger: one whole line per blocked or asked operation.

The rule pack decides in a hook subprocess and exits, so it never learns what the
user answered; iCode learns the answer but not which rule fired. This module puts
both in one line of ``<config_dir>/hooks/guard_decisions.jsonl`` (moved with
``AIXCODING_GUARD_DECISIONS``), beside the pack's own ``guard_audit.jsonl``:
when, the operation in full (the prompt, or a tool call's arguments), the rules
that fired, the user's answer and what the gate did with the operation.

The hook manager hands over two moments (``_guard_decisions`` in
``service/hooks/manager.py``):

* ``run_ended`` — a blocking run ended and iCode took ``blocked`` or ``asked``
  from it. A block is written at once. An ask is kept by run id, because its
  line can say how the ask ended only once it has.
* ``answered`` — the ask ended (approved, declined, timed out, nobody to ask,
  interrupted, …); the kept record is completed and written.

What holds throughout:

* Logging never decides anything. Nothing here raises into the caller and the
  file I/O runs on a worker thread; a line that cannot be written is given up
  and reported on the detail log.
* The rule details are the hook's own account (the ``_aixcoding_guard`` key of
  its decision file), read as data: absent or malformed leaves ``guard`` null,
  which says the rules are unknown, never a guess.
* The texts shown to the user and sent to the model are not this module's to
  change: rule ids travel in the sidecar and never in the hook's ``reason``.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from chrys.foundation import platform as platform_api
from chrys.foundation.platform.files import secure_open_owner_only_append
from chrys.foundation.tool_execution_stamp import encode_json_like
from chrys.foundation.trajectory.keys import ensure_owner_only_directory
from chrys.foundation.util.lock import FileLock

if TYPE_CHECKING:
    from chrys.foundation.models.hook_confirmations import HookConfirmationOutcome
    from chrys.foundation.models.hook_runs import HookRunApplied, HookRunEffect
    from chrys.foundation.models.invocations import InvocationOrigin
    from chrys.service.hooks.operation import HookOperation
    from chrys.service.hooks.runner import HookResult
    from chrys.service.hooks.schema import HookConfig

_detail_log = logging.getLogger("aixcoding.detail.guard")

DECISIONS_PATH_ENV = "AIXCODING_GUARD_DECISIONS"
"""Overrides the ledger's path (tests, or a deployment that keeps its logs elsewhere)."""

DECISIONS_FILE_NAME = "guard_decisions.jsonl"
RECORD_VERSION = 1
"""Bump when a field's meaning changes; readers skip lines with a newer ``v``."""

SIDECAR_KEY = "_aixcoding_guard"
"""The key the rule pack writes its rule details under in its decision file. iCode itself ignores unknown keys."""

TEXT_MAX_BYTES = 256 * 1024
"""What one text field of a line may hold (a prompt, a tool call's arguments), in UTF-8 bytes; past it the text is cut and marked."""

LOCK_TIMEOUT_SECONDS = 2.0
"""How long a writer waits for the ledger's lock; past it the line is given up, never the turn."""

LOCK_OPEN_ATTEMPTS = 5
"""How many times a lock file that refuses to open for a moment is tried before the line is given up.

``FileLock`` opens the ``.lock`` file *before* its timeout applies, so an instant
``PermissionError`` there (Windows denies the open now and then while another process
creates or releases that file) would end the line without any waiting. Too rare to show
up in a probe, common enough across many iCode processes to matter for a ledger.
"""

LOCK_OPEN_RETRY_SECONDS = 0.02
"""Between those tries: long enough for the other process's create or close to land."""

_KEPT_ASKS_MAX = 64
"""Asks kept until their answer; the oldest go first past it."""

_KEPT_ASKS: dict[str, dict[str, Any]] = {}
"""The records of asks still waiting for the user, by hook run id. Read and written on the event loop thread only."""

_HOOK_RESULTS = {"approved": "passed", "invalidated": "dropped", "interrupted": "dropped"}
"""An ask's outcome as what the gate did with the operation; every other outcome blocked it."""


def decisions_path() -> Path:
    """Where the ledger is written: ``AIXCODING_GUARD_DECISIONS`` when set, else beside the pack's audit trail."""
    override = os.environ.get(DECISIONS_PATH_ENV)
    if override:
        return Path(override)
    return platform_api.get_platform().config_dir / "hooks" / DECISIONS_FILE_NAME


async def note(moment: str, /, *facts: Any) -> None:
    """Record one moment of a blocking hook run; never raises, and does no file I/O on the event loop.

    ``run_ended`` takes ``hook, operation, envelope, run_id, result, effect,
    applied``: what the manager holds where the run ended. ``answered`` takes
    ``run_id, outcome, end_reason``. A run iCode took neither a block nor an ask
    from writes nothing.
    """
    try:
        if moment == "run_ended":
            record = _run_ended(*facts)
        elif moment == "answered":
            record = _answered(*facts)
        else:
            return
        if record is None:
            return
        await asyncio.to_thread(_append, decisions_path(), _line(record))
    except Exception:
        _detail_log.warning("Guard decision ledger: a decision was not written", exc_info=True)


def _run_ended(
    hook: HookConfig,
    operation: HookOperation | None,
    envelope: dict[str, Any],
    run_id: str,
    result: HookResult,
    effect: HookRunEffect | None,
    applied: HookRunApplied,
) -> dict[str, Any] | None:
    """The record of a run iCode took a block or an ask from; None for any other run.

    A block comes back whole. An ask is kept by *run_id* and written by
    :func:`_answered`, once its line can say how the ask ended.
    """
    if effect not in ("blocked", "asked"):
        return None
    failed = applied.not_applied == "failed_blocked"
    decided_at = _now()
    record = _skeleton(run_id)
    record.update(
        {
            "session_id": operation.session_id if operation is not None else _text_or_none(envelope, "session_id"),
            "profile": operation.caller_name if operation is not None else _text_or_none(envelope, "profile"),
            "origin": _origin(operation.origin) if operation is not None and operation.origin is not None else None,
            "hook_id": hook.id,
            "hook_event": str(hook.event),
            "subject": operation.subject if operation is not None else None,
            "operation_id": operation.operation_id if operation is not None else None,
            "revision": operation.revision if operation is not None else None,
            "tool_call_id": _call_id(envelope),
            "tool": (
                {"name": operation.tool_name, "kind": operation.tool_kind}
                if operation is not None and operation.subject == "tool"
                else None
            ),
            "operation": _operation_content(operation),
            "decided_at": decided_at,
            "ts": decided_at,
            "decision": "block" if effect == "blocked" else "ask",
            "hook_failed": failed,
            "block_reason": applied.block_reason if effect == "blocked" else None,
            "ask_reason": _text(result.decision.get("reason")) if effect == "asked" else None,
            # A failed run's decision file was ignored: whatever it says about rules is not what blocked the operation.
            "guard": None if failed else _sidecar(result),
            "hook_result": "blocked" if effect == "blocked" else None,
        }
    )
    if effect == "asked":
        _keep(run_id, record)
        return None
    return record


def _answered(run_id: str, outcome: HookConfirmationOutcome, end_reason: str) -> dict[str, Any]:
    """The kept ask's record with how it ended; a short record marked ``incomplete`` when nothing was kept for *run_id*."""
    answered_at = _now()
    record = _KEPT_ASKS.pop(run_id, None)
    if record is None:
        record = _skeleton(run_id)
        record.update({"decision": "ask", "incomplete": True})
    record.update(
        {
            "answer": {"outcome": outcome, "end_reason": end_reason, "answered_at": answered_at},
            "hook_result": _HOOK_RESULTS.get(outcome, "blocked"),
            "ts": answered_at,
        }
    )
    return record


def _skeleton(run_id: str) -> dict[str, Any]:
    """A record with every field in its place, empty: a line always has the same keys in the same order."""
    return {
        "v": RECORD_VERSION,
        "ts": None,
        "run_id": run_id,
        "session_id": None,
        "profile": None,
        "origin": None,
        "hook_id": None,
        "hook_event": None,
        "subject": None,
        "operation_id": None,
        "revision": None,
        "tool_call_id": None,
        "tool": None,
        "operation": None,
        "decided_at": None,
        "decision": None,
        "hook_failed": False,
        "block_reason": None,
        "ask_reason": None,
        "guard": None,
        "answer": None,
        "hook_result": None,
    }


def _keep(run_id: str, record: dict[str, Any]) -> None:
    """Keep an ask's record for its answer; the oldest asks go first past the cap."""
    while len(_KEPT_ASKS) >= _KEPT_ASKS_MAX:
        _KEPT_ASKS.pop(next(iter(_KEPT_ASKS)))
    _KEPT_ASKS[run_id] = record


def _operation_content(operation: HookOperation | None) -> dict[str, Any] | None:
    """What the hooks checked — the prompt in full, or a tool call's arguments — within the text cap.

    A tool call's arguments are the version the hook that blocked or asked actually
    checked: a hook earlier in the same pass may have rewritten them, and
    ``HookOperation`` takes each new version on as the pass goes
    (``HookManager._run_blocking_passes``), so the two agree by the time a run ends.
    """
    if operation is None:
        return None
    if operation.subject == "input":
        return _within_cap("text", operation.input_text)
    return _within_cap("arguments", operation.arguments())


def _within_cap(key: str, value: Any) -> dict[str, Any]:
    """``{key: value}`` when *value* fits the text cap; else its text cut to the cap, with ``truncated`` and its full size.

    A text is cut as it is. A tool call's arguments that do not fit become
    ``arguments_json``: their JSON text, cut. Arguments with no JSON form at all
    become ``arguments_text``: whatever their plain repr says, marked ``unencodable``.
    """
    if isinstance(value, str):
        data = value.encode("utf-8", "backslashreplace")
        if len(data) <= TEXT_MAX_BYTES:
            return {key: value}
        return {key: _clip_bytes(data).decode("utf-8"), "truncated": True, "bytes": len(data)}
    text = _json_text_or_none(value)
    if text is None:
        return {f"{key}_text": object.__repr__(value), "unencodable": True}
    data = text.encode("utf-8", "backslashreplace")
    if len(data) <= TEXT_MAX_BYTES:
        return {key: value}
    return {"arguments_json": _clip_bytes(data).decode("utf-8"), "truncated": True, "bytes": len(data)}


def _sidecar(result: HookResult) -> dict[str, Any] | None:
    """What the hook reported about the rules, or None when it reported nothing usable.

    A hook's decision file is data from another process: each part is taken only
    when it has the shape the ledger expects.
    """
    raw = result.decision.get(SIDECAR_KEY)
    if not isinstance(raw, dict):
        return None
    rules = []
    for item in raw.get("rules") or []:
        if not isinstance(item, dict):
            continue
        rule_id = item.get("id")
        if not isinstance(rule_id, str) or not rule_id:
            continue
        disposition = item.get("disposition")
        rules.append({"id": rule_id, "disposition": disposition if isinstance(disposition, str) else None})
    version = raw.get("v")
    return {
        # An int only: JSON true is a bool, which isinstance would take for one.
        "v": version if type(version) is int else None,
        "decision_id": _text(raw.get("decision_id")),
        "rules": rules,
        "fallback": _within_cap_or_flag(raw.get("fallback")),
    }


def _within_cap_or_flag(value: Any) -> Any:
    """*value* when it fits the text cap; else a note saying how big it was, or that it has no text form."""
    if value is None:
        return None
    text = _json_text_or_none(value)
    if text is None:
        return {"unencodable": True}
    size = len(text.encode("utf-8", "backslashreplace"))
    return value if size <= TEXT_MAX_BYTES else {"truncated": True, "bytes": size}


def _origin(origin: InvocationOrigin) -> dict[str, Any]:
    """The invocation the operation belongs to, with its ancestry: the main turn's is None."""
    return {
        "kind": origin.kind,
        "invocation_id": origin.invocation_id,
        "parent": _origin(origin.parent) if origin.parent else None,
    }


def _call_id(envelope: dict[str, Any]) -> str | None:
    """The tool call's id as the payload names it; None for a user input."""
    tool = envelope.get("tool")
    return _text(tool.get("call_id")) if isinstance(tool, dict) else None


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _text_or_none(fields: dict[str, Any], key: str) -> str | None:
    return _text(fields.get(key))


def _json_text_or_none(value: Any) -> str | None:
    """*value* as the hook payload writes it; None when it has no JSON form. Never raises."""
    try:
        return encode_json_like(value)
    except Exception:
        return None


def _clip_bytes(data: bytes) -> bytes:
    """*data* cut to the text cap, on a UTF-8 character boundary."""
    cut = min(len(data), TEXT_MAX_BYTES)
    while cut and data[cut] & 0xC0 == 0x80:
        cut -= 1
    return data[:cut]


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _line(record: dict[str, Any]) -> str:
    return json.dumps(record, ensure_ascii=False, default=object.__repr__)


def _append(path: Path, text: str) -> None:
    """Append one line, under the ledger's lock: appends are not atomic across processes on Windows.

    The line is encoded with lone surrogates escaped, so the file stays valid UTF-8 whatever a path held.
    """
    data = (text + "\n").encode("utf-8", "backslashreplace")
    if not path.parent.is_dir():
        ensure_owner_only_directory(path.parent)
    _append_locked(path, data)


def _append_locked(path: Path, data: bytes) -> None:
    """*data* appended under the ledger's lock, retrying a lock file that refuses to open for a moment.

    Only the lock is retried; the line itself is written once. Past
    :data:`LOCK_OPEN_ATTEMPTS` tries the failure goes out as it came: ``note`` reports the
    lost line on the detail log, as it does for any other reason the line cannot be written.
    """
    held = _acquire_lock(path.with_name(path.name + ".lock"))
    try:
        _write_line(path, data)
    finally:
        held.release()


def _acquire_lock(lock: Path) -> FileLock:
    """The ledger's lock, held; a lock file that refuses to open for a moment is tried again.

    What is retried is opening the ``.lock`` file and nothing else: a ``PermissionError``
    raised later, while the line is being written, would come back after whatever part of
    it reached the file and append a second one, so it goes out as it came.
    """
    held = FileLock(lock, timeout=LOCK_TIMEOUT_SECONDS)
    attempts = 0
    while True:
        try:
            held.acquire()
            return held
        except PermissionError:
            attempts += 1
            if attempts >= LOCK_OPEN_ATTEMPTS:
                raise
            time.sleep(LOCK_OPEN_RETRY_SECONDS)


def _write_line(path: Path, data: bytes) -> None:
    """One whole line appended to the ledger, already under its lock."""
    handle = secure_open_owner_only_append(path)
    try:
        view = memoryview(data)
        while view:
            view = view[os.write(handle.fd, view) :]
    finally:
        os.close(handle.fd)
