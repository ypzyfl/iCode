# ADR-acp-session-fork--standard-session-fork-contract：采用标准 ACP `session/fork` 协议暴露会话复制能力

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认；被取代时由新 ADR 回指，本文状态行改为：被取代（被 ADR-<batch-slug>--<decision-slug> 取代）——括号内即后继 ID（check_docs 按此格式校验）。
校验：uv run python aixcoding/tools/check_docs.py
-->

- 责任人：兰荣达
- 状态：已确认
- 确认日期： 2026-12-29
- 确认意见：无

> 本文为决策时点快照；现行规则以 `DEVELOPMENT.md §3（R1/R2）` 与 `src/chrys/app/acp/doc/frontend-api.md` 为准。

## 背景

桌面端需要通过 ACP 调用 iCode 已有的会话复制（Session Fork）与会话回退（Session Rollback）能力。当前 `main_aixcoding_cli` 已通过扩展方法 `session/rollback` 暴露会话回退，但尚未暴露会话复制。

所依赖的 ACP Python SDK 已内置标准 `session/fork` 协议类型（`ForkSessionRequest`、`ForkSessionResponse`、`SessionForkCapabilities`）及路由（`acp.agent.router`），且 `src/chrys/app/cli/acp.py` 已传入 `use_unstable_protocol=True`。需确定对外暴露协议形态以及历史重放行为。

## 决策

1. **协议形态**：采用标准 ACP `session/fork`（在 `initialize` 的 `agentCapabilities.sessionCapabilities.fork` 声明支持，方法名 `session/fork`，无下划线前缀），而非 Chrys 私有扩展方法 `_session/fork`；响应为标准 `ForkSessionResponse(sessionId, modes, models)`，并在 `_meta.chrys.parentSessionId` 附带规范父会话 ID。
2. **生命周期与历史重放**：`session/fork` 同时支持活跃会话与磁盘非活跃会话，复制完成后立即在 `AcpSessionManager` 激活新会话，并按 `new_session` 契约推送 `warnings`、`chrys/runtime_update`、`plan` 与 `available_commands_update`，但**不在 `ForkSessionResponse` 返回前推送 `replay_session_history`**。桌面端拿到新 `sessionId` 后可直接继续对话、调 `session/history` 拉取历史，或调 `session/load`（复用已激活会话并触发标准历史重放）。

## 理由

1. **遵循标准优先原则**：`src/chrys/app/acp/doc/frontend-api.md` 明确要求优先使用标准 ACP，仅在标准无对应概念时退回私有扩展。采用标准 `session/fork` 既与 ACP SDK 原生对齐，也能在未来上游实现原生 `session/fork` 时无缝过渡，桌面端无需迁移协议。
2. **最小化上游改动面（R1）**：无需修改 `ACP_EXTENSION_METHODS`、`ACP_EXTENSION_NOTIFICATIONS`、`ACP_EXTENSION_API_VERSION` 或上游能力钉死测试 `test_server_capabilities.py`，仅在 `server.py` 增加 2 处极小接线点。
3. **否决私有扩展 `_session/fork`**：与 SDK 已存在的标准方法冲突，增加未来上游升级后的双轨维护成本。
4. **否决响应前内联重放历史**：在 `ForkSessionResponse` 到达客户端之前，客户端尚不知晓新 `sessionId`，提前推送大量带新 `sessionId` 的 `session/update` 历史块易导致客户端丢弃或乱序缓存；而 `session/load` 对已激活会话天然幂等且不重启引擎，按需拉取/重放更安全。

## 后果

- 桌面端对接会话复制时，检查 `agentCapabilities.sessionCapabilities.fork` 存在后直接发送标准 JSON-RPC 请求 `session/fork`（而非 `_session/fork`），同时继续使用 `_session/rollback`（经 `ext_method("session/rollback", ...)`）调用会话回退。
- 后续上游若原生实现 `session/fork`，升级评估时需逐项核对上游是否支持非活跃会话、是否内联重放历史以及 `_meta.chrys.parentSessionId` 字段，确认等价后再经责任人裁决淘汰定制点。
