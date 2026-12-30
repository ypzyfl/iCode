# 自评审记录：ACP 会话复制暴露与桌面端对接说明（acp-session-fork）

<!--
签认规则（R10 · 记录档）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认一次后，后续追加评审记录不触发重签。
双 AI 规则：评审 AI 必须与主力开发 AI 不同（不同工具或不同模型），如实记录标识。
完整操作见 SELF-REVIEW-HOWTO.md。
-->

- 责任人：兰荣达
- 状态：已确认
- 确认日期： 2026-12-30
- 确认意见：无
- 开发 AI：Gemini Neon (Medium) / Antigravity
- 评审 AI：Gemini Pro（独立只读评审子代理 `98da2740-9389-4179-ae5e-c57190321ad7`）

## 2026-12-29 评审结论：通过（2 轮评审收敛，主要问题清零）

- 轮次：2 轮（第 1 轮发现 5 项 blocker → 全量修复 → 第 2 轮复审确认清零并补齐 2 处细微项）
- 方案与实现评估：方案与动机高度一致，上游仅修改 `src/chrys/app/acp/server.py` 单文件（`+23 / −0`，2 处 R3 标记），全部业务编排外置至 `src/chrys/app/aixcoding/acp/session_fork.py`，文档与实现对齐。
- blocker 处置：
  1. `desktop-integration-guide.md` 中 `availableRollbackTurns` 误写为来自 `chrys/session_runtime` 及响应含不存在字段 `reachedTarget`/`filesFailed`、`outcome: "reverted"` → 已逐一核对 `server.py::_mutations_payload`、`_rollback_result_payload` 与 `RestoreOutcome`（`applied`/`noop`/`failed`）并全部修正，同步补齐 `_session/history` 前缀、`targetTurn == 0` 跳过 `chrys/runtime_update` 及 `session/diff` 字段说明。
  2. `closing` / `_delete_claims` 会话会落入非活跃复制路径及短 ID 锁键不一致 → 已新增 `_lookup_managed_session` 与 `_assert_not_closing_or_deleting`，并经 `AsyncExitStack` 对短于 12 字符的 selector 在解析规范 ID 后追加 `manager._saved_session_lock(meta.session_id)` 重检；验证见 `verification.md` 2026-12-29 复审后复测节。
  3. `additionalDirectories` / `mcpServers` / 空 `primary_cwd` 校验晚于写盘导致残留孤立副本 → 已前置校验并在 `load_session` 失败时清理孤立目录，同时对齐 `_request_error` 的 `-32602` / `-32603` 错误码映射；验证见 `verification.md`。
  4. 活跃会话复制错误过滤遗漏 `Error(code="workflow_active")` → 已放宽过滤覆盖 `workflow_active`，并改为从公开出口 `chrys.service.state.store` 导入 `SessionForkError`/`SessionNotFoundError` 且增加 `same_session_id` 校验；验证见 `verification.md`。
  5. 定制测试覆盖缺口与真实 `AcpSessionManager` 行为锚定 → 已扩充至 16 条用例（含真实 `AcpSessionManager._delete_claims` 行为锚定、真实 `WorkspaceRegistry` 继承、真实 `JsonFileStateStore` / `record_fork` / `build_agent_router`）；验证见 `verification.md`（265 passed）。
- 未修项（次要问题，记录供责任人确认）：
  - `aixcoding/tests/acp/test_session_fork.py` | 完整引擎启动的 `AcpSessionManager.load_session` 与 `SessionLifecycleManager.on_session_fork` 在轻量单测中仍使用轻量 manager/handler 替身（真实 `ChrysAcpServer`、`JsonFileStateStore`、`EventBus`、`build_agent_router`、`record_fork`、`WorkspaceRegistry` 及 `AcpSessionManager._delete_claims` 已真实调用） | 启动完整 `AgentEngine` 依赖模型配置与完整运行时初始化，轻量单测已覆盖协议路由、磁盘复制、锁与边界，完整端到端联调由桌面端联调与上游 CI 覆盖。
  - `src/chrys/app/aixcoding/acp/session_fork.py` | 非活跃会话空检查未单独扫描 side-questions 且缺失 `primary_cwd` 报错复用"不同工作区"提示 | 桌面端 ACP 不暴露 side-questions 且目录缺失时同样拒绝写盘，不构成风险。
