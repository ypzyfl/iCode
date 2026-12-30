# 设计：禁止无头执行命令（headless-mode-ban）

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认。校验：uv run python aixcoding/tools/check_docs.py
-->

- 责任人：施利利
- 状态：已确认
- 确认日期：2026-12-29
- 确认意见：同意新增的 R3 项、workflow -- run 拦截规则、沙箱前接线改为通用预检钩子，CI 暴露的上游测试/探测文件局部隔离与 check_wheel.py 的 UTF-8 编解码统一（_icode_env 设 PYTHONIOENCODING=utf-8），以及 5 个夹具收敛到公共辅助 guard_isolation.py 的 R2 项



## 方案概述

仅在 CLI 入口按**顶层/二级命令名**拒绝 4 个无头执行入口，其它行为保持不变：

- `run`
- `workflow run` / `workflows run`
- `rsi eval`
- `rsi optimize`

合并 0.41.0 后，上游 `src/chrys/app/cli/app.py::main()` 最先调用 `_enable_sandbox(sys.argv[1:])`，其后才调用定制挂接 `aixcoding_startup()`（C004）。沙箱初始化失败会以 `SystemExit(78)` 抢在守卫之前终止进程（例如本机 `process` 后端 Seatbelt 不可用时 `--sandbox run hi` 只报沙箱错误、不输出禁用提示），且沙箱开关置于命令名前时守卫读到的 `argv[0]` 是 `--sandbox` 而漏拦。因此采用**方案 A（拆分守卫前移）**，并把上游接线做成**通用预检钩子**：`_enable_sandbox()` 之前新增一个通用入口 `aixcoding_preflight(argv)`，按序执行 `_PREFLIGHT_HANDLERS` 中的纯检查（无头命令守卫是其中一项）；`_TASKS` 仍留在 `_enable_sandbox()` 之后，保住上游「sandbox confines only threads started after it」的不变量。后续新增沙箱前检查只改定制包，不再改上游文件。

命中禁用命令时向 stderr 输出中文提示并抛出 `SystemExit(2)`；不导入/不执行对应子命令、不解析其参数、不加载配置与引擎，不启动沙箱 broker，不做任何其它启动任务。

```text
icode …（任意调用）
  └─ main()
       ├─ aixcoding_preflight(sys.argv[1:])   ← 通用预检钩子（方案 A：沙箱启动之前）
       │    └─ _PREFLIGHT_HANDLERS 按序执行（均为纯检查，可 raise SystemExit 终止）
       │         └─ command_guard.enforce_command_guard
       │              ├─ 跳过前置 --sandbox / --no-sandbox / --sandbox-on-unavailable[=...]
       │              ├─ 命中 run / workflow(s) run / rsi eval|optimize
       │              │    → stderr: 无头模式已禁用。 + SystemExit(2)
       │              └─ 其它 → 放行
       ├─ _enable_sandbox(sys.argv[1:])   ← 上游，沙箱 before any thread exists
       ├─ aixcoding_startup()  → 兜底守卫 + _TASKS（环境变量 / 文件日志 / 网关观察者）
       ├─ acp / serve / 管理命令 / …
       └─ 默认 TUI（含无终端现状，不改）
```

### 匹配规则（纯字符串、与上游分发口径一致）

匹配前轻量跳过前置沙箱全局开关（`--sandbox`、`--no-sandbox`、`--sandbox-on-unavailable` 及 `--sandbox-on-unavailable=<refuse|warn>`；遇 `--` 时与 `parse_flags` 一致，保留 `--` 及其后全部参数、不再剥离），口径对齐 `src/chrys/foundation/sandbox/startup.py::parse_flags`，但不导入上游模块、不校验开关取值、不发出沙箱诊断——非法开关的报错仍归上游 `_enable_sandbox()`，守卫只负责在它之前拦住禁用命令。

上游 `_enable_sandbox()` 还接受 `workflow -- run` / `workflows -- run`，会先去掉紧跟命令名的 `--` 再分发（`src/chrys/app/cli/app.py::_enable_sandbox`）。守卫按同一口径处理：`workflow`/`workflows` 后紧跟 `-- run` 时视同 `workflow run`。

| 剥离前置沙箱开关后的参数 | 处理 |
|---|---|
| `argv[0] == "run"` | 拒绝 |
| `argv[0] in {"workflow", "workflows"}` 且 `argv[1] == "run"` | 拒绝 |
| `argv[0] in {"workflow", "workflows"}` 且 `argv[1:3] == ["--", "run"]`（上游 `workflow -- run` 写法） | 拒绝 |
| `argv[0] == "rsi"` 且 `argv[1] in {"eval", "optimize"}` | 拒绝 |
| 其它（含空参数、`--help`/`--version`、未知子命令回退 TUI、`__tui_subprocess__`） | 放行 |

- 由于守卫在参数解析前执行，被禁命令的 `--help` 也会被拒绝（`workflow run --help`、`rsi eval --help` 同理）；`workflow --help`、`rsi --help` 等保留。
- 复数别名 `workflows` 与上游 `_PLURAL_ALIASES` 对齐（当前影响被禁命令的别名只有 `workflows -> workflow`）。
- `workflow -- validate`、`workflow -- list`、`workflow --` 不受影响，照常放行。
- 提示文案（中文定制文案，ADR-0010）：固定输出 `无头模式已禁用。`（不拼接命令名与入口引导）；退出码固定 `2`（与参数/用法拒绝同档）。

### 代码落点

- 新增定制文件：`src/chrys/app/aixcoding/startup/command_guard.py`
  - 纯函数 `blocked_command(argv: Sequence[str]) -> str | None`：先剥离前置沙箱开关，再按字面规则返回被禁的展示命令名或 None；
  - `enforce_command_guard(argv: Sequence[str]) -> None`：命中时打印 stderr 并 `raise SystemExit(2)`；
  - 不依赖任何上游模块、不读环境变量/配置、无 I/O 副作用（除 stderr），异常路径仅 `SystemExit`。
- 新增定制开发工具：`aixcoding/tools/check_wheel_guard.py`（wheel 检查对禁用命令的拒绝契约探测，stdlib-only，不进 wheel；供 `scripts/check_wheel.py` 导入）。
- 新增定制测试辅助：`aixcoding/tests/headless_mode/guard_isolation.py`（`isolate_headless_command_guard(monkeypatch)`：只从 `_PREFLIGHT_HANDLERS` 移除无头命令守卫处理器并屏蔽 `startup.enforce_command_guard` 兜底，保留其它预检处理器；供上游 5 个测试模块的 autouse 夹具调用）。
- 修改上游文件（R2）：`src/chrys/app/cli/app.py::main()` 在 `_enable_sandbox(sys.argv[1:])` 之前新增 2 行调用 + 1 行 marker，导入并执行通用预检钩子 `aixcoding_preflight(sys.argv[1:])`（不出现具体政策名）。父包 `chrys.app.aixcoding.startup` 顶层除 `logging.getLogger()` 外无副作用（`tasks.py` 的上游 import 全在函数体内），因此该导入不会在沙箱 confine 前产生线程、文件或环境副作用。
- 修改定制文件：`src/chrys/app/aixcoding/startup/__init__.py`
  - 新增通用预检入口 `aixcoding_preflight(argv: Sequence[str]) -> None`：按序调用 `_PREFLIGHT_HANDLERS` 中的处理器，传入 `argv`；处理器以 `raise SystemExit` 终止启动，意外异常不吞（由调用方崩溃而不是静默放行）；当前处理器为 `(enforce_command_guard,)`；
  - 保留 `aixcoding_startup()` 开头、`_TASKS` 循环之前的 `enforce_command_guard(sys.argv[1:])` 作兜底（防上游将来移动挂接点）；
  - 仍在循环之外，不加入 `_TASKS`，不进入 per-task `except Exception` 吞错路径（`SystemExit` 继承自 `BaseException`）；既有任务顺序与幂等语义不变。
- 不改动：各子命令模块、TUI、ACP、serve、parser/帮助文案、沙箱实现。

### 范围边界（已确认）

- 保留：`workflow list/validate`（含默认 list）、`rsi start` 及全部其它 rsi 管理子命令、所有管理命令、`--help`/`--version`、`serve`、`acp`、默认 TUI；
- 不改造无终端（无 TTY）启动 TUI 行为（维持现状）；
- `--help` 中仍会显示 `run`/`workflow`/`rsi` 文案（无上游 parser 改动，运行时拒绝）；
- 直接 Python 调用（`from chrys.app.cli.run import main`）不经过 CLI 守卫，属明确非目标。

## 备选方案对比

| 方案 | 优点 | 缺点 | 升级冲突面（文件数×行数×耦合度，R1） | 结论 |
|---|---|---|---|---|
| **方案 A：拆分守卫前移（本方案）** | 守卫在沙箱启动前拒绝：被禁命令零 broker 开销、不依赖沙箱隐式退出；沙箱不可用/开关前置时仍能稳定输出禁用提示与 exit 2；`_TASKS` 留在 `_enable_sandbox()` 之后，保住 confine 不变量；业务逻辑仍全在定制模块 | 上游产品代码新增 1 处接线（+4 行含 marker）与 R3 marker 登记；守卫需与上游沙箱开关口径同步 | **1 上游产品文件 +4 行**（另 R2：测试适配 1 文件 + wheel 检查脚本 1 文件） | **采用** |
| 方案 B：守卫留 `aixcoding_startup()` 原位、内部剥离沙箱开关 | 零上游产品文件改动，R2 清单不变 | 沙箱初始化失败会先 `SystemExit(78)` 抢在守卫之前（实测 `--sandbox run hi` 不输出禁用提示）；被禁命令仍付约 2.5s broker 启动开销并依赖 broker 见 EOF 自动退出的隐含行为 | 0 上游产品文件 | 否（无法保证禁用契约） |
| 方案 C：把 `aixcoding_startup()` 整段前移到 `_enable_sandbox()` 之前 | 零上游产品文件改动 | 整段前移既修不了开关前置导致的漏拦（`blocked_command` 仍读原始 `argv`），又让 `_TASKS` 的线程/文件/环境副作用发生在 confine 之前，违反 `app.py:288`、`guard.py:467`、`bootstrap.py:113-118` 的硬约束 | 0 上游产品文件 | 否（违反沙箱不变量且不修绕过） |
| 改 `app/cli/app.py::main()` 分发前拦截/删分支 | 逻辑最直观，与分发同处 | 上游产品代码改动与 marker；入口重构时冲突；仍需改测试 | 1 文件 ~10 行 | 否（接触面大于方案 A） |
| 从上游 parser/各子命令模块移除 | 帮助文案干净、无法绕过 | 3+ 上游文件、删除上游能力与大量测试，违反 R1/R2 | 3-4 文件，数十~上百行 | 否 |
| 在 `run.py`/`workflow.py`/`rsi.py` 内部各自拦截 | 直接调用模块也会被禁 | 3 个上游文件，拦截发生在参数解析/入口之后；上方面积大 | 3 文件 | 否 |
| 扩大禁用范围（连同 workflow list/validate、rsi start 等） | 口径更“彻底” | 误伤管理与调试能力，与责任人确认的范围冲突 | 同方案 A | 否（已确认保留） |

R1 自查：是。全部业务逻辑外置到定制模块 `src/chrys/app/aixcoding/startup/command_guard.py`；上游产品侧仅 `src/chrys/app/cli/app.py::main()` 新增 1 处通用预检钩子接线（+4 行含 marker，无业务判断逻辑、不出现具体政策名）；另有 10 处上游测试/工具适配（`tests/app/cli/test_app.py`、8 个 guard 回归测试或沙箱探测文件的隔离夹具、`scripts/check_wheel.py`），均列入 R2 表并带 marker。

## 上游改动清单（R2）

上游产品代码 1 文件（方案 A 的命令守卫前移接线）；另有测试适配与打包检查脚本适配（`tests/`、`scripts/` 视同上游），均需责任人签认本文档批准：

| 文件 | 改什么 | 预估行数 | 标记注释位置 |
|---|---|---|---|
| `src/chrys/app/cli/app.py` | `main()` 在 `argv = _enable_sandbox(sys.argv[1:])` 之前导入并调用通用预检钩子 `chrys.app.aixcoding.startup.aixcoding_preflight(sys.argv[1:])`；被禁命令在沙箱初始化之前以 `SystemExit(2)` 退出，不启动 broker；`_TASKS` 与其它启动顺序不变 | 4 行（2 行代码 + 1 行空行 + 1 行 marker） | 调用块上一行加单行英文 marker `# AIxCoding customizations: generic pre-sandbox startup hook (checks live in chrys.app.aixcoding.startup)` |
| `tests/app/cli/test_app.py` | `test_chrys_run_dispatches_to_run_subcommand`：`cli_app.main()` 在 `["chrys","run",...]` 下被守卫拒绝，旧断言（返回 fake run_main 的 7）不再成立；改为断言被拒（`SystemExit` 退出码 2、未调用 `run_module.main`、stderr 含禁用提示）。其余 `rsi list`、ACP、serve、TUI、help 用例保留不动（均已实测/确认与改造兼容）。 | ~10 行（净改 1 个测试函数） | 改动处上一行加单行英文 marker `# AIxCoding headless-mode-ban: run is disabled by startup command guard (src/chrys/app/aixcoding/startup)` |
| `tests/app/cli/test_missing_working_dir.py` | 新增 autouse 夹具 `_isolate_headless_command_guard`：调用 `aixcoding/tests/headless_mode/guard_isolation.py::isolate_headless_command_guard`，只从 `_PREFLIGHT_HANDLERS` 移除无头命令守卫处理器并屏蔽 `startup.enforce_command_guard` 兜底（保留其它预检处理器），让 `test_dispatch_from_deleted_directory_with_trusted_workdir_config` 等通过 `cli_app.main()` 驱动 `run` 路由的测试保留原有业务断言（PR #200 第五轮 blocker-4 与第六轮非阻塞收敛建议） | +8 行（1 个夹具） | 夹具上一行加 marker `# AIxCoding headless-mode-ban: isolate the startup guards so these tests can still drive the CLI run route` |
| `tests/app/cli/test_guard_storage_startup.py` | 同上夹具；隔离后 `test_real_bootstrap_and_engine_restore_custom_storage` 5 个参数化用例恢复通过 | +8 行 | 同上 marker |
| `tests/app/cli/test_guard_review.py` | 同上夹具；隔离后 `test_restored_workdir_unavailable_guard_warns_before_dispatch`、`test_real_headless_restore_keeps_saved_directory_policy` 恢复通过 | +8 行 | 同上 marker |
| `tests/app/cli/test_guard_restore_workspace.py` | 同上夹具；隔离后 `test_restored_workspace_roots_agree` 16 个参数化用例恢复通过 | +8 行 | 同上 marker |
| `tests/foundation/test_guard.py` | `_UNTOUCHED` 子进程脚本在调用 `main()` 前只移除无头命令守卫处理器并屏蔽 `enforce_command_guard` 兜底（保留其它预检处理器），使 `test_a_whole_turn_without_the_sandbox_leaves_the_process_untouched[installed|hidden]` 保持原断言（CI 第二轮整改，第六轮改为只隔离无头处理器） | +8 行（2 行导入 + 4 行守卫隔离 + 1 行注释改写 + 1 行 marker） | `@pytest.mark.parametrize` 上一行加 marker `# AIxCoding headless-mode-ban: isolate the startup guards inside _UNTOUCHED so this real CLI turn can run` |
| `tests/app/cli/test_guard_empty_workdir.py` | 模块级 autouse 夹具 `_isolate_headless_command_guard`（同一公共辅助函数）；隔离后 `test_empty_workdir_matches_actual_cli_restore[False|True]` 恢复通过 | +8 行（1 个夹具） | 夹具上一行加 marker `# AIxCoding headless-mode-ban: isolate the startup guards so these tests can still drive the CLI run route` |
| `tests/foundation/sandbox/test_unified_entry.py` | `test_cli_sandbox_task_outside_workdir` 的子进程脚本在 `sys.exit(app.main())` 前只移除无头命令守卫处理器并屏蔽 `enforce_command_guard` 兜底；隔离后 3 个参数化用例恢复通过 | +8 行（2 行导入 + 4 行守卫隔离 + 1 行注释改写 + 1 行 marker） | `@needs_kernel` 上一行加 marker `# AIxCoding headless-mode-ban: isolate the startup guards in the child script so this sandbox probe can run` |
| `tests/foundation/sandbox/_storage_startup_child.py` | 真实 CLI 探测子进程在 `main()` 内导入完成后只移除无头命令守卫处理器并屏蔽 `enforce_command_guard` 兜底；隔离后 `test_real_cli_storage_survives_confinement_and_another_restore` 12 个参数化用例恢复通过 | +8 行 | 隔离行上一行加 marker `# AIxCoding headless-mode-ban: isolate the startup guards so the real CLI probe can reach run` |
| `scripts/check_wheel.py` | `HELP_COMMANDS` 移除 `("run",)`；在 `check_install` 内接入仓库根 `sys.path` 并调用 fork 侧 `aixcoding/tools/check_wheel_guard.py::probe_disabled_headless`（复用现有 `run()`，由 helper 把非 0 退出当作待校验结果）探测禁用契约：退出码 2、stdout 为空、stderr 含禁用提示；把 `icode_env` 的构造抽成顶层 `_icode_env(home, tools)` 并在清理 `CHRYS_`/`PYTHON*` 后显式设置 `PYTHONIOENCODING=utf-8`，`run()` 同时以 `encoding="utf-8", errors="replace"` 解码父进程侧输出——父子进程编码统一为 UTF-8，修复中文 Windows（CP936）与 Python 3.15（UTF-8）组合下中文拒禁提示被解码成乱码的误判（PR #200 第六轮 blocker-5）；该定制模块在 `aixcoding/tools/`，stdlib-only。其余命令的 help 检查不变。原因：守卫拒绝 `run --help`，原 wheel 检查执行到该命令必然失败（评审 blocker-2）。 | +27/-10 | `HELP_COMMANDS` 上一行、`_icode_env` 的 `PYTHONIOENCODING` 行上一行、`check_install` 调用块上一行、`run()` 的 `encoding=` 行上一行各加 `# AIxCoding headless-mode-ban: ...` marker（共 4 处） |

若责任人不同意改动上游测试，替代路径是把该断言改为测试允许命令/删除该用例（同样属于上游测试改动的其他形态）；不存在保持旧断言同时实现禁用的不改测试方案。

## 对上游隐式行为的假设

| 假设（上游行为） | 我方依赖方式 | 假设失效时的表现 |
|---|---|---|
| `src/chrys/app/cli/app.py::main()` 在 `_enable_sandbox(sys.argv[1:])` 之后调用 `aixcoding_startup()`（0.41.0 合并后的顺序；C004 挂接点不再位于第一行；原「`aixcoding_startup()` 是 `main()` 第一行调用」假设已失效） | `main()` 内在 `_enable_sandbox()` 之前调用通用预检钩子 `aixcoding_preflight`（守卫注册在其中）；`aixcoding_startup()` 内保留兜底调用，`_TASKS` 顺序不变 | 若上游把 `_enable_sandbox()` 移到守卫之后或新增更早的退出路径，守卫可能被抢先；由行为锚定测试（真实调用 `cli_app.main()` 触发带 `SystemExit(78)` 的沙箱失败场景）报警 |
| 沙箱仅在进程启动时 confine「之后启动的线程」（`app.py:288`、`guard.py:467`、`bootstrap.py:113-118`），且开启失败先于守卫 `SystemExit(78)` | 只前移纯函数守卫（导入父包顶层无线程/文件/环境副作用），`_TASKS` 留在 `_enable_sandbox()` 之后；守卫在沙箱之前拦禁用命令 | 若守卫模块或其父包顶层新增线程/文件/环境副作用，Linux 沙箱会因 `thread_count() > 1` 失败；由沙箱启动与守卫顺序用例报警 |
| CLI 分发按 `sys.argv[1:]` 的 `argv[0]` 与 `argv[1]` 字面匹配子命令；`_PLURAL_ALIASES` 目前只有 `workflows -> workflow` 影响禁用集合；`startup.py::parse_flags` 可在命令名前剥离 `--sandbox`/`--no-sandbox`/`--sandbox-on-unavailable[=...]` | 守卫按剥离前置沙箱开关后的字面规则匹配 `run` / `workflow(s) run` / `rsi eval|optimize` | 上游新增禁用命令的别名或其它全局前置参数时，守卫可能漏拦；测试包含 `workflows` 与沙箱开关前置用例，规范要求新增别名/开关时同步更新 |
| `main()` 无参数、从 `sys.argv` 读取参数（`pyapp_main` 与 `python -m` 同路径） | 守卫读取 `sys.argv[1:]` | 若上游改为显式 `main(argv)` 或入口改换，需同步调整守卫入参 |
| `aixcoding_startup()` 对 `_TASKS` 逐个 `except Exception`，不影响 `SystemExit` | 兜底守卫放在 `_TASKS` 循环之外并抛 `SystemExit(2)` | 若结构被改导致守卫异常被吞，测试（预期 `SystemExit`）报警 |
| 各子命令模块内部执行不受 CLI 入口守卫约束（测试与内部脚本可直调 `main`） | 只约束 `icode` CLI 入口，不修改模块本身 | 直接 Python import 调用可绕过；已列为非目标，若后续要求覆盖再评估模块内拦截 |

## 定制点登记预告

上游定制挂接 C004 仍在 `src/chrys/app/cli/app.py::main()`（`AIxCoding customizations: startup hooks on every icode invocation`，登记于 `batches/auth-logging/design.md`），本次在其之前新增 1 处通用预检钩子接线（不按功能命名，后续沙箱前检查追加到 `_PREFLIGHT_HANDLERS` 即可，不再改上游）；本批次对 `src/chrys/app/aixcoding/startup/__init__.py` 的修改与 `command_guard.py` 均在定制包内。

上游 marker 共十三处、分布于十一个文件，均为 R2 表批准的适配（产品入口 `src/chrys/app/cli/app.py`、测试 `tests/app/cli/test_app.py` 与 8 个 guard 回归测试或沙箱探测文件、打包检查脚本 `scripts/check_wheel.py`）：

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
|---|---|---|---|---|---|---|
| headless-mode-ban:pre-sandbox-preflight | src/chrys/app/cli/app.py | AIxCoding customizations: generic pre-sandbox startup hook | 1 | `src/chrys/app/cli/app.py::main()`（`_enable_sandbox` 之前调用通用预检钩子 `aixcoding_preflight`） | 中（上游产品入口，合并 0.41.x 时需保留该行） | 〔上游并入同类钩子 / 启动顺序可承载定制〕上游提供通用预检挂接点或 `_enable_sandbox` 不再位于 `main()` 开头时移除 |
| headless-mode-ban:test-app-run-guard | tests/app/cli/test_app.py | AIxCoding headless-mode-ban: run is disabled by startup command guard | 1 | `tests/app/cli/test_app.py::test_chrys_run_dispatches_to_run_subcommand`（`run` 分发断言） | 低（单条测试断言适配，冲突面单函数级） | 〔政策变更〕无头模式禁用政策被推翻（命令守卫整体退役）时移除 |
| headless-mode-ban:check-wheel-guard | scripts/check_wheel.py | AIxCoding headless-mode-ban: | 4 | `scripts/check_wheel.py`（`HELP_COMMANDS` 移除 `run`；`_icode_env` 统一子进程 `PYTHONIOENCODING=utf-8`；`check_install` 内接入 `sys.path` 并调用；`run()` 以 UTF-8 解码子进程输出；探测逻辑在 `aixcoding/tools/check_wheel_guard.py`） | 中（三平台 wheel 检查） | 〔政策变更〕无头模式禁用政策被推翻（命令守卫整体退役）时移除 |
| headless-mode-ban:test-guard-isolation-whole-turn | tests/foundation/test_guard.py | AIxCoding headless-mode-ban: isolate the startup guards | 1 | `_UNTOUCHED` 子进程脚本内在 `main()` 前隔离两处守卫 | 低（脚本字符串内 4 行，冲突面单个测试脚本） | 〔政策变更〕守卫退役，或上游为 CLI 测试提供隔离入口时移除 |
| headless-mode-ban:test-guard-isolation-empty-workdir | tests/app/cli/test_guard_empty_workdir.py | AIxCoding headless-mode-ban: isolate the startup guards | 1 | 模块级 autouse 夹具 `_isolate_headless_command_guard` | 低（单夹具，冲突面夹具级） | 〔政策变更〕守卫退役，或上游为 CLI 测试提供隔离入口时移除 |
| headless-mode-ban:test-guard-isolation-unified-entry | tests/foundation/sandbox/test_unified_entry.py | AIxCoding headless-mode-ban: isolate the startup guards | 1 | `test_cli_sandbox_task_outside_workdir` 子进程脚本内在 `app.main()` 前隔离两处守卫 | 低（脚本字符串内 4 行，冲突面单个测试函数） | 〔政策变更〕守卫退役，或上游为 CLI 测试提供隔离入口时移除 |
| headless-mode-ban:test-guard-isolation-storage-child | tests/foundation/sandbox/_storage_startup_child.py | AIxCoding headless-mode-ban: isolate only the headless guard so the real CLI probe can reach run | 1 | `main()` 导入完成后只移除无头守卫处理器并屏蔽兜底 | 低（8 行，冲突面探测子进程脚本） | 〔政策变更〕守卫退役，或上游为 CLI 测试提供隔离入口时移除 |
| headless-mode-ban:test-guard-isolation-missing-working-dir | tests/app/cli/test_missing_working_dir.py | AIxCoding headless-mode-ban: isolate the startup guards | 1 | 模块级 autouse 夹具 `_isolate_headless_command_guard` | 低（单夹具，冲突面夹具级） | 〔政策变更〕守卫退役，或上游为 CLI 测试提供隔离入口时移除 |
| headless-mode-ban:test-guard-isolation-storage-startup | tests/app/cli/test_guard_storage_startup.py | AIxCoding headless-mode-ban: isolate the startup guards | 1 | 模块级 autouse 夹具 `_isolate_headless_command_guard` | 低（单夹具，冲突面夹具级） | 〔政策变更〕守卫退役，或上游为 CLI 测试提供隔离入口时移除 |
| headless-mode-ban:test-guard-isolation-review | tests/app/cli/test_guard_review.py | AIxCoding headless-mode-ban: isolate the startup guards | 1 | 模块级 autouse 夹具 `_isolate_headless_command_guard` | 低（单夹具，冲突面夹具级） | 〔政策变更〕守卫退役，或上游为 CLI 测试提供隔离入口时移除 |
| headless-mode-ban:test-guard-isolation-restore-workspace | tests/app/cli/test_guard_restore_workspace.py | AIxCoding headless-mode-ban: isolate the startup guards | 1 | 模块级 autouse 夹具 `_isolate_headless_command_guard` | 低（单夹具，冲突面夹具级） | 〔政策变更〕守卫退役，或上游为 CLI 测试提供隔离入口时移除 |

## 风险与最坏情况

- **误伤保留命令**：守卫只匹配 4 个精确模式；测试计划覆盖全部边界（`workflow list/validate/default/--help`、`rsi start/list/dataset/--help`、`acp`、`serve`、TUI、`--help`/`--version`、未知子命令回退）。命中误伤的修复是改匹配表后覆盖测试；回滚 `git revert` 定制提交即可恢复。
- **绕过**：`python -c "from chrys.app.cli.run import main; main(...)"` 等直接导入调用可绕过。行为属于产品策略而非安全边界，已在非目标中确认。
- **帮助文案不一致**：`--help` 仍列出被禁命令；因不改上游 parser，这是已知取舍（用户已知悉“尽量不改上游代码”）；若后续要求隐藏，需另批 R2 修改上游 parser。
- **上游产品入口改动**：`src/chrys/app/cli/app.py::main()` 新增 1 处通用预检钩子接线（+4 行含 marker），冲突面为该行；若上游重排 `main()` 的启动顺序，需确保 `aixcoding_preflight()` 仍在 `_enable_sandbox()` 之前，且 `aixcoding_startup()` 的兜底调用仍在 `_TASKS` 循环之外。预检处理器必须是纯检查，不得在沙箱 confine 前启动线程、写文件或修改环境。
- **沙箱开关口径同步**：守卫前置剥离规则与 `startup.py::parse_flags` 对齐但不导入上游模块；若上游新增全局前置参数，需同步更新剥离表，否则可能被漏拦（安全降级为上游参数报错）。
- **上游测试与打包检查脚本改动**：仅 1 条分发测试断言更新与 `scripts/check_wheel.py` 的 1 处探测适配，经签认本文档的 R2 表批准；若上游重构，合并冲突面为单函数/单探测块级。
- **无日志副作用**：守卫在 `_configure_environment`/`_ensure_file_sink` 之前退出，被拒调用不写文件日志（仅 stderr）；这是“快速无副作用拒绝”的有意设计；如未来要求落日志可调整顺序，但当前不需要。
- **最坏情况**：预检处理器逻辑写错导致某保留命令被误拦或某禁用命令漏拦——上述映射表与 A/B/C 手工场景 + 自动化测试可检出；最坏只需从 `_PREFLIGHT_HANDLERS` 移除该处理器并回滚测试改动，无数据/状态迁移。

## ADR 判定

按 DEVELOPMENT.md §6 四问逐项检查：

- ① 有被认真考虑但否决的备选方案（改上游 dispatch、删除 parser 命令、各模块内拦截、扩大禁用范围）——**是**；
- ② 撤销代价高（依赖方向/落点/数据格式/对外契约）——否（可 git revert，无持久数据）；
- ③ 约束未来工作模式，后来者会问“为什么 fork 禁用了无头命令、如何恢复、为何改上游测试”——**是**；
- ④ 依赖上游非公开接口或行为（依赖 `main()` 的 `_enable_sandbox()` 与 C004 调用顺序、沙箱「before any thread exists」不变量、`sys.argv` 分发字面匹配与沙箱开关口径）——**是**。

触发 ADR → 全局池 ADR：`aixcoding/docs/standards/adr/headless-mode-ban--startup-command-gate.md`（责任人已签认，2026-12-28）。落地后决策有两处实质变更（拒绝提示改为固定短句；上游适配范围新增 `scripts/check_wheel.py`），由 `aixcoding/docs/standards/adr/headless-mode-ban--startup-command-gate-r2.md` 取代；合并 0.41.0 后守卫改为方案 A（命令守卫前移至 `_enable_sandbox()` 之前、上游产品代码新增 `app.py` 接线、守卫剥离前置沙箱开关），按 DEVELOPMENT.md「决策更新的处理」再由 `aixcoding/docs/standards/adr/headless-mode-ban--startup-command-gate-r3.md` 取代 r2；随后上游接线改为通用预检钩子 `aixcoding_preflight`（不按功能命名），由 `aixcoding/docs/standards/adr/headless-mode-ban--startup-command-gate-r4.md` 取代 r3，旧 ADR 正文不动、状态改为被取代。

## 验证方式

按 [test-plan.md](test-plan.md)：

1. 新增定制测试 `aixcoding/tests/headless_mode/`（守卫纯逻辑含前置沙箱开关剥离 + 真实 `cli_app.main()` 行为锚定，含沙箱初始化被 stub 为 `SystemExit(78)` 时守卫仍先拒绝的用例）；
2. 上游受影响测试 `uv run pytest tests/app/cli/test_app.py -n0`、相邻 CLI 回归 `tests/app/cli/test_run.py tests/app/cli/test_workflow*.py tests/app/cli/test_rsi*.py`；
3. 定制测试全量 `uv run pytest aixcoding/tests -m "not integration and not gc_calibration"`；
4. 手工/子进程验收（A/B/C 组：禁用 / 保留 / ACP 与 serve 不受影响），结果记入 `verification.md`；
5. 文档及定制点对账：`uv run python aixcoding/tools/check_docs.py`（签认后 `--closure`）与 `uv run python aixcoding/tools/gen_customizations.py --strict`；
6. 门禁：改动文件 `ruff check` / `ruff format --check` / `ty check --python-platform linux|darwin|win32 src/chrys`；
7. 打包验证：`uv build` 后 `uv run python scripts/check_wheel.py dist/icode_tui-*.whl`（含被禁命令退出码 2 / stdout 空 / stderr 提示探测）。
