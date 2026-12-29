# 需求：禁止无头执行命令（headless-mode-ban）

> 活文档：随时更新、不签认（git 留痕）；意图确认由 design 签认承载。

## 背景与问题

当前 iCode 提供无头（不启动 TUI、no user interaction）执行入口：`icode run`、`icode workflow run`、`icode rsi eval/optimize`。这些入口会绕过工具审批并以无界面方式运行 Agent，不符合本 fork 希望“只用 TUI 或桌面端 ACP 交互”的产品口径。

需求已与责任人确认（2026-12-25）：

- 禁止**无头执行类**命令：`run`、`workflow run`、`rsi eval`、`rsi optimize`；
- 保留其它入口与能力（包含管理类命令、`rsi start`、TUI、`serve`、`acp`）；
- 不影响桌面端通过 `icode acp` 调用引擎；
- 尽量不改上游代码；
- 无终端（无 TTY）下启动 TUI 的行为不做改造，维持现状。

## 目标与非目标

- 目标：
  - CLI 入口拒绝 `run`、`workflow run`（含复数别名 `workflows run`）、`rsi eval`、`rsi optimize`，返回非 0 并在 stderr 给出明确中文提示；
  - 拦截发生在任何命令逻辑、参数解析、配置加载和 Agent 启动之前；
  - 其它所有命令、TUI、`serve`、`acp` 的行为与现状一致；
  - 尽量不改上游代码；确需改动时只保留最小接线，上游产品代码与测试改动均走 R2 审批（当前为 `src/chrys/app/cli/app.py::main()` 1 处通用预检钩子接线）。
- 非目标：
  - 不禁用 `workflow list`、`workflow validate`、无子命令 `workflow`（默认 list）；
  - 不禁用 `rsi start` 及 `rsi create/list/get/tree/delete/dataset validate/install`；
  - 不禁用 `agent`、`model`、`approval`、`hook`、`workspace`、`trajectory`、`install`、`uninstall`；
  - 不修改 `icode acp`（桌面端）、`icode serve`（浏览器版 TUI）；
  - 不改变默认 `icode` TUI 启动行为（包括无终端环境下维持现状）；
  - 不隐藏/删除 `--help` 中的命令文案（不改上游 parser）；
  - 不做运行时可配置开关或环境变量开关；
  - 不处理通过直接 `import` 子命令模块调用 `main()` 的 Python 内部调用（仅约束 `icode` CLI 入口）。

## 用户场景

1. 用户在终端敲 `icode run "…" -a Code` → 直接被拒绝，stderr 输出无头模式禁用提示，不调用模型。
2. 桌面端以 `icode acp --agent Code --approval manual` 启动 ACP stdio 服务 → 行为不变，`initialize` 正常响应。
3. 用户在终端敲 `icode workflow list` / `icode rsi start` / `icode agent list` → 与改造前一致可用。
4. 用户在真实终端敲 `icode` → 正常进入 TUI。

## 验收标准

- [x] `icode run` 任意参数（含参数不完整）均被拒绝，非 0 退出，stderr 为无头模式禁用提示，不进入 run 逻辑；
- [x] `icode workflow run …` 与 `icode workflows run …` 均被拒绝；`workflow list`、`workflow validate`、无子命令 `workflow`、`workflow --help` 仍正常；
- [x] `icode rsi eval …`、`icode rsi optimize …` 被拒绝；`rsi start`、`rsi list`、`rsi dataset validate`、`rsi --help` 等仍正常；
- [x] 保留命令全部保持原行为：`agent`/`model` 等管理命令、顶层 `--help`/`--version`、默认 TUI（含 `__tui_subprocess__`）、`serve`、`acp`；
- [x] `acp` 在无 TTY 管道下 `initialize` 正常返回 JSON-RPC 响应；
- [x] 无终端（无 TTY）启动 TUI 维持现状，不新增拦截；
- [x] 上游产品代码仅含经 R2 批准的 1 处通用预检钩子接线（`src/chrys/app/cli/app.py::main()`，+4 行含 1 行 marker）；上游测试与工具适配共 10 个文件，仅限经 R2 批准的条目：`scripts/check_wheel.py` 的拒绝契约探测与 UTF-8 输出编码统一、`tests/app/cli/test_app.py` 中 `run` 分发用例的断言适配、8 个 guard 回归/沙箱探测文件对无头守卫的局部隔离（使用公共辅助 `aixcoding/tests/headless_mode/guard_isolation.py` 或子进程脚本内等价隔离）；
- [x] 新增定制测试覆盖上述行为并全部通过；A/B/C 场景（禁用 / 保留 / ACP 与 serve 不受影响）手工/子进程验证通过（记录见 `verification.md`；C-03 `serve` 浏览器端到端未自动化）；
- [x] 文档管线（design / ADR / test-plan / plan / verification / self-review）按规范闭环。

## 开放问题

- 无（2026-12-25 已确认：保留 `rsi start`、保留 `workflow list/validate`、无终端 TUI 维持现状、`acp` 不受影响、尽量不改上游代码）。
