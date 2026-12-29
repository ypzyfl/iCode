# 测试方案：禁止无头执行命令（headless-mode-ban）

> 活文档：随时更新、不签认；其质量由双 AI 自审（SELF-REVIEW-HOWTO）与行为锚定测试本身保障。

## 测试范围与策略

- **单元层**（`aixcoding/tests/headless_mode/`）：纯函数 `blocked_command(argv)` / `enforce_command_guard(argv)`，覆盖禁用集合、保留集合、别名、空参数与边界；不导入上游 CLI 模块。
- **行为锚定层**（同一测试目录）：按 DEVELOPMENT.md §5 行为锚定要求，真实调用上游入口 `chrys.app.cli.app.main()`（即 C004 挂接点 `aixcoding_startup` 的调用方，**不 mock 该符号本身**）：
  - 设定 `sys.argv` 为被禁命令，断言 `main()` 抛出 `SystemExit`、exit code 为 2、stderr 含中文禁用提示、对应子命令模块的 `main` 未被调用（可 monkeypatch 子命令模块作为非锚点协作对象验证未被调用）；
  - 设定 `sys.argv` 为保留命令（`acp`、`serve`、`workflow list`、`rsi list`、`rsi start`、默认 TUI、`--help`、`--version`），断言不被守卫拦截并进入原分发（可用已有测试桩/仅 monkeypatch 下游分派函数作为协作者，不 mock `aixcoding_startup`/`main`）。
- **回归层**：上游 CLI 相邻测试：`tests/app/cli/test_app.py`（含 R2 批准的单用例适配）、`test_guard_review.py`、`test_guard_storage_startup.py`、`test_guard_restore_workspace.py`、`test_missing_working_dir.py`、`test_guard_empty_workdir.py`（以上 5 个 guard 回归文件通过公共辅助 `aixcoding/tests/headless_mode/guard_isolation.py` 只隔离无头守卫处理器，保留其它预检处理器与原有沙箱/恢复/存储业务断言）、`tests/foundation/test_guard.py`、`tests/foundation/sandbox/test_storage_startup.py`（子进程 `_storage_startup_child.py`）、`tests/foundation/sandbox/test_unified_entry.py`（后三者在子进程脚本内只移除无头守卫处理器）、`test_run.py`、`test_workflow.py`、`test_workflow_validate.py`、`test_rsi*.py`、`tests/app/acp/test_stdio.py`（ACP 不受影响）。
- **端到端手工层**：A（禁用）/ B（保留）/ C（ACP 与 serve 不受影响）三组子进程/管道验收，命令与结果记入 `verification.md`（2026-12-28）；D 组无终端场景已确认不改造，仅作现状参考、不参与验收。
- **打包检查层**：`scripts/check_wheel.py` 在 wheel 干净安装后对禁用命令断言退出码 2、stdout 为空、stderr 含禁用提示；`aixcoding/tests/headless_mode/test_wheel_probe_contract.py` 锁定该探测契约。

## 覆盖矩阵

| 验收标准（对应 requirements.md） | 测试入口（文件::用例） | 类型 |
|---|---|---|
| `run` 任意参数被拒、非 0、stderr 中文提示、不进入 run 逻辑 | `aixcoding/tests/headless_mode/test_command_guard.py`（参数化 `run`/`run hello -a Code`/`run --help`）；`test_entry_guard.py::test_real_main_blocks_headless_command_before_tasks_and_dispatch`（参数化） | 单元 + 行为锚定 |
| `workflow run` / `workflows run` 被拒；`workflow list/validate/default/--help` 保留 | `test_command_guard.py`（边界矩阵）；`test_entry_guard.py::test_real_main_blocks_headless_command_before_tasks_and_dispatch`（参数化）、`test_real_main_allows_preserved_commands` | 单元 + 行为锚定 |
| `rsi eval` / `rsi optimize` 被拒；`rsi start` 等 rsi 子命令保留 | `test_command_guard.py`（子命令矩阵）；`test_entry_guard.py::test_real_main_blocks_headless_command_before_tasks_and_dispatch`（参数化）、`test_real_main_allows_preserved_commands` | 单元 + 行为锚定 |
| 沙箱开关置于命令名前（`--sandbox run hi` 等）仍被拒，且在 `_enable_sandbox()` 之前拒绝 | `test_command_guard.py`（前置开关矩阵）；`test_entry_guard.py::test_real_main_blocks_headless_command_before_sandbox_startup`（断言 `_enable_sandbox` 未被调用） | 单元 + 行为锚定 |
| 通用预检钩子：处理器按序执行、传入 `argv`、`SystemExit` 终止后续处理器、意外异常不吞、`main()` 中先于 `_enable_sandbox()` 调用 | `test_preflight_hook.py`（`_PREFLIGHT_HANDLERS` 顺序、异常传播、`main()` 调用顺序） | 单元 + 行为锚定 |
| `workflow -- run` / `workflows -- run` 被拒；`workflow -- validate`、`workflow -- list`、`workflow --` 保留 | `test_command_guard.py`（`--` 分隔符矩阵）；`test_entry_guard.py::test_real_main_blocks_headless_command_before_sandbox_startup`（参数化） | 单元 + 行为锚定 |
| 保留管理命令、顶层 `--help`/`--version`、默认 TUI、`__tui_subprocess__` | `test_command_guard.py`（allow 矩阵）；`test_entry_guard.py::test_real_main_allows_preserved_commands`、`test_real_main_allows_tui_routes`、`test_real_main_allows_tui_subprocess_route`、`test_real_main_allows_top_level_help_and_version`；上游现有 `tests/app/cli/test_app.py` 分发用例 | 单元 + 行为锚定 + 回归 |
| `serve` 不被拦截 | `test_command_guard.py`；`tests/app/cli/test_app.py` 现有 serve 分发用例；手工/子进程验收（verification.md：`serve --help` 退出码 0；`serve` 浏览器端到端需人工、未自动化） | 单元 + 回归 + 手工 |
| `acp` 无 TTY 正常 initialize、不受守卫影响 | `aixcoding/tests/acp/` 现有测试；`tests/app/acp/test_stdio.py`；手工/子进程 ACP initialize 管道握手（verification.md：PASS） | 行为锚定/回归 + 手工 |
| 无终端 TUI 维持现状 | 无新增拦截测试；守卫 allow 矩阵覆盖默认 TUI 与 `__tui_subprocess__`；无终端 TUI 不改造，仅现状观察 | 单元 + 手工观察 |
| wheel 安装后被禁命令拒绝契约 | 定制契约测试 `aixcoding/tests/headless_mode/test_wheel_probe_contract.py`（用假 runner 直接调用 `probe_disabled_headless`：正常拒绝、检查型 runner 抛出的非 0 退出、反斜杠转义的提示均通过；错误退出码、stdout 非空、缺提示、输出无法解码均 `SystemExit`）；打包验证 `scripts/check_wheel.py`（退出码 2 / stdout 空 / stderr 提示） | 契约 + 打包 |
| 上游产品代码仅含已批准的 1 处接线（`src/chrys/app/cli/app.py`）及批准适配改动（测试 + `scripts/check_wheel.py`） | `git diff` 核对 R2 表；`uv run python aixcoding/tools/gen_customizations.py --strict`；`check_docs.py` | 检查 |
| 新增测试全绿、既有回归通过 | `uv run pytest aixcoding/tests/headless_mode -n0`；`uv run pytest tests/app/cli -n0`；`uv run pytest aixcoding/tests -m "not integration and not gc_calibration"` | 全量回归 |
| 上游 guard 类回归（入口守卫隔离后业务断言不变） | `tests/app/cli/test_guard_review.py`、`test_guard_storage_startup.py`、`test_guard_restore_workspace.py`、`test_missing_working_dir.py`；A/B 对照基线 `f1225aa02` 均为 156 passed | 回归 + A/B |

## 异常与降级路径

- 守卫为纯字符串判定，无 I/O、无配置读取、无外部调用；输入为空、只有选项、未知子命令、非 ASCII 参数均按“放行”处理（不误拦）。
- 守卫发现问题（异常/测试失败）时宁可停止上线并通过 `git revert` 回滚；不做吞错降级，避免“静默放行”变成安全/合规漏口。
- 若 `aixcoding_startup()`/`main()` 接线被上游改变，行为锚定测试（真实调用 `main()`）会失败并阻断合并。
- `--help` 文案仍列出禁用命令属于已确认的取舍，不作为异常处理。

## 手工验证记录

2026-12-28 已执行 A/B/C 组子进程与管道验收，各条命令与结果记入 `verification.md` 的「2026-12-28 手工与子进程验收」节：A 组 5 条全部退出码 2 且输出中文禁用提示；B 组 9 条全部退出码 0；C-01 ACP initialize 管道握手 PASS、C-02 `serve --help` 退出码 0。C-03（`serve` 浏览器端到端）需人工交互，未自动化执行；D 组无终端 TUI 维持现状、不验收。
