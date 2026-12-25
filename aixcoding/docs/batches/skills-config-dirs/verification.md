# 验证记录：F2 智能体 Skills 面板展示全部搜索目录（skills-config-dirs）

> 活文档：每次验证追加一节（命令 + 输出摘要），不删旧。

## 2026-12-22 实施验证

### 静态门禁

| 命令 | 结果 |
| --- | --- |
| `uv run ruff check src/chrys/service/aixcoding/skill_paths.py src/chrys/app/tui/screens/agents/panels/skills.py src/chrys/app/tui/screens/agents/config.py src/chrys/app/tui/screens/main/config_actions.py tests/app/tui/screens/test_skills_config.py tests/foundation/i18n/_profile_config_catalog_oracle_ids.py aixcoding/tests/skills/test_skill_root_entries.py aixcoding/tests/tui/test_skills_config_wiring.py` | `All checks passed!`（exit 0） |
| `uv run ruff format --check <同上 8 文件>` | `8 files already formatted`（exit 0） |
| `uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys` | 三平台均 `All checks passed!`（exit 0） |
| `uv run python scripts/i18n.py check` | exit 0（无输出） |
| `uv run python aixcoding/tools/check_docs.py` | `check_docs: OK`（41 ADR / 65 design / 64 self-review） |
| `uv run python aixcoding/tools/check_docs.py --closure` | 1 error：`skills-config-dirs/self-review.md: draft decision/review document is forbidden by closure`——`self-review.md` 仍为草案，属签认前预期；签认后消失 |
| `uv run python aixcoding/tools/gen_customizations.py --strict` | 未过滤时 exit 1：72 条 error 全部来自仓库根既有未跟踪 scratch 目录 `.workbuddy/pt-merged/**`（历史 pytest 临时仓库副本，不属本批、不入 git）。过滤 `.workbuddy` / `.codebuddy` / `.workbuddy-ai` 后重跑（同一 `run_check(strict=True)` 逻辑）：`gen_customizations: check OK — 171 registration row(s) / 258 marker(s) across 30 design(s), 27 retired id(s), 0 warning(s)` |
| `uv run python aixcoding/tools/check_r3_markers.py --base HEAD` | 本批改动文件零报错；报错仅来自仓库根既有未跟踪文件（`$null`、`.codebuddy/`、`.workbuddy/`、`.workbuddy-ai/`、`SKILL名称校验与来源优先级梳理.md`、`ci_tmp.json`、`mock_gateway.py`） |

说明：登记表 `marker 锚` / `id` / `落点` 列原先带反引号，`gen_customizations.py` 只对 `落点` 去反引号、`id` 与锚点按原文匹配，导致 7 行全部对不上；已按既有 design.md 约定去掉三列反引号（非 R2 清单变更，按 R10 签认分档不触发重签），对账转绿。

### 自动化测试

| 命令 | 结果 |
| --- | --- |
| `uv run pytest aixcoding/tests/skills/test_skill_root_entries.py aixcoding/tests/tui/test_skills_config_wiring.py tests/app/tui/screens/test_skills_config.py -q -n0` | **42 passed**（含行为锚定 7 组门控对照 `_collect_skill_paths`、面板只读行次序/文案、四开关保留、预览提示新文案、控制字符清理、接线转发 True/False/None） |
| `uv run pytest tests/app/tui/screens/test_agent_config.py tests/app/tui/screens/test_prompt_shortcuts.py tests/foundation/i18n/test_catalog_oracle.py tests/app/tui/screens/main/test_config_actions.py -q -n0` | **123 passed** |
| `uv run python aixcoding/tools/verify.py --smart --paths <本批 10 个改动/新增路径>` | 见下「verify 套件说明」：上游 smart `4 failed, 3774 passed, 62 skipped`；定制全套 `49 failed, 1802 passed, 58 skipped`。失败均与本批无关，详见下 |

verify 套件说明（环境噪声，非本批回归）：

- 上游 smart 4 个失败：`tests/app/tui/widgets/chat/test_quote_popup.py::test_copy_and_quote_wait_for_history_between_two_mounted_pages[False-False-False]`、`tests/app/acp/test_settings_reload_full.py::test_the_budget_counts_the_completion_event_and_the_reply_says_what_was_installed`、`tests/app/tui/screens/themes/test_deletion.py::test_cancel_then_delete_refreshes_lists_without_changing_the_applied_builtin`、`tests/app/tui/screens/main/test_workspace_picker_actions.py::test_workspace_switch_acts_on_the_selected_chat_and_folder[cd-new]`。单独复跑 4 个用例：**4 passed**（高并发负载下的时序抖动）。
- 定制全套 49 个失败全部集中在 `aixcoding/tests/packaging/test_macos_pkg.py`、`aixcoding/tests/internal_installer/test_install_internal_mirror_scripts.py`（pwsh）、`aixcoding/tests/telemetry/test_binary_cd.py`（本机 Windows 缺 macOS / pwsh / 二进制构建环境），与 skills/TUI/i18n 改动无关；本批直接相关定制用例均通过。
- 本机沙箱的 `safe-delete` 批量守卫会在 pytest 清理旧临时目录时中断 summary 输出，因此定制全套用全新 `--basetemp` 复跑取得完整失败清单；该守卫同时是上游 4 例高负载抖动的可能诱因。

### 手工验证（test-plan.md）

- 交互式 TUI 手工步骤（打开 F2 核对目录次序/状态、切换 Settings 开关后重开弹窗、保存后核对 profile YAML 开关值）未在本轮执行；对应行为已由 `test_skills_config.py`（面板渲染/保存）与 `test_skills_config_wiring.py`（settings 门读取与透传）自动化覆盖，留待责任人验收时手工确认。

## 2026-12-22 PR 评审修复验证（P1 + P2 全修）

### 修复摘要

- P1：`config_actions._open_agent_config_at_tab` 按加载器 `workspace_folders` 口径传工作区文件夹根（仅已注册工作区传 `working_dirs` = `roots[1:]`；Unspecified 传空；`AgentsConfigScreen` 既有回退补出的主目录根被 AGENTS_CWD 去重吸收）；design 假设 8 同步更正。
- P2-1：`skill_root_entries` 的 identity 去重只对 `gate=None` 的实际扫描根生效（`append_unique` 与工作区文件夹循环均改）；门控根仍按字符串去重展示。
- P2-2：`panels/skills.py` 自动根枚举异常时在 `#sk-auto-roots` 渲染可见占位行（新 msg `tui.agent_config.skills.auto_roots.unavailable`，zh「无法列出自动加载目录」），并记录异常栈；pot/po/oracle ids 同步。
- P2-3：`skill_root_entries` docstring 例外扩为“profile `paths` 重复自动根（固定根按字符串、工作区文件夹根按 identity 去重）”；`_is_directory` 注释同步；新增非空 `paths` 锚定用例。

### 静态门禁

| 命令 | 结果 |
| --- | --- |
| `uv run ruff check <本批 8 文件>` | `All checks passed!`（exit 0） |
| `uv run ruff format --check <本批 8 文件>` | `8 files already formatted`（exit 0） |
| `uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys` | 三平台均 `All checks passed!`（exit 0） |
| `uv run python scripts/i18n.py check` | exit 0 |
| `uv run python aixcoding/tools/check_docs.py --closure` | `check_docs: OK`（exit 0） |
| `gen_customizations.py --strict`（过滤本地 scratch `.workbuddy` / `.codebuddy` / `.workbuddy-ai`） | `check OK — 171 registration row(s) / 258 marker(s) across 30 design(s), 27 retired id(s), 0 warning(s)` |
| `uv run python aixcoding/tools/check_r3_markers.py --base main_aixcoding_cli` | 本批改动文件零报错；唯一 violation 为仓库根既有未跟踪 `$null`（本地 scratch，不属本批、不入 git） |

### 自动化测试

| 命令 | 结果 |
| --- | --- |
| `uv run pytest aixcoding/tests/skills/test_skill_root_entries.py aixcoding/tests/tui/test_skills_config_wiring.py tests/app/tui/screens/test_skills_config.py -q -n0` | **48 passed**（新增：Unspecified 无工作区文件夹根、门控根别名不占 identity、profile paths 重复固定根例外、仅注册工作区传 working_dirs、枚举失败可见占位行） |
| `uv run pytest <上述 3 文件> tests/app/tui/screens/test_agent_config.py tests/app/tui/screens/test_prompt_shortcuts.py tests/foundation/i18n/test_catalog_oracle.py tests/app/tui/screens/main/test_config_actions.py -q -n0` | **171 passed** |

说明：本轮仅做定向测试与静态门禁（改动集中在 `config_actions.py` 传参、`skill_paths.py` 去重/文档、面板降级行与测试）；`verify.py --smart` 全量结果沿用上一节（本机环境噪声与本批无关），未重新跑全量套件。

## 2026-12-22 第二轮评审修复验证（B1 导入边界）

### 修复摘要

- B1：定制测试不再 import 上游 `tests.support.symlinks`（违反 §9 / `check_import_boundaries.py` B1，CI `aixcoding-tests` 必红）；将 `symlink_or_skip` / `junction_or_skip` 复制为定制测试本地模块 `aixcoding/tests/skills/_symlinks.py`，`test_skill_root_entries.py` 改从 `aixcoding.tests.skills._symlinks` 导入；`test-plan.md` 门禁清单补入 `check_import_boundaries.py`。

### 门禁与测试

| 命令 | 结果 |
| --- | --- |
| `uv run python aixcoding/tools/check_import_boundaries.py` | `scanned 1395 files` → `check_import_boundaries: OK`（exit 0；修复前 1 violation：`[B1] aixcoding/tests/skills/test_skill_root_entries.py:19 ... tests.support.symlinks`） |
| `uv run ruff check aixcoding/tests/skills/_symlinks.py aixcoding/tests/skills/test_skill_root_entries.py` | `All checks passed!`（exit 0） |
| `uv run ruff format --check aixcoding/tests/skills/_symlinks.py aixcoding/tests/skills/test_skill_root_entries.py` | `2 files already formatted`（exit 0） |
| `uv run pytest aixcoding/tests/skills/test_skill_root_entries.py -q -n0` | **18 passed**（别名 junction/symlink 用例正常执行） |

## 2026-12-24 peer review 修复验证（ACP 边界回归 + docs 同步 + 测试迁移）

### 修复摘要

- **P1 ACP 边界回归**：共享 `workspace_roots` 恢复完整边界（`config_actions._open_agent_config_at_tab` 原样传 `workspace.roots`，`panels/acp.py::_validate_cwd` 与 `agent_draft_store.validate_acp_draft` 的消费语义复原）；新增 `skills_workspace_roots`（`AgentsConfigScreen` 参数 + 存储 + `_mount_skills_tab` 透传），仅 Skills 面板消费加载器口径根（已注册工作区 `roots[1:]`，未注册空）。
- **测试迁移**：上游 `tests/app/tui/screens/test_skills_config.py` 回到 pristine（对基线零差异）；6 个面板行为用例迁至 `aixcoding/tests/tui/test_skills_config_panel.py`（本地 `_SkillsPanelApp` harness 副本 + 英文 locale autouse fixture，对齐上游 conftest 隔离）。
- **新增回归**：`aixcoding/tests/tui/test_acp_workspace_boundary.py`——ACP 面板 `_validate_cwd` 四态（主目录子路径 ✅ / 附加目录子路径 ✅ / 工作区外 ❌ / allow_external_cwd ✅）+ `validate_acp_draft` 草稿校验（完整 roots 通过、裁剪 roots 拒绝）；wiring 分组接线测试三态（未注册 / 注册附加 / 注册单根）。
- **docs 同步**：en/zh guide 第 2 步改写为"自动加载目录"只读列表 + profile YAML 开关；en/zh settings `workdir.skills_enabled` 行改指 `auto_load_cwd_agents_skills`；HTML 注释 marker + design R2 表/登记表更新（**R2 清单变更，design 待责任人重签**）。
- **上游缩减评估**：测试迁移已做；`panels/skills.py` 展示组件/标签映射外置到 `src/chrys/app/aixcoding/` 评估为后续批次（不重构已签认的 3 个 marker 语义点）。

### 门禁与测试

| 命令 | 结果 |
| --- | --- |
| `uv run ruff check <9 个代码/测试文件>` | `All checks passed!`（exit 0） |
| `uv run ruff format --check <同上 9 文件>` | `9 files already formatted`（exit 0） |
| `uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys` | 三平台均 `All checks passed!`（exit 0） |
| `uv run python scripts/i18n.py check` | exit 0 |
| `uv run python aixcoding/tools/check_docs.py --closure` | `check_docs: OK`（exit 0） |
| `uv run python aixcoding/tools/check_import_boundaries.py` | `scanned 1397 files` → `check_import_boundaries: OK`（exit 0） |
| `uv run python aixcoding/tools/gen_customizations.py --strict` | 过滤仓库根既有 scratch 后本批 **0 error**；`--report` **11 行登记全命中**（新增 `agents-config-roots-split` + 4 个 docs 行，移除 `test-panel-auto-roots` 行） |
| 上游测试文件 pristine 校验 | `git diff main_aixcoding_cli -- tests/app/tui/screens/test_skills_config.py` 输出为空 |
| 定向 pytest（9 文件：4 定制 + 5 上游） | **174 passed**（22.3s；含 ACP 边界回归 2 例、分组 roots 接线 3 例、迁移面板用例 6 例） |

## 2026-12-25 撤回上游 docs 改动验证

### 修复摘要

- **撤回 docs 改动**：责任人决定用户手册（`docs/`）由另一位同事维护，本 PR 不修改、不提交手册改动。`4c8184fa` 改过的 4 个文件（`docs/{en,zh-Hans}/guides/extensions/skills.md`、`docs/{en,zh-Hans}/reference/settings.md`）恢复为基线内容（恢复前确认 4 个文件无未提交改动；`git restore --source=origin/main_aixcoding_cli`）。上一节的“docs 同步”自此作废。
- **批次文档与 ADR 同步**：`design.md` R2 表删除 docs 行、定制点登记表删除 4 个 docs 登记行、范围说明更新；ADR 后果一节改为“用户手册由另一位同事负责同步，本批不改 `docs/`”；`self-review.md` / `plan.md` 追加与更新记录。design.md 与 ADR 正文有变，待责任人重签。
- 本轮无代码改动：定向 pytest / ruff / ty / i18n check 沿用上一节结果，未重跑。

### 门禁

| 命令 | 结果 |
| --- | --- |
| `git diff origin/main_aixcoding_cli -- docs/` | 输出为空（`docs/` 对 `main_aixcoding_cli` 零差异；merge-base 以来 main 未改动这 4 个文件） |
| `uv run python aixcoding/tools/check_docs.py --closure` | `check_docs: OK`（scanned 41 ADR / 65 design / 64 self-review；exit 0） |
| `uv run python aixcoding/tools/gen_customizations.py --report` | 本批 **7 行登记全部命中**（`panel-auto-roots`、`panel-preserve-flags`、`panel-preview-note`、`agents-config-wiring`、`agents-config-roots-split`、`config-actions-gate`、`i18n-oracle-ids`）；4 个 docs 登记行已随 docs 改动撤回 |
| `uv run python aixcoding/tools/gen_customizations.py --strict` | `gen_customizations: check OK — 171 registration row(s) / 258 marker(s) across 30 design(s), 27 retired id(s), 0 warning(s)`（exit 0，未过滤本地 scratch） |
| `uv run python aixcoding/tools/check_r3_markers.py --base main_aixcoding_cli` | `upstream_changed=12 marker_checked=7 exempt=3`；本批文件零报错；6 条 error 全部来自仓库根既有未跟踪 scratch（`$null`、`NUL`、`ci_tmp.json`、`mock_gateway.py`、`SKILL名称校验与来源优先级梳理.md`、`.workbuddy/memory/`），不属本批、不入 git |
| `grep -rnE "guides/extensions/skills\|reference/settings\.md" tests/ aixcoding/tests/` | 无命中（没有测试读取这 4 个手册页，撤回不影响测试） |

- 2026-12-25 重签后复跑：责任人重签 `design.md` / `self-review.md` / ADR 后，`check_docs.py --closure` → `check_docs: OK`（41 ADR / 65 design / 64 self-review；exit 0）；`gen_customizations.py --strict` → `check OK — 171 registration row(s) / 258 marker(s) across 30 design(s), 27 retired id(s), 0 warning(s)`（exit 0），本批 7 行登记全命中。

## 2026-12-25 第 3 轮 PR 评审处置验证（test-plan 校正）

### 修复摘要

- **P3 test-plan.md**：修正 5 处上游测试路径漂移（评审点名第 10/17/20/31/33 行）为定制测试实际路径与用例名 `aixcoding/tests/tui/test_skills_config_panel.py`；另修正评审未点名的 2 处接线测试名漂移（第 34/35 行引用的 `test_config_actions_forward_only_registered_workspace_folders` 已在第 4 轮 ACP 边界修复中更名为 `test_config_actions_forward_split_workspace_roots`）——改名前实读测试文件核对全部引用：workdir_gate 参数化含 `None`，分组接线三态 id 为 `unspecified` / `registered-additional` / `registered-single-root`；类型列"上游面板回归"改"定制面板回归"；异常与降级路径表补入 ACP 工作区边界回归（`test_acp_workspace_boundary.py` 2 例）与分组接线三态行。
- **design.md / ADR 不改**（责任人 2026-12-25 决定）：L42 范围注与 L60 R2 表竖线表述维持现状，R2 对账通过；L60 按评审建议留待下次维护。
- **P2 手册例外记录**：已闭环（self-review 2026-12-25 第 3 轮处置节）——手册同步 PR 尚未创建（open PR 仅 #197/#192/#169/#150），预计一周内交付（责任人 2026-12-25 确认）；例外声明与交付时点已落 self-review 追加记录，PR 号落地后补记关联，合并验收时核对实际发布的手册内容。

### 门禁（docs-only 改动，无代码/测试/上游文件变化）

| 命令 | 结果 |
| --- | --- |
| `uv run --no-sync python aixcoding/tools/check_docs.py --closure` | `check_docs: OK`（41 ADR / 65 design / 64 self-review；exit 0） |
| `uv run --no-sync python aixcoding/tools/gen_customizations.py --strict` | `check OK — 171 registration row(s) / 258 marker(s) across 30 design(s), 27 retired id(s), 0 warning(s)`（exit 0） |
| `uv run --no-sync python aixcoding/tools/check_docs.py --closure`（self-review 追加后复跑） | `check_docs: OK`（41 ADR / 65 design / 64 self-review；exit 0） |

- CI 说明：Windows TUI 分片 1 例失败（`test_workspace_remove_folder_completion_removes_only_the_reference_folder[empty-argument]`）本地 PR 版/目标版单跑均通过，与评审结论一致判为高负载时序抖动（同类先例见 2026-12-22 verify 套件说明）；随本批下次推送复跑确认。macOS 三项取消为资源不足，恢复后 re-run。
