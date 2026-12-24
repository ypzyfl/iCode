# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Real build-entry harnesses for the stream-stall wiring regression tests.

Every helper drives the production entry point itself — ``builder.build_agent``
(main agent and its sub-agent registration) and
``agent_node_build.build_kernel_node`` (workflow node) — with only external
model access replaced by ``MockChatClient``. The profile read, the
``effective_stall_timeout`` mapping call and the downstream wiring stay real:
no test here ever calls the mapper to feed a hand-built collaborator.

The isolation technique mirrors upstream's ``initialization_build`` and
workflow hosting harnesses, kept self-contained per ADR-0001 (the checker
never imports ``tests/``).
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, create_autospec

import pytest

from chrys.foundation.config.settings import Settings
from chrys.foundation.events.bus import EventBus
from chrys.foundation.models.invocations import InvocationOrigin
from chrys.foundation.models.workspace import Workspace
from chrys.orchestration.engine.build import builder
from chrys.orchestration.invoker.acp import AcpInvocationCounters
from chrys.orchestration.invoker.origin import BoundEmitter
from chrys.orchestration.invoker.resources import Conversation
from chrys.orchestration.sub_agents import tools as children
from chrys.orchestration.workflows import agent_node_build
from chrys.service.agent_middleware import ResponseBatchCounter
from chrys.service.agent_middleware.injection import InjectionMiddleware
from chrys.service.approval.policy import ApprovalMode
from chrys.service.llm.mock import MockChatClient
from chrys.service.mcp.cache import MCPConnectionCache
from chrys.service.profiles.agents.registry import AgentProfileRegistry
from chrys.service.profiles.agents.schema import (
    AgentProfile,
    CompactionConfig,
    ModelConfig,
    SkillsConfig,
    SubAgentRef,
    SubAgentsConfig,
    ToolsConfig,
)
from chrys.service.profiles.models.registry import ModelProfileRegistry
from chrys.service.profiles.models.schema import ModelProfile
from chrys.service.session.sub_agent_logs import SubAgentLogStats
from chrys.service.skills import adapter as skills_adapter
from chrys.service.workflows.admission import AgentBinding

ENV_OVERRIDE = "AIXCODING_STREAM_STALL_TIMEOUT"
_MODULE = "chrys.kernel.aixcoding.stream_stall"
_DETAIL_LOGGER = "aixcoding.detail.stream_stall"


def assert_fallback_logged(caplog: pytest.LogCaptureFixture) -> None:
    """The module-missing fallback must be traceable in the detail volume only (DEVELOPMENT.md §9)."""
    detail_records = [record for record in caplog.records if record.name == _DETAIL_LOGGER]
    assert detail_records, "falling back to the profile value must be traceable in the detail log"
    assert detail_records[0].levelno == 5
    assert detail_records[0].exc_info is not None
    main_volume = [
        record
        for record in caplog.records
        if record.name.startswith("aixcoding.") and not record.name.startswith("aixcoding.detail")
    ]
    assert not main_volume, "technical events must not reach the main aixcoding log volume"


def make_model_profile(profile_id: str, *, http_read_timeout: float | None = None) -> ModelProfile:
    """A mock-provider profile; ``http_read_timeout`` left at the 300s default unless given."""
    values: dict[str, Any] = {"id": profile_id, "name": profile_id, "provider": "mock", "model_id": "mock"}
    if http_read_timeout is not None:
        values["http_read_timeout"] = http_read_timeout
    return ModelProfile(**values)  # type: ignore[arg-type]


class EntryBuild:
    """Build the real main agent — and, with ``sub_agents``, its registered sub-agent tool.

    Only ``create_client`` and skill-path discovery are replaced; everything
    between the registries and the returned ``AgentBuildResult`` — the profile
    resolution and the stream-stall wiring included — is production code.
    """

    def __init__(
        self,
        root: Path,
        *,
        sub_agents: bool = False,
        main_http_read_timeout: float | None = None,
        sub_http_read_timeout: float | None = None,
    ) -> None:
        self.root = root
        self.registry = AgentProfileRegistry()
        self.models = ModelProfileRegistry()
        self.models.register(make_model_profile("mock-model", http_read_timeout=main_http_read_timeout))
        self.models.register(make_model_profile("sub-mock-model", http_read_timeout=sub_http_read_timeout))
        self.profile = AgentProfile(
            name="Parent",
            instructions="Synthetic wiring probe.",
            tools=ToolsConfig(builtins=[]),
            compaction=CompactionConfig(enabled=False),
            sub_agents=(
                SubAgentsConfig(agents=[SubAgentRef(profile="Explore", tool_name="Explore")])
                if sub_agents
                else SubAgentsConfig()
            ),
        )
        self.registry.register(self.profile)
        if sub_agents:
            self.registry.register(self._child_profile())
        self.bus = EventBus()

    def _child_profile(self) -> AgentProfile:
        return AgentProfile(
            name="Explore",
            instructions="You explore on the parent's behalf.",
            tools=ToolsConfig(builtins=[]),
            skills=SkillsConfig(auto_load_user_agents_skills=False, auto_load_cwd_agents_skills=False),
            compaction=CompactionConfig(enabled=False),
            # Pin the child's own model profile so the sub-agent wiring reads its http_read_timeout.
            model=ModelConfig(profile_id="sub-mock-model"),
        )

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def _client(*_args: Any, **_kwargs: Any) -> MockChatClient:
            return MockChatClient()

        for module in (builder, children):
            monkeypatch.setattr(module, "create_client", create_autospec(module.create_client, side_effect=_client))
        monkeypatch.setattr(
            skills_adapter,
            "_collect_skill_paths",
            create_autospec(skills_adapter._collect_skill_paths, return_value=[]),
        )

    async def build(self, cache: MCPConnectionCache) -> builder.AgentBuildResult:
        return await builder.build_agent(
            profile=self.profile,
            settings=Settings(model_profile="mock-model", workspace_change_notice=False),
            workspace=None,
            session_id="stream-stall-entry-probe",
            bus=self.bus,
            agent_registry=self.registry,
            injection=InjectionMiddleware(),
            batch_counter=ResponseBatchCounter(),
            on_intermediate=MagicMock(),
            on_usage=MagicMock(),
            model_registry=self.models,
            approval_mode=ApprovalMode.BYPASS,
            session_dir=self.root / "session",
            mcp_cache=cache,
        )


def capture_make_tool(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, float]]:
    """Record ``(tool_name, stream_attempt_timeout)`` each real registration passes to ``_make_tool``."""
    calls: list[tuple[str, float]] = []
    real_make_tool = children.SubAgentTools._make_tool

    def _spy(tool_self: children.SubAgentTools, tool_name: str, description: str, **kwargs: Any) -> Any:
        calls.append((tool_name, kwargs["stream_attempt_timeout"]))
        return real_make_tool(tool_self, tool_name, description, **kwargs)

    monkeypatch.setattr(children.SubAgentTools, "_make_tool", _spy)
    return calls


def capture_policy_and_recipe(monkeypatch: pytest.MonkeyPatch) -> tuple[list[float | None], list[float | None]]:
    """Record the timeouts reaching ``KernelSubAgentPolicy`` and ``WireRecipe`` inside a child run."""
    policy_timeouts: list[float | None] = []
    recipe_timeouts: list[float | None] = []
    real_policy = children.KernelSubAgentPolicy
    real_recipe = children.WireRecipe

    class _PolicySpy(real_policy):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            policy_timeouts.append(kwargs.get("stream_attempt_timeout"))
            super().__init__(*args, **kwargs)

    class _RecipeSpy(real_recipe):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            recipe_timeouts.append(kwargs.get("stall_timeout_seconds"))
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(children, "KernelSubAgentPolicy", _PolicySpy)
    monkeypatch.setattr(children, "WireRecipe", _RecipeSpy)
    return policy_timeouts, recipe_timeouts


async def invoke_sub_agent(result: builder.AgentBuildResult, prompt: str = "inspect the tree") -> str:
    """Run the registered sub-agent tool once, the way a parent tool loop would, and return its text."""
    (tool,) = result.sub_agent_tools.get_tools()
    contents = await tool.invoke(prompt=prompt)
    return "".join(content.text or "" for content in contents)


class _PassObserverStub:
    """``abort_cause`` is the only ``KernelPassObserver`` member a node build consults."""

    def abort_cause(self) -> None:
        return None


class _ArchiveStub:
    """``log_dir`` is the only ``AgentNodeArchive`` member a node build reads."""

    def __init__(self, root: Path) -> None:
        self._root = root

    @property
    def log_dir(self) -> Path:
        return self._root / "debug"


def make_node_resources(
    tmp_path: Path, cache: MCPConnectionCache, bus: EventBus, settings: Settings | None = None
) -> agent_node_build.AgentNodeResources:
    """The session-side resources one kernel workflow node borrows, as the runner assembles them.

    The usage publisher is a stand-in: the build only touches it when the node
    registers sub-agents, and this probe's node has none.
    """
    return agent_node_build.AgentNodeResources(
        bus=bus,
        session_id="wf-node-wiring-probe",
        session_dir=tmp_path / "session",
        approval_anchor="stream-stall-wiring-probe",
        usage_publisher=SimpleNamespace(
            accumulate_invocation_usage=lambda *_args: None,
            accumulate_side_call_usage=lambda *_args: None,
            drain=_noop_none,
        ),
        workspace=Workspace.from_cwd(str(tmp_path)),
        settings=settings or Settings(model_profile="wf-mock-model"),
        approval_mode=lambda: ApprovalMode.BYPASS,
        approval_judge_for=lambda _model: None,
        hook_manager=None,
        mutation_tracker=None,
        mutation_coordinator=None,
        spill_quota=None,
        background_tasks=None,
        allow_user_interaction=False,
        mcp_cache=cache,
        agent_registry=None,
        model_registry=None,
    )


def make_node_callbacks(bus: EventBus, invocation_id: str) -> agent_node_build.AgentNodeCallbacks:
    """The activation-shell callbacks one kernel workflow node needs during construction."""

    async def _sleep(_seconds: int) -> bool:
        return True

    emitter = BoundEmitter(
        bus=bus,
        origin=InvocationOrigin("workflow_node", "wf-node-wiring-probe", invocation_id, None),
    )
    return agent_node_build.AgentNodeCallbacks(
        observer=_PassObserverStub(),
        content=lambda: None,
        response_ready=_noop_none,
        checkpoint=_noop_none,
        usage=_noop_none,
        side_call_usage=_noop_none,
        wire_retry=_noop_none,
        service_retry=_noop_none,
        interruptible_sleep=_sleep,
        emitter=lambda: emitter,
        acp_usage=_noop_none,
        adopt_translator=_noop_none,
        acp_counters=AcpInvocationCounters(),
    )


async def build_workflow_node(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    cache: MCPConnectionCache,
    *,
    http_read_timeout: float | None = None,
) -> agent_node_build.KernelNodeParts:
    """Run the real ``build_kernel_node`` entry with a mock client and a single-agent node."""
    bus = EventBus()
    monkeypatch.setattr(
        agent_node_build,
        "create_client",
        create_autospec(agent_node_build.create_client, side_effect=_mock_client),
    )
    model = make_model_profile("wf-mock-model", http_read_timeout=http_read_timeout)
    node_profile = AgentProfile(
        name="Node",
        instructions="Synthetic workflow node.",
        tools=ToolsConfig(builtins=[]),
        skills=SkillsConfig(auto_load_user_agents_skills=False, auto_load_cwd_agents_skills=False),
        compaction=CompactionConfig(enabled=False),
    )
    binding = AgentBinding(node_id="node", agent=node_profile, model=model, instructions_suffix="")
    return await agent_node_build.build_kernel_node(
        Conversation(),
        binding=binding,
        node_id="node",
        invocation_id="wf-inv-1",
        res=make_node_resources(tmp_path, cache, bus),
        archive=_ArchiveStub(tmp_path),
        callbacks=make_node_callbacks(bus, "wf-inv-1"),
        stats=SubAgentLogStats(),
    )


def _mock_client(*_args: Any, **_kwargs: Any) -> MockChatClient:
    return MockChatClient()


def _noop_none(*_args: Any, **_kwargs: Any) -> None:
    return None
