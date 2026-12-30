# 设计：ACP 会话复制暴露与桌面端对接说明（acp-session-fork）

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认。校验：uv run python aixcoding/tools/check_docs.py
-->

- 责任人：兰荣达
- 状态：已确认
- 确认日期： 2026-12-29
- 确认意见： 无

## 方案概述

利用项目已启用的 ACP SDK 标准 `session/fork` 路由（`src/chrys/app/cli/acp.py` 已传 `use_unstable_protocol=True`，`acp.agent.router` 已内置 `session/fork -> agent.fork_session`），在**单个上游文件** `src/chrys/app/acp/server.py` 保留最小接线点，将全部编排逻辑外置到定制模块 `src/chrys/app/aixcoding/acp/session_fork.py`（app 档，ADR-0011）。

```
Desktop Client ── JSON-RPC "session/fork" (sessionId, cwd, additionalDirectories?, mcpServers?) ──▶ ChrysAcpServer.fork_session (上游最小接线)
                                                                                                            │
                                                                                                            ▼
                                                                                     src/chrys/app/aixcoding/acp/session_fork.py
                                                                                      ├─ 活跃会话分支：
                                                                                      │    1. 校验 cwd 匹配 & 串行化锁（mutation_lock + reserve_turn + prompt_lock）
                                                                                      │    2. 订阅 SessionForked / Error 并发布 SessionFork(session_id)
                                                                                      │       → 复用上游 engine.on_session_fork（落盘、fork_session、trajectory prelude、workspace 归属）
                                                                                      └─ 非活跃会话分支：
                                                                                           1. 校验 cwd 绝对路径与会话归属、非空、Chat 类型
                                                                                           2. asyncio.to_thread(state_store.fork_session, canonical_id, last_surface=ACP)
                                                                                           3. 写入 trajectory fork prelude（service.trajectory.fork.record_fork）+ 复制 workspace 归属
                                                                                                            │
                                                                                                            ▼
                                                                                      4. manager.load_session(cwd, new_session_id, additionalDirectories, mcpServers)
                                                                                      5. 挂载 title / nested-wait 监听，推送 warnings / runtime_update / plan / workspace_commands
                                                                                      6. 返回 ForkSessionResponse(sessionId, modes, models, _meta={chrys: {parentSessionId}})
```

关键设计决策：

1. **标准 ACP `session/fork` 而非私有扩展方法**：
   - `acp` SDK 已定义 `ForkSessionRequest`、`ForkSessionResponse`、`SessionForkCapabilities` 及 `Agent.fork_session` 路由，且 `chrys acp` 已启用 `use_unstable_protocol=True`。
   - `initialize` 在 `SessionCapabilities` 中声明 `fork=acp_schema.SessionForkCapabilities()`，不修改 `ACP_EXTENSION_METHODS` / `ACP_EXTENSION_NOTIFICATIONS` / `ACP_EXTENSION_API_VERSION`，`tests/app/acp/test_server_capabilities.py` 无需改动。
2. **不于 `session/fork` 响应前重放历史（避免未知 `sessionId` 竞态）**：
   - `session/fork` 激活新会话后，与 `new_session` 对齐：挂载标题/取消监听，推送 `warnings`、`chrys/runtime_update`、`plan` 与 `available_commands_update`，随后返回 `ForkSessionResponse`（含新 `sessionId`）。
   - 不在 `ForkSessionResponse` 返回之前向客户端推送大量 `replay_session_history` 块（客户端此时尚未收到新 `sessionId`）。客户端收到新 `sessionId` 后可按需：① 直接复用 UI 已有父会话消息并立即 `session/prompt`；② 调 `session/history` 拉取结构化历史；③ 调 `session/load`（复用已激活会话、零重启开销并触发完整标准 ACP 历史重放）。
3. **活跃与非活跃会话双路径**：
   - **活跃会话**：通过 `manager._mutating_session(session)`（复刻上游 `audit_runtime` 兜底）+ `reserve_turn()` + `prompt_lock` 串行化（`reserve_turn()` 在 `prompt_lock` 全程持有，复制期间并发 `session/prompt` 直接返回 `-32602` 拒绝而非排队），校验 `cwd` 后通过 `EventBus` 发布 `SessionFork`，100% 复用上游 `on_session_fork`（等待 agent load 空闲、落盘保存、空会话检查、`fork_session`、trajectory prelude、workspace 归属）。
   - **非活跃会话**：复用 `manager._resolve_active_session`（含 `_reject_closing`）与 `manager._resolve_session_meta`（精确规范 ID 或 12 字符短 ID；并先查 `state_store.load_session_meta` 使直接传入 Workflow 会话 ID 时返回明确的 Chat-only 报错而无需额外扫描 `list_sessions(kind="workflow")`），经 `StateStore.fork_session` 与 `service/trajectory/fork.py::record_fork`（检查返回 `bool` 并对 `False` 记 detail 日志）完成复制；先完成 `cwd` / `additionalDirectories` / `mcpServers` 与非空校验再写盘，避免产生孤立副本。
4. **失败清理原子性**：若 `load_session` 激活新会话之后、响应返回之前的任何步骤失败（或任务取消），立即 `await manager.close(session.session_id, expected=session)`，防止泄漏无人引用的活跃会话。

## 备选方案对比

| 方案 | 优点 | 缺点 | 升级冲突面（文件数×行数×耦合度，R1） | 结论 |
|---|---|---|---|---|
| **A（采纳）**：标准 ACP `session/fork` + 逻辑全外置 `src/chrys/app/aixcoding/acp/session_fork.py` | 符合 ACP 标准规范与 `frontend-api.md` 原则 2；SDK 已内置路由无需改 CLI；不触碰 `ACP_EXTENSION_METHODS` 和能力钉死测试；上游仅改 1 文件 | 桌面端须按标准 ACP `session/fork`（无下划线前缀）调用 | **极低**：1 个上游文件（`server.py`），约 +22 行，零修改既有逻辑流 | **采纳** |
| B：新增 Chrys 私有扩展方法 `_session/fork`（写入 `ACP_EXTENSION_METHODS`） | 与 `session/rollback` 同属 `ext_method` 通道 | 违背 `frontend-api.md` "Prefer standard ACP"；与 SDK 内置标准方法背离；未来上游实现标准 `session/fork` 时桌面端需迁移；需改动能力列表与分派链 | 中：1 个上游文件，多处修改元组/分派且与未来标准冲突 | 否决 |
| C：同时修改 `server.py` 与 `session_manager.py`（在 `AcpSessionManager` 新增 `fork_session` 方法） | 内部 helper 复用略直接 | 上游文件数翻倍（2 个文件），`session_manager.py` 本身变更频繁，rebase 冲突风险高 | 中高：2 个上游文件，约 +60 行 | 否决（R1：单文件接线已可通过公开 API 干净完成） |

## 上游改动清单（R2；无上游改动则删除本节）

| 文件 | 改什么 | 预估行数 | 标记注释位置 |
|---|---|---|---|
| `src/chrys/app/acp/server.py` | ① `initialize()` 的 `SessionCapabilities(...)` 中新增 `fork=acp_schema.SessionForkCapabilities(),`（2 行：1 标记 + 1 代码）；② `ChrysAcpServer` 类内新增 `async def fork_session(...)` 方法（约 20 行：签名 + lazy import 调用 `chrys.app.aixcoding.acp.session_fork.handle_fork_session`） | 约 +22 / −0 | ① `# AIxCoding acp: advertise session/fork capability (src/chrys/app/aixcoding/acp/session_fork)`<br>② `# AIxCoding acp: session/fork handler (src/chrys/app/aixcoding/acp/session_fork)` |

R1 自查（必答）：

- **能否完全不改上游？** 不能。ACP SDK 经结构化路由调用 `ChrysAcpServer.fork_session` 并读取 `initialize()` 返回的 `SessionCapabilities.fork`，若不改 `server.py`，客户端既无法发现能力也无法路由请求（运行时 monkey-patch 属禁止的静默 patch）。
- **业务逻辑是否已全部外置到定制模块？** 是。活跃/非活跃分支判断、cwd 校验、回合并发栅栏、`SessionFork` 事件收发、非活跃会话 fork + trajectory prelude + workspace 归属、激活新会话后的 watcher 与通知推送、失败清理与响应组装全部在 `src/chrys/app/aixcoding/acp/session_fork.py`。
- **接线点是否已最小化？** 是。仅修改 `src/chrys/app/acp/server.py` 1 个上游文件（2 个相邻度独立的结构性位置：能力声明 + 入口方法），不改 `session_manager.py`、`cli/acp.py` 及任何上游测试文件。
- **逐行归属**：`server.py` 第 1 处（2 行）为 `SessionCapabilities.fork` 声明，属上游握手构造器必留字段；第 2 处（约 20 行）为 `ChrysAcpServer.fork_session` 协议入口签名、lazy import 与单行委托调用（传入 `self` 与请求参数），无任何业务逻辑可继续外移。
- **硬约束**：`fork_session` 为结构性协议接线（失败应显式返回 JSON-RPC 错误而非静默吞错），方法内 lazy import `handle_fork_session`；标记注释遵循 R3 规范。

## 对上游隐式行为的假设

1. **`chrys acp` 已启用 `use_unstable_protocol=True`**：`src/chrys/app/cli/acp.py:189` 构造 `AgentSideConnection` 时固定传入 `use_unstable_protocol=True`，使 `acp.agent.router` 自动将 `session/fork` 路由到 `ChrysAcpServer.fork_session`。失效表现：客户端调用 `session/fork` 返回 `Method not found`。验证：定制集成测试通过真实 `AgentSideConnection` / router 路径调用 `session/fork`。
2. **`on_session_fork` 在 `SessionFork` 事件发布后内联执行并发布终态事件**：`EventBus.publish()` 内联 await `subscribe()` 处理器（`AGENTS.md` 契约），`session_lifecycle.py::on_session_fork` 完成后必发布 `SessionForked` 或 `Error(code="session_fork_*")` 之一。失效表现：`fork_session` 收不到结果而报错。验证：行为锚定测试真实触发 `SessionFork` 链路。
3. **`JsonFileStateStore.fork_session` 校验非 Chat 会话并原子写盘**：`service/state/_fork.py` 在写盘前拒绝非 Chat 会话，使用临时目录 + `os.replace` 原子发布并更新 MRU。失效表现：非 Chat 会话被错误复制或残留脏目录。验证：行为锚定测试真实调用 `JsonFileStateStore.fork_session`。
4. **`AcpSessionManager.load_session` 对已激活会话幂等重放且不重启引擎**：客户端在 `session/fork` 后若调用 `session/load(sessionId=new_id, cwd=...)`，`load_session` 复用已激活会话（`reused_existing=True`）并重放历史。失效表现：桌面端二次 `load` 报错或重复建 host。验证：定制集成测试覆盖 `session/fork` 后接 `session/load` 与 `session/prompt`。
5. **`ChrysAcpServer` 生命周期辅助方法签名稳定**：`session_fork.py` 复用 `ChrysAcpServer` 既有受保护方法（`_watch_session_titles`、`_watch_nested_wait_cancellations`、`_send_warning`、`_send_runtime_update`、`_send_plan_update`、`_send_workspace_commands`、`_session_mode_state`、`_session_model_state`、`_session_opened`）以保持与 `new_session` / `load_session` 完全一致的会话初始化契约；升级时通过定制测试直接核对这些方法存在且行为一致。

## 定制点登记预告

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
|---|---|---|---|---|---|---|
| acp-session-fork:capability | src/chrys/app/acp/server.py | AIxCoding acp: advertise session/fork capability | 1 | `ChrysAcpServer.initialize` / `acp_schema.SessionCapabilities.fork` | 低 | 〔上游已等价实现〕上游 `ChrysAcpServer.initialize` 已原生声明 `SessionCapabilities.fork` |
| acp-session-fork:handler | src/chrys/app/acp/server.py | AIxCoding acp: session/fork handler | 1 | `ChrysAcpServer.fork_session` / `AcpSessionManager.load_session` / `SessionFork` / `JsonFileStateStore.fork_session` | 中 | 〔上游已等价实现〕上游 `ChrysAcpServer` 已原生实现 `fork_session` 且支持活跃与非活跃会话复制 |

## 风险与最坏情况

- **风险 1：活跃会话并发回合竞态** — 若复制期间有新 `session/prompt` 并发进入，可能导致落盘状态不一致。缓解：复用与 `rollback` 相同的 `mutation_lock` + `reserve_turn()` + `prompt_lock` 栅栏，在锁内检查 `execution_busy()`。
- **风险 2：新会话激活后推送失败导致会话泄漏** — 若 `load_session` 已注册新会话但后续通知推送抛出异常或被取消，会导致孤立活跃会话驻留内存。缓解：`try ... except BaseException` 中立即 `await manager.close(session.session_id, expected=session)`。
- **风险 3：上游未来新增原生 `fork_session`** — 升级合入时 `server.py` 出现直接文本冲突（显式可见），按 `UPGRADE-RUNBOOK.md` 对比上游语义与我方契约后交责任人裁决是否淘汰定制点。
- **回滚方式**：移除 `src/chrys/app/acp/server.py` 2 处标记代码并删除 `src/chrys/app/aixcoding/acp/session_fork.py` 与 `aixcoding/tests/acp/test_session_fork.py` 即可零残留回滚。

## ADR 判定

按 `DEVELOPMENT.md §6` 判定 checklist 逐项核对：

1. **有被认真考虑但否决的备选方案？** 是（标准 ACP `session/fork` vs 私有扩展 `_session/fork`；以及响应前不重放历史 vs 内联重放）。
2. **撤销代价高（对外契约）？** 是（桌面端将直接依赖 `session/fork` 协议契约与 `_meta.chrys.parentSessionId`）。
3. **约束未来工作模式，后来者会问"为什么这么做"？** 是。
4. **依赖上游非公开接口或行为？** 部分（依赖 `ChrysAcpServer` 内部会话激活辅助方法与 `use_unstable_protocol=True`）。

结论：命中 ①②③，已在全局 `aixcoding/docs/standards/adr/` 新建 `ADR-acp-session-fork--standard-session-fork-contract`。
