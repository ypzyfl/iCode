# ADR-headless-mode-ban--startup-command-gate：通过定制启动守卫禁用无头执行命令

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认；被取代时由新 ADR 回指，本文状态行改为：被取代（被 ADR-<batch-slug>--<decision-slug> 取代）——括号内即后继 ID（check_docs 按此格式校验）。
校验：uv run python aixcoding/tools/check_docs.py

命名与编号：文件统一放 standards/adr/<batch-slug>--<decision-slug>.md，H1 加 ADR- 前缀；
batch-slug 必须对应既有批次目录，决策 slug 在本批次内稳定且唯一。旧 NNNN-标题.md 保持兼容，
ADR-0023/0024 是最后两个旧数字编号；新 ADR 不再取全局数字高水位。

ADR 判定 checklist（出 ADR 的门槛，任一"是"；粒度是决策不是功能）：
① 有被认真考虑但否决的备选方案
② 撤销代价高（依赖方向/目录落点/数据格式/对外契约）
③ 约束未来工作模式，后来者会问"为什么"
④ 依赖上游非公开接口或行为（另登记定制清单 anchor）
反面清单（不出）：模块内实现选择、唯一合理路径、纯文档修正。

自包含快照原则：决策节完整记录当时定的机制内容，写定不改；规范演进不回改本文——
重大规则变更出新 ADR，本文标"被取代"。指向规范的引用仅作导航注记
（"本文为决策时点快照；现行以 <规范条款> 为准"），不作为决策内容。

决策更新处理：决策实质变更 → 新建 ADR 取代（背景须引用旧 ADR 并说明"什么变了"），
旧 ADR 仅改头部状态、正文不动、不触发重签；原地修改仅限错别字/链接/背景补充等
非决策性修正。
-->

- 责任人：施利利
- 状态：被取代（被 ADR-headless-mode-ban--startup-command-gate-r2 取代）
- 确认日期：2026-12-28
- 确认意见：

> 本文为决策时点快照；现行规则以 `DEVELOPMENT.md`（R1/R2/R4/R9）与 `DIRECTORY.md` §3 为准。

## 背景

本 fork 的产品口径只保留交互界面：默认 TUI（`icode`）、浏览器 TUI（`icode serve`）与桌面端 ACP（`icode acp`）。上游提供的无头执行入口——`run`、`workflow run`、`rsi eval`、`rsi optimize`——会绕过审批、无界面运行 Agent，不符合口径，需要禁用；同时必须保证 `acp` 桌面端（无 TTY 管道 stdio）与其它 CLI 命令不受影响。

需求确认（2026-12-25）：禁用范围为上述 4 个执行入口；保留 `workflow list/validate`（含默认 list）、`rsi start` 与 rsi 其它管理子命令、所有管理命令、`--help`/`--version`、`serve`、`acp`、默认 TUI（无终端启动 TUI 维持现状不改造）；尽量不改上游代码。

约束：`src/chrys/app/cli/app.py::main()` 是 `icode` 唯一 CLI 分发入口，且每次调用第一行都会执行已有定制挂接 `aixcoding_startup()`（C004，位于定制包 `src/chrys/app/aixcoding/startup/`，定制包本身无需 R2 上游改动）。分发按 `sys.argv[1:]` 的顶层/二级命令字面匹配（`_PLURAL_ALIASES` 中影响禁用集合的只有 `workflows -> workflow`）。

## 决策

在定制启动入口 `aixcoding_startup()` 最前面（`_TASKS` 循环之前）调用命令守卫 `enforce_command_guard(sys.argv[1:])`，按以下白名单/黑名单禁用：

- 拒绝：`argv[0] == "run"`；`argv[0] in {"workflow", "workflows"}` 且 `argv[1] == "run"`；`argv[0] == "rsi"` 且 `argv[1] in {"eval", "optimize"}`；
- 命中时向 stderr 输出中文提示（含“无头模式已禁用”与可用入口引导）并以 `SystemExit(2)` 退出；
- 其它参数（含空、`--help`/`--version`、未知子命令、`__tui_subprocess__`、`acp`、`serve`、所有保留命令）原样通过；
- 守卫逻辑全部落在新定制文件 `src/chrys/app/aixcoding/startup/command_guard.py`，不修改上游产品代码；`src/chrys/app/aixcoding/startup/__init__.py` 仅新增一处调用；
- 唯一上游测试适配（`tests/app/cli/test_app.py` 的 `run` 分发用例改为断言拒绝）作为 R2 条目随本批次 design 签认批准，并加 R3 marker；
- 不修改上游 parser/帮助文案；不新增运行时可配置开关。

## 理由

- **不修改上游产品代码**（R1/R2）：复用既有 C004 启动挂接，上游产品接触面为 0；守卫在分发前执行，天然隔离 `acp`/`serve`/TUI/管理命令，降低升级冲突与误伤风险；回滚只需撤销定制提交。
- **被否决的备选**：
  - 改上游 `app/cli/app.py::main()` 分发前拦截或删除分发分支——需要改上游并承担入口重构冲突，且守卫仍需放在分发前，收益不抵上游足迹；
  - 从上游 parser/各子命令模块删除命令——上游改动面最大，破坏直接调用方与大量上游测试，且违背“尽量不改上游代码”；
  - 在 `run.py`/`workflow.py`/`rsi.py` 各自模块内部拦截——3 个上游文件，拦截发生在参数解析/入口之后，覆盖面与上游面积均更差；
  - 扩大禁用至 workflow/rsi 全部子命令——与责任人确认的范围冲突，误伤管理/调试能力。
- 已知取舍：`--help` 仍列出被禁命令（无上游 parser 改动）；直接 Python import 子命令模块调用 `main()` 不属于 CLI 入口守卫范围（产品策略，非安全边界）；被拒调用在配置/日志任务之前退出，不落文件日志。

## 后果

- 本 fork 的任何 `icode` CLI 调用在进入分发前先过命令守卫；被禁命令稳定失败（exit 2 + 中文 stderr），无模型调用、无副作用。
- 后续若上游新增禁用命令的别名、改变 `sys.argv` 传参方式或移动 `aixcoding_startup()` 调用，需同步更新守卫并依赖行为锚定测试报警（测试真实调用 `chrys.app.cli.app.main()`，不 mock 锚点）。
- 重新启用无头命令须撤销本 ADR 对应的守卫调用（并恢复被适配的上游测试），或由上游提供官方命令禁用机制时改接官方机制；本文状态按规则标“被取代”。
