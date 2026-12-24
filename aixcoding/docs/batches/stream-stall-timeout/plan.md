# 任务清单：流式看门狗默认超时 300 秒提升为 600 秒（stream-stall-timeout）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**2026-12-24 方案简化（已实现并验证，待责任人重签 design 与新 ADR）**：责任人拍板撤回原「消费端 4 处
映射 + 定制模块 `stream_stall.py`」方案（含 PR #197 上的两个提交 `4d72d001`、`213c60f9`），改为
「源默认值单一来源」：

- `schema.py`：`ModelProfile.http_read_timeout` 默认 300 → 600（唯一默认值）；
- `loader.py`：`_coerce_float` 默认值引用 `ModelProfile.http_read_timeout`（去掉第二份字面量 300.0）；
- `screen.py`：TUI 表单留空兜底引用 `str(ModelProfile.http_read_timeout)`（去掉第三份字面量 "300.0"）；
- `tests/service/profiles/models/test_loader.py`：上游默认值断言同步 600.0；
- 删除旧方案代码：`src/chrys/kernel/aixcoding/stream_stall.py`、`aixcoding/tests/stream_stall/*`（6 个旧测试文件）、
  4 处上游接线（clients.py / builder.py / tools.py / agent_node_build.py 恢复上游原文）；
- 新增定制测试 `aixcoding/tests/stream_stall/test_default_timeout.py`（8 条行为锚定测试）。

上游改动 4 文件 `+9/−4`。验证记录见 `verification.md` 2026-12-24 节。下一步：责任人重签 `design.md`
与新 ADR `standards/adr/stream-stall-timeout--schema-default-600.md`（R2 清单变更）；签认后提交并
`git push --force-with-lease` 更新 PR #197；新方案的双 AI 自审由责任人安排（评审 AI 需与开发 AI 不同）。

## 待办

- [x] 阅读开发规范与目录规范，确认管线要求
- [x] 首版方案（消费端 4 处接线）设计与实现、双 AI 自审、签认、提交（PR #197，提交 4d72d001 / 213c60f9）
- [x] 2026-12-24 责任人拍板：撤回消费端映射，改为 schema 默认值单一来源方案
- [x] 撤回旧方案代码（删除 stream_stall.py 与旧定制测试目录，4 处上游接线还原）
- [x] 实现新方案：schema.py 默认 600；loader.py、screen.py 引用 schema 默认值；test_loader.py 断言 600
- [x] 新增定制测试 `aixcoding/tests/stream_stall/test_default_timeout.py`（8 passed）
- [x] 更新 requirements / design（草案待重签）/ test-plan / 新 ADR（草案待签）/ plan / verification
- [ ] 责任人签认 `design.md` 与 `standards/adr/stream-stall-timeout--schema-default-600.md`
- [ ] 新方案双 AI 自审（自审记录追加进 `self-review.md`）
- [ ] 本地提交并 `git push --force-with-lease` 更新 PR #197（PR 描述同步新方案）
- [ ] `check_docs.py --closure` 全绿（签认后草案 error 消除）

## 挂起与备忘

- 旧方案（已撤回）的 4 个定制点 id 已移入 design「退役记录」；
  `standards/adr/stream-stall-timeout--legacy-300-to-600.md` 头部状态已改为「被取代（被
  ADR-stream-stall-timeout--schema-default-600 取代）」，正文一字未改（§6 决策更新流程）。
- 已撤回旧方案的环境变量开关、detail 日志与降级机制全部取消；不再有 `AIXCODING_STREAM_STALL_TIMEOUT`。
- TUI 兜底 `screen.py:2431` 的 `or "300.0"` 已改为引用 schema 默认值（责任人 2026-12-24 明确指示）。
- 只有 1 个默认值来源后，后续调整默认超时只需改 `schema.py` 一处。
- `tests/orchestration/workflows/test_package_trust.py` 在 Windows 长路径下失败为环境既有问题（干净 HEAD
  同样复现），与本批无关。
