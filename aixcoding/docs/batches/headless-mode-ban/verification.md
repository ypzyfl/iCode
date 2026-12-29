# 验证记录：禁止无头执行命令（headless-mode-ban）

> 活文档（不签认）。交付证据（R7）：实际执行的命令与输出摘要；真实性由双 AI 自审与评审抽查保障。

## 2026-12-28 门禁与自动化测试

命令：

```
uv run ruff check src/chrys/app/aixcoding/startup/command_guard.py scripts/check_wheel.py aixcoding/tools/check_wheel_guard.py aixcoding/tests/headless_mode/
uv run ruff format --check src/chrys/app/aixcoding/startup/command_guard.py scripts/check_wheel.py aixcoding/tools/check_wheel_guard.py aixcoding/tests/headless_mode/
```

结果：`All checks passed!` / `6 files already formatted`（exit 0）。

命令：

```
uv run pytest tests/app/cli/test_app.py aixcoding/tests/headless_mode -q -p no:cacheprovider
```

结果：`105 passed in 13.58s`（含 `test_wheel_probe_contract.py` 用假 runner 直接调用 `probe_disabled_headless` 的通过路径与异常路径）。评审描述的「Windows + 父进程 `PYTHONUTF8=1`」解码失败场景在本机（macOS）无法复现，未实测，仅由 `stderr is None` 的单元用例覆盖。

命令：

```
uv run python aixcoding/tools/check_docs.py
uv run python aixcoding/tools/check_docs.py --closure
uv run python aixcoding/tools/gen_customizations.py --strict
uv run python aixcoding/tools/check_r2_diff.py --base f93ddc2d
uv run python aixcoding/tools/check_r3_markers.py --base f93ddc2d
```

结果：`check_docs: scanned 44 ADR(s), 69 design(s), 68 self-review(s) under aixcoding/docs` / `check_docs: OK`；closure `check_docs: OK`；`gen_customizations: check OK — 177 registration row(s) / 265 marker(s) across 32 design(s), 31 retired id(s), 0 warning(s)`；`check_r2_diff: base=f93ddc2d changed=15 upstream_changed=2 approved_pool=157 ... check_r2_diff: OK`；`check_r3_markers: base=f93ddc2d upstream_changed=2 marker_checked=2 exempt=3 ... check_r3_markers: OK`。

## 2026-12-28 打包与 wheel 验证

命令：

```
uv build
uv run python scripts/check_wheel.py dist/icode_tui-0.38.0-py3-none-any.whl
```

结果：`Successfully built dist/icode_tui-0.38.0-py3-none-any.whl`；wheel 在干净 uv tool 环境安装后输出 `Installed 1 executable: aixcoding-cli` / `==> aixcoding-cli reports 0.38.0; 12 help screens render` / `==> aixcoding-cli refuses 5 disabled headless command(s)` / `==> installed package probes pass`（exit 0）。

命令：

```
uv run ty check --error-on-warning --python-platform linux src/chrys
uv run ty check --error-on-warning --python-platform darwin src/chrys
uv run ty check --error-on-warning --python-platform win32 src/chrys
```

结果：三平台均 `All checks passed!`（exit 0）。

## 2026-12-28 手工与子进程验收

在项目根目录用 `.venv/bin/aixcoding-cli` 逐条执行。

A 组（禁用命令）：

```
run hello
workflow run no-such-workflow-xyz
workflows run no-such-workflow-xyz
rsi eval
rsi optimize
```

结果：5 条全部 `exit=2`，stderr 首行 `无头模式已禁用。`

B 组（保留命令）：

```
workflow list --json
workflow
workflow validate src/chrys/service/workflows/builtins/demo-workflow.py
rsi start --help
rsi list --json
rsi dataset validate --help
agent list
--help
--version
```

结果：全部 `exit=0`；依次输出 workflow 列表 JSON（demo-workflow）、表格、`PASS demo-workflow (file) · 23 nodes · 27 edges`、rsi start 帮助、`[]`、dataset validate 帮助、agent 表（Code 等）、顶层 usage、`0.38.0`；仅既有设置键 warning。

C 组（ACP 与 serve）：

```
.venv/bin/aixcoding-cli serve --help
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":1,"clientCapabilities":{},"clientInfo":{"name":"test","version":"0"}}}' | perl -e 'alarm 15; exec @ARGV' .venv/bin/aixcoding-cli acp --agent Code --approval manual
```

结果：`serve --help` `exit=0`（usage 正常）；ACP 无 TTY 管道握手输出 `PASS ACP initialize`（initialize 响应含 `protocolVersion` 与 `agentCapabilities`）。未执行项：`serve` 浏览器端到端（需人工交互）；无终端 TUI 已确认不改造，未作观察。

## 0.41.0 合并后方案 A 补验（守卫前移至沙箱启动之前）

> 2026-12-29 后续：沙箱前接线已改为通用预检钩子 `aixcoding_preflight`，上游 marker 改为通用语义，登记 ID 改为 `headless-mode-ban:pre-sandbox-preflight`；行为不变。测试数从 95 增至 147（`aixcoding/tests/headless_mode` 加 `tests/app/cli/test_app.py`，含新增 `test_preflight_hook.py`）。详见 ADR r4。

背景：`_enable_sandbox()` 合并后先于 `aixcoding_startup()`；`design.md` 修订为方案 A（守卫单独前移、`_TASKS` 留原位、守卫剥离前置沙箱开关，R2 新增 `src/chrys/app/cli/app.py` +4 行含 1 行空行），ADR r3 已签认（2026-12-29）。

真实 CLI 端到端（本机 `process` 后端 Seatbelt `sandbox_init failed: Operation not permitted`，即 r2 下会 `exit=78` 且无禁用提示的场景）：

```text
aixcoding-cli --sandbox run hi                                  → exit=2, stderr 无头模式已禁用。
aixcoding-cli --no-sandbox workflow run demo                    → exit=2, stderr 无头模式已禁用。
aixcoding-cli --sandbox rsi eval --agent Code                    → exit=2, stderr 无头模式已禁用。
aixcoding-cli --sandbox-on-unavailable=refuse --sandbox run hi   → exit=2, stderr 无头模式已禁用。
aixcoding-cli --sandbox workflow list                            → exit=0, workflow 列表正常
```

`workflow -- run` 漏口补验（2026-12-29，macOS，工作目录 `/tmp`）：

```text
aixcoding-cli workflow -- run x                                  → exit=2, stderr 无头模式已禁用。, 约 0.2s
aixcoding-cli --sandbox workflows -- run x                       → exit=2, stderr 无头模式已禁用。, 约 0.2s
aixcoding-cli workflow -- validate nope.py                      → exit=1, 进入 validate（文件不存在）
aixcoding-cli workflow list                                     → exit=0, 放行
```

自动化与门禁：

- `aixcoding/tests/headless_mode`：`95 passed`（新增前置沙箱开关剥离、「`_enable_sandbox` 抛 `SystemExit(78)` 时守卫仍先拒绝」行为锚定用例，以及 `workflow -- run` 的单元与行为锚定用例）；
- `tests/app/cli/test_app.py`：`47 passed`；
- `ruff check` / `ruff format --check` / `ty check`（linux、darwin、win32）：全部通过；
- `check_docs.py`、`gen_customizations.py --strict`（186 登记行 / 274 marker / 0 warning）、`check_r2_diff.py --base HEAD`：全部 OK；
- `scripts/chrys_test.py --smart --paths <本次改动>`：`819 passed, 4 skipped, 58 failed`；`aixcoding/tests -m "not integration and not gc_calibration"`：`2065 passed, 49 skipped, 7 failed`。

上述失败经 `git archive HEAD src/chrys` 对照组逐类复现分类：① 本机 macOS Seatbelt 不可用导致沙箱相关测试 `exit=78`（既有环境问题）；③ 本机缺 `sha256sum` 导致 `test_binary_cd` 资源包测试失败，以及 caseless volume 路径测试差异（既有环境问题）。另：本机 WorkBuddy 运行时的 `sitecustomize.py` 替换 `shutil.rmtree` 会导致 `tests/service/state/test_session_migration.py` 收集错误，跑测试时需清空 `PYTHONPATH`。

> **更正（2026-12-29）**：上文第 ② 项「上游部分测试真实调用 `icode run`，与既有 headless-mode-ban 政策冲突（`exit=2`）」被当时误归为既有环境问题，实际是本批次的回归。经 PR #200 第五轮评审指出后，已在 4 个上游测试文件加隔离夹具修复，见下一节。

## PR #200 第五轮评审整改（2026-12-29）

1. **Blocker-4 上游回归**：`_enable_sandbox()` / `aixcoding_startup()` 之前的入口守卫使 4 个上游 CLI 测试文件的 `run` 路由用例在 `command_guard.enforce_command_guard` 处 `SystemExit(2)`。在 `tests/app/cli/test_missing_working_dir.py`、`test_guard_storage_startup.py`、`test_guard_review.py`、`test_guard_restore_workspace.py` 各加一个模块级 autouse 夹具 `_isolate_headless_command_guard`，局部隔离两处守卫（`startup._PREFLIGHT_HANDLERS = ()`、`startup.enforce_command_guard` 置空），原有业务断言不变，未 skip、未改为断言退出码 2；每处带 R3 marker 并登记 R2。
2. **Finding-5 格式**：`ruff format` 修正 `ADR-headless-mode-ban--startup-command-gate-r4.md` 内嵌 Python 示例（`_PREFLIGHT_HANDLERS` 与函数定义间补空行）；`ruff format --check` 对该文件通过。
3. **A/B 对照**（本机 macOS，清空 `PYTHONPATH`，基线副本用 `git archive f1225aa02 src tests pyproject.toml` 解到 `/tmp`，并补入已编译的 `zh-Hans/LC_MESSAGES/chrys.mo`，否则中文用例因缺翻译产物失败）：

   | 版本 | 四个测试文件结果 |
   |---|---|
   | 基线 `f1225aa02` | `156 passed` |
   | 当前分支（含整改） | `156 passed` |

   整改前当前分支为 `129 passed, 27 failed`（16 个 `test_guard_restore_workspace.py`、5 个 `test_guard_storage_startup.py`、4 个 `test_missing_working_dir.py`、2 个 `test_guard_review.py`；与评审在 Windows 上看到的 21 项失败同源，差异来自平台跳过）。
4. 复跑门禁：`gen_customizations.py --strict`（190 行 / 278 marker）、`check_r3_markers.py --base f1225aa02`（7 个上游文件 7 处 marker）、`check_docs.py --closure`、ruff 检查与格式检查均通过；`aixcoding/tests/headless_mode` 与 `tests/app/cli/test_app.py` 147 passed。

## PR #200 CI 复查整改（2026-12-29，第二轮）

CI run 52434878670（提交 `632468e8e`）暴露了上一轮只覆盖 4 个测试文件的遗漏：

| 失败项 | 数量 | 原因 | 整改 |
|---|---|---|---|
| `tests/app/cli/test_guard_empty_workdir.py::test_empty_workdir_matches_actual_cli_restore[False/True]` | 2 | 进程内 `app.main()` 走 `run` 被守卫拒绝 | 模块级 autouse 夹具 `_isolate_headless_command_guard` |
| `tests/foundation/test_guard.py::test_a_whole_turn_without_the_sandbox_leaves_the_process_untouched[installed/hidden]` | 2 | `_UNTOUCHED` 子进程脚本调用 `main()` 走 `run` | 脚本内 `main()` 前隔离两处守卫 |
| `tests/foundation/sandbox/test_storage_startup.py::test_real_cli_storage_survives_confinement_and_another_restore[12 组]` | 12 | `_storage_startup_child.py` 真实 CLI 探测走 `run` | 子进程 `main()` 导入后隔离两处守卫 |
| `tests/foundation/sandbox/test_unified_entry.py::test_cli_sandbox_task_outside_workdir[existing/deleted/deleted_no_workdir]` | 3 | 子进程脚本调用 `app.main()` 走 `run` | 脚本内 `app.main()` 前隔离两处守卫 |
| wheel 检查（Windows，Python 3.15.3） | 1 | `check_wheel.py::run()` 未指定编码；Python 3.15 子进程按 UTF-8 输出中文拒禁提示，父进程按 cp1252 解码抛 `UnicodeDecodeError` | `run()` 增加 `encoding="utf-8", errors="replace"`（scripts/check_wheel.py，R2 已登记） |

本机（macOS，清空 `PYTHONPATH`）复跑四个测试文件：整改前 `78 项中 19 项失败`（59 passed），整改后 `78 passed`；其中 storage_startup 12 组、test_unified_entry 3 组在本机与 Linux CI 上失败，Windows CI 仅前两组文件共 4 项（另两组带 `needs_kernel` 或平台条件）。门禁：`gen_customizations.py --strict`（194 行 / 283 marker）、`check_r3_markers.py --base f1225aa02`（11 个上游文件 11 处 marker）、`check_docs.py --closure`、ruff 检查与格式检查均通过。Windows wheel 检查的编码修复仅由代码审查确认，本机为 macOS 未实测。

## PR #200 第六轮评审整改（2026-12-29，第三轮）

1. **Blocker-5（Windows wheel 检查编码）**：
   - 根因确认：上一轮只在父进程加了 `encoding="utf-8"`，而子进程环境由 `icode_env` 清理 `PYTHON*` 后未指定输出编码；中文 Windows 下 Python 3.14 子进程重定向 stderr 默认 CP936，与父进程 UTF-8 解码不一致，中文提示被解成乱码导致 `stderr lacks the disabled-headless prompt` 误判。
   - 修复（`scripts/check_wheel.py`）：把环境构造抽成顶层 `_icode_env(home, tools)`，在清理 `CHRYS_`/`PYTHON*` 后显式设置 `PYTHONIOENCODING="utf-8"`；`run()` 保留 `encoding="utf-8", errors="replace"`，父子两侧统一 UTF-8。
   - 回归测试（`aixcoding/tests/headless_mode/test_wheel_probe_contract.py`，+4 项）：`_icode_env` 清掉继承的 `PYTHONIOENCODING=cp936`/`PYTHONPATH` 并固定 `utf-8`；真实子进程在注入 `PYTHONIOENCODING=cp936` 的环境变量下按 `_icode_env` 启动，输出的 `sys.stderr.encoding` 为 `utf-8`，拒禁提示按 UTF-8 解码等于 `无头模式已禁用。`。
   - 本机为 macOS，无法复现 CP936 默认 locale，测试通过“父环境故意设 cp936、子进程由 `_icode_env` 改写为 utf-8”验证；中文 Windows 的真实 CP936 组合仍需 CI 复核。
2. **非阻塞 1（隔离收敛）**：新增定制测试辅助 `aixcoding/tests/headless_mode/guard_isolation.py::isolate_headless_command_guard(monkeypatch)`，只从 `_PREFLIGHT_HANDLERS` 移除无头命令守卫并屏蔽 `startup.enforce_command_guard` 兜底，保留其它预检处理器；5 个上游 guard 测试模块的 autouse 夹具改为调用该辅助（上游各减 3 行）；3 个子进程脚本改为等价的“只移除无头守卫”过滤。新增单元测试验证隔离后其它处理器仍在且守卫被屏蔽。
3. **非阻塞 2（文档同步）**：`requirements.md:49` 改为 10 个上游适配文件；`plan.md:24` 改为 11 个上游文件、ADR r4 已签认（2026-12-29）现状；`design.md` R2 表、登记行（check_wheel marker 计数 4、storage-child anchor）、代码落点、`test-plan.md` 同步。
4. 验证：`aixcoding/tests/headless_mode` 104 passed；本机 10 个相关测试文件合计 385 passed；`check_docs.py --closure`、`gen_customizations.py --strict`（194 行 / 284 marker）、`check_r2_diff.py --base f1225aa02`、`check_r3_markers.py --base f1225aa02`（11 个上游文件 11 处 marker）、ruff 检查与格式检查通过。



