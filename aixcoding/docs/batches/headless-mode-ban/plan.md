# 任务清单：禁止无头执行命令（headless-mode-ban）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**已完成**（2026-12-28）：design、ADR 与 self-review 已签认（2026-12-28）；实现、定制测试、手工/子进程验收、双 AI 评审（`self-review.md`）与文档闭环（`check_docs.py --closure`、`gen_customizations.py --strict`）均已完成并提交（分支 `feat/headless-mode-ban`）。

## 待办

- [x] 调研无头模式启动方式与无终端 TUI 行为（结论落 `requirements.md`、`design.md` 与 `verification.md` 手工验收节）
- [x] 责任人确认范围（2026-12-25）：禁 `run` / `workflow run` / `rsi eval` / `rsi optimize`；保留 `workflow list/validate`、`rsi start` 及管理命令、TUI、`serve`、`acp`；无终端 TUI 维持现状；尽量不改上游代码
- [x] 起草 `requirements.md` / `design.md` / `test-plan.md` / `plan.md` 与 ADR 草案
- [x] 责任人审阅并签认 `design.md`（含 R2 上游测试适配表）与 `ADR-headless-mode-ban--startup-command-gate`（2026-12-28）
- [x] 实施：新增 `src/chrys/app/aixcoding/startup/command_guard.py` 并在 `aixcoding_startup()` 首部接入
- [x] 实施：按 R2 批准更新 `tests/app/cli/test_app.py` 的 `run` 分发用例（带 AIxCoding marker）
- [x] 实施：新增定制测试 `aixcoding/tests/headless_mode/`（纯逻辑 + 真实 `cli_app.main()` 行为锚定）
- [x] 验证：按 `test-plan.md` 执行自动化与手工场景，结果追加 `verification.md`
- [x] 双 AI 自审：产出 `self-review.md`（提 PR 前，模板见 standards/templates/self-review.md）
- [x] 文档闭环与交付：`check_docs.py`（含 closure）、`gen_customizations.py --strict`、ruff/format/ty 通过；已提交 `feat/headless-mode-ban`

## 挂起与备忘

- 上游改动范围（0.41.0 合并后方案 A）：产品代码 1 文件 `src/chrys/app/cli/app.py`（+4 行含 1 行空行与 marker，`_enable_sandbox()` 之前调用通用预检钩子 `aixcoding_preflight`）；另 2 个 R2 文件（`tests/`、`scripts/` 视同上游）——`tests/app/cli/test_app.py` 1 条测试适配，以及 `scripts/check_wheel.py` 的 wheel 探测适配（守卫拒绝 `run --help`，原帮助探测必然失败，评审 blocker-2）。`design.md` 正文已按方案 A 修订，R3 新增项已由责任人签认（确认意见「同意新增的 R3 项」）；ADR r3 已签认（2026-12-29）。待办：`design.md` 与 ADR r3 签认之后又补充了 `workflow -- run` 拦截规则，需责任人再次确认。
- 已确认不做：无终端 TUI 拦截、隐藏 `--help` 中的禁用命令文案、`rsi start` 禁用、管理子命令禁用、直接 Python 模块调用的拦截。
- 现状环境提示：`~/.chrys/settings.yaml` 的 `model.catalog.base_url` unknown-key warning 为既有噪音，与本批次无关。
- 无终端（无 TTY）TUI 行为仅作基线观察，不参与验收。
