# 自评审记录：F2 智能体 Skills 面板展示全部搜索目录（skills-config-dirs）

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-22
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
