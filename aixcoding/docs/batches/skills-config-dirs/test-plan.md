# 测试方案：F2 智能体 Skills 面板展示全部搜索目录（skills-config-dirs）

> 活文档：随时更新、不签认；其质量由双 AI 自审（SELF-REVIEW-HOWTO）与行为锚定测试本身保障。

## 测试范围与策略

分三层：

1. **定制单元/行为锚定**（新增 `aixcoding/tests/skills/test_skill_root_entries.py`）：`skill_root_entries` 的次序、来源、状态、门控、去重、枚举根；直接调用上游真实 `adapter._collect_skill_paths` 做"已搜索路径序列 = 自动根序列"一致性断言（禁 mock 锚点本身）；隔离用 monkeypatch `skill_paths.user_aixcoding_dir` / `desktop_app_data_dir` / `adapter.user_agents_dir` 与 `get_platform`。
2. **面板回归**（定制测试 `aixcoding/tests/tui/test_skills_config_panel.py`——迁移自上游 `tests/app/tui/screens/test_skills_config.py`，上游文件对基线零改动）：勾选框已移除、只读行渲染与状态文案、预览提示新文案、控制字符清理、枚举失败可见占位行、`get_config()` 保留四个开关。**接线断言落在新定制测试** `aixcoding/tests/tui/test_skills_config_wiring.py`（`workspace_roots` / `workdir_skills_enabled` 透传、仅已注册工作区传工作区文件夹根、`settings_handle` 读取、`AgentsConfigScreen` 层透传）；**ACP 工作区边界回归**落 `aixcoding/tests/tui/test_acp_workspace_boundary.py`（ACP 面板 cwd 校验与 `validate_acp_draft` 草稿校验，守护共享 `workspace_roots` 完整边界）；上游 `test_agent_config.py` / `tests/app/tui/screens/main/test_config_actions.py` 零改动（既有断言不引用已删控件，经复核保持通过）。
3. **i18n 与文档门禁**：`scripts/i18n.py check`、`tests/foundation/i18n/test_catalog_oracle.py`、`check_docs.py --closure`、`gen_customizations.py --strict`、`check_import_boundaries.py`（定制测试不得 import 上游 `tests/support/` 设施）、ruff/ty。

## 覆盖矩阵

| 验收标准（requirements.md） | 测试入口（文件::用例） | 类型 |
|---|---|---|
| 1. 勾选框移除、卡片保留 | `aixcoding/tests/tui/test_skills_config_panel.py::test_auto_load_checkboxes_are_gone`、`test_skill_card_preview_note_names_the_settings_switch` + 既有卡片增删/校验用例保持通过 | 定制面板回归 |
| 2. 次序/来源/状态/去重展示 | `aixcoding/tests/skills/test_skill_root_entries.py::test_entries_match_upstream_auto_root_order`、`test_fixed_roots_listed_when_missing`、`test_enumerated_roots_only_when_present`、`test_duplicate_paths_deduped`；面板渲染 `test_panel_lists_auto_roots_in_order` | 行为锚定 + 定制面板回归 |
| 3. 门控状态正确 | `test_workdir_gate_off_marks_agents_cwd_and_workspace_roots_not_searched`、`test_profile_toggles_mark_sources_not_searched`、`test_workdir_gate_off_does_not_gate_aixcoding_cwd_root`；面板状态文案断言 | 行为锚定 + 定制面板回归 |
| 4. 保存保留四个开关 | `aixcoding/tests/tui/test_skills_config_panel.py::test_get_config_preserves_all_auto_load_flags`（含 `false` 组合） | 定制面板回归 |
| 5. 与真实扫描序列一致 | `test_entries_match_upstream_auto_root_order`（参数化门控组合，直接调 `_collect_skill_paths`）、`test_entries_match_upstream_without_workspace_folders`（未注册工作区无工作区文件夹根）、`test_gated_user_agents_alias_does_not_hide_scanned_workspace_root`（门控根不占 identity 去重）、`test_profile_path_duplicate_of_fixed_root_keeps_panel_row`（profile paths 重复固定根的已声明例外） | 行为锚定 |
| 6. 门禁全绿 | `verify.py --smart --paths ...`、ruff、ty 三平台、`scripts/i18n.py check`、`check_docs.py --closure`、`gen_customizations.py --strict`、`check_import_boundaries.py` | 门禁 |

## 异常与降级路径

| 场景 | 预期 | 用例 |
|---|---|---|
| 目录不存在/不可读（`is_dir` 抛 OSError） | `exists=False`，不抛错、不阻塞面板渲染 | `test_unreadable_root_reports_missing_without_raising` |
| team-skills 容器缺失/不可读 | 枚举根为空，不列假根 | `test_enumerated_roots_only_when_present` |
| `settings_handle` 为 None | 按 `workdir.skills_enabled=False` 处理 | `aixcoding/tests/tui/test_skills_config_wiring.py::test_config_actions_forward_workdir_gate`（参数化含 `None`） |
| 路径含控制字符/孤立代理 | 展示文本经 `sanitize_legacy_scalar` 清理，不破坏终端 | `aixcoding/tests/tui/test_skills_config_panel.py::test_auto_root_rows_sanitize_control_characters` |
| 自动根全部缺失 | 面板仍渲染固定根（状态"未找到"），不出现空白区 | `test_panel_lists_auto_roots_in_order`（`rows[0]` 以 `— Not found` 结尾） |
| 自动根枚举抛异常 | 面板在自动目录区渲染一行可见占位说明（`sk-auto-root-unavailable`），并记录异常栈 | `aixcoding/tests/tui/test_skills_config_panel.py::test_auto_root_failure_renders_visible_fallback` |
| 未注册（Unspecified）工作区带额外会话目录 | 控制器不传工作区文件夹根，面板不显示假"已搜索"的 `<目录>/.agents/skills` 行 | `aixcoding/tests/tui/test_skills_config_wiring.py::test_config_actions_forward_split_workspace_roots`（参数 `registered=False`）+ `test_entries_match_upstream_without_workspace_folders` |
| 已注册工作区带 working_dirs | 只传 `working_dirs`（不含主目录），与加载器 `workspace_folders` 一致 | `test_config_actions_forward_split_workspace_roots`（`registered=True`） |
| 共享 `workspace_roots` 被按 Skills 口径裁剪（第 4 轮 P1 回归） | ACP 面板 cwd 校验与 `validate_acp_draft` 草稿校验仍以完整 `workspace.roots` 为边界（主目录必须在内） | `aixcoding/tests/tui/test_acp_workspace_boundary.py::test_acp_cwd_under_primary_root_passes_validation`、`test_acp_draft_validation_uses_full_shared_roots`；分组接线三态 `test_config_actions_forward_split_workspace_roots`（id：`unspecified` / `registered-additional` / `registered-single-root`） |
| 门控关闭的用户根与工作区文件夹别名同一目录 | 门控根不占 identity 去重，面板仍列出被扫描的 `Workspace folder agents` 行 | `test_gated_user_agents_alias_does_not_hide_scanned_workspace_root`（Windows 用 junction，POSIX 用 symlink） |
| profile `paths` 重复自动根 | 加载器保留 profile 副本、去重自动副本；面板仍列自动根行（已声明例外） | `test_profile_path_duplicate_of_fixed_root_keeps_panel_row` |

## 手工验证步骤

- `uv run aixcoding-cli` 打开 F2 → Skills：核对自动目录区顺序与状态；切换 `Settings → Safety → Working directory trust → Load working directory skills` 后重开弹窗核对状态变化。
- 修改 profile YAML `auto_load_aixcoding_user_skills: false` 后打开 F2 保存：YAML 值保持 `false`。
- 结果记入 `verification.md`。
