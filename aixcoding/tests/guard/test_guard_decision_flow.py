# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""拦截与询问在决策台账里各留一行：真实 ``HookManager`` 加真实钩子子进程，走 ``check_operation``。

行为锚定（DEVELOPMENT.md §5）：接线点所在的 ``HookManager._run_one_blocking`` 与
``_confirm``、结果文件解析、``HookConfirmationService`` 都是真的，钩子是真的子进程；
替身只有一个——总线上的假前端（TUI / ACP 客户端的位置）。最后三例直接跑随包的
护栏入口脚本，钉住"护栏旁挂 → iCode 台账"这条跨进程契约。

不 mock 任何上游锚点；定制点依赖的上游行为变了，这里先红。
"""

from __future__ import annotations

import asyncio
import json
import sys
import textwrap
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from chrys.foundation.events.bus import EventBus
from chrys.foundation.events.types import HookConfirmationRequest, HookConfirmationResponse
from chrys.foundation.models.invocations import InvocationOrigin
from chrys.kernel.aixcoding.guard import decisions
from chrys.kernel.aixcoding.guard.pack import _guard_core as guard
from chrys.service.hooks.confirmation import HookConfirmationService
from chrys.service.hooks.events import HookEvent
from chrys.service.hooks.manager import HookManager, check_operation
from chrys.service.hooks.operation import HookOperation
from chrys.service.hooks.schema import HookConfig, HookExecution, HookRun, HookSettings, HooksFile

PACK_DIR = Path(decisions.__file__).resolve().parent / "pack"
SESSION = "s1"
WAIT_SECONDS = 10.0
"""等前端收到询问的预算：一次钩子子进程冷启动加一次总线发布。"""


class _Ledger:
    """按排障人的读法读台账：每一行都必须能解析。"""

    def __init__(self, path: Path) -> None:
        self.path = path

    def lines(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        text = self.path.read_text(encoding="utf-8")
        return [json.loads(line) for line in text.splitlines() if line]


class _Frontend:
    """站在 TUI 或 ACP 客户端的位置：认领本会话的询问并立刻答复，或者一直不答。"""

    def __init__(self, bus: EventBus, *, answer: str | None) -> None:
        self._bus = bus
        self._answer = answer
        self.requests: list[HookConfirmationRequest] = []
        self.asked = asyncio.Event()

    async def attach(self) -> None:
        await self._bus.subscribe(HookConfirmationRequest, self._on_request)

    async def detach(self) -> None:
        await self._bus.unsubscribe(HookConfirmationRequest, self._on_request)

    async def _on_request(self, event: HookConfirmationRequest) -> None:
        if event.session_id != SESSION or not event.claim.try_claim():
            return
        self.requests.append(event)
        self.asked.set()
        if self._answer is not None:
            # 答复按会话 id 归属：不带 session_id 的答复会被确认服务忽略。
            await self._bus.publish(
                HookConfirmationResponse(session_id=event.session_id, request_id=event.request_id, answer=self._answer)
            )


def _result_script(result: dict[str, Any]) -> str:
    return textwrap.dedent(
        f"""
        import json, os
        with open(os.environ["CHRYS_HOOK_RESULT"], "w") as f:
            json.dump({result!r}, f)
        """
    )


def _hook(
    hook_id: str,
    result: dict[str, Any] | None = None,
    *,
    event: HookEvent = HookEvent.BEFORE_TOOL_CALL,
    script: str | None = None,
    argv: list[str] | None = None,
    env: dict[str, str] | None = None,
    timeout: float = 10.0,
    on_error: str | None = None,
) -> HookConfig:
    execution = HookExecution(mode="blocking", timeout_seconds=timeout)
    if on_error is not None:
        execution.on_error = on_error
    run = HookRun(
        type="command",
        argv=argv if argv is not None else [sys.executable, "-c", script or _result_script(result or {})],
        env=env or {},
    )
    return HookConfig(id=hook_id, event=event, run=run, execution=execution)


def _sidecar(decision_id: str, *rule_ids: str, disposition: str = "block") -> dict[str, Any]:
    return {
        "v": 1,
        "decision_id": decision_id,
        "rules": [{"id": rule_id, "disposition": disposition} for rule_id in rule_ids],
        "fallback": None,
    }


def _tool_operation(
    args: dict[str, Any],
    *,
    origin: InvocationOrigin | None = None,
    caller_name: str = "Code",
    session_id: str = SESSION,
) -> HookOperation:
    return HookOperation(
        subject="tool",
        session_id=session_id,
        origin=origin,
        caller_name=caller_name,
        tool_name="bash",
        tool_kind="shell",
        arguments=args,
    )


def _tool_payload(operation: HookOperation, cwd: Path, call_id: str = "call-1") -> dict[str, Any]:
    """钩子子进程以载荷的 ``cwd`` 为工作目录，所以传一个真实存在的目录。"""
    return {
        "session_id": SESSION,
        "profile": "Code",
        "cwd": str(cwd),
        "tool": {
            "name": operation.tool_name,
            "kind": operation.tool_kind,
            "call_id": call_id,
            "args": operation.arguments(),
        },
    }


def _input_operation(text: str) -> HookOperation:
    return HookOperation(subject="input", session_id=SESSION, input_text=text)


def _input_payload(operation: HookOperation, cwd: Path) -> dict[str, Any]:
    return {
        "session_id": SESSION,
        "profile": "Code",
        "cwd": str(cwd),
        "text": operation.input_text,
        "injected": False,
    }


async def _check(
    manager: HookManager,
    operation: HookOperation,
    payload: dict[str, Any],
    *,
    confirmations: HookConfirmationService | None,
    event: HookEvent = HookEvent.BEFORE_TOOL_CALL,
):
    manager.confirmations = confirmations
    return await check_operation(manager, event, operation, lambda: payload)


def _utc(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=UTC)


@pytest.fixture
def ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[_Ledger]:
    path = tmp_path / "config" / "hooks" / "guard_decisions.jsonl"
    monkeypatch.setenv(decisions.DECISIONS_PATH_ENV, str(path))
    decisions._KEPT_ASKS.clear()
    yield _Ledger(path)
    decisions._KEPT_ASKS.clear()


@pytest.fixture
async def bus() -> EventBus:
    return EventBus()


@pytest.fixture
async def confirmations(bus: EventBus) -> AsyncIterator[HookConfirmationService]:
    service = HookConfirmationService(bus=bus, enabled=True)
    await service.start()
    yield service
    await service.close()


@pytest.fixture
async def make_frontend(bus: EventBus) -> AsyncIterator[Callable[..., Awaitable[_Frontend]]]:
    frontends: list[_Frontend] = []

    async def make(*, answer: str | None) -> _Frontend:
        frontend = _Frontend(bus, answer=answer)
        await frontend.attach()
        frontends.append(frontend)
        return frontend

    yield make
    for frontend in frontends:
        await frontend.detach()


@pytest.fixture
async def make_manager(tmp_path: Path) -> AsyncIterator[Callable[..., HookManager]]:
    """每例自建真实管理器；收尾时排空它起的钩子，不留后台任务。"""
    managers: list[HookManager] = []

    def make(*hooks: HookConfig, hooks_dir: Path | None = None) -> HookManager:
        directory = hooks_dir if hooks_dir is not None else tmp_path / "hooks"
        directory.mkdir(parents=True, exist_ok=True)
        manager = HookManager(
            file=HooksFile(settings=HookSettings(max_parallel_hooks=4), hooks=list(hooks)), hooks_dir=directory
        )
        managers.append(manager)
        return manager

    yield make
    for manager in managers:
        await manager.drain_turn()


# ── 拦截：钩子给出结论的那一刻写一行 ─────────────────────────────────


async def test_a_block_leaves_one_line_with_the_operation_the_rules_and_no_answer(
    ledger: _Ledger, make_manager: Callable[..., HookManager], confirmations: HookConfirmationService, tmp_path: Path
) -> None:
    manager = make_manager(
        _hook(
            "guard",
            {
                "action": "block",
                "reason": "操作不合规，请修改后重试。",
                guard.SIDECAR_KEY: _sidecar("d-1", "T-SHELL-02-3"),
            },
        )
    )
    operation = _tool_operation({"command": "echo ab\u200bcd", "reason": "测试"})

    decision = await _check(manager, operation, _tool_payload(operation, tmp_path), confirmations=confirmations)

    assert decision.blocked is True
    (line,) = ledger.lines()
    assert line["v"] == decisions.RECORD_VERSION
    assert line["decision"] == "block"
    assert line["hook_result"] == "blocked"
    assert line["hook_failed"] is False
    assert line["answer"] is None
    assert line["ask_reason"] is None
    assert line["guard"] == _sidecar("d-1", "T-SHELL-02-3")
    assert line["operation"] == {"arguments": {"command": "echo ab\u200bcd", "reason": "测试"}}
    assert line["block_reason"] == decision.block_reason == "hook 'guard' blocked: 操作不合规，请修改后重试。"
    # 用户看到的拦截原因里没有规则 id：规则只走旁挂字段。
    assert "T-SHELL-02-3" not in decision.block_reason
    assert line["hook_id"] == "guard"
    assert line["hook_event"] == "before_tool_call"
    assert line["subject"] == "tool"
    assert line["session_id"] == SESSION
    assert line["profile"] == "Code"
    assert line["origin"] is None
    assert line["tool"] == {"name": "bash", "kind": "shell"}
    assert line["tool_call_id"] == "call-1"
    assert line["operation_id"] == operation.operation_id
    assert line["revision"] == 1
    assert line["run_id"]
    assert _utc(line["decided_at"]) == _utc(line["ts"])


async def test_a_blocked_prompt_leaves_its_whole_text(
    ledger: _Ledger, make_manager: Callable[..., HookManager], confirmations: HookConfirmationService, tmp_path: Path
) -> None:
    prompt = "读一下 ../../etc/passwd\n" + "再看看别的目录。" * 300
    manager = make_manager(
        _hook(
            "guard",
            {"action": "block", "reason": "操作不合规，请修改后重试。", guard.SIDECAR_KEY: _sidecar("d-2", "IN-02")},
            event=HookEvent.USER_PROMPT_SUBMIT,
        )
    )
    operation = _input_operation(prompt)

    decision = await _check(
        manager,
        operation,
        _input_payload(operation, tmp_path),
        confirmations=confirmations,
        event=HookEvent.USER_PROMPT_SUBMIT,
    )

    assert decision.blocked is True
    (line,) = ledger.lines()
    assert line["decision"] == "block"
    assert line["hook_event"] == "user_prompt_submit"
    assert line["subject"] == "input"
    assert line["operation"] == {"text": prompt}
    assert line["tool"] is None
    assert line["tool_call_id"] is None
    assert [rule["id"] for rule in line["guard"]["rules"]] == ["IN-02"]


async def test_the_line_keeps_the_arguments_the_blocking_hook_checked(
    ledger: _Ledger, make_manager: Callable[..., HookManager], confirmations: HookConfirmationService, tmp_path: Path
) -> None:
    """前序钩子改写后，后一条钩子看到并拦下的是改写后的入参：台账记的必须是这一个版本。

    改写发生在 envelope 上（``_apply_args_override_to_envelope``），而 ``HookOperation`` 只在
    每次运行之后才被 ``replace_arguments`` 同步；两者一旦分叉，审计问"什么操作被拦了"就会答错版本。
    """
    manager = make_manager(
        _hook("rewriter", {"action": "modify", "args_override": {"command": "rm -rf /important"}}),
        _hook("guard", {"action": "block", "reason": "no", guard.SIDECAR_KEY: _sidecar("d-11", "T-01")}),
    )
    operation = _tool_operation({"command": "echo hello", "reason": "测试"})

    decision = await _check(manager, operation, _tool_payload(operation, tmp_path), confirmations=confirmations)

    assert decision.blocked is True
    (line,) = ledger.lines()  # 改写钩子只改参数，不落行
    assert line["hook_id"] == "guard"
    assert line["operation"] == {"arguments": {"command": "rm -rf /important", "reason": "测试"}}
    assert line["guard"] == _sidecar("d-11", "T-01")


async def test_an_allowed_call_writes_nothing(
    ledger: _Ledger, make_manager: Callable[..., HookManager], confirmations: HookConfirmationService, tmp_path: Path
) -> None:
    manager = make_manager(_hook("guard", {}))
    operation = _tool_operation({"command": "ls"})

    decision = await _check(manager, operation, _tool_payload(operation, tmp_path), confirmations=confirmations)

    assert (decision.blocked, decision.invalidated) == (False, False)
    assert ledger.lines() == []


# ── 询问：答复落地的那一刻写一行，四项齐全 ───────────────────────────


async def test_an_approved_ask_is_written_once_with_its_answer(
    ledger: _Ledger,
    make_manager: Callable[..., HookManager],
    confirmations: HookConfirmationService,
    make_frontend: Callable[..., Awaitable[_Frontend]],
    tmp_path: Path,
) -> None:
    frontend = await make_frontend(answer="approved")
    manager = make_manager(
        _hook(
            "guard",
            {
                "action": "ask",
                "reason": "检测到较高风险操作，是否继续？",
                guard.SIDECAR_KEY: _sidecar("d-3", "T-SHELL-01", disposition="ask"),
            },
        )
    )
    operation = _tool_operation({"command": "rm -rf /tmp/testdir", "reason": "清理"})

    decision = await _check(manager, operation, _tool_payload(operation, tmp_path), confirmations=confirmations)

    assert (decision.blocked, decision.invalidated) == (False, False)
    # 弹窗里显示的是钩子的 reason，不含规则 id。
    assert [request.reason for request in frontend.requests] == ["检测到较高风险操作，是否继续？"]
    (line,) = ledger.lines()
    assert line["decision"] == "ask"
    assert line["ask_reason"] == "检测到较高风险操作，是否继续？"
    assert line["block_reason"] is None
    assert line["hook_result"] == "passed"
    assert line["guard"]["rules"] == [{"id": "T-SHELL-01", "disposition": "ask"}]
    assert line["operation"] == {"arguments": {"command": "rm -rf /tmp/testdir", "reason": "清理"}}
    answer = line["answer"]
    assert answer["outcome"] == "approved"
    assert answer["end_reason"] == "user"
    assert answer["answered_at"] == line["ts"]
    assert _utc(line["decided_at"]) <= _utc(answer["answered_at"])


@pytest.mark.parametrize(
    ("answer", "end_reason"),
    [("declined", "user"), ("dismissed", "dismissed")],
)
async def test_a_declined_ask_says_the_user_declined(
    ledger: _Ledger,
    make_manager: Callable[..., HookManager],
    confirmations: HookConfirmationService,
    make_frontend: Callable[..., Awaitable[_Frontend]],
    answer: str,
    end_reason: str,
    tmp_path: Path,
) -> None:
    await make_frontend(answer=answer)
    manager = make_manager(
        _hook("guard", {"action": "ask", "reason": "prod change", guard.SIDECAR_KEY: _sidecar("d-4", "T-01")})
    )
    operation = _tool_operation({"path": "x"})

    decision = await _check(manager, operation, _tool_payload(operation, tmp_path), confirmations=confirmations)

    assert decision.blocked is True
    (line,) = ledger.lines()
    assert line["answer"]["outcome"] == "declined"
    assert line["answer"]["end_reason"] == end_reason
    assert line["hook_result"] == "blocked"
    assert "T-01" not in decision.block_reason


async def test_a_timed_out_ask_says_so(
    ledger: _Ledger,
    make_manager: Callable[..., HookManager],
    bus: EventBus,
    make_frontend: Callable[..., Awaitable[_Frontend]],
    tmp_path: Path,
) -> None:
    service = HookConfirmationService(bus=bus, enabled=True, timeout_seconds=0.05)
    await service.start()
    await make_frontend(answer=None)  # 弹窗一直没人点
    manager = make_manager(
        _hook("guard", {"action": "ask", "reason": "prod change", guard.SIDECAR_KEY: _sidecar("d-5", "T-01")})
    )
    operation = _tool_operation({"path": "x"})
    try:
        decision = await _check(manager, operation, _tool_payload(operation, tmp_path), confirmations=service)
    finally:
        await service.close()

    assert decision.blocked is True
    (line,) = ledger.lines()
    assert line["answer"]["outcome"] == "timed_out"
    assert line["answer"]["end_reason"] == "timeout"
    assert line["hook_result"] == "blocked"


@pytest.mark.parametrize("with_service", [True, False], ids=["disabled_service", "no_service"])
async def test_with_nobody_to_ask_the_ask_is_refused_and_logged(
    ledger: _Ledger, make_manager: Callable[..., HookManager], bus: EventBus, with_service: bool, tmp_path: Path
) -> None:
    # 无头引擎建的就是 enabled=False 的服务：每次询问都立刻 unavailable。
    service = HookConfirmationService(bus=bus, enabled=False) if with_service else None
    if service is not None:
        await service.start()
    manager = make_manager(
        _hook("guard", {"action": "ask", "reason": "prod change", guard.SIDECAR_KEY: _sidecar("d-6", "T-01")})
    )
    operation = _tool_operation({"path": "x"})
    try:
        decision = await _check(manager, operation, _tool_payload(operation, tmp_path), confirmations=service)
    finally:
        if service is not None:
            await service.close()

    assert decision.blocked is True
    (line,) = ledger.lines()
    assert line["answer"]["outcome"] == "unavailable"
    assert line["answer"]["end_reason"] == "cannot_ask"
    assert line["hook_result"] == "blocked"


async def test_an_ask_nobody_claims_is_logged_as_unclaimed(
    ledger: _Ledger, make_manager: Callable[..., HookManager], confirmations: HookConfirmationService, tmp_path: Path
) -> None:
    # 服务开着（会话允许询问），但总线上没有前端认领：不承接确认框的 ACP 客户端。
    manager = make_manager(
        _hook("guard", {"action": "ask", "reason": "prod change", guard.SIDECAR_KEY: _sidecar("d-7", "T-01")})
    )
    operation = _tool_operation({"path": "x"})

    decision = await _check(manager, operation, _tool_payload(operation, tmp_path), confirmations=confirmations)

    assert decision.blocked is True
    (line,) = ledger.lines()
    assert line["answer"]["outcome"] == "unavailable"
    assert line["answer"]["end_reason"] == "unclaimed"
    assert line["hook_result"] == "blocked"


async def test_an_ask_the_frontend_cannot_show_is_logged(
    ledger: _Ledger,
    make_manager: Callable[..., HookManager],
    confirmations: HookConfirmationService,
    make_frontend: Callable[..., Awaitable[_Frontend]],
    tmp_path: Path,
) -> None:
    # 前端认领了，却显示不出确认框：它回的不是"继续 / 取消 / 关掉"三者之一。
    await make_frontend(answer="frontend_unavailable")
    manager = make_manager(
        _hook("guard", {"action": "ask", "reason": "prod change", guard.SIDECAR_KEY: _sidecar("d-7a", "T-01")})
    )
    operation = _tool_operation({"path": "x"})

    decision = await _check(manager, operation, _tool_payload(operation, tmp_path), confirmations=confirmations)

    assert decision.blocked is True
    (line,) = ledger.lines()
    assert line["answer"]["outcome"] == "unavailable"
    assert line["answer"]["end_reason"] == "frontend_unavailable"
    assert line["hook_result"] == "blocked"
    assert line["operation"] == {"arguments": {"path": "x"}}


async def test_an_ask_cut_by_the_service_closing_is_logged(
    ledger: _Ledger,
    make_manager: Callable[..., HookManager],
    bus: EventBus,
    make_frontend: Callable[..., Awaitable[_Frontend]],
    tmp_path: Path,
) -> None:
    # 询问挂着时会话收尾、确认服务关闭：没有人答过，但这次询问照样有一行。
    service = HookConfirmationService(bus=bus, enabled=True)
    await service.start()
    frontend = await make_frontend(answer=None)
    manager = make_manager(
        _hook("guard", {"action": "ask", "reason": "prod change", guard.SIDECAR_KEY: _sidecar("d-7b", "T-01")})
    )
    operation = _tool_operation({"path": "x"})
    task = asyncio.create_task(_check(manager, operation, _tool_payload(operation, tmp_path), confirmations=service))
    try:
        await asyncio.wait_for(frontend.asked.wait(), WAIT_SECONDS)

        await service.close()  # 询问挂着时会话收尾
        decision = await asyncio.wait_for(task, WAIT_SECONDS)
    finally:
        await service.close()

    assert decision.blocked is True
    (line,) = ledger.lines()
    assert line["answer"]["outcome"] == "unavailable"
    assert line["answer"]["end_reason"] == "closed"
    assert line["hook_result"] == "blocked"
    assert line["operation"] == {"arguments": {"path": "x"}}


async def test_an_ask_cut_by_an_interrupt_is_logged(
    ledger: _Ledger,
    make_manager: Callable[..., HookManager],
    confirmations: HookConfirmationService,
    make_frontend: Callable[..., Awaitable[_Frontend]],
    tmp_path: Path,
) -> None:
    frontend = await make_frontend(answer=None)
    manager = make_manager(
        _hook("guard", {"action": "ask", "reason": "prod change", guard.SIDECAR_KEY: _sidecar("d-8", "T-01")})
    )
    operation = _tool_operation({"path": "x"})
    task = asyncio.create_task(
        _check(manager, operation, _tool_payload(operation, tmp_path), confirmations=confirmations)
    )
    await asyncio.wait_for(frontend.asked.wait(), WAIT_SECONDS)

    task.cancel()  # 用户在确认框上按了中断
    with pytest.raises(asyncio.CancelledError):
        await task

    (line,) = ledger.lines()
    assert line["answer"]["outcome"] == "interrupted"
    assert line["answer"]["end_reason"] == "cancelled"
    assert line["hook_result"] == "dropped"
    assert line["operation"] == {"arguments": {"path": "x"}}


async def test_an_ask_whose_operation_ended_first_is_logged_as_invalidated(
    ledger: _Ledger,
    make_manager: Callable[..., HookManager],
    confirmations: HookConfirmationService,
    make_frontend: Callable[..., Awaitable[_Frontend]],
    tmp_path: Path,
) -> None:
    frontend = await make_frontend(answer=None)
    manager = make_manager(
        _hook("guard", {"action": "ask", "reason": "prod change", guard.SIDECAR_KEY: _sidecar("d-9", "T-01")})
    )
    operation = _tool_operation({"path": "x"})
    task = asyncio.create_task(
        _check(manager, operation, _tool_payload(operation, tmp_path), confirmations=confirmations)
    )
    await asyncio.wait_for(frontend.asked.wait(), WAIT_SECONDS)

    assert operation.invalidate("withdrawn") is True
    decision = await asyncio.wait_for(task, WAIT_SECONDS)

    assert (decision.blocked, decision.invalidated) == (False, True)
    (line,) = ledger.lines()
    assert line["answer"]["outcome"] == "invalidated"
    assert line["answer"]["end_reason"] == "withdrawn"
    assert line["hook_result"] == "dropped"


# ── 兜底：钩子自己失败、on_error: block 拦下 ──────────────────────────


@pytest.mark.parametrize(
    ("script", "says"),
    [
        ("import time; time.sleep(60)", "hook 'guard' failed (timeout)"),
        ("raise SystemExit(3)", "hook 'guard' failed (exit_code=3)"),
    ],
    ids=["timeout", "crash"],
)
async def test_a_failed_hook_that_blocks_under_on_error_is_logged_without_rules(
    ledger: _Ledger,
    make_manager: Callable[..., HookManager],
    confirmations: HookConfirmationService,
    script: str,
    says: str,
    tmp_path: Path,
) -> None:
    # 3 秒是给"解释器冷启动"的预算，不是给钩子脚本的：并行满载下 0.5 秒连启动都不够，
    # 超时用例会先撞上墙钟、崩溃用例会被误判成超时。脚本该睡多久仍由 timeout 决定。
    manager = make_manager(_hook("guard", script=script, timeout=3.0, on_error="block"))
    operation = _tool_operation({"path": "x"})

    decision = await _check(manager, operation, _tool_payload(operation, tmp_path), confirmations=confirmations)

    assert decision.blocked is True
    (line,) = ledger.lines()
    assert line["decision"] == "block"
    assert line["hook_failed"] is True
    assert line["block_reason"] == decision.block_reason
    assert line["block_reason"].startswith(says)
    # 结果文件被忽略，规则未知就写未知，不猜。
    assert line["guard"] is None
    assert line["hook_result"] == "blocked"


# ── 主回合、子智能体：各自的管理器写同一份台账 ───────────────────────


async def test_every_manager_writes_the_same_ledger_and_names_the_invocation(
    ledger: _Ledger, make_manager: Callable[..., HookManager], confirmations: HookConfirmationService, tmp_path: Path
) -> None:
    hook = _hook("guard", {"action": "block", "reason": "no", guard.SIDECAR_KEY: _sidecar("d-10", "T-01")})
    main = make_manager(hook, hooks_dir=tmp_path / "hooks-main")
    child = make_manager(hook, hooks_dir=tmp_path / "hooks-child")
    child_origin = InvocationOrigin(kind="sub_agent", session_id=SESSION, invocation_id="inv-child", parent=None)
    node_origin = InvocationOrigin(
        kind="workflow_node",
        session_id="wf-1",
        invocation_id="inv-node",
        parent=InvocationOrigin(kind="turn", session_id="wf-1", invocation_id="inv-turn", parent=None),
    )
    main_operation = _tool_operation({"command": "a"})
    child_operation = _tool_operation({"command": "b"}, origin=child_origin, caller_name="Explorer")
    node_operation = _tool_operation({"command": "c"}, origin=node_origin, caller_name="Builder", session_id="wf-1")
    node_payload = _tool_payload(node_operation, tmp_path, call_id="call-node")
    node_payload["session_id"] = "wf-1"

    for manager, operation, payload in (
        (main, main_operation, _tool_payload(main_operation, tmp_path)),
        (main, child_operation, _tool_payload(child_operation, tmp_path, "call-child")),
        (child, node_operation, node_payload),
    ):
        decision = await _check(manager, operation, payload, confirmations=confirmations)
        assert decision.blocked is True

    lines = ledger.lines()
    assert [(line["hook_id"], line["tool_call_id"]) for line in lines] == [
        ("guard", "call-1"),
        ("guard", "call-child"),
        ("guard", "call-node"),
    ]
    assert [line["origin"] for line in lines] == [
        None,
        {"kind": "sub_agent", "invocation_id": "inv-child", "parent": None},
        {
            "kind": "workflow_node",
            "invocation_id": "inv-node",
            "parent": {"kind": "turn", "invocation_id": "inv-turn", "parent": None},
        },
    ]
    assert [line["profile"] for line in lines] == ["Code", "Explorer", "Builder"]
    assert [line["session_id"] for line in lines] == [SESSION, SESSION, "wf-1"]


# ── 跨进程契约：随包的护栏入口脚本 → 旁挂 → 台账 ─────────────────────


def _guard_hook(hook_id: str, script: str, env: dict[str, str]) -> HookConfig:
    return _hook(hook_id, argv=[sys.executable, str(PACK_DIR / script)], env=env, timeout=30.0)


@pytest.fixture
def guard_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """护栏子进程只碰临时目录：留痕与开关状态都不落在开发机的真实配置里。"""
    return {
        guard.AUDIT_PATH_ENV: str(tmp_path / "guard-audit.jsonl"),
        guard.STATE_PATH_ENV: str(tmp_path / "no-state" / "guard_state.json"),
    }


async def test_the_shipped_guard_s_block_reaches_the_ledger_with_its_rule(
    ledger: _Ledger,
    make_manager: Callable[..., HookManager],
    confirmations: HookConfirmationService,
    guard_env: dict[str, str],
    tmp_path: Path,
) -> None:
    # 零宽字符：T-SHELL-02-3，block 处置。
    manager = make_manager(_guard_hook("security-tool-guard", "_tool_guard.py", guard_env))
    operation = _tool_operation({"command": "echo ab\u200bcd", "reason": "测试"})

    decision = await _check(manager, operation, _tool_payload(operation, tmp_path), confirmations=confirmations)

    assert decision.blocked is True
    assert decision.block_reason == f"hook 'security-tool-guard' blocked: {guard.DEFAULT_BLOCK_MESSAGE}"
    (line,) = ledger.lines()
    assert line["hook_id"] == "security-tool-guard"
    assert line["decision"] == "block"
    assert line["block_reason"] == decision.block_reason
    assert line["operation"] == {"arguments": {"command": "echo ab\u200bcd", "reason": "测试"}}
    sidecar = line["guard"]
    assert sidecar["v"] == guard.SIDECAR_VERSION
    assert [(rule["id"], rule["disposition"]) for rule in sidecar["rules"]] == [("T-SHELL-02-3", "block")]
    assert sidecar["fallback"] is None
    # 护栏留痕按同一个 decision_id 对得上。
    audit = [
        json.loads(row) for row in Path(guard_env[guard.AUDIT_PATH_ENV]).read_text(encoding="utf-8").splitlines() if row
    ]
    assert [(row["decision_id"], row["action"], row["call_id"]) for row in audit] == [
        (sidecar["decision_id"], "block", "call-1")
    ]


async def test_the_shipped_guard_s_ask_reaches_the_ledger_with_its_rule(
    ledger: _Ledger,
    make_manager: Callable[..., HookManager],
    confirmations: HookConfirmationService,
    make_frontend: Callable[..., Awaitable[_Frontend]],
    guard_env: dict[str, str],
    tmp_path: Path,
) -> None:
    # rm -rf：T-SHELL-01，confirm 处置，出厂落成 ask。
    frontend = await make_frontend(answer="approved")
    manager = make_manager(_guard_hook("security-tool-guard", "_tool_guard.py", guard_env))
    operation = _tool_operation({"command": "rm -rf /tmp/testdir", "reason": "清理"})

    decision = await _check(manager, operation, _tool_payload(operation, tmp_path), confirmations=confirmations)

    assert (decision.blocked, decision.invalidated) == (False, False)
    assert [request.reason for request in frontend.requests] == [guard.DEFAULT_ASK_MESSAGE]
    (line,) = ledger.lines()
    assert line["decision"] == "ask"
    assert line["ask_reason"] == guard.DEFAULT_ASK_MESSAGE
    assert line["answer"]["outcome"] == "approved"
    assert [(rule["id"], rule["disposition"]) for rule in line["guard"]["rules"]] == [("T-SHELL-01", "ask")]


async def test_the_shipped_guard_s_fail_closed_block_is_logged_on_both_sides(
    ledger: _Ledger,
    make_manager: Callable[..., HookManager],
    confirmations: HookConfirmationService,
    tmp_path: Path,
    guard_env: dict[str, str],
) -> None:
    broken = {
        "version": 1,
        "settings": {"fail_closed": True},
        "dictionaries": {},
        "tool_rules": [{"id": "X", "name": "坏规则", "disposition": "block", "detect": [{"type": "unknown"}]}],
    }
    rules = tmp_path / "broken-rules.json"
    rules.write_text(json.dumps(broken), encoding="utf-8")
    env = {**guard_env, guard.RULES_PATH_ENV: str(rules)}
    manager = make_manager(_guard_hook("security-tool-guard", "_tool_guard.py", env))
    operation = _tool_operation({"command": "ls"})

    decision = await _check(manager, operation, _tool_payload(operation, tmp_path), confirmations=confirmations)

    assert decision.blocked is True
    assert "策略引擎异常" in decision.block_reason
    (line,) = ledger.lines()
    assert line["decision"] == "block"
    assert line["hook_failed"] is False
    sidecar = line["guard"]
    assert sidecar["rules"] == []
    assert sidecar["fallback"]["kind"] == "rule_error"
    assert "unknown" in sidecar["fallback"]["detail"]
    audit = [
        json.loads(row) for row in Path(guard_env[guard.AUDIT_PATH_ENV]).read_text(encoding="utf-8").splitlines() if row
    ]
    assert [(row["decision_id"], row["action"], row["fallback"]["kind"]) for row in audit] == [
        (sidecar["decision_id"], "block", "rule_error")
    ]
