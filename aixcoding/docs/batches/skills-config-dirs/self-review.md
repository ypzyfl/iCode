# 自评审记录：F2 智能体 Skills 面板展示全部搜索目录（skills-config-dirs）

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-25
- 确认意见：无特殊已经
- 开发 AI：WorkBuddy 主力开发 AI（DeepSeek-V4.1-Flash）
- 评审 AI：WorkBuddy 独立评审子代理（GLM-5.4）

## 2026-12-22 评审结论：通过（1 轮）

- 轮次：1 轮（评审 + 修复；修复均为局部、由开发 AI 按同一模板复核）
- 方案与实现评估（技术评审摘要）：
  - 大方向表态：合理。界面展示必须由真实扫描根集合派生，只为 2/8 个根提供可点开关必然语义不对称；只读列表让门控原因可见，业务逻辑外置到定制服务层、上游只留渲染与传参，升级冲突面集中（评审 T1）。
  - 关键决策逐条意见：
    1. 方案 A（去勾选框 + 只读列表）| 同意：责任人已拍板；被否决的 B 保留两个开关仍留"能点/不能点"误解且隐藏全局门未消除。
    2. 定制层镜像 `_collect_skill_paths` + 行为锚定测试 | 同意：上游零业务改动，测试直接调真实私有函数，漂移即红；若上游未来公开根元数据 API 应迁移。
    3. 固定根缺失也列出、枚举根仅存在时列出 | 同意：与上游一致且让缺失可见。
    4. 打开弹窗读一次 `workdir_skills_enabled`，handle 为 None 按 `False` | 同意：与设置默认值一致，弹窗期间改设置不刷新已在假设登记。
    5. `get_config()` 回填开关 | 采纳评审建议改为 `dataclasses.replace(self._skills, ...)`，未编辑字段自动保留，避免上游新增字段再次丢失。
  - T1-T4 要点：结构与问题匹配；实现逐段对照 `adapter.py:201-289` 次序/去重/门控一致；测试非空（变异验证可定位到具体破坏行）；主要风险是上游私有函数镜像与两处根枚举重复，前者由锚定测试兜住、后者保留为不修项。
  - 临时项与例外：无临时写死/绕行/降级；`_auto_root_entries` 异常降级带 `_LOG.exception`（§9）；`skill_paths.py` 两处 `OSError` 兜底已补就地注释。
- blocker 处置：
  - F1（`verification.md` 仍为"待验证"占位，与 `plan.md` 勾选矛盾，违 R7）→ 已补全 `verification.md`（静态门禁、42+123 测试、verify 套件说明与手工项），并同步 `plan.md` 状态与备忘。
- 其余 findings 处置：
  - F2（`panel-preview-note` 锚点无直接测试、控制字符渲染无测）→ 已修：`tests/app/tui/screens/test_skills_config.py` 新增 `test_skill_card_preview_note_names_the_settings_switch`、`test_auto_root_rows_sanitize_control_characters`；相关测试 42 passed。
  - F3（登记表 anchor 未写镜像的上游私有符号）→ 已修：`design.md` `panel-auto-roots` 行 anchor 补 `adapter._collect_skill_paths` 与 `adapter.user_agents_dir()`；非 R2 清单变更不触发重签。
  - F5（`get_config()` 手工枚举字段易复发丢值）→ 已修：改用 `dataclasses.replace`。
  - F6（`_is_directory` / 工作区文件夹 `except OSError` 无痕迹）→ 已修：补就地注释说明降级语义。
  - F7（`test-plan.md` 用例名/文件漂移、未登记新定制测试）→ 已修：覆盖矩阵与异常表对齐实际测试名，接线断言标注落 `aixcoding/tests/tui/test_skills_config_wiring.py`，上游两测试零改动。
  - F9（docstring 强表述与 profile paths 别名边界）→ 已修：docstring 收敛为"除非 profile `paths` 条目按文件系统 identity 别名工作区文件夹根"。
- 未修项（次要问题，待责任人拍板）：
  - F4 `src/chrys/service/aixcoding/skill_paths.py`：HOME aixcoding 根枚举在 `user_aixcoding_skill_paths` 与 `skill_root_entries` 两处重复，可抽共享 helper | 不修理由：R5 最小变更，`user_aixcoding_skill_paths` 是线上扫描路径，本批不动；两处均有测试兜底，留待后续重构批次。
  - F8 `src/chrys/app/tui/screens/agents/panels/skills.py`：新增 msg 常量块与 helper 距语义 marker 较远 | 不修理由：设计/登记表按 3 个语义点粒度已签认，补 marker 会改预期计数并需重签，脚本对账已通过。

## 2026-12-22 PR 评审（第 2 轮）

- 评审来源：PR 评审意见（Request Changes，P1 ×1 + P2 ×3 + P3 建议若干）；本记录为追加，不触发记录档重签（R10 签认分档）。
- 处置：
  - P1（面板 `workspace_roots` 口径 ≠ 上游 `runtime.workspace_folders`，未注册工作区显示假“已搜索”）→ **已修**：`config_actions._open_agent_config_at_tab` 仅对已注册工作区传 `roots[1:]`（`working_dirs`），Unspecified 传空；design 假设 8 更正；新增 `test_config_actions_forward_only_registered_workspace_folders` 与 `test_entries_match_upstream_without_workspace_folders`。
  - P2-1（被门控根计入 identity 去重集）→ **已修**：`skill_root_entries` 的 identity 只对 `gate=None` 根生效；工作区文件夹循环同样区分门控；新增 junction/symlink 别名锚定用例 `test_gated_user_agents_alias_does_not_hide_scanned_workspace_root`（并处理了门控根占 `seen` 字符串集合同样会隐藏别名行的问题）。
  - P2-2（降级“可见”承诺与实现不符）→ **已修**：枚举异常时在 `#sk-auto-roots` 渲染可见占位行（新 msg + pot/po/oracle ids 同步），注释与实现一致；新增 `test_auto_root_failure_renders_visible_fallback`。
  - P2-3（docstring 例外声明不完整、profile paths 零覆盖）→ **已修**：docstring 例外扩为固定根（字符串）与工作区文件夹根（identity）两类；新增 `test_profile_path_duplicate_of_fixed_root_keeps_panel_row`。
  - P3-1（枚举键字符串）→ 不改：当前字典键与枚举 `.value` 一一对应，`gen_customizations`/测试已覆盖；改用枚举键属风格优化，留待后续批次。
  - P3-2（compose 多次 stat）→ 不改：目录缺失为快速路径，代价可接受。
  - P3-3（工作区文件夹 `OSError` 注释）→ **已修**：注释改为如实说明面板比加载器更宽容（加载器可能向上传播）。
  - P3-4（PR 描述缺 §7 三节）→ **已补**：PR 描述增加验收标准勾验、self-review 摘要与未验证事项、回滚方式与文档/定制清单更新。
  - P3-5（变更导览行数差异）→ 已在 PR 描述如实列出实际行数与 R2 预估差异说明。
  - P3-6（plan.md 记账滞后）→ **已修**：状态与待办勾选更新。
  - P3-7（手工 TUI 验证）→ 保留：`verification.md` 如实登记，留待合并验收时按 test-plan 手工步骤过一遍。
- 本轮验证：ruff/format、ty 三平台、`scripts/i18n.py check`、`check_docs.py --closure`、`gen_customizations.py --strict`（过滤本地 scratch）、R3（`--base main_aixcoding_cli`，仅仓库根未跟踪 `$null` 噪声）均通过；定向测试 48 passed，含受影响上游测试 171 passed；详见 `verification.md` 末节。

## 2026-12-22 PR 评审（第 3 轮）

- 评审来源：第二轮 PR 评审（1 blocker B1 + 2 次要）；本记录为追加，不触发记录档重签。
- B1（定制测试 `test_skill_root_entries.py` import 上游 `tests.support.symlinks`，违反 §9 / `check_import_boundaries.py` B1，CI 必红）→ **已修**：复制为本地 `aixcoding/tests/skills/_symlinks.py` 并改本地导入；`check_import_boundaries.py` 复跑 OK（1395 files，0 violation）；`test-plan.md` 门禁清单补入该守卫并记录实跑结果于 `verification.md`。
- 本轮验证：`check_import_boundaries.py` OK、ruff/format 通过、`test_skill_root_entries.py` 18 passed。

## 2026-12-24 peer review（第 4 轮）

- 评审来源：同事 peer review 报告（Request Changes：P1 ACP 边界回归 + P2 docs 过期 + P2 上游缩减建议）；本记录为追加，不触发记录档重签。
- P1（共享 `workspace_roots` 被按 Skills 口径裁剪，多根工作区下 ACP 面板 cwd 校验与草稿校验把主目录子路径误判为工作区外）→ **已修**：`config_actions` 共享 roots 恢复完整 `workspace.roots`；新增 `skills_workspace_roots` 仅 Skills 消费加载器口径根；新增 `test_acp_workspace_boundary.py`（ACP 面板四态 + `validate_acp_draft` 草稿校验对）与分组接线测试三态（未注册 / 注册附加 / 注册单根）；未注册与单根的 Skills 展示回归测试保留（`test_entries_match_upstream_without_workspace_folders` 等不变）。
- P2 docs（4 处操作说明仍指向已删勾选框）→ **已修**：en/zh guide 第 2 步改写为只读"自动加载目录"列表 + profile YAML 开关；en/zh settings `workdir.skills_enabled` 行改指 `auto_load_cwd_agents_skills`；HTML 注释 marker + design R2 表新增 docs 行（**R2 清单变更，design 待责任人重签后合并**）。
- P2 上游缩减：新增面板测试已迁回定制目录（上游测试文件 pristine）；展示组件/标签映射外置到 `src/chrys/app/aixcoding/` 评估为后续批次——本批不重构已签认的 3 个 marker 语义点，避免二次扩大 R2 面；升级时按登记表 anchor 复查。
- CI 失败说明：peer review 时 `AIxCoding quality gate` / `AIxCoding upstream gate` / `ci / Test (macos)` 失败未归因；本机对应等价门禁全绿（含 import boundary 修复后），待本轮推送后按最新 CI 结果归因处置。
- 本轮验证：ruff/format（9 文件）、ty 三平台、i18n check、check_docs closure、check_import_boundaries（1397 files OK）、gen_customizations（11 行全命中 / strict 0 本批 error）、定向 pytest **174 passed**；详见 verification.md 第 4 节。

## 2026-12-25 责任人决定：撤回上游 docs 改动（追加记录）

- 来源：责任人决定——用户手册（`docs/`）由另一位同事维护，本 PR 不修改、不提交手册改动；本记录为追加，不触发记录档重签。
- 处置：
  - 撤回 `4c8184fa` 对 4 个上游手册文件的改动（`docs/{en,zh-Hans}/guides/extensions/skills.md`、`docs/{en,zh-Hans}/reference/settings.md`），恢复为基线内容（对 `main_aixcoding_cli` 零差异）。
  - 第 4 轮 P2 docs 的处置由“已修（改上游 docs）”更正为**不在本 PR 修**：手册中引用已删勾选框的操作说明由手册负责人在其手册批次同步（与 requirements 非目标、design 范围说明一致）。
  - `design.md` R2 表删除 docs 行、定制点登记表删除 4 个 docs 登记行（登记回到 7 行）；ADR 后果一节同步。design.md 与 ADR 为签认文档，正文有变，**待责任人重签**。
- 本轮验证：见 `verification.md` 末节（撤回上游 docs 改动验证）。
- 2026-12-25：责任人已重签 `design.md`、`self-review.md` 与 ADR（确认日期 2026-12-25），上一条“待责任人重签”自此关闭。

## 2026-12-25 第 3 轮 PR 评审处置（追加记录）

- 评审来源：第 3 轮独立评审报告（建议暂缓合并：P2 手册同步证据缺口 + P3 批次文档校正 + CI 复核；无新增运行时缺陷）；本记录为追加，不触发记录档重签。
- 处置：
  - P3 test-plan.md：修正评审点名的 5 处上游测试路径漂移（第 10/17/20/31/33 行）为定制测试实际路径与用例名；另修正评审未点名的 2 处接线测试名漂移（第 34/35 行引用的 `test_config_actions_forward_only_registered_workspace_folders` 已于第 4 轮更名为 `test_config_actions_forward_split_workspace_roots`，改名前实读测试文件核对参数化取值与三态 id）；覆盖矩阵类型列改“定制面板回归”；异常与降级路径表补入 ACP 工作区边界回归与分组接线三态行。design.md L60 R2 表竖线表述按评审建议留待下次维护（当前对账通过），本轮 design / ADR 不改（责任人 2026-12-25 决定）。
  - P2 手册例外记录（评审要求的例外声明 + 关联 PR + 交付时点）：维持 2026-12-25 责任人决定——4 页手册（`docs/{en,zh-Hans}/guides/extensions/skills.md`、`docs/{en,zh-Hans}/reference/settings.md`）中引用已删勾选框的操作说明由手册负责人在其手册 PR 同步，本批对“用户可见变更同批更新文档”按此例外执行；截至 2026-12-25 手册 PR 尚未创建（GitHub open PR 已核：仅 #197/#192/#169/#150），预计一周内交付（责任人 2026-12-25 确认，具体以手册 PR 落地为准），PR 号落地后在本记录补记关联；合并验收时核对实际发布的手册内容。
  - CI：Windows TUI 分片 1 例失败（`test_workspace_remove_folder_completion_removes_only_the_reference_folder[empty-argument]`）本地 PR 版 / 目标版单跑均通过，判为高负载时序抖动（同类先例见 2026-12-22 verify 套件说明），随本批下次推送复跑确认；macOS 三项取消为资源不足，恢复后 re-run（责任人 2026-12-25 确认，不作为合并阻塞）。
- 本轮验证：docs-only 批次记录改动（test-plan / verification / self-review）；门禁与复跑结果见 `verification.md` 第 3 轮评审处置节。
