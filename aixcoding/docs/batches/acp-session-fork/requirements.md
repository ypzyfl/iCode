# 需求：ACP 会话复制暴露与桌面端对接说明（acp-session-fork）

> 活文档：随时更新、不签认（git 留痕）；意图确认由 design 签认承载。

## 背景与问题

桌面端项目需要接入 iCode 的**会话复制（Session Fork）**与**会话回退（Session Rollback）**两项能力。经核查最新 `main_aixcoding_cli`（基于上游 0.41.0）：

- **会话回退**已通过 ACP 完整暴露（`session/rollback` RPC、`chrys/rollback_result` 通知、`chrys/session_runtime` 中的 `availableRollbackTurns`、`session/mutations`、`session/diff`），桌面端可直接调用；
- **会话复制**仅在内核/引擎/存储层与 TUI 中可用（`SessionFork` / `SessionForked` 事件、`JsonFileStateStore.fork_session`、`service/trajectory/fork.py`），尚未通过 ACP 服务端暴露，导致桌面端无法调用。

本次任务需以**最小上游改动**在 ACP 侧补齐会话复制能力，并产出一份覆盖**会话复制 + 会话回退**的完整桌面端对接说明文档。

## 目标与非目标

- 目标：
  1. 在 ACP 服务端通过标准 ACP `session/fork` 暴露会话复制能力，并在 `initialize` 的 `agentCapabilities.sessionCapabilities.fork` 中声明能力。
  2. 支持复制**当前活跃会话**与**磁盘已保存的非活跃会话**（均须为 Chat 会话且有真实消息、cwd 匹配），复制完成后自动激活新会话并返回 `ForkSessionResponse`（含 `sessionId`、`modes`、`models` 及 `_meta.chrys.parentSessionId`）。
  3. 完整复刻既有会话复制边界与保护：运行中回合拒绝复制、空会话拒绝复制、Workflow 会话拒绝复制、未知/跨工作区会话拒绝复制，且保留 trajectory fork prelude 与 workspace 归属。
  4. 将业务逻辑收敛至定制模块 `src/chrys/app/aixcoding/acp/session_fork.py`，上游改动控制在最小单文件接线面。
  5. 输出面向桌面端的完整 ACP 对接说明文档（同时覆盖会话复制与会话回退）。
- 非目标：
  - 不修改桌面端代码（本仓仅提供服务端暴露与对接文档）。
  - 不修改上游既有 `session/rollback` 语义与接口。
  - 不修改上游 `JsonFileStateStore.fork_session` 或引擎 `on_session_fork` 核心逻辑。
  - 不新增第三方依赖。

## 用户场景

1. **活跃会话分叉**：用户在桌面端当前对话中点击"复制会话"，桌面端调用 `session/fork`，服务端先落盘保存当前状态并创建独立副本会话、激活该副本会话后返回新 `sessionId`；原会话与副本会话后续对话互不干扰。
2. **历史会话复制**：用户在桌面端历史会话列表中对未加载的旧会话点击"复制会话"，桌面端调用 `session/fork`，服务端校验 cwd 与会话非空后复制磁盘状态、补写 trajectory prelude 并激活副本会话，桌面端可立即切换并继续对话。
3. **异常与边界拦截**：对空会话、正在运行回合的会话、Workflow 会话、不存在或跨 cwd 的会话发起 `session/fork`，服务端返回明确的 JSON-RPC `-32602` 错误且不产生孤立副本文件。

## 验收标准

- [ ] `initialize` 响应的 `agentCapabilities.sessionCapabilities.fork` 非空（声明支持 `session/fork`）。
- [ ] 通过 ACP 协议调用 `session/fork` 可复制**活跃** Chat 会话：返回新 `sessionId`、`modes`、`models` 与 `_meta.chrys.parentSessionId`，新会话已激活且可直接 `session/prompt` / `session/history` / `session/load`，原会话保持活跃且状态不受影响。
- [ ] 通过 ACP 协议调用 `session/fork` 可复制**非活跃**（已保存于磁盘）Chat 会话：返回新 `sessionId` 并激活新会话，历史消息、trajectory fork prelude 与 workspace 归属完整保留。
- [ ] 边界场景正确拒绝（JSON-RPC `-32602`）且不残留孤立文件或泄漏活跃会话：运行中回合、空会话、Workflow 会话、不存在会话、cwd 不匹配会话、非法相对路径 `cwd`。
- [ ] 上游改动仅限已批准的 R2 清单且标注 R3 标记；定制测试全部通过，`check_docs.py` 与 `gen_customizations.py --strict` 通过。
- [ ] 产出桌面端对接说明文档 `aixcoding/docs/batches/acp-session-fork/desktop-integration-guide.md`，完整说明会话复制与会话回退的协议、参数、响应、通知、错误码与调用时序。

## 开放问题

- 无（已明确范围与协议选型，详见 `design.md` 与 `ADR-acp-session-fork--standard-session-fork-contract`）。
