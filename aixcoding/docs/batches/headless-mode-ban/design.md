# 设计：禁止无头执行命令（headless-mode-ban）

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认。校验：uv run python aixcoding/tools/check_docs.py
-->

- 责任人：施利利
- 状态：已确认
- 确认日期：2026-12-28
- 确认意见：同意新增的 R2 项

## 方案概述

仅在 CLI 入口按**顶层/二级命令名**拒绝 4 个无头执行入口，其它行为保持不变：

- `run`
- `workflow run` / `workflows run`
- `rsi eval`
- `rsi optimize`

复用已有的定制启动入口 `aixcoding_startup()`（`src/chrys/app/cli/app.py::main()` 第一行调用，C004 挂接点），在其中最先执行命令守卫。命中禁用命令时向 stderr 输出中文提示并抛出 `SystemExit(2)`；不导入/不执行对应子命令、不解析其参数、不加载配置与引擎，不做任何其它启动任务。

```text
icode …（任意调用）
  └─ main()
       ├─ aixcoding_startup()
       │    └─ command_guard.enforce_command_guard(sys.argv[1:])
       │         ├─ 命中 run / workflow(s) run / rsi eval|optimize
       │         │    → stderr: 无头模式已禁用… + SystemExit(2)
       │         └─ 其它 → 放行
       ├─ acp / serve / 管理命令 / …
       └─ 默认 TUI（含无终端现状，不改）
```

### 匹配规则（纯字符串、与上游分发口径一致）

| `sys.argv[1:]` | 处理 |
|---|---|
| `argv[0] == "run"` | 拒绝 |
| `argv[0] in {"workflow", "workflows"}` 且 `argv[1] == "run"` | 拒绝 |
| `argv[0] == "rsi"` 且 `argv[1] in {"eval", "optimize"}` | 拒绝 |
| 其它（含空参数、`--help`/`--version`、未知子命令回退 TUI、`__tui_subprocess__`） | 放行 |

- 由于守卫在参数解析前执行，被禁命令的 `--help` 也会被拒绝（`workflow run --help`、`rsi eval --help` 同理）；`workflow --help`、`rsi --help` 等保留。
- 复数别名 `workflows` 与上游 `_PLURAL_ALIASES` 对齐（当前影响被禁命令的别名只有 `workflows -> workflow`）。
- 提示文案（中文定制文案，ADR-0010）：固定输出 `无头模式已禁用。`（不拼接命令名与入口引导）；退出码固定 `2`（与参数/用法拒绝同档）。

### 代码落点

- 新增定制文件：`src/chrys/app/aixcoding/startup/command_guard.py`
  - 纯函数 `blocked_command(argv: Sequence[str]) -> str | None`（返回被禁的展示命令名或 None）；
  - `enforce_command_guard(argv: Sequence[str]) -> None`：命中时打印 stderr 并 `raise SystemExit(2)`；
  - 不依赖任何上游模块、不读环境变量/配置、无 I/O 副作用（除 stderr），异常路径仅 `SystemExit`。
- 新增定制开发工具：`aixcoding/tools/check_wheel_guard.py`（wheel 检查对禁用命令的拒绝契约探测，stdlib-only，不进 wheel；供 `scripts/check_wheel.py` 导入）。
- 修改定制文件：`src/chrys/app/aixcoding/startup/__init__.py`
  - 在 `aixcoding_startup()` 开头、`_TASKS` 循环之前调用 `enforce_command_guard(sys.argv[1:])`；
  - 不加入 `_TASKS`，不进入 per-task `except Exception` 吞错路径（`SystemExit` 继承自 `BaseException`，且显式在循环外调用）；既有任务顺序与幂等语义不变。
- 不改动：`src/chrys/app/cli/app.py`、各子命令模块、TUI、ACP、serve、parser/帮助文案。

### 范围边界（已确认）

- 保留：`workflow list/validate`（含默认 list）、`rsi start` 及全部其它 rsi 管理子命令、所有管理命令、`--help`/`--version`、`serve`、`acp`、默认 TUI；
- 不改造无终端（无 TTY）启动 TUI 行为（维持现状）；
- `--help` 中仍会显示 `run`/`workflow`/`rsi` 文案（无上游 parser 改动，运行时拒绝）；
- 直接 Python 调用（`from chrys.app.cli.run import main`）不经过 CLI 守卫，属明确非目标。

## 备选方案对比

| 方案 | 优点 | 缺点 | 升级冲突面（文件数×行数×耦合度，R1） | 结论 |
|---|---|---|---|---|
| **启动守卫（本方案）** | 上游产品代码零改动；在分发前最早拒绝且无副作用；ACP/serve/TUI 天然隔离；回滚只需撤销定制改动 | `--help` 仍展示被禁命令；依赖 C004 启动挂接（已有登记与测试锚点）；上游 1 条分发测试与 wheel 检查脚本需适配 | **0 上游产品文件**（R2：测试适配 1 文件 + wheel 检查脚本 1 文件） | **采用** |
| 改 `app/cli/app.py::main()` 分发前拦截/删分支 | 逻辑最直观，与分发同处 | 上游产品代码改动与 marker；入口重构时冲突；仍需改测试 | 1 文件 ~10 行 | 否（违反“尽量不改上游代码”） |
| 从上游 parser/各子命令模块移除 | 帮助文案干净、无法绕过 | 3+ 上游文件、删除上游能力与大量测试，违反 R1/R2 | 3-4 文件，数十~上百行 | 否 |
| 在 `run.py`/`workflow.py`/`rsi.py` 内部各自拦截 | 直接调用模块也会被禁 | 3 个上游文件，拦截发生在参数解析/入口之后；上方面积大 | 3 文件 | 否 |
| 扩大禁用范围（连同 workflow list/validate、rsi start 等） | 口径更“彻底” | 误伤管理与调试能力，与责任人确认的范围冲突 | 同启动守卫 | 否（已确认保留） |

R1 自查：是。全部业务逻辑外置到定制模块 `src/chrys/app/aixcoding/startup/command_guard.py`；上游产品代码无新增接线、无新增 marker；复用既有 C004 启动挂接点，接线点数量为零新增；另有 2 处上游工具/测试适配（`tests/app/cli/test_app.py`、`scripts/check_wheel.py`），均列入 R2 表并带 marker。

## 上游改动清单（R2）

上游产品代码 0 文件。上游改动为测试适配与打包检查脚本适配（`tests/`、`scripts/` 视同上游，需责任人签认本文档批准）：

| 文件 | 改什么 | 预估行数 | 标记注释位置 |
|---|---|---|---|
| `tests/app/cli/test_app.py` | `test_chrys_run_dispatches_to_run_subcommand`：`cli_app.main()` 在 `["chrys","run",...]` 下被守卫拒绝，旧断言（返回 fake run_main 的 7）不再成立；改为断言被拒（`SystemExit` 退出码 2、未调用 `run_module.main`、stderr 含禁用提示）。其余 `rsi list`、ACP、serve、TUI、help 用例保留不动（均已实测/确认与改造兼容）。 | ~10 行（净改 1 个测试函数） | 改动处上一行加单行英文 marker `# AIxCoding headless-mode-ban: run is disabled by startup command guard (src/chrys/app/aixcoding/startup)` |
| `scripts/check_wheel.py` | `HELP_COMMANDS` 移除 `("run",)`；在 `check_install` 内接入仓库根 `sys.path` 并调用 fork 侧 `aixcoding/tools/check_wheel_guard.py::probe_disabled_headless`（复用现有 `run()`，由 helper 把非 0 退出当作待校验结果）探测禁用契约：退出码 2、stdout 为空、stderr 含禁用提示；该定制模块在 `aixcoding/tools/`，stdlib-only。其余命令的 help 检查不变。原因：守卫拒绝 `run --help`，原 wheel 检查执行到该命令必然失败（PR #200 评审 blocker-2）。 | ~8 行 | `HELP_COMMANDS` 上一行与 `check_install` 调用块上一行各加 `# AIxCoding headless-mode-ban: ...` marker（共 2 处） |

若责任人不同意改动上游测试，替代路径是把该断言改为测试允许命令/删除该用例（同样属于上游测试改动的其他形态）；不存在保持旧断言同时实现禁用的不改测试方案。

## 对上游隐式行为的假设

| 假设（上游行为） | 我方依赖方式 | 假设失效时的表现 |
|---|---|---|
| `src/chrys/app/cli/app.py::main()` 每次 CLI 调用最先调用 `aixcoding_startup()`（当前 C004 挂接点） | 守卫在 `aixcoding_startup()` 内执行，先于 `argv` 分发 | 若上游移动/删除该调用或对某些入口跳过，守卫失效（命令恢复可用）；由行为锚定测试（真实调用 `cli_app.main()` 触发被禁命令）报警 |
| CLI 分发按 `sys.argv[1:]` 的 `argv[0]` 与 `argv[1]` 字面匹配子命令；`_PLURAL_ALIASES` 目前只有 `workflows -> workflow` 影响禁用集合 | 守卫按同样字面规则匹配 `run` / `workflow(s) run` / `rsi eval|optimize` | 上游新增禁用命令的别名或支持全局参数前置时，守卫可能漏拦；测试包含 `workflows` 别名用例，规范要求新增别名时同步更新 |
| `main()` 无参数、从 `sys.argv` 读取参数（`pyapp_main` 与 `python -m` 同路径） | 守卫读取 `sys.argv[1:]` | 若上游改为显式 `main(argv)` 或入口改换，需同步调整守卫入参 |
| `aixcoding_startup()` 对 `_TASKS` 逐个 `except Exception`，不影响 `SystemExit` | 守卫放在 `_TASKS` 循环之外并抛 `SystemExit(2)` | 若结构被改导致守卫异常被吞，测试（预期 `SystemExit`）报警 |
| 各子命令模块内部执行不受 CLI 入口守卫约束（测试与内部脚本可直调 `main`） | 只约束 `icode` CLI 入口，不修改模块本身 | 直接 Python import 调用可绕过；已列为非目标，若后续要求覆盖再评估模块内拦截 |

## 定制点登记预告

上游产品代码零接触：复用既有 C004（`src/chrys/app/cli/app.py:188`，`AIxCoding customizations: startup hooks on every icode invocation`，登记于 `batches/auth-logging/design.md`）；本批次对 `src/chrys/app/aixcoding/startup/__init__.py` 的修改与新增 `command_guard.py` 均在定制包内，不产生新的上游产品定制点。

上游 marker 两处，均为 R2 表批准的适配（测试 `tests/app/cli/test_app.py` 与打包检查脚本 `scripts/check_wheel.py`）：

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
|---|---|---|---|---|---|---|
| headless-mode-ban:test-app-run-guard | tests/app/cli/test_app.py | AIxCoding headless-mode-ban: run is disabled by startup command guard | 1 | `tests/app/cli/test_app.py::test_chrys_run_dispatches_to_run_subcommand`（`run` 分发断言） | 低（单条测试断言适配，冲突面单函数级） | 〔政策变更〕无头模式禁用政策被推翻（命令守卫整体退役）时移除 |
| headless-mode-ban:check-wheel-guard | scripts/check_wheel.py | AIxCoding headless-mode-ban: | 2 | `scripts/check_wheel.py`（`HELP_COMMANDS` 移除 `run`；`check_install` 内接入 `sys.path` 并调用；探测逻辑在 `aixcoding/tools/check_wheel_guard.py`） | 中（三平台 wheel 检查） | 〔政策变更〕无头模式禁用政策被推翻（命令守卫整体退役）时移除 |

## 风险与最坏情况

- **误伤保留命令**：守卫只匹配 4 个精确模式；测试计划覆盖全部边界（`workflow list/validate/default/--help`、`rsi start/list/dataset/--help`、`acp`、`serve`、TUI、`--help`/`--version`、未知子命令回退）。命中误伤的修复是改匹配表后覆盖测试；回滚 `git revert` 定制提交即可恢复。
- **绕过**：`python -c "from chrys.app.cli.run import main; main(...)"` 等直接导入调用可绕过。行为属于产品策略而非安全边界，已在非目标中确认。
- **帮助文案不一致**：`--help` 仍列出被禁命令；因不改上游 parser，这是已知取舍（用户已知悉“尽量不改上游代码”）；若后续要求隐藏，需另批 R2 修改上游 parser。
- **上游测试与打包检查脚本改动**：仅 1 条分发测试断言更新与 `scripts/check_wheel.py` 的 1 处探测适配，经签认本文档的 R2 表批准；若上游重构，合并冲突面为单函数/单探测块级。
- **无日志副作用**：守卫在 `_configure_environment`/`_ensure_file_sink` 之前退出，被拒调用不写文件日志（仅 stderr）；这是“快速无副作用拒绝”的有意设计；如未来要求落日志可调整顺序，但当前不需要。
- **最坏情况**：守卫逻辑写错导致某保留命令被误拦或某禁用命令漏拦——上述映射表与 A/B/C 手工场景 + 自动化测试可检出；最坏只需删除 `enforce_command_guard` 调用并回滚测试改动，无数据/状态迁移。

## ADR 判定

按 DEVELOPMENT.md §6 四问逐项检查：

- ① 有被认真考虑但否决的备选方案（改上游 dispatch、删除 parser 命令、各模块内拦截、扩大禁用范围）——**是**；
- ② 撤销代价高（依赖方向/落点/数据格式/对外契约）——否（可 git revert，无持久数据）；
- ③ 约束未来工作模式，后来者会问“为什么 fork 禁用了无头命令、如何恢复、为何改上游测试”——**是**；
- ④ 依赖上游非公开接口或行为（依赖 C004 启动挂接的调用顺序与 `sys.argv` 分发字面匹配）——**是**。

触发 ADR → 全局池 ADR：`aixcoding/docs/standards/adr/headless-mode-ban--startup-command-gate.md`（责任人已签认，2026-12-28）。落地后决策有两处实质变更（拒绝提示改为固定短句；上游适配范围新增 `scripts/check_wheel.py`），按 DEVELOPMENT.md「决策更新的处理」由 `aixcoding/docs/standards/adr/headless-mode-ban--startup-command-gate-r2.md` 取代，旧 ADR 正文不动、状态改为被取代。

## 验证方式

按 [test-plan.md](test-plan.md)：

1. 新增定制测试 `aixcoding/tests/headless_mode/`（守卫纯逻辑 + 真实 `cli_app.main()` 行为锚定）；
2. 上游受影响测试 `uv run pytest tests/app/cli/test_app.py -n0`、相邻 CLI 回归 `tests/app/cli/test_run.py tests/app/cli/test_workflow*.py tests/app/cli/test_rsi*.py`；
3. 定制测试全量 `uv run pytest aixcoding/tests -m "not integration and not gc_calibration"`；
4. 手工/子进程验收（A/B/C 组：禁用 / 保留 / ACP 与 serve 不受影响），结果记入 `verification.md`；
5. 文档及定制点对账：`uv run python aixcoding/tools/check_docs.py`（签认后 `--closure`）与 `uv run python aixcoding/tools/gen_customizations.py --strict`；
6. 门禁：改动文件 `ruff check` / `ruff format --check` / `ty check --python-platform linux|darwin|win32 src/chrys`；
7. 打包验证：`uv build` 后 `uv run python scripts/check_wheel.py dist/icode_tui-*.whl`（含被禁命令退出码 2 / stdout 空 / stderr 提示探测）。
