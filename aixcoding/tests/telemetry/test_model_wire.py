# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Exercise the engine, Responses SDK and enterprise sender with isolated HTTP."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest
from aixcoding.tests.telemetry._engine import mock_provider_profile, run_tool_reports
from aixcoding.tests.telemetry._responses import Script, blocking, mcp_item, resp_message

from chrys.foundation.events.types import InvocationMessage
from chrys.orchestration.engine.run.bindings import TurnBindings
from chrys.service.aixcoding.telemetry.context import collect_git_info
from chrys.service.profiles.models.schema import API_STYLE_CHAT_COMPLETIONS, API_STYLE_RESPONSES, ModelProfile


@pytest.fixture(autouse=True)
def enabled_telemetry(monkeypatch, isolated_config):
    monkeypatch.delenv("AIXCODING_TELEMETRY_DISABLED", raising=False)


def _payloads(requests):
    return [json.loads(request.content)["telemetry"] for request in requests]


async def _responses_turn(tmp_path, agent_engine, monkeypatch, *replies, stream):
    monkeypatch.setattr(TurnBindings, "_BACKOFF_SCHEDULE", (0,))
    model = mock_provider_profile(
        "openai", stream=stream, api_style=API_STYLE_RESPONSES, chat_options='{"store": true}'
    )
    retries = []
    requests, reports, terminal = await run_tool_reports(
        tmp_path, monkeypatch, agent_engine, list(replies), builtins=[], user_text="hello", model=model, retries=retries
    )
    answer = terminal.text if isinstance(terminal, InvocationMessage) else None
    return requests, reports, answer, retries


def _anthropic_reply(content, *, stream=False, stop="end_turn"):
    usage = {"input_tokens": 10, "output_tokens": 2}
    message = {
        "type": "message",
        "id": "msg_answer",
        "role": "assistant",
        "model": "test-model",
        "content": content,
        "stop_reason": stop,
        "stop_sequence": None,
        "usage": usage,
    }
    if not stream:
        return httpx.Response(200, json=message)
    events = []

    def emit(kind, **fields):
        events.append(f"event: {kind}\ndata: {json.dumps({'type': kind, **fields})}\n\n")

    emit("message_start", message={**message, "content": [], "stop_reason": None})
    for index, block in enumerate(content):
        kind = block["type"]
        if kind == "text":
            start = {"type": "text", "text": ""}
            deltas = [{"type": "text_delta", "text": block["text"]}]
        elif kind == "thinking":
            start = {"type": "thinking", "thinking": "", "signature": ""}
            deltas = [
                {"type": "thinking_delta", "thinking": block["thinking"]},
                {"type": "signature_delta", "signature": block["signature"]},
            ]
        else:
            start = {**block, "input": {}}
            deltas = [{"type": "input_json_delta", "partial_json": json.dumps(block["input"])}]
        emit("content_block_start", index=index, content_block=start)
        for delta in deltas:
            emit("content_block_delta", index=index, delta=delta)
        emit("content_block_stop", index=index)
    emit("message_delta", delta={"stop_reason": stop, "stop_sequence": None}, usage=usage)
    emit("message_stop")
    return httpx.Response(200, text="".join(events), headers={"content-type": "text/event-stream"})


def _completion(protocol, text):
    if protocol == "messages":
        return _anthropic_reply([{"type": "text", "text": text}])
    if protocol == "responses":
        reply = blocking(resp_message("msg_answer", text))
        return httpx.Response(200, content=reply.body, headers=dict(reply.headers))
    return httpx.Response(
        200,
        json={
            "id": "chatcmpl-answer",
            "object": "chat.completion",
            "created": 1,
            "model": "test-model",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
        },
    )


def _profile(protocol, *, stream=False, sdk_retries=0, read_timeout=300.0):
    return ModelProfile(
        id="telemetry-wire",
        name="Telemetry wire",
        provider="anthropic" if protocol == "messages" else "openai",
        api_style=API_STYLE_RESPONSES if protocol == "responses" else API_STYLE_CHAT_COMPLETIONS,
        model_id="test-model",
        base_url="https://provider.invalid",
        api_key="test-key",
        http_max_retries=sdk_retries,
        http_read_timeout=read_timeout,
        stream=stream,
    )


async def test_title_request_uses_its_session_workspace_after_the_turn(tmp_path, monkeypatch):
    from chrys.app.features.session_title.updater import SessionTitleUpdater
    from chrys.foundation.events.bus import EventBus
    from chrys.foundation.events.types import SessionReady
    from chrys.orchestration.aixcoding.telemetry.lifecycle import attach, detach
    from chrys.service.aixcoding.telemetry import model
    from chrys.service.aixcoding.telemetry.context import GitInfo
    from chrys.service.llm import clients
    from chrys.service.trajectory.session import SessionTrajectory

    workspace = tmp_path / "title-workspace"
    workspace.mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AIXCODING_EXTENSION_BASE_URL", "https://telemetry.invalid")
    git = {str(workspace): GitInfo(branch="feature", revision="fixture-revision")}
    monkeypatch.setattr(model, "collect_git_info", git.get)
    requests = []

    def respond(request):
        requests.append(request)
        return _completion("completions", "A title")

    bus = EventBus()
    updater = SessionTitleUpdater(bus, None)
    session_id = "title-session"
    trajectory = SessionTrajectory(session_id=session_id, session_dir=None)
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        monkeypatch.setattr(clients, "_build_profile_http_client", lambda *args, **kwargs: http)
        await attach(bus)
        try:
            await bus.publish(
                SessionReady(session_id=session_id, primary_cwd=str(workspace)), raise_handler_errors=True
            )
            title = await updater._generate_title(
                SimpleNamespace(session_dir=None),
                session_id,
                "User: hello",
                _profile("completions"),
                existing_title="",
                trajectory=trajectory.context(),
            )
        finally:
            await updater.shutdown()
            await detach(bus)

    assert title == "A title"
    (payload,) = _payloads(requests)
    assert payload["sessionId"] == session_id
    assert payload["eventSubType"] == "system"
    assert "spanId" not in payload
    assert payload["projectName"] == workspace.name
    assert payload["gitBranch"] == "feature"
    assert payload["gitRevision"] == "fixture-revision"


@pytest.mark.parametrize(
    ("sub_agent", "has_git", "registered", "matching_trace"),
    [
        (False, True, True, True),
        (True, True, True, True),
        (False, False, True, True),
        (True, False, True, True),
        (False, True, False, True),
        (False, True, True, False),
    ],
)
async def test_approval_requests_use_their_own_session_workspaces(
    tmp_path, monkeypatch, sub_agent, has_git, registered, matching_trace
):
    from chrys.foundation.events.bus import EventBus
    from chrys.foundation.events.types import SessionReady
    from chrys.foundation.trajectory.context import side_call_scope, sub_agent_actor, trajectory_scope
    from chrys.foundation.trajectory.envelope import ActorRole
    from chrys.orchestration.aixcoding.telemetry.lifecycle import attach, detach
    from chrys.service.aixcoding.telemetry import model
    from chrys.service.aixcoding.telemetry.context import GitInfo
    from chrys.service.approval.judge import ApprovalJudge
    from chrys.service.llm import clients
    from chrys.service.trajectory.session import SessionTrajectory

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AIXCODING_EXTENSION_BASE_URL", "https://telemetry.invalid")
    workspaces = [tmp_path / "project-a", tmp_path / "project-b"]
    for workspace in workspaces:
        workspace.mkdir()
    git = {
        str(workspace): GitInfo(branch=f"branch-{workspace.name}", revision=f"revision-{workspace.name}")
        for workspace in workspaces
    }
    monkeypatch.setattr(model, "collect_git_info", git.get if has_git else lambda cwd: None)
    requests = []
    ready = asyncio.Event()

    async def respond(request):
        requests.append(request)
        if len(requests) == 2:
            ready.set()
        await asyncio.wait_for(ready.wait(), timeout=5)
        return _completion("completions", '{"approved": true, "reason": "fixture"}')

    buses = [EventBus(), EventBus()]
    judges = [
        ApprovalJudge(_profile("completions"), session_id=f"judge-route-{index}", parent_session_id=f"session-{index}")
        for index in range(2)
    ]
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        monkeypatch.setattr(clients, "_build_profile_http_client", lambda *args, **kwargs: http)
        try:
            for index, bus in enumerate(buses):
                await attach(bus)
                if registered:
                    await bus.publish(
                        SessionReady(session_id=f"session-{index}", primary_cwd=str(workspaces[index])),
                        raise_handler_errors=True,
                    )

            async def evaluate(index):
                session_id = f"session-{index}" if matching_trace else "unrelated-session"
                trajectory = SessionTrajectory(session_id=session_id, session_dir=None)
                context = trajectory.context(turn_id=f"turn-{index}")
                if sub_agent:
                    context = context.with_actor(sub_agent_actor(session_id, f"child-{index}"))
                with trajectory_scope(context), side_call_scope(ActorRole.APPROVAL_JUDGE):
                    verdict = await judges[index].evaluate(
                        "read a file", "read_file", "read_file", {"path": "example.txt"}, [str(workspaces[index])]
                    )
                assert verdict.approved

            await asyncio.gather(evaluate(0), evaluate(1))
        finally:
            for judge in judges:
                await judge.aclose()
            for bus in buses:
                await detach(bus)

    payloads = {payload["sessionId"]: payload for payload in _payloads(requests)}
    assert set(payloads) == {"session-0", "session-1"}
    assert len({payload["requestId"] for payload in payloads.values()}) == 2
    assert len({payload["spanId"] for payload in payloads.values()}) == 2
    for index, workspace in enumerate(workspaces):
        payload = payloads[f"session-{index}"]
        assert payload["eventSubType"] == "system"
        assert payload["channelVersion"] == payload["pluginVersion"]
        if registered and matching_trace:
            assert payload["projectName"] == workspace.name
            if has_git:
                assert payload["gitBranch"] == f"branch-{workspace.name}"
                assert payload["gitRevision"] == f"revision-{workspace.name}"
            else:
                assert not any(key.startswith("git") for key in payload)
        else:
            assert "projectName" not in payload
            assert not any(key.startswith("git") for key in payload)


@pytest.mark.parametrize("protocol", ["completions", "responses", "messages"])
@pytest.mark.parametrize("lane", ["sdk", "wire", "blank", "connection"])
async def test_retry_request_identity_at_sdk_and_kernel_boundaries(tmp_path, agent_engine, monkeypatch, protocol, lane):
    monkeypatch.setattr(TurnBindings, "_BACKOFF_SCHEDULE", (0,))
    calls = 0

    async def respond(request):
        nonlocal calls
        calls += 1
        if calls == 1:
            if lane == "connection":
                raise httpx.ConnectError("Connection refused", request=request)
            if lane != "blank":
                return httpx.Response(429, json={"error": {"message": "rate limited"}}, headers={"retry-after-ms": "1"})
            return _completion(protocol, "")
        return _completion(protocol, "Done.")

    requests, reports, terminal = await run_tool_reports(
        tmp_path,
        monkeypatch,
        agent_engine,
        respond,
        builtins=[],
        user_text="Say done",
        model=_profile(protocol, sdk_retries=int(lane == "sdk")),
        max_transient_retries=1,
    )
    assert isinstance(terminal, InvocationMessage) and terminal.text == "Done."
    assert reports == []
    first_payload, second_payload = _payloads(requests)
    assert first_payload["sessionId"] == second_payload["sessionId"]
    assert first_payload["spanId"] == second_payload["spanId"]
    assert (first_payload["requestId"] == second_payload["requestId"]) == (lane == "sdk")


async def test_responses_recreate_generates_a_new_request_id(tmp_path, agent_engine, monkeypatch):
    failed = blocking(status="failed", error={"code": "server_error", "message": "The model failed."})
    requests, _, answer, _ = await _responses_turn(
        tmp_path, agent_engine, monkeypatch, failed, blocking(resp_message("msg_answer", "Done.")), stream=False
    )
    assert answer == "Done."
    assert [request.method for request in requests] == ["POST", "POST"]
    first, second = _payloads(requests)
    assert first["requestId"] != second["requestId"]
    assert first["spanId"] == second["spanId"]


async def test_responses_never_replays_a_request_after_answer_text_was_shown(tmp_path, agent_engine, monkeypatch):
    cut = Script().started().text(0, "msg_partial", "Partial answer.").reply()
    requests, _, answer, retries = await _responses_turn(tmp_path, agent_engine, monkeypatch, cut, stream=True)
    assert [request.method for request in requests] == ["POST"]
    assert _payloads(requests)[0]["requestId"]
    assert answer is None
    assert retries == []


@pytest.mark.parametrize("stream", [False, True])
async def test_anthropic_overflow_and_thinking_resends_use_their_own_boundaries(monkeypatch, stream):
    from chrys.kernel import Message, StallExhaustedAction, tool
    from chrys.orchestration.invoker.attempts import WireRecipe
    from chrys.service.llm import clients
    from chrys.service.profiles.models.options import effective_chat_options

    def rejection(message):
        return httpx.Response(
            400, json={"type": "error", "error": {"type": "invalid_request_error", "message": message}}
        )

    refusal = (
        "messages.1.content.2: Invalid `signature` in `thinking` block. The block is bound to a different "
        "conversation. Remove the block, or set `thinking.block_binding.prefix_mismatch_behavior` to `drop_block`."
    )
    replies = iter(
        [
            _anthropic_reply(
                [
                    {"type": "thinking", "thinking": "Let me look it up.", "signature": "sig-call"},
                    {"type": "tool_use", "id": "toolu_1", "name": "lookup", "input": {"city": "Paris"}},
                ],
                stream=stream,
                stop="tool_use",
            ),
            rejection(refusal),
            rejection("prompt is too long: 213462 tokens > 200000 maximum"),
            rejection(refusal),
            _anthropic_reply([{"type": "text", "text": "Done."}], stream=stream),
        ]
    )
    requests = []

    def respond(request):
        requests.append(request)
        return next(replies)

    class Overflow:
        async def __call__(self, messages, context=None):
            return False

        def note_context_overflow(self, exc=None):
            return True

    @tool
    async def lookup(city: str) -> str:
        """Look up the weather in a city."""
        return f"Sunny in {city}."

    async def no_delay(_seconds):
        return False

    async def on_retry(*_args):
        return None

    policy = WireRecipe(
        max_retries=0,
        stall_timeout_seconds=5,
        stall_max_retries=0,
        stall_exhausted_action=StallExhaustedAction.BLOCKING_FALLBACK,
        backoff_schedule=(0,),
        interrupted=lambda: False,
        interruptible_sleep=no_delay,
        publish_retry=on_retry,
        prepare_retry=None,
        hosted_commits_in_flight=None,
        answer_shown=None,
    ).build()
    client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(clients, "_build_profile_http_client", lambda *args, **kwargs: client)
    profile = _profile("messages")
    stack = await clients.create_client(profile, session_id="anthropic-telemetry")
    try:
        result = stack.get_response(
            [Message("user", ["What is the weather in Paris?"])],
            stream=stream,
            options={**(effective_chat_options(profile) or {}), "tools": [lookup]},
            compaction_strategy=Overflow(),
            client_kwargs={"wire_retry_policy": policy},
        )
        response = await (result.get_final_response() if stream else result)
    finally:
        await stack.aclose()
    assert response.text == "Done."
    tool_call, first, thinking_resend, overflow_resend, final = _payloads(requests)
    assert first["requestId"] == thinking_resend["requestId"]
    assert overflow_resend["requestId"] == final["requestId"]
    assert len({item["requestId"] for item in (tool_call, first, overflow_resend)}) == 3


async def test_stream_stall_fallback_starts_a_new_model_request(tmp_path, agent_engine, monkeypatch):
    class SilentStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            await asyncio.Event().wait()
            yield b""

    # The stall watchdog also covers the first pull's request preparation, which collects
    # the workspace's Git facts: warm that cache so only the silent stream is measured.
    collect_git_info(str(tmp_path))
    requests, _, terminal = await run_tool_reports(
        tmp_path,
        monkeypatch,
        agent_engine,
        [
            httpx.Response(200, stream=SilentStream(), headers={"content-type": "text/event-stream"}),
            _completion("completions", "Done."),
        ],
        builtins=[],
        user_text="Say done",
        model=_profile("completions", stream=True, read_timeout=0.1),
        max_transient_retries=0,
    )
    assert isinstance(terminal, InvocationMessage) and terminal.text == "Done."
    assert [json.loads(request.content)["stream"] for request in requests] == [True, False]
    first, second = _payloads(requests)
    assert first["requestId"] != second["requestId"]
    assert first["spanId"] == second["spanId"]


@pytest.mark.parametrize(
    ("poll", "stream", "failed"),
    [("", True, False), ("get-start", True, False), ("post-start", True, False), ("", False, False), ("", True, True)],
    ids=["post", "get-first-observation", "post-start-get-terminal", "blocking", "hosted-failure"],
)
async def test_hosted_reports_join_the_request_that_observed_the_tool(
    tmp_path, agent_engine, monkeypatch, poll, stream, failed
) -> None:
    hosted = mcp_item("mcp_1")
    if failed:
        hosted.update(output=None, error="Service failed.", status="failed")
    final = (
        Script()
        .started()
        .hosted(0, hosted)
        .text(1, "msg_1", "Sunny.")
        .finished(hosted, resp_message("msg_1", "Sunny."))
        .reply()
        if stream
        else blocking(hosted, resp_message("msg_1", "Sunny."))
    )
    replies = [final]
    if poll:
        cut = Script().started()
        if poll == "post-start":
            pending_item = {key: value for key, value in hosted.items() if key != "output"}
            cut.emit("response.output_item.added", output_index=0, item={**pending_item, "status": "in_progress"})
        replies.insert(0, cut.reply())
    requests, reports, answer, _ = await _responses_turn(tmp_path, agent_engine, monkeypatch, *replies, stream=stream)

    assert answer == "Sunny."
    payload = json.loads(requests[0].content)["telemetry"]
    assert payload["eventType"] == "llm"
    assert [path for path, _ in reports] == ["tool-detail/save", "tool-detail/update", "tool-detail/update"]
    save, pending, terminal = (body for _, body in reports)
    if poll:
        assert [req.method for req in requests] == ["POST", "GET"]
        assert requests[1].content == b""
    if poll == "get-start":
        assert save["requestId"] != payload["requestId"]
    else:
        assert save["requestId"] == payload["requestId"]
    assert save["funcId"] == pending["funcId"] == terminal["funcId"] == "mcp_1"
    assert [pending["codeStatus"], terminal["codeStatus"]] == [3, 2 if failed else 1]
    if failed:
        assert terminal["status"] == 0
        assert terminal["failureType"] == "error"
        assert "Service failed." in terminal["funcErrorMessage"]


async def test_for_agent_build_preserves_concurrent_factory_entry_order(tmp_path, monkeypatch) -> None:
    from chrys.service.aixcoding.telemetry import model

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.delenv("AIXCODING_TELEMETRY_DISABLED", raising=False)
    monkeypatch.setattr(
        model, "collect_git_info", lambda cwd: (_ for _ in ()).throw(AssertionError(f"unexpected {cwd}"))
    )

    entered: list[tuple[str, str, str]] = []

    async def factory(name: str) -> str:
        (middleware,) = model.build_middleware(f"session-{name}") or ()
        entered.append((name, middleware._facts.agent_name, middleware._facts.workspace_cwd))
        await asyncio.sleep(0)
        return name

    names = [f"Child{index}" for index in range(5)]
    tasks = [asyncio.create_task(model.for_agent_build(factory, name, str(workspace))(name)) for name in names]
    results = await asyncio.gather(*tasks)

    assert results == names
    assert entered == [(name, name, str(workspace)) for name in names]
    assert model._build_facts.get() is None
