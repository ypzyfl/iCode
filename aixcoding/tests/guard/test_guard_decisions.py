# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""记录器本身：记录怎么构造、怎么截断、怎么读旁挂字段、怎么落盘；不经钩子管线。

管线那一侧（真实 ``HookManager`` 加真实钩子子进程）在 ``test_guard_decision_flow.py``。
这里驱动 ``decisions.note`` 用的是真实的 ``HookConfig`` / ``HookResult`` /
``HookRunApplied`` / ``HookOperation`` 对象，不用替身。
"""

from __future__ import annotations

import asyncio
import json
import logging
import subprocess
import sys
import typing
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from chrys.foundation import platform as platform_api
from chrys.foundation.models.hook_confirmations import HookConfirmationOutcome
from chrys.foundation.models.hook_runs import HookRunApplied
from chrys.kernel.aixcoding.guard import decisions
from chrys.service.hooks.events import HookEvent
from chrys.service.hooks.operation import HookOperation
from chrys.service.hooks.runner import HookResult
from chrys.service.hooks.schema import HookConfig, HookExecution, HookRun

SESSION = "s1"
WRITERS = 4
LINES_PER_WRITER = 25
CHILD_WAIT_SECONDS = 60.0


class _Capture(logging.Handler):
    """直接挂在记录器的 logger 上：不依赖它是否向 root 传播。"""

    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


class _Ledger:
    def __init__(self, path: Path) -> None:
        self.path = path

    def lines(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line]


@pytest.fixture
def ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[_Ledger]:
    path = tmp_path / "config" / "hooks" / "guard_decisions.jsonl"
    monkeypatch.setenv(decisions.DECISIONS_PATH_ENV, str(path))
    decisions._KEPT_ASKS.clear()
    yield _Ledger(path)
    decisions._KEPT_ASKS.clear()


@pytest.fixture
def detail_log() -> Iterator[_Capture]:
    capture = _Capture()
    decisions._detail_log.addHandler(capture)
    yield capture
    decisions._detail_log.removeHandler(capture)


def _hook() -> HookConfig:
    return HookConfig(
        id="guard",
        event=HookEvent.BEFORE_TOOL_CALL,
        run=HookRun(type="command", argv=["unused"]),
        execution=HookExecution(mode="blocking"),
    )


def _result(decision: dict[str, Any] | None = None, *, exit_code: int | None = 0) -> HookResult:
    return HookResult(hook_id="guard", exit_code=exit_code, decision=decision or {})


def _tool_operation(args: dict[str, Any] | None = None) -> HookOperation:
    return HookOperation(
        subject="tool",
        session_id=SESSION,
        caller_name="Code",
        tool_name="bash",
        tool_kind="shell",
        arguments=args or {},
    )


def _input_operation(text: str) -> HookOperation:
    return HookOperation(subject="input", session_id=SESSION, caller_name="Code", input_text=text)


async def _run_ended(
    effect: str | None,
    result: HookResult,
    *,
    operation: HookOperation | None = None,
    applied: HookRunApplied | None = None,
    envelope: dict[str, Any] | None = None,
    run_id: str = "run-1",
) -> None:
    await decisions.note(
        "run_ended",
        _hook(),
        operation,
        envelope if envelope is not None else {"session_id": SESSION},
        run_id,
        result,
        effect,
        applied if applied is not None else HookRunApplied(),
    )


async def _answer(run_id: str, outcome: str, end_reason: str = "user") -> None:
    await decisions.note("answered", run_id, outcome, end_reason)


# ── 旁挂字段：钩子写的是数据，按形状逐项取 ───────────────────────────


async def test_a_blocked_run_without_a_sidecar_says_the_rules_are_unknown(ledger: _Ledger) -> None:
    await _run_ended("blocked", _result({"action": "block", "reason": "no"}), operation=_tool_operation({"path": "x"}))

    (line,) = ledger.lines()
    assert line["guard"] is None
    assert line["decision"] == "block"
    assert line["hook_failed"] is False


@pytest.mark.parametrize("sidecar", ["text", 7, ["x"], None], ids=["text", "number", "list", "null"])
async def test_a_sidecar_that_is_not_an_object_is_treated_as_absent(ledger: _Ledger, sidecar: Any) -> None:
    await _run_ended("blocked", _result({"action": "block", decisions.SIDECAR_KEY: sidecar}))

    (line,) = ledger.lines()
    assert line["guard"] is None


async def test_a_sidecar_is_taken_shape_by_shape(ledger: _Ledger) -> None:
    sidecar = {
        "v": "1",
        "decision_id": "d-1",
        "rules": [
            {"id": "A", "disposition": "block"},
            {"id": ""},
            "junk",
            {"id": 3},
            {"id": "B"},
        ],
        "fallback": {"kind": "rule_error", "detail": "bad"},
    }
    await _run_ended("blocked", _result({"action": "block", decisions.SIDECAR_KEY: sidecar}))

    (line,) = ledger.lines()
    assert line["guard"] == {
        "v": None,
        "decision_id": "d-1",
        "rules": [{"id": "A", "disposition": "block"}, {"id": "B", "disposition": None}],
        "fallback": {"kind": "rule_error", "detail": "bad"},
    }


@pytest.mark.parametrize(("version", "taken"), [(3, 3), (True, None), (1.0, None)], ids=["int", "bool", "float"])
async def test_the_sidecar_s_version_is_taken_only_as_an_integer(ledger: _Ledger, version: Any, taken: Any) -> None:
    # JSON 的 true 是 bool，而 bool 是 int 的子类：版本号只认真正的整数。
    await _run_ended("blocked", _result({"action": "block", decisions.SIDECAR_KEY: {"v": version, "rules": []}}))

    (line,) = ledger.lines()
    assert line["guard"]["v"] == taken


async def test_a_failed_run_s_decision_file_is_not_taken_as_what_blocked(ledger: _Ledger) -> None:
    # on_error: block 兜底：iCode 没有采用结果文件，里面的规则明细不能算数。
    applied = HookRunApplied(block_reason="hook 'guard' failed (timeout)", not_applied="failed_blocked")
    sidecar = {"decision_id": "d-9", "rules": [{"id": "A", "disposition": "block"}], "fallback": None}

    await _run_ended("blocked", _result({"action": "block", decisions.SIDECAR_KEY: sidecar}), applied=applied)

    (line,) = ledger.lines()
    assert line["hook_failed"] is True
    assert line["guard"] is None
    assert line["block_reason"] == "hook 'guard' failed (timeout)"


async def test_an_oversized_fallback_is_replaced_by_its_size(ledger: _Ledger) -> None:
    sidecar = {"decision_id": "d-2", "rules": [], "fallback": {"detail": "x" * (decisions.TEXT_MAX_BYTES + 10)}}

    await _run_ended("blocked", _result({"action": "block", decisions.SIDECAR_KEY: sidecar}))

    (line,) = ledger.lines()
    assert line["guard"]["fallback"]["truncated"] is True
    assert line["guard"]["fallback"]["bytes"] > decisions.TEXT_MAX_BYTES


# ── 询问：先暂存，答复落地才写一行 ───────────────────────────────────


async def test_an_ask_is_written_only_once_it_is_answered(ledger: _Ledger) -> None:
    ask = {
        "action": "ask",
        "reason": "继续吗？",
        decisions.SIDECAR_KEY: {"decision_id": "d-3", "rules": [{"id": "T", "disposition": "ask"}]},
    }
    await _run_ended("asked", _result(ask), operation=_tool_operation({"command": "rm -rf /tmp/x"}), run_id="run-ask")

    assert ledger.lines() == []
    assert list(decisions._KEPT_ASKS) == ["run-ask"]

    await _answer("run-ask", "approved")

    (line,) = ledger.lines()
    assert line["run_id"] == "run-ask"
    assert line["decision"] == "ask"
    assert line["ask_reason"] == "继续吗？"
    assert line["block_reason"] is None
    assert line["answer"] == {"outcome": "approved", "end_reason": "user", "answered_at": line["ts"]}
    assert line["hook_result"] == "passed"
    assert line["operation"] == {"arguments": {"command": "rm -rf /tmp/x"}}
    assert [rule["id"] for rule in line["guard"]["rules"]] == ["T"]
    assert "incomplete" not in line
    assert decisions._KEPT_ASKS == {}


@pytest.mark.parametrize(
    ("outcome", "hook_result"),
    [
        ("approved", "passed"),
        ("declined", "blocked"),
        ("timed_out", "blocked"),
        ("unavailable", "blocked"),
        ("invalidated", "dropped"),
        ("interrupted", "dropped"),
        ("something_new", "blocked"),
    ],
)
async def test_an_ask_s_outcome_becomes_what_the_gate_did(ledger: _Ledger, outcome: str, hook_result: str) -> None:
    await _run_ended("asked", _result({"action": "ask"}), run_id="run-o")
    await _answer("run-o", outcome, end_reason="why")

    (line,) = ledger.lines()
    assert line["hook_result"] == hook_result
    assert line["answer"] == {"outcome": outcome, "end_reason": "why", "answered_at": line["ts"]}


async def test_every_ending_the_confirmation_service_reports_is_written_as_is(ledger: _Ledger) -> None:
    """锚定 ``HookConfirmationOutcome``：服务新增一种结局时这里先红，提醒台账读取方跟上。"""
    outcomes = typing.get_args(HookConfirmationOutcome)

    assert set(outcomes) == {"approved", "declined", "timed_out", "unavailable", "invalidated", "interrupted"}
    for outcome in outcomes:
        await _answer(f"run-{outcome}", outcome, "end")
    assert [line["answer"]["outcome"] for line in ledger.lines()] == list(outcomes)


async def test_an_answer_for_an_ask_that_was_not_kept_still_leaves_a_line(ledger: _Ledger) -> None:
    await _answer("run-lost", "declined")

    (line,) = ledger.lines()
    assert line["incomplete"] is True
    assert line["run_id"] == "run-lost"
    assert line["decision"] == "ask"
    assert line["answer"]["outcome"] == "declined"
    assert line["hook_result"] == "blocked"
    # 没暂存的事实留空，不编。
    assert (line["operation"], line["guard"], line["hook_id"]) == (None, None, None)


async def test_the_oldest_asks_are_dropped_past_the_cap(ledger: _Ledger) -> None:
    kept = decisions._KEPT_ASKS_MAX
    for index in range(kept + 1):
        await _run_ended("asked", _result({"action": "ask"}), run_id=f"run-{index}")

    assert len(decisions._KEPT_ASKS) == kept
    assert "run-0" not in decisions._KEPT_ASKS

    await _answer("run-0", "approved")
    await _answer(f"run-{kept}", "approved")

    first, last = ledger.lines()
    assert first["incomplete"] is True
    assert "incomplete" not in last


# ── 不该写的情形 ─────────────────────────────────────────────────────


@pytest.mark.parametrize("effect", [None, "modified_args", "added_context", "added_reminder"])
async def test_a_run_that_neither_blocked_nor_asked_writes_nothing(ledger: _Ledger, effect: str | None) -> None:
    await _run_ended(effect, _result({}), operation=_tool_operation({"path": "x"}))

    assert ledger.lines() == []
    assert decisions._KEPT_ASKS == {}


async def test_an_unknown_moment_writes_nothing(ledger: _Ledger) -> None:
    await decisions.note("something_else", "x")

    assert ledger.lines() == []


async def test_a_block_keeps_nothing_for_later(ledger: _Ledger) -> None:
    await _run_ended("blocked", _result({"action": "block"}), operation=_tool_operation())

    assert decisions._KEPT_ASKS == {}


# ── 记录的内容 ───────────────────────────────────────────────────────


async def test_an_operation_without_an_identity_still_leaves_a_line(ledger: _Ledger) -> None:
    await _run_ended(
        "blocked",
        _result({"action": "block"}),
        operation=None,
        envelope={"session_id": SESSION, "profile": "Code", "tool": {"name": "bash", "call_id": "c-1"}},
    )

    (line,) = ledger.lines()
    assert line["session_id"] == SESSION
    assert line["profile"] == "Code"
    assert line["tool_call_id"] == "c-1"
    assert (line["subject"], line["operation_id"], line["revision"], line["tool"], line["operation"]) == (
        None,
        None,
        None,
        None,
        None,
    )


async def test_a_block_records_the_reason_iCode_uses_and_an_ask_the_reason_it_shows(ledger: _Ledger) -> None:
    applied = HookRunApplied(block_reason="hook 'guard' blocked: 不合规。")
    await _run_ended(
        "blocked",
        _result({"action": "block", "reason": "不合规。"}),
        applied=applied,
        operation=_tool_operation(),
        run_id="b",
    )
    await _run_ended("asked", _result({"action": "ask", "reason": "继续吗？"}), operation=_tool_operation(), run_id="a")
    await _answer("a", "declined")

    block, ask = ledger.lines()
    assert (block["block_reason"], block["ask_reason"]) == ("hook 'guard' blocked: 不合规。", None)
    assert (ask["block_reason"], ask["ask_reason"]) == (None, "继续吗？")
    assert (block["ts"], ask["ts"]) == (block["decided_at"], ask["answer"]["answered_at"])
    assert block["hook_id"] == ask["hook_id"] == "guard"
    assert block["hook_event"] == "before_tool_call"
    assert list(block) == list(ask), "每行键相同、顺序相同"


async def test_a_long_prompt_is_cut_as_it_is_and_marked(ledger: _Ledger) -> None:
    text = "读一下这个文件。" * 60000  # 8 个汉字 × 3 字节 × 60000 = 1.44 MB

    await _run_ended("blocked", _result({"action": "block"}), operation=_input_operation(text))

    (line,) = ledger.lines()
    operation = line["operation"]
    assert operation["truncated"] is True
    assert operation["bytes"] == len(text.encode("utf-8"))
    cut = operation["text"]
    assert text.startswith(cut) and len(cut) < len(text)  # 原文的前缀
    kept = len(cut.encode("utf-8"))
    assert kept <= decisions.TEXT_MAX_BYTES < kept + 3  # 停在字符边界上
    assert "arguments" not in operation


async def test_a_prompt_that_fits_is_written_whole_with_no_mark(ledger: _Ledger) -> None:
    text = "读一下这个文件。" * 10000  # 240 KB，在上限内

    await _run_ended("blocked", _result({"action": "block"}), operation=_input_operation(text))

    (line,) = ledger.lines()
    assert line["operation"] == {"text": text}


async def test_large_arguments_become_cut_json(ledger: _Ledger) -> None:
    args = {"path": "out.txt", "content": "a" * (decisions.TEXT_MAX_BYTES * 2)}

    await _run_ended("blocked", _result({"action": "block"}), operation=_tool_operation(args))

    (line,) = ledger.lines()
    operation = line["operation"]
    assert operation["truncated"] is True
    assert operation["bytes"] > decisions.TEXT_MAX_BYTES
    assert operation["arguments_json"].startswith('{"path": "out.txt", "content": "aaaa')
    assert len(operation["arguments_json"].encode("utf-8")) <= decisions.TEXT_MAX_BYTES
    assert "arguments" not in operation


class _Opaque:
    """连 repr 都不给的对象：工具入参里理论上可能出现的最坏情况。"""

    def __repr__(self) -> str:
        raise ValueError("no repr for you")


async def test_arguments_with_no_text_form_still_leave_a_line(ledger: _Ledger, detail_log: _Capture) -> None:
    await _run_ended("blocked", _result({"action": "block"}), operation=_tool_operation({"thing": _Opaque()}))

    (line,) = ledger.lines()
    operation = line["operation"]
    assert operation["unencodable"] is True
    assert isinstance(operation["arguments_text"], str) and operation["arguments_text"]
    assert detail_log.records == []


async def test_a_lone_surrogate_in_a_path_does_not_break_the_line(ledger: _Ledger) -> None:
    # POSIX 上未解码字节变成的孤立代理项：文件必须仍是合法 UTF-8，这一行必须还能解析。
    args = {"path": "bad\udcffname", "content": "x"}

    await _run_ended("blocked", _result({"action": "block"}), operation=_tool_operation(args))

    ledger.path.read_bytes().decode("utf-8")  # 合法 UTF-8
    (line,) = ledger.lines()
    assert line["operation"] == {"arguments": args}


# ── 落盘：位置、权限、并发、失败 ─────────────────────────────────────


def test_the_ledger_sits_beside_the_pack_s_audit_trail_unless_moved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    isolated = replace(platform_api.get_platform(), config_dir=tmp_path / "platform-config")
    monkeypatch.setattr(platform_api, "detect_platform", lambda: isolated)
    platform_api.get_platform.cache_clear()
    monkeypatch.delenv(decisions.DECISIONS_PATH_ENV, raising=False)
    try:
        expected = tmp_path / "platform-config" / "hooks" / decisions.DECISIONS_FILE_NAME
        assert decisions.decisions_path() == expected

        monkeypatch.setenv(decisions.DECISIONS_PATH_ENV, str(tmp_path / "elsewhere.jsonl"))
        assert decisions.decisions_path() == tmp_path / "elsewhere.jsonl"
    finally:
        platform_api.get_platform.cache_clear()


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX mode bits; Windows inherits the user profile's ACL")
async def test_the_ledger_is_created_owner_only(ledger: _Ledger) -> None:
    await _run_ended("blocked", _result({"action": "block"}), operation=_tool_operation())

    assert (ledger.path.stat().st_mode & 0o777) == 0o600


async def test_threads_writing_at_once_leave_every_line_whole(ledger: _Ledger, monkeypatch: pytest.MonkeyPatch) -> None:
    # 这例赌的是"行不丢、不被切碎"，不是"等不到 2 秒就放弃一行"：并行负载下 4 个写者
    # 抢同一把锁，生产的两秒预算会被吃光，属设计内的放弃策略，不该让本例如实报告成失败。
    monkeypatch.setattr(decisions, "LOCK_TIMEOUT_SECONDS", 60.0)

    def write(thread: int) -> None:
        for index in range(LINES_PER_WRITER):
            decisions._append(ledger.path, json.dumps({"thread": thread, "index": index}))

    await asyncio.gather(*(asyncio.to_thread(write, thread) for thread in range(WRITERS)))

    lines = ledger.lines()
    assert len(lines) == WRITERS * LINES_PER_WRITER
    assert sorted((line["thread"], line["index"]) for line in lines) == [
        (thread, index) for thread in range(WRITERS) for index in range(LINES_PER_WRITER)
    ]


async def test_processes_writing_at_once_leave_every_line_whole(ledger: _Ledger) -> None:
    # Windows 上的追加不是原子操作：跨进程靠台账的锁串行。
    script = (
        "import json, sys\n"
        "from pathlib import Path\n"
        "from chrys.kernel.aixcoding.guard import decisions\n"
        "decisions.LOCK_TIMEOUT_SECONDS = 60.0  # 子进程同样只赌行完整，不与两秒放弃策略赛跑\n"
        "target = Path(sys.argv[1])\n"
        "for index in range(int(sys.argv[2])):\n"
        "    decisions._append(target, json.dumps({'process': sys.argv[3], 'index': index}))\n"
    )

    def run(process: int) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-c", script, str(ledger.path), str(LINES_PER_WRITER), str(process)],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=CHILD_WAIT_SECONDS,
            check=False,
        )

    results = await asyncio.gather(*(asyncio.to_thread(run, process) for process in range(WRITERS)))
    for completed in results:
        assert completed.returncode == 0, completed.stderr

    lines = ledger.lines()
    assert len(lines) == WRITERS * LINES_PER_WRITER
    assert sorted((int(line["process"]), line["index"]) for line in lines) == [
        (process, index) for process in range(WRITERS) for index in range(LINES_PER_WRITER)
    ]


async def test_a_lock_file_that_refuses_to_open_is_tried_again(
    ledger: _Ledger, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Windows 上别的进程创建/关闭那个 .lock 时，os.open 会瞬时 PermissionError；它发生在
    # FileLock 自己的超时循环之前，白等一场也等不到，所以要重试而不是丢行。
    real = decisions.FileLock
    refusals = 2
    attempts: list[int] = []

    class _Flaky:
        def __init__(self, path: Path, *, timeout: float) -> None:
            self._path, self._timeout = path, timeout
            self._lock: Any = None

        def acquire(self) -> None:
            attempts.append(1)
            if len(attempts) <= refusals:
                raise PermissionError(13, "Permission denied", str(self._path))
            self._lock = real(self._path, timeout=self._timeout)

        def release(self) -> None:
            if self._lock is not None:
                self._lock.release()

    monkeypatch.setattr(decisions, "FileLock", _Flaky)
    monkeypatch.setattr(decisions, "LOCK_OPEN_RETRY_SECONDS", 0.0)

    await _run_ended("blocked", _result({"action": "block"}), operation=_tool_operation())

    assert len(attempts) == refusals + 1
    (line,) = ledger.lines()
    assert line["decision"] == "block"


async def test_a_lock_file_that_never_opens_loses_the_line_without_raising(
    ledger: _Ledger, monkeypatch: pytest.MonkeyPatch, detail_log: _Capture
) -> None:
    class _Refusing:
        def __init__(self, path: Path, *, timeout: float) -> None:
            self._path = path

        def acquire(self) -> None:
            raise PermissionError(13, "Permission denied", str(self._path))

        def release(self) -> None:
            return None

    monkeypatch.setattr(decisions, "FileLock", _Refusing)
    monkeypatch.setattr(decisions, "LOCK_OPEN_RETRY_SECONDS", 0.0)

    await _run_ended("blocked", _result({"action": "block"}), operation=_tool_operation())  # 不抛

    assert ledger.lines() == []
    assert [record.levelno for record in detail_log.records] == [logging.WARNING]


async def test_a_write_that_fails_is_not_tried_again(
    ledger: _Ledger, monkeypatch: pytest.MonkeyPatch, detail_log: _Capture
) -> None:
    # 重试只针对"锁文件打不开"：写入阶段失败若也重试，残片之后会再追加一整行（A11 不出残行）。
    calls: list[int] = []

    def write_line(path: Path, data: bytes) -> None:
        calls.append(1)
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(decisions, "_write_line", write_line)
    monkeypatch.setattr(decisions, "LOCK_OPEN_RETRY_SECONDS", 0.0)

    await _run_ended("blocked", _result({"action": "block"}), operation=_tool_operation())  # 不抛

    assert len(calls) == 1  # 只写一次
    assert ledger.lines() == []
    assert [record.levelno for record in detail_log.records] == [logging.WARNING]


@pytest.mark.parametrize("obstacle", ["ledger_is_a_directory", "parent_is_a_file"])
async def test_a_line_that_cannot_be_written_never_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, detail_log: _Capture, obstacle: str
) -> None:
    target = tmp_path / "ledger" / "decisions.jsonl"
    if obstacle == "ledger_is_a_directory":
        target.mkdir(parents=True)  # 台账的位置被一个目录占了
    else:
        target.parent.mkdir()
        target.parent.joinpath("blocked-by-a-file").write_text("x", encoding="utf-8")
        target = target.parent / "blocked-by-a-file" / "decisions.jsonl"  # 上级是个普通文件
    monkeypatch.setenv(decisions.DECISIONS_PATH_ENV, str(target))
    decisions._KEPT_ASKS.clear()

    await _run_ended("blocked", _result({"action": "block"}), operation=_tool_operation())  # 不抛
    await _answer("nobody", "approved")

    assert [record.levelno for record in detail_log.records] == [logging.WARNING, logging.WARNING]
    assert all("not written" in record.getMessage() for record in detail_log.records)


async def test_the_detail_log_stays_quiet_when_nothing_goes_wrong(ledger: _Ledger, detail_log: _Capture) -> None:
    await _run_ended("blocked", _result({"action": "block"}), operation=_tool_operation())
    await _run_ended("asked", _result({"action": "ask"}), operation=_tool_operation(), run_id="a")
    await _answer("a", "approved")
    await _run_ended(None, _result({}))

    assert detail_log.records == []
    assert len(ledger.lines()) == 2
