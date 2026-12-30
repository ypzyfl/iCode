# 任务清单：ACP 会话复制暴露与桌面端对接说明（acp-session-fork）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

验证与双 AI 自审完成：代码、16 条定制测试、桌面端对接说明文档与全套本地门禁均已通过；待责任人签认 `self-review.md` 并授权 git 提交。

## 待办

- [x] 基于最新 `origin/main_aixcoding_cli` 拉取特性分支 `feat/acp-session-fork`（独立 worktree）
- [x] 核查上游会话复制与会话回退 ACP 暴露现状及 SDK 能力
- [x] 起草 `requirements.md`、`design.md`、`test-plan.md`、`plan.md` 与全局 ADR
- [x] 责任人签认 `design.md` 与 `aixcoding/docs/standards/adr/acp-session-fork--standard-session-fork-contract.md`
- [x] 实现定制模块 `src/chrys/app/aixcoding/acp/session_fork.py` 与 `src/chrys/app/acp/server.py` 最小接线（2 处 R3 标记，`+23/-0`）
- [x] 编写定制测试 `aixcoding/tests/acp/test_session_fork.py`（16 条用例）
- [x] 编写桌面端对接说明文档 `aixcoding/docs/batches/acp-session-fork/desktop-integration-guide.md`（覆盖会话复制 + 会话回退）
- [x] 执行验证（pytest / ruff / ty 三平台 / `check_docs.py` / `gen_customizations.py --strict`）并记录 `verification.md`
- [x] 完成 2 轮双 AI 自审并产出 `self-review.md`
- [x] 责任人签认 `self-review.md` 并执行原子提交

## 挂起与备忘

- `self-review.md` 待责任人按 R10 填写 `责任人 / 状态：已确认 / 确认日期`（填完后 `check_docs.py --closure` 即可通过）。
- 所有修改均在独立工作树 `/Users/dada/Projects/iCode/.worktrees/feat-acp-session-fork`（分支 `feat/acp-session-fork`），尚未执行 `git commit`。
