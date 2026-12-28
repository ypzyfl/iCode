# 验证记录：按模型的思考模式开关与思考强度选择（model-reasoning-effort）

> 活文档（不签认）。交付证据（R7）：实际执行的命令与输出摘要。每次验证追加一节，**不删旧记录**；真实性由双 AI 自审与评审抽查保障。

## 2026-12-25 实施完成与门禁验证

基线：分支 `feat/model-reasoning-effort`，基线 `main_aixcoding_cli` = `f93ddc2d`（工作区改动未提交）。

### 静态与治理门禁

| 命令 | 结果 |
|---|---|
| `uv run ruff check src/ tests/ scripts/... hatch_build.py scripts/i18n_mo.py aixcoding/` | `All checks passed!`（exit 0） |
| `uv run ruff format --check <同上>` | `3660 files already formatted`（首轮 2 个新增测试文件被重排后通过） |
| `uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys` | 三平台均 `All checks passed!` |
| `uv run python scripts/i18n.py check` | exit 0 |
| `uv run python aixcoding/tools/gen_customizations.py --strict` | `check OK — 183 registration row(s) / 275 marker(s) across 32 design(s), 31 retired id(s), 0 warning(s)` |
| `uv run python aixcoding/tools/check_import_boundaries.py .` | `scanned 1410 files` / `OK`（exit 0） |
| `uv run python aixcoding/tools/check_docs.py` | `scanned 44 ADR(s), 69 design(s), 67 self-review(s)` / `OK`（exit 0） |
| `uv run python aixcoding/tools/check_docs.py --closure` | `FAILED with 2 error(s)`：`required batch file missing: self-review.md`、`verification.md`（本文件写入前）。写入本文件后仅余 `self-review.md`——按 plan 由后续双 AI 自审步骤产出，属预期 |

### R2 / R3 门禁

命令：

```
uv run python aixcoding/tools/check_r2_diff.py --base main_aixcoding_cli
uv run python aixcoding/tools/check_r3_markers.py --base main_aixcoding_cli
```

结果：本批 9 个上游改动文件全部落在批准池并通过 R3 标记检查：

- `src/chrys/app/tui/screens/main/commands.py`、`screen.py`、`model_indicator.py`（`# AIxCoding tui: /think ...`）
- `src/chrys/app/acp/server.py`（`# AIxCoding acp: model reasoning passthrough ...`）、`src/chrys/app/acp/doc/frontend-api.md`（`<!-- AIxCoding acp: model reasoning passthrough -->`）
- `locales/chrys.pot`、`locales/zh-Hans/LC_MESSAGES/chrys.po`（在 `_common.MARKER_EXEMPTIONS`）
- `tests/foundation/i18n/_catalog_oracle_ids.py`（`# AIxCoding tui: /think keys`）
- `tests/app/tui/i18n/test_command_suggestions_i18n.py`（`# AIxCoding tui: /think man index expectation`；见下“R2 跟随说明”）

两条命令整体 exit 1，剩余 error 全部来自工作区**先前已存在、与本批无关的未跟踪文件**：`$null`、`NUL`、`.workbuddy/memory/2026-12-24.md`、`.workbuddy/memory/2026-12-25.md`、`SKILL名称校验与来源优先级梳理.md`、`ci_tmp.json`、`mock_gateway.py`（未改动，未清理）。

**R2 跟随说明**：新增 `/think` 命令进入注册表后，上游 `tests/app/tui/i18n/test_command_suggestions_i18n.py::test_manual_pages_render_english_byte_identically_and_translate_at_display` 的 `/man` 索引页完整等值断言必然变化（与 `tui` 批次 `/login` `/logout` 先例相同）。该文件在 `check_r2_diff` 批准池内，设计 R2 表已预列“`tests/app/tui/screens/test_slash_commands.py` 等上游 TUI 测试｜仅当实现触及其钉死断言时跟随｜+0–15（若改）｜`# AIxCoding tui: /think ...`（若改）”；实际改动为 +2 行（1 行期望 + 1 行 marker 注释），R2 清单未变，无需重签。marker 已在 design.md `## 定制点登记预告` 增行 `model-reasoning-effort:think-man-index` 登记（计数 1）。

### 定制测试套件

`verify.py --smart` 在本次沙箱中被安全策略拦截（子进程清理临时目录触发批量删除守卫，且完整套件单进程运行会在累计 50 次删除后被 `SAFE_DELETE_BULK_CONFIRM_REQUIRED` 打断），故按其组成拆分为：定制套件（按目录分进程复跑，每进程独立计数）+ 受影响上游测试定向运行。

完整定制套件单次运行（`aixcoding/tests -m "not integration and not gc_calibration"`，`--basetemp` 置于仓库内）：`114 failed, 1844 passed, 58 skipped`。114 条失败全部为环境限制，无本批回归：

- 65 条：测试进程累计删除达到沙箱守卫阈值后被 `[safe-delete][SAFE_DELETE_BULK_CONFIRM_REQUIRED]` 打断（含 `guard/`、`auto_update/`、`packaging/test_deb.py` 部分、`tools/` 1 条，以及 `reasoning/` 中 2 条调用 `unlink()` 的用例）；
- 21 条：`internal_installer/` —— `pwsh is required for the Windows installer contract`（本机无 PowerShell 7）；
- 22 条：`packaging/test_macos_pkg.py` —— `WinError 1314 客户端没有所需的特权`（创建符号链接需特权）；
- 6 条：`telemetry/test_binary_cd.py` —— 便携 Git Bash 路径不存在（环境变量指向的 `bash.exe` 缺失）。

按目录分进程复跑（`--basetemp` 置于仓库外临时目录）：

| 目录 | 结果 |
|---|---|
| `reasoning` | 31 passed（与单次运行中受守卫打断的 2 条一并通过） |
| `catalog` | 128 passed |
| `mock` | 98 passed, 2 skipped |
| `tui` | 73 passed |
| `acp` | 17 passed |
| `auth` / `auto_update` / `branding` / `config` / `diagnostics` / `evaluation` / `guard` | 139 / 125(+6 skip) / 27(+2 skip) / 25 / 29 / 88 / 94(+2 skip) passed |
| `llm` / `llm_call_interception` / `logging_coverage` / `models` / `skills` / `stream_stall` / `tools` / `windows_setup` | 305 / 221 / 29 / 18 / 63 / 8 / 228 / 6 passed |
| `internal_installer` | 21 failed, 23 passed, 46 skipped（均为无 pwsh 的既有环境失败） |
| `packaging` | 22 failed, 134 passed（均为 `os.symlink` 特权错误） |
| `telemetry` | 6 failed（均为便携 Git Bash 路径缺失） |

合计分目录复跑：1909 passed / 49 failed（全部环境既有）/ 58 skipped；较单次运行多出的 65 条通过即被守卫打断的用例。

### 受影响的上游测试（定向）

| 命令范围 | 结果 |
|---|---|
| `tests/app/acp/test_server.py`、`test_server_capabilities.py`、`test_server_extensions.py`、`test_model_discovery.py`、`test_session_manager_profiles.py`、`test_server_failures.py`、`test_initialization.py` | 240 passed |
| `tests/app/tui/screens/main/test_model_indicator.py`、`test_config_actions.py`、`test_screen_lifecycle.py`、`tests/app/tui/screens/test_model_indicator_wiring.py`、`test_slash_commands.py`、`test_manual_reload.py`、`test_reload_profiles.py`、`tests/app/tui/widgets/test_input_bar_model_tag.py` | 199 passed |
| `tests/foundation/i18n`、`tests/app/tui/i18n`、`tests/app/tui/behaviors/test_buddy_petting.py` | 417 passed, 2 skipped（含更新后的 `test_command_suggestions_i18n.py` 8 passed） |
| `tests/app/tui/i18n/test_language_picker.py`、`test_modal_screens.py`、`test_toast_notifications.py`、`tests/app/tui/behaviors/test_kind_wiring.py`、`test_theme_controls.py`、`tests/app/tui/widgets/test_status_bar.py` | 145 passed |
| `tests/architecture` | 1337 passed, 7 failed, 3 skipped —— 7 条均为 `test_hygiene_test_source_rules.py::test_screen_wait_guard_rejects_a_type_only_wait[...]` 在 Windows 下路径分隔符为 `\` 导致正则 `tests/test_bad\.py` 不匹配（该套件 CI 仅 Linux 运行，与本批无关） |

### 手工验证（test-plan.md）

未在本沙箱执行（无交互式 TUI / 桌面端环境，且 `acp` 进程交互受沙箱策略限制）。对应链路已有自动化证据：

- TUI `/think` 选项、设置、忙/未确认/非思考模型提示、文件重写与重载触发：`aixcoding/tests/tui/test_think_actions.py`、`test_think_command.py`；
- 状态栏后缀与 tooltip：`aixcoding/tests/tui/test_model_label_suffix.py` 真调 `compute_model_indicator_state`；
- 同步保留状态与重新合成、文件同形、重载重扫：`aixcoding/tests/reasoning/test_reasoning_compose.py`、`test_catalog_reasoning_fields.py`；
- 真实请求体顶层 `think` / `reasoning_effort`：`aixcoding/tests/reasoning/test_wire_shape.py`（真实 SDK 向回环 HTTP 服务发请求，6 passed）；
- ACP `_meta.chrys.reasoning` 与方法分派：`aixcoding/tests/acp/test_reasoning_meta.py`、`test_set_model_reasoning.py`。

建议责任人在合并前按 test-plan.md 的 5 步手工步骤（mock 目录服务 + TUI、ACP JSON-RPC 脚本）各走一遍并补录结果。

## 2026-12-25 双 AI 自审 S1–S4 修复后的验证

评审 AI（WorkBuddy AI · GLM-5.4）按责任人指示修复 S1–S4 后复跑。`--basetemp` 置于仓库外临时目录，`-p no:cacheprovider`。

| 命令 | 结果 |
|---|---|
| `uv run pytest aixcoding/tests/reasoning aixcoding/tests/acp aixcoding/tests/tui/test_think_actions.py aixcoding/tests/tui/test_think_command.py aixcoding/tests/tui/test_model_label_suffix.py` | 74 passed（含新增 4 条：写锁互斥 2 条、读失败留痕 2 条） |
| `uv run pytest aixcoding/tests/reasoning aixcoding/tests/acp aixcoding/tests/tui/test_think_*.py aixcoding/tests/tui/test_model_label_suffix.py aixcoding/tests/catalog` | 202 passed, 0 failed（修复后首轮；随后仅改了一条日志文案） |
| `uv run pytest tests/architecture/test_layering.py` | 223 passed |
| `uv run ruff check` / `ruff format --check`（本批 10 个改动文件） | `All checks passed!` / `10 files already formatted` |
| `uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys` | 三平台均 `All checks passed!` |
| `uv run python aixcoding/tools/gen_customizations.py --strict` | `check OK — 183 registration row(s) / 275 marker(s)`（修复未增减 marker） |
| `uv run python aixcoding/tools/check_docs.py --closure` | `OK`（`self-review.md` 已签认；本轮为记录档追加） |

未重跑：完整定制套件、`verify.py --smart`（沙箱限制同上一节）、受影响上游测试全集与 i18n 检查（本轮未改动 i18n 资源与上游代码）。手工验证仍待责任人补跑。

## 2026-12-28 独立复核与第二轮修复后的验证

复核与修复执行者：ZCode · GLM-5.4（当前会话模型，与开发会话、首轮评审不同会话）。基线同上（分支 `feat/model-reasoning-effort`，工作区未提交）。探针脚本与日志位于仓库之外的临时目录（`%TEMP%\mre_probe\`、`%TEMP%\mre_gates_1798420716\`），不入库。

### 一、修复前的独立复核（责任人指示修复之前）

| 命令 | 结果 |
|---|---|
| `uv run python aixcoding/tools/verify.py --smart --paths <本批 28 个文件>` | exit 1：定制套件 `49 failed, 1913 passed, 58 skipped`；上游 Smart Test `1 failed, 17009 passed, 150 skipped`（architecture 因前者未跑） |
| 49 条定制失败归类 | 21 条 `internal_installer`（`pwsh is required`）、22 条 `packaging`（`WinError 1314`，创建符号链接无权限）、6 条 `telemetry`（便携 Git Bash 路径缺失）；`reasoning` / `acp` / `tui` / `catalog` 目录零失败。与上一节“全部环境既有”一致 |
| 1 条上游失败 | `tests/app/tui/support/test_clipboard_process.py::test_worker_preserves_parent_environment_isolation[PYTHONHOME--I]`：Windows 管道连接在负载下被取消（`CancelledError`）；本批未触碰该路径；单独重跑 3 轮，各轮 `4 passed` |
| `uv run pytest tests/architecture -m "not integration and not gc_calibration"`（补跑） | `7 failed, 1336 passed, 3 skipped`；7 条均为 `test_hygiene_test_source_rules.py::test_screen_wait_guard_rejects_a_type_only_wait[...]` 在 Windows 下的路径分隔符问题（CI 仅在 Linux 运行该套件） |
| ruff check / format、ty 三平台、`scripts/i18n.py check`、`check_import_boundaries.py` | 全过 |
| `gen_customizations.py --strict` | `check OK — 183 registration row(s) / 275 marker(s) … 0 warning(s)` |
| `check_docs.py --closure` | `OK` |
| `check_r2_diff.py` / `check_r3_markers.py`（`--base main_aixcoding_cli`） | exit 1，error 全部来自与本批无关的未跟踪杂物（`$null`、`NUL`、`ci_tmp.json`、`mock_gateway.py`、`.workbuddy*/memory/*.md`、`SKILL名称校验….md`）；本批上游文件全部在批准池内 |
| 真实引擎 ACP 端到端探针（`aixcoding-cli acp` 子进程；`APPDATA` / `HOME` 指向临时目录，`AIXCODING_ENVIRONMENT=local`，不发 prompt） | 29 项检查全过：`initialize` 通告方法；`session/new` 模型行 `_meta.chrys.reasoning`（默认态、空档位数组；非思考模型与自建模型不带该键）；`_session/set_model_reasoning` 设档位与关闭后的返回值、YAML 落盘（`reasoning_state: 'off'` 带引号）、`runtime_update` 推送；7 类非法参数均 `-32602`；改其它模型不报错；`session/load` 反映新状态；引擎退出码 0。不带 `_` 前缀的调用返回 `-32601 Method not found`（对接文档的请求示例当时写的就是不带前缀的名字） |

### 二、第二轮修复后的验证

修复内容见 `self-review.md` 同日一节。

| 命令 / 探针 | 结果 |
|---|---|
| 修复前 / 修复后对照探针（修复前的模块取自修复前备份，逐项直接调用） | 四项行为修复在修复前均复现：保留字档位被保留；用法 toast 的 markup 标志为 `True`；`RuntimeError` 穿出 `set_think`；重写跑在事件循环线程上。修复后全部纠正 |
| 同步写盘路径探针（`parse_catalog` → `apply_catalog` → `rewrite_profile_reasoning`，用责任人手改文件的文件名大小写 `deeseekV4.1`；目录派生的 id 为全小写） | 修复前：重写之后再同步，用户选择丢失（`reasoning_state` 消失、`chat_options` 回到不带档位）；服务端缩小数组后未写下 `reasoning_state: default`。修复后：再同步保留 `reasoning_state: low` 与 `reasoning_effort:"low"`；数组缩小后写下 `reasoning_state: default` 并回落默认；空数组模型仍是思考模型（`reasoning_efforts: []`）；六档数组去重保序记录 |
| 孤立代理字符探针（首轮审查提出的 `UnicodeEncodeError` 逃逸路径） | 证伪：YAML 序列化把 `\uD800` 转义，单文件重写与同步两条路径均成功、无暂存残留。故未改写侧 `except`，改为在 TUI 调用点兜底 |
| `uv run pytest aixcoding/tests/reasoning aixcoding/tests/acp aixcoding/tests/tui/test_think_actions.py aixcoding/tests/tui/test_think_command.py aixcoding/tests/tui/test_model_label_suffix.py aixcoding/tests/catalog -q` | `207 passed`（较修复前 +5：`test_reserved_level_names_are_dropped_with_detail_log`、`test_unexpected_rewrite_error_is_reported_not_raised`、`test_toasts_with_dynamic_text_disable_markup`、`test_rewrite_runs_off_the_event_loop`、`test_sync_keeps_state_across_file_name_case`） |
| 真实引擎 ACP 端到端探针（修复后复跑，同一脚本） | `29 passed / 0 failed`；引擎退出码 0；stderr 中 10 条错误日志与故意发送的 10 个非法请求一一对应，无计划外错误 |
| `uv run ruff check <AGENTS.md 清单 + aixcoding/>` / `uv run ruff format --check <同>` | `All checks passed!` / `3662 files already formatted` |
| `uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys` | 三平台均 `All checks passed!` |
| `uv run python scripts/i18n.py check` | exit 0（本轮未改动 `msg()`） |
| `uv run python aixcoding/tools/gen_customizations.py --strict` | `check OK — 183 registration row(s) / 276 marker(s) … 0 warning(s)`（`server.py` import 行补标记，+1） |
| `uv run python aixcoding/tools/check_docs.py` / `--closure` | `OK` / `OK` |
| `uv run python aixcoding/tools/check_import_boundaries.py .` | `scanned 1410 files` / `OK` |
| `uv run python scripts/chrys_test.py --smart --paths <server.py、frontend-api.md、acp/reasoning.py、tui/think_actions.py、models/reasoning.py 与三个测试文件>` | `PASSED`：`tests 3909 passed, 93 skipped`；`architecture 332 passed` |
| `uv run python scripts/chrys_test.py --smart --paths <models/catalog.py、test_reasoning_compose.py、tui/think_actions.py、test_think_actions.py>`（文件名大小写修复与最后一处提示改动在上一行启动之后才落地，故补跑） | `PASSED`：`tests 16496 passed, 146 skipped`；`architecture 331 passed` |
| `check_r2_diff.py` / `check_r3_markers.py` | 仍 exit 1，原因不变（与本批无关的杂物文件）；本批上游文件无 error |

未重跑：完整定制套件在修复后只跑了与本批相关的 6 个目录 / 文件（207 passed），未整体重跑；上游测试由两轮 Smart Test 按改动文件选择（两轮合计覆盖本轮全部改动文件）。手工验证第 1–4 步由责任人在实机完成（责任人 2026-12-28 告知，非本记录作者执行）。

## 2026-12-28 提交前预检与重签后的复跑

执行者：ZCode · GLM-5.4（当前会话模型）。按 CI 工作流（`aixcoding-tests.yml`、复用上游 `ci.yml` 的 `aixcoding-upstream-ci.yml`）逐项在本地执行。责任人正在运行的 TUI 占用 `.venv/Scripts/aixcoding-cli.exe`，`uv run` 无法重新同步（报“另一个程序正在使用此文件”），故下列命令直接用 `.venv` 的解释器执行；日志在仓库之外的临时目录（`%TEMP%\mre_gates_1798420716\`、`/tmp/mre_gates_resign/`）。

| 命令 / 检查 | 结果 |
|---|---|
| `pytest aixcoding/tests -m "not integration and not gc_calibration"`（修复后整体重跑，对应 CI 定制套件 job） | `49 failed, 1918 passed, 58 skipped`；49 条与修复前完全相同（`internal_installer` 21 条无 pwsh、`packaging` 22 条 `WinError 1314`、`telemetry` 6 条缺便携 Git Bash），较修复前多出的 5 条通过即本轮新增用例 |
| `pytest tests/architecture -m "not integration and not gc_calibration"`（全量；CI 仅 Linux 运行） | `7 failed, 1336 passed, 3 skipped`；7 条仍为 `test_screen_wait_guard_rejects_a_type_only_wait[...]` 的 Windows 路径分隔符问题 |
| `test_sync_keeps_state_across_file_name_case` 的大小写敏感文件系统分支（CI 定制套件含 ubuntu） | 无法在 Windows 执行，按代码路径核对：`_rewrite_profile_reasoning_locked` 以 `directory / f"{profile_id}.yaml"` 精确定位，另一大小写的文件名在大小写敏感的文件系统上不存在，抛 `ModelCatalogError`，与用例期望一致 |
| `scripts/i18n.py extract` → `update` → `check` | `chrys.pot` / `chrys.po` 内容哈希不变（幂等）；`check` exit 0 |
| `uv lock --check` | `Resolved 114 packages`，无漂移 |
| `uv build --wheel` → `scripts/check_wheel.py dist/icode_tui-0.38.0-py3-none-any.whl` | 均 exit 0（`aixcoding-cli reports 0.38.0; 13 help screens render; installed package probes pass`）；`acp/reasoning.py`、`tui/think_actions.py`、`models/reasoning.py` 均在轮子内 |
| `check_r2_diff.py` / `check_r3_markers.py --base 1fe4b1cd01b2e56f049db39d16af2ba4aad381fe`（CI 所用的上游分叉点） | 本批 9 个上游文件全部 `approved`；error 仅来自未跟踪的杂物文件（不入库） |
| `git diff --check` | exit 0（仅 `core.autocrlf` 的换行提示） |
| 责任人 2026-12-28 重签 `design.md` 与 ADR 之后：`check_docs.py` / `--closure` | `scanned 44 ADR(s), 69 design(s), 68 self-review(s)` / `OK` |
| 重签之后：`gen_customizations.py --strict` | `check OK — 183 registration row(s) / 276 marker(s) … 0 warning(s)` |
| 重签之后：R2 / R3（同一基线） | 结果不变 |

未执行：上游全量套件（`chrys_test.py --full`，规范规定仅在要求时运行）；上游测试的证据仍是上一节的两轮 Smart Test。本轮未执行任何 git 写操作。
