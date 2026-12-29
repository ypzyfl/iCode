# ADR-headless-mode-ban--startup-command-gate-r3：命令守卫前移至沙箱启动之前，上游入口新增一处接线

- 责任人：施利利
- 状态：被取代（被 ADR-headless-mode-ban--startup-command-gate-r4 取代）
- 确认日期：2026-12-29
- 确认意见：按当前策略执行（含 workflow -- run 拦截规则）

> 本文为决策时点快照；现行规则以 `DEVELOPMENT.md`（R1/R2/R4/R9/R10/R13）与 `DIRECTORY.md` §3 为准。
>
> 本文取代 `ADR-headless-mode-ban--startup-command-gate-r2`（2026-12-28 签认）。**变更点**：
>
> 1. 合并 0.41.0 后 `src/chrys/app/cli/app.py::main()` 最先执行 `_enable_sandbox(sys.argv[1:])`，其后才调用 `aixcoding_startup()`；原「C004 是 `main()` 第一行」的上游假设失效。命令守卫从 `aixcoding_startup()` 拆出，前移到 `_enable_sandbox()` 之前单独调用，`_TASKS` 仍留在 `_enable_sandbox()` 之后（方案 A）；
> 2. 守卫在匹配前轻量剥离前置沙箱全局开关（`--sandbox`、`--no-sandbox`、`--sandbox-on-unavailable[=...]`），堵住开关置于命令名前时的漏拦；
> 3. R2 上游产品代码从 0 文件变为 1 文件：`src/chrys/app/cli/app.py::main()` 新增 2 行调用 + 1 行 marker，并登记定制点 `headless-mode-ban:app-early-guard`；
> 4. 匹配规则新增一条：`workflow`/`workflows` 后紧跟 `-- run` 的写法（上游 `_enable_sandbox()` 会去掉该 `--` 再分发）视同 `workflow run` 拒绝，堵住 `workflow -- run` 穿过守卫进入工作流执行的漏口。
>
> 未变更：禁用集合、固定短句 `无头模式已禁用。`、退出码 2、保留命令范围、两处既有 R2 适配（`tests/app/cli/test_app.py`、`scripts/check_wheel.py`）、`aixcoding_startup()` 内的兜底守卫与 `_TASKS` 顺序、不修改上游 parser/帮助文案、不新增 Ruff 豁免。

## 背景

r2 的守卫方案已随批次 `headless-mode-ban` 落地：在定制启动入口 `aixcoding_startup()` 最前面调用 `enforce_command_guard(sys.argv[1:])`，拒绝 `run`、`workflow run`/`workflows run`、`rsi eval`、`rsi optimize`，其余命令原样通过；上游产品代码零改动。

合并上游 0.41.0（PR #201，进程文件访问沙箱）后，暴露出两个契约缺陷：

- `_enable_sandbox()` 排在 `aixcoding_startup()` 之前。本机实测 `aixcoding-cli --sandbox run hi` 在 `process` 后端 Seatbelt 初始化失败时以 `SystemExit(78)` 退出，stderr 只有 `sandbox initialization failed: Operation not permitted`，**没有** `无头模式已禁用。`，退出码也不是 2。沙箱初始化失败路径（`bootstrap.py:145-151`、`guard.py:479-485`）抢在守卫之前终止进程；配置了 `sandbox.files.on_unavailable` 或非法 `--sandbox-on-unavailable` 同理。
- `_enable_sandbox()` 用 `parse_flags()` 剥离命令名前的沙箱开关后再分发，而守卫读的是原始 `sys.argv[1:]`。`--sandbox run hi`、`--sandbox workflow run x`、`--no-sandbox run hi` 等调用会让 `blocked_command()` 看到 `argv[0] == "--sandbox"` 而放行。

约束：上游沙箱要求「Runs before anything else in the process — the sandbox confines only threads started after it」（`app.py:288-289`）、「before any thread exists」（`guard.py:467`）；Linux 上 `confine.thread_count() > 1` 直接 `_fail()`（`bootstrap.py:113-118`），且 `freeze_process_env()` 之后不能改进程环境。因此不能把整个 `aixcoding_startup()`（含 `_TASKS`）移到 `_enable_sandbox()` 之前。

## 决策

采用**方案 A（拆分守卫前移）**：

- 在 `src/chrys/app/cli/app.py::main()` 中，于 `argv = _enable_sandbox(sys.argv[1:])` **之前**导入并调用 `chrys.app.aixcoding.startup.command_guard.enforce_command_guard(sys.argv[1:])`（2 行代码 + 1 行空行 + 1 行 marker，共 +4 行，R2 批准并登记 `headless-mode-ban:app-early-guard`）；
- `command_guard.blocked_command()` 匹配前轻量跳过前置 `--sandbox` / `--no-sandbox` / `--sandbox-on-unavailable[=...]`（遇 `--` 时与 `parse_flags` 一致，保留 `--` 及其后全部参数、不再剥离），口径对齐 `startup.py::parse_flags`，但不导入上游模块、不校验开关取值、不发出沙箱诊断；
- 拒绝：`argv[0] == "run"`；`argv[0] in {"workflow", "workflows"}` 且 `argv[1] == "run"`；`argv[0] in {"workflow", "workflows"}` 且 `argv[1:3] == ["--", "run"]`（口径对齐 `cli/app.py::_enable_sandbox` 对 `workflow -- run` 的处理）；`argv[0] == "rsi"` 且 `argv[1] in {"eval", "optimize"}`；命中时向 stderr 输出固定短句 `无头模式已禁用。` 并 `raise SystemExit(2)`；
- `_TASKS` 仍留在 `_enable_sandbox()` 之后由 `aixcoding_startup()` 执行，并保留 `aixcoding_startup()` 开头的兜底守卫调用（防上游将来移动挂接点）；
- 其余上游适配（`tests/app/cli/test_app.py` 的 `run` 分发断言、`scripts/check_wheel.py` 的拒绝契约探测）与拒绝契约探测模块 `aixcoding/tools/check_wheel_guard.py` 保持不变；
- 不修改上游 parser/帮助文案、沙箱实现、运行时可配置开关；不新增 Ruff 豁免。

## 理由

- **为什么前移守卫而非把沙箱纳入禁用范围**：沙箱是内核级文件访问纵深防御，覆盖 TUI 与 `icode acp` 等必须保留的能力；无头禁用是产品口径，禁的是无交互执行入口。两者正交，不能互相替代。
- **为什么方案 A 而非方案 B（守卫留原位、内部剥开关）**：仅剥开关能修漏拦，但沙箱初始化失败仍先于守卫 `SystemExit(78)`，无法保证「被禁命令一律 `无头模式已禁用。` + 退出码 2」；且被禁命令需先付 broker 启动开销、依赖 broker 见 EOF 自动退出的隐含行为。
- **为什么方案 A 而非方案 C（`aixcoding_startup()` 整段前移）**：整段前移既修不了开关前置漏拦（`blocked_command()` 仍读原始 `argv`），又让 `_TASKS`（环境变量注入、日志文件 sink、网关观察者）发生在沙箱 confine 之前，破坏「before any thread exists」不变量，Linux 上可能直接导致沙箱启用失败。
- **为什么可以安全前移导入**：`chrys.app.aixcoding.startup` 包顶层除 `logging.getLogger()` 外无副作用；`startup/tasks.py` 的上游 import 全在函数体内，因此 `main()` 最前导入 `command_guard` 不会在 confine 前启动线程、写文件或修改环境。
- **上游接触面最小化**：`app.py` 仅 2 行无业务逻辑的接线加 1 行 marker，全部判断留在定制包，符合 R1/R2；升级 0.41.x 时冲突面为单行级。

## 后果

- 本 fork 的任何 CLI 调用在进入沙箱初始化前先过命令守卫；被禁命令稳定失败（exit 2 + stderr `无头模式已禁用。`），无 broker 启动、无模型调用、无文件日志副作用。
- 沙箱启用与关闭对被禁命令的行为一致：即使 `process` 后端不可用、或 `sandbox.files.on_unavailable: refuse`、或前置了非法 `--sandbox-on-unavailable`，被禁命令仍先输出禁用提示并以 2 退出。
- 上游 `src/chrys/app/cli/app.py` 自此有 1 处 R2 接线与 marker；后续上游升级若移动 `_enable_sandbox()` 或引入更早的退出路径，需同步守卫位置，并由行为锚定测试报警。
- 守卫剥离的前置沙箱开关口径需与 `startup.py::parse_flags` 同步；上游新增全局前置参数时须更新剥离表。同理，`workflow -- run` 的识别口径需与 `_enable_sandbox()` 同步；上游若为其它命令增加类似的分隔符写法，须同步守卫并补行为锚定用例。
- 旧 ADR `ADR-headless-mode-ban--startup-command-gate-r2` 自本文签认起被取代，其正文保持签认时的原样。
