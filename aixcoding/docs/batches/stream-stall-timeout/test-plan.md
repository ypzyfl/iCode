# 测试方案：流式看门狗默认超时 300 秒提升为 600 秒（stream-stall-timeout）

> 活文档：随时更新、不签认；其质量由双 AI 自审（SELF-REVIEW-HOWTO）与行为锚定测试本身保障。

## 测试范围与策略

- 落点：`aixcoding/tests/stream_stall/`（定制测试唯一落点，显式运行）。
- 纯函数单元测试：直接调用 `chrys.kernel.aixcoding.stream_stall.effective_stall_timeout`，覆盖
  300→600、非 300 保留、`None` 透传、环境变量优先/非法回退。
- 行为锚定测试（真调上游符号断言行为，**不 mock 锚点本身**，见 DEVELOPMENT.md §5）：
  - `ModelProfile` 默认值仍是 300.0，映射后为 600.0（锚 `ModelProfile.http_read_timeout`）；
  - `create_client(profile)`（默认 300）构造出的 SDK 客户端 `timeout.read == 600.0`，
    且 `write`/`pool`/`connect` 仍为 profile 原值（锚 `clients.py` 的 `httpx.Timeout` 构造；
    仅构造不发起网络请求，结束 `aclose()`）；
  - `AIXCODING_STREAM_STALL_TIMEOUT=777` 时 `create_client` 产出的 `timeout.read == 777.0`，
    `write`/`pool` 仍为 profile 原值（env 覆盖经真实消费端生效）；
  - `get_final_response(fake_client, stream=False, timeout=1e-9)` 直接返回不超时（真调
    `one_shot.py::get_final_response`，fake client 为锚点外协作对象），锁定「非流式忽略 `timeout`、
    唯一兜底为 client `read` 超时（默认 300→600）」这一事实（对应 requirements 已知波及面）；
  - `TurnBindings(stream_attempt_timeout=effective(300.0))` 后 `_stream_attempt_timeout == 600.0`，
    `_build_wire_retry_policy()` 产出的策略看门狗超时为 600.0（锚主 Agent 两层看门狗消费点）；
  - `KernelSubAgentPolicy(stream_attempt_timeout=effective(300.0), ...)` 与子代理
    `WireRecipe(stall_timeout_seconds=effective(300.0), ...).build()` 的看门狗超时为 600.0
    （锚子 Agent 两层消费点）；
  - `WireRecipe(stall_timeout_seconds=effective(300.0), ...).build()` 与 `AttemptRunner`
    的 `stream_timeout=lambda: effective(300.0)` 取值为 600.0（锚工作流节点消费点）。
  - 说明：接线块本身（上游 4 处调用是否被保留）由 marker 登记 + `gen_customizations.py --strict`
    对账保障；接线块运行时抛异常回退由 `except Exception` 写 detail 日志可查（见下）；行为锚定测试
    负责证明上游符号仍接受并传播 600 这一取值，接线块存在性与回退可独立发现性另由真实构建入口
    回归测试覆盖（见下）。
- 降级路径：模拟定制模块 import 失败（`sys.modules` 置 `None` 或 monkeypatch 抛错）验证接线块
  回退 profile 原值、请求构建不中断、并写 `aixcoding.detail.stream_stall` 级别 5 日志（含堆栈）；
  环境变量非法值验证回退 + detail 日志记录、主日志卷无输出。
- 真实构建入口回归测试（2026-12-24 评审 B2 补测）：主 Agent `build_agent` / 子 Agent 注册 + invoke /
  工作流 `build_kernel_node` 三条生产路径 × 四情形（默认 300→600、显式 120 保留、env 777 覆盖、
  模块导入失败回退 + detail 日志），共享 harness `_entry_harness.py`（pytest 不收集）；从真实构建
  入口捕获下游构造实参，测试自身不调用映射函数；接线回退由逐处变异副本验证可独立发现
  （变异记录见 verification.md）。

## 覆盖矩阵

| 验收标准（对应 requirements.md） | 测试入口（文件::用例） | 类型（单元/契约/端到端/行为锚定） |
|---|---|---|
| 默认 300 → 看门狗与流式 HTTP `read` 超时均为 600 | `aixcoding/tests/stream_stall/test_effective_timeout.py::test_legacy_default_maps_to_600`；`test_upstream_anchors.py::test_client_read_timeout_is_600_for_default_profile`、`::test_turn_bindings_keeps_mapped_timeout`、`::test_sub_agent_policy_keeps_mapped_timeout`、`::test_wire_recipe_keeps_mapped_timeout` | 单元 + 行为锚定 |
| 显式非 300 值保持（120/900） | `test_effective_timeout.py::test_explicit_values_are_preserved`；`test_upstream_anchors.py::test_explicit_read_timeout_is_preserved` | 单元 + 行为锚定 |
| 环境变量覆盖优先且两处同时生效 | `test_effective_timeout.py::test_env_override_wins`（参数化覆盖 60/300/900）；`test_upstream_anchors.py::test_env_override_reaches_client_read_timeout` | 单元 + 行为锚定 |
| 非法环境变量被忽略并记 detail 日志 | `test_effective_timeout.py::test_invalid_env_is_ignored_and_logged_to_detail`（参数化：`abc`、`0`、`-5`、`nan`、`inf`、`-inf`）与 `::test_blank_env_is_invalid_and_logged_to_detail`（空串/空白） | 单元 |
| 模块导入失败降级为原值且可查 | `test_wiring_fallback.py::test_missing_module_falls_back_to_profile_value`（经 `create_client` 验证接线块回退，并断言写 `aixcoding.detail.stream_stall` 级别 5 日志、主卷无输出） | 单元 |
| 上游默认值不变（300.0）、既有上游测试不改 | `test_upstream_anchors.py::test_model_profile_default_is_still_300` | 行为锚定 |
| `connect`/`write`/`pool` 保持原值；流式 side call 300 秒进展超时不受影响 | `test_upstream_anchors.py::test_client_read_timeout_is_600_for_default_profile`（`write`/`pool`/`connect` 断言）；流式 side call 未接线（`one_shot.py::_await_with_timeout` 仍取 profile 原值），由 R2 清单范围约束 | 行为锚定 |
| 非流式 `get_final_response` 忽略 `timeout`、唯一兜底为 client `read` 超时（默认 300→600）事实锁定 | `test_upstream_anchors.py::test_non_streaming_side_call_ignores_timeout_and_relies_on_client_read` | 行为锚定 |
| 真实构建入口回归（B2）：默认 300 → 主 Agent / 子 Agent / 工作流三条生产路径均映射 600 | `test_main_agent_wiring.py::test_main_agent_build_maps_default_profile_to_600`（真调 `builder.build_agent`，断言真实 `bindings._stream_attempt_timeout`、`_attempts._stream_timeout()`、`_build_wire_retry_policy().stall_timeout_seconds`）；`test_sub_agent_wiring.py::test_sub_agent_registration_maps_default_profile_to_600`（注册 + invoke，捕获 `_make_tool`、`KernelSubAgentPolicy.__init__`、`WireRecipe.__init__` 实参）；`test_workflow_node_wiring.py::test_workflow_node_build_maps_default_profile_to_600`（真调 `build_kernel_node`，断言 `run_kwargs["client_kwargs"]["wire_retry_policy"].stall_timeout_seconds` 与 `backend._attempts._stream_timeout()`） | 真实构建入口回归 |
| 真实构建入口回归（B2）：显式 120 三条生产路径保留 | `test_main_agent_wiring.py::test_main_agent_build_preserves_explicit_read_timeout`、`test_sub_agent_wiring.py::test_sub_agent_registration_preserves_explicit_read_timeout`、`test_workflow_node_wiring.py::test_workflow_node_build_preserves_explicit_read_timeout` | 真实构建入口回归 |
| 真实构建入口回归（B2）：env 777 三条生产路径覆盖 | `test_main_agent_wiring.py::test_main_agent_build_applies_env_override`、`test_sub_agent_wiring.py::test_sub_agent_registration_applies_env_override`、`test_workflow_node_wiring.py::test_workflow_node_build_applies_env_override` | 真实构建入口回归 |
| 真实构建入口回归（B2）：模块导入失败回退 profile 原值 + detail 日志 | `test_main_agent_wiring.py::test_main_agent_build_falls_back_to_profile_when_module_missing`、`test_sub_agent_wiring.py::test_sub_agent_registration_falls_back_to_profile_when_module_missing`、`test_workflow_node_wiring.py::test_workflow_node_build_falls_back_to_profile_when_module_missing` | 真实构建入口回归 |

## 异常与降级路径

- 定制模块导入失败 / 抛错：接线块 `try/except Exception` 回退 `profile.http_read_timeout`，
  并写 `aixcoding.detail.stream_stall`（级别 5、`exc_info=True`）日志，不中断 agent 构建与请求
  （§9 降级可查）。
- 环境变量非法（非数字、≤0、NaN、Inf、空串）：忽略，按正常映射；仅写
  `aixcoding.detail.stream_stall`（级别 5），不写主日志卷（§9 日志分层）。
- `value is None`：返回 `None`，不引入 600 默认，避免改变未传值调用方的语义。

## 手工验证步骤（若需）

1. 默认 profile 下发起流式请求，确认日志/行为中看门狗与 httpx 读超时按 600 秒；
   可用 `AIXCODING_STREAM_STALL_TIMEOUT=5` 临时缩短验证 5 秒触发 `Streaming response produced no progress for 5s`，
   并观察其进入重试/阻塞兜底流程。结果记入 `verification.md`。
