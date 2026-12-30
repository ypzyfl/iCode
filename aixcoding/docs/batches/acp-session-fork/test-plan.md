# 测试方案：ACP 会话复制暴露与桌面端对接说明（acp-session-fork）

> 活文档：随时更新、不签认；其质量由双 AI 自审（SELF-REVIEW-HOWTO）与行为锚定测试本身保障。

## 测试范围与策略

- 测试落点：`aixcoding/tests/acp/test_session_fork.py`（定制测试独立目录，不修改上游 `tests/`）。
- 测试层级：
  1. **能力声明与协议路由测试**：验证 `initialize` 返回 `sessionCapabilities.fork`，以及通过真实 ACP SDK `build_agent_router(..., use_unstable_protocol=True)` 路由 `session/fork` 到 `ChrysAcpServer.fork_session`。
  2. **行为锚定集成测试（禁 mock 锚点本身）**：使用真实 `JsonFileStateStore`、真实 `AcpSessionManager`、真实 `ChrysAcpServer` 与真实 `SessionFork` / `on_session_fork` / `load_session` 链路（仅 stub 客户端连接与模型/运行时最小依赖），验证活跃会话复制、非活跃会话复制、副本可继续 `session/load` / `session/history`、trajectory prelude 写入与 workspace 归属继承。
  3. **异常与边界路径测试**：验证运行中回合、空会话、Workflow 会话、不存在会话、跨 cwd 会话、非法相对路径 cwd、以及激活后推送失败时的会话清理回滚。

## 覆盖矩阵

| 验收标准（对应 requirements.md） | 测试入口（文件::用例） | 类型 |
|---|---|---|
| `initialize` 声明 `sessionCapabilities.fork` | `aixcoding/tests/acp/test_session_fork.py::test_initialize_advertises_session_fork_capability` | 契约/行为锚定 |
| ACP SDK `session/fork` 路由到 `fork_session` | `aixcoding/tests/acp/test_session_fork.py::test_router_dispatches_standard_session_fork` | 契约/行为锚定 |
| 复制**活跃** Chat 会话并激活副本、原会话不受影响 | `aixcoding/tests/acp/test_session_fork.py::test_fork_active_session_succeeds_and_activates_copy` | 端到端/行为锚定 |
| 复制**非活跃**（磁盘已保存）Chat 会话并保留历史与 trajectory prelude | `aixcoding/tests/acp/test_session_fork.py::test_fork_inactive_session_succeeds_and_writes_prelude` | 端到端/行为锚定 |
| 副本支持 `session/load` 复用已激活会话并重放历史 | `aixcoding/tests/acp/test_session_fork.py::test_forked_session_supports_subsequent_load_replay` | 端到端/行为锚定 |
| 运行中回合拒绝复制 | `aixcoding/tests/acp/test_session_fork.py::test_fork_rejects_active_turn` | 边界 |
| 空会话拒绝复制（活跃与非活跃） | `aixcoding/tests/acp/test_session_fork.py::test_fork_rejects_empty_session` | 边界 |
| Workflow 会话拒绝复制 | `aixcoding/tests/acp/test_session_fork.py::test_fork_rejects_workflow_session` | 边界 |
| 不存在会话 / 跨 cwd / 相对路径 cwd 拒绝复制且不写孤立副本 | `aixcoding/tests/acp/test_session_fork.py::test_fork_rejects_missing_or_mismatched_cwd` | 边界 |
| 激活后通知推送失败时自动关闭新会话不泄漏 | `aixcoding/tests/acp/test_session_fork.py::test_fork_closes_new_session_if_post_open_send_fails` | 异常清理 |

## 异常与降级路径

- 活跃会话复制触发 `on_session_fork` 返回 `Error` 时，转为 JSON-RPC `-32602`（`invalid_params`）并附带明确原因。
- 非活跃会话写入 trajectory fork prelude 失败时（如只读/异常），记录 detail 日志但不阻塞已落盘的合法副本激活（与上游 `record_fork` 降级语义一致）。
- `load_session` 之后任意推送/校验抛错时，必须 `close(new_session_id, expected=session)`，保证活跃会话表无残留。

## 手工验证步骤（若需）

```bash
uv run pytest aixcoding/tests/acp/test_session_fork.py -v
uv run pytest tests/app/acp/test_server_capabilities.py -v
uv run python aixcoding/tools/verify.py --smart --paths src/chrys/app/acp/server.py src/chrys/app/aixcoding/acp/session_fork.py
uv run python aixcoding/tools/check_docs.py
uv run python aixcoding/tools/gen_customizations.py --strict
```
