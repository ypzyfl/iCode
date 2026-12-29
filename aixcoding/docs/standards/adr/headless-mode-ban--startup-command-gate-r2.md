# ADR-headless-mode-ban--startup-command-gate-r2：拒绝提示固定短句，wheel 检查改用拒绝契约探测

- 责任人：施利利
- 状态：被取代（被 ADR-headless-mode-ban--startup-command-gate-r3 取代）
- 确认日期：2026-12-28
- 确认意见：

> 本文为决策时点快照；现行规则以 `DEVELOPMENT.md`（R1/R2/R4/R9/R13）与 `DIRECTORY.md` §3 为准。
>
> 本文取代 `ADR-headless-mode-ban--startup-command-gate`（2026-12-28 签认）。**变更点**：
>
> 1. 拒绝提示由「含被拦命令名与可用入口引导」改为固定短句 `无头模式已禁用。`（责任人指示，不再引导 TUI/ACP 入口）；
> 2. 上游适配范围由 1 个文件扩为 2 个：新增 `scripts/check_wheel.py`——守卫在参数解析前执行，`run --help` 同样被拒，原 wheel 帮助探测必然失败（PR #200 评审 blocker-2），改为拒绝契约探测；
> 3. 拒绝契约的探测逻辑落在定制模块 `aixcoding/tools/check_wheel_guard.py`，上游脚本只保留 `HELP_COMMANDS` 的 1 行移除与 1 处调用（+8/-1）。
>
> 未变更：禁用集合与匹配规则、挂接位置（C004 `aixcoding_startup()` 最前、`_TASKS` 循环之外）、退出码 2、保留命令范围、「不修改上游 parser/帮助文案」。

## 背景

旧 ADR 的守卫方案已随批次 `headless-mode-ban` 落地：在定制启动入口 `aixcoding_startup()` 最前面调用 `enforce_command_guard(sys.argv[1:])`，拒绝 `run`、`workflow run`/`workflows run`、`rsi eval`、`rsi optimize`，其余命令原样通过；上游产品代码零改动，唯一上游改动是 `tests/app/cli/test_app.py` 的 `run` 分发用例。

落地后的两处事实推动了决策更新：

- 责任人要求拒绝提示只保留 `无头模式已禁用。`，不再拼接被拦命令名，也不再引导使用交互界面。原文案硬编码命令名 `aixcoding-cli`，曾因写成不存在的 `icode` 被评审指出；为规避 RUF001 还一度新增了文件级 Ruff 豁免（R13 无依据，评审 blocker-1）。固定短句同时消除了这两个问题。
- `scripts/check_wheel.py`（CD 与 CI 的 wheel 安装验证）把 `run --help` 当作帮助探测项并以 `check=True` 执行；守卫拒绝 `run --help` 并以 2 退出，该步骤必然失败，CI 的 `Install wheel` 已经红过。

约束：`scripts/check_wheel.py` 是 stdlib-only 的上游脚本（pyproject 已为其登记 `T20`/`S603`/`S607` 的既有 per-file-ignore）；`aixcoding/tools/` 下直接调用 `subprocess` 会触发 S603，免掉需新增 Ruff 豁免（R13）。`check_wheel.py` 的 `run()` 以 `text=True` 且未指定 encoding 解码子进程输出，而传给子进程的 `icode_env` 显式过滤了 `PYTHON*`：父进程处于 UTF-8 模式而子进程按系统代码页写出时，解码线程失败，`CalledProcessError.stderr` 为 `None`。

## 决策

在定制启动入口 `aixcoding_startup()` 最前面（`_TASKS` 循环之前）调用命令守卫 `enforce_command_guard(sys.argv[1:])`：

- 拒绝：`argv[0] == "run"`；`argv[0] in {"workflow", "workflows"}` 且 `argv[1] == "run"`；`argv[0] == "rsi"` 且 `argv[1] in {"eval", "optimize"}`；
- 命中时向 stderr 输出固定短句 `无头模式已禁用。`（不拼接命令名与入口引导，不使用会触发 RUF001 的全角标点）并以 `SystemExit(2)` 退出；
- 其它参数（含空、`--help`/`--version`、未知子命令、`__tui_subprocess__`、`acp`、`serve`、所有保留命令）原样通过；
- 守卫逻辑全部落在新定制文件 `src/chrys/app/aixcoding/startup/command_guard.py`，不修改上游产品代码；`src/chrys/app/aixcoding/startup/__init__.py` 仅新增一处调用；
- 上游适配共 2 个文件，作为 R2 条目随本批次 design 签认批准，并加 R3 marker：
  - `tests/app/cli/test_app.py`：`run` 分发用例改为断言拒绝；
  - `scripts/check_wheel.py`：`HELP_COMMANDS` 移除 `("run",)`；`check_install` 内把仓库根接入 `sys.path` 并调用定制模块 `aixcoding/tools/check_wheel_guard.py::probe_disabled_headless`，复用脚本既有的 `run()`（不改其签名、不改 `icode_env`）；其余命令的帮助探测不变；
- 拒绝契约（由 `probe_disabled_headless` 校验）：`run --help`、`workflow run`、`workflows run`、`rsi eval`、`rsi optimize` 每条都必须退出码为 2、stdout 为空、stderr 含 `无头模式已禁用。`（也接受非 UTF-8 stderr 的反斜杠转义形式）；任一条不满足即 `sys.exit` 并指明命令与原因；子进程输出无法解码（`stdout`/`stderr` 为 `None`）时同样 `sys.exit`，提示父子进程编码不一致及处理办法，不把它当作拒绝成功或失败；
- 不跳过对 `run` 的 wheel 验证；不修改上游 parser/帮助文案；不新增运行时可配置开关；不新增 Ruff 豁免。

## 理由

- **固定短句**：责任人决定不再向用户引导入口；文案不再依赖命令名常量，守卫保持零上游依赖，也无需 RUF001 豁免（R13）。
- **修改 `scripts/check_wheel.py` 而非跳过验证**：守卫拒绝 `run --help` 是已签设计的既定行为，评审明确要求保留；直接跳过会让 wheel 安装态失去对 `run` 的任何检查。改为拒绝契约探测后，`run` 仍被验证，且验证的是现行行为。
- **探测逻辑放定制模块、脚本只留调用**：R4 要求新增代码落 `aixcoding/`；上游 diff 由内联的约 +31 行缩到 +8/-1，降低升级冲突面。helper 不直接调用 `subprocess`，而是接收调用方的 `run()`，因此不需要新增 S603 豁免。
- **不修改 `run()` 的解码方式**：给 `run()` 加 `encoding="utf-8", errors="replace"` 能从根上消除解码失败，但要改动上游既有行并扩大 R2 范围；现状 CI 父子进程编码一致、不触发该问题，故只在 helper 中把无法解码识别为明确的错误。
- **保留其余命令的帮助探测**：只有 `run --help` 与守卫冲突；`workflow --help`、`rsi --help` 等仍按原样验证。

## 后果

- 本 fork 的任何 CLI 调用在进入分发前先过命令守卫；被禁命令稳定失败（exit 2 + stderr `无头模式已禁用。`），无模型调用、无副作用。
- CD 与 CI 的 wheel 安装验证继续覆盖 `run`：以退出码 2、空 stdout、含提示的 stderr 为通过条件；据 PR #200 评审记录，拒绝契约探测落地后 CI 的 `Install wheel (windows)` 已通过。
- `scripts/check_wheel.py` 自此依赖仓库布局（需要 `aixcoding/tools/check_wheel_guard.py` 存在）；该脚本本就依赖仓库根（`.python-version`、`git ls-files aixcoding/manual`），未新增约束类别。
- 在「父进程 UTF-8 模式、子进程系统代码页」的环境下运行 `check_wheel.py`，会得到明确的编码不一致错误而非通过；处理办法是不设置 `PYTHONUTF8`/`PYTHONIOENCODING` 运行，或让父子进程使用同一编码。
- 后续若上游新增禁用命令的别名、改变 `sys.argv` 传参方式或移动 `aixcoding_startup()` 调用，需同步更新守卫并依赖行为锚定测试报警；若 upstream 重构 `scripts/check_wheel.py` 的 `HELP_COMMANDS` 或 `check_install`，需同步 helper 的调用点。
- 旧 ADR `ADR-headless-mode-ban--startup-command-gate` 自本文签认起被取代，其正文保持签认时的原样。
