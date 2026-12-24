# 设计：F2 智能体 Skills 面板展示全部搜索目录（skills-config-dirs）

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-24
- 确认意见：尽量少改上游文件，如果必须要改，要少而集中的改，尽量新增定制包，然后通过导入的形式修改上有文件。除非必须要改动上游，涉及到修改上游文件方案要多方面进行评估，是否存在不修改也能达到同样效果的方案。

## 方案概述

三层结构：**定制服务层算数据**（零上游改动）→ **上游 TUI 最小接线**（渲染与传参）→ **i18n 与测试同步**。

```
F2 AgentsConfigScreen
  │  workspace_cwd, workspace_roots, workdir_skills_enabled（读自 settings_handle）
  ▼
SkillsConfigPanel（上游，方案 A：去勾选框）
  │  skill_root_entries(config, workspace_cwd, workspace_roots, workdir_skills_enabled)
  ▼
chrys.service.aixcoding.skill_paths（定制服务层，新增 SkillRootEntry 模型与枚举）
  │  与 adapter._collect_skill_paths 同次序/同去重/同门控：
  │  ~/.chrys/skills → <cwd>/.aixcoding/skills
  │  → ~/.aixcoding/{skills,market-skills,team-skills/<team>}
  │  → ~/.aixcoding_intellij/{skills,market-skills,team-skills/<team>}
  │  → 桌面端安装存储（全部环境 × 全部账号）
  │  → ~/.agents/skills → <cwd>/.agents/skills → 工作区文件夹 .agents/skills
  ▼
只读列表行：来源标签 + 路径 + 状态（已搜索 / 未找到 / 未搜索及原因）
```

要点：

1. **定制服务层**（`src/chrys/service/aixcoding/skill_paths.py`，既有定制文件，非上游）新增：
   - `SkillRootSource`（来源枚举）、`SkillRootGate`（未搜索原因枚举：`AIXCODING_USER_OFF` / `AIXCODING_CWD_OFF` / `AGENTS_USER_OFF` / `AGENTS_CWD_PROFILE_OFF` / `WORKDIR_SKILLS_OFF`）、`SkillRootEntry(source, path, exists, gate)`；
   - `skill_root_entries(config, *, workspace_cwd, workspace_roots=(), workdir_skills_enabled=False)`：按 `_collect_skill_paths` 的自动根次序（不含 profile `paths`，它们仍由可编辑卡片展示）生成条目；固定根（chrys 用户目录、aixcoding 各根、agents 用户/工作目录）缺失也列出（`exists=False`），枚举根（team 子目录、桌面端安装存储、工作区文件夹）只在存在时列出；同路径按解析后字符串去重（先到先得）；identity 去重仅对实际扫描（`gate=None`）的根生效（与上游一致）；门控与上游一致（aixcoding 工作区根不受 `workdir.skills_enabled` 管控）。
   - 复用既有 `user_aixcoding_dir()` / `_team_skill_dirs()` / `desktop_installed_skill_paths()` 与 `adapter.user_agents_dir()`（局部导入，测试 monkeypatch 生效），`~/.chrys/skills` 走 `get_platform().config_dir`。
2. **上游 TUI 接线**（方案 A）：
   - `panels/skills.py`：删除两个 `Checkbox`、对应 tooltip/路径 Label 及 CSS、四个旧 msg 常量；新增只读区 `Auto-loaded directories`（标题 + 说明 + 行列表，状态文案走 `msg()` 以便中英本地化）；枚举异常时渲染一行可见占位说明（§9，文案走 `msg()`）并记录异常栈；构造参数新增 `workspace_roots` / `workdir_skills_enabled`；`get_config()` 原样带回 `self._skills` 的四个自动加载开关（不再从控件读）；`_AUTO_LOAD_COVERED` 文案更新为不再引用已删除的勾选框名称（保留 "Also auto-loaded" 开头）。
   - `agents/config.py`：`AgentsConfigScreen.__init__` 新增 `skills_workspace_roots: list[str] | None = None`（仅 Skills 消费的加载器口径根，见假设 8）与 `workdir_skills_enabled: bool = False`；共享 `workspace_roots` 保持完整语义不变（ACP 面板 cwd 校验与草稿校验以其为完整工作区边界）；`_mount_skills_tab` 向面板传 `skills_workspace_roots` 与 `workdir_skills_enabled`。
   - `main/config_actions.py`：`_open_agent_config_at_tab` 从 `self._services.settings_handle` 读取 `workdir_skills_enabled`（handle 为 None 时默认 `False`，与 Settings 默认一致）；共享 `workspace_roots` 原样传完整 `workspace.roots`，另按加载器口径计算 `skills_workspace_roots`（已注册工作区传 `roots[1:]`，未注册传空）一并传入。
3. **i18n 同步**：上游面板新增/删除/修改 `msg()` 后按 AGENTS.md i18n 流程跑 `scripts/i18n.py extract → update → 翻译 zh po → check`，同步 `tests/foundation/i18n/_profile_config_catalog_oracle_ids.py` 的固定 id 集合。

> 用户手册（`aixcoding/manual/`）由另一位同事负责，不在本批范围。

## 备选方案对比

| 方案                                                     | 优点                                | 缺点                                                 | 升级冲突面（文件数×行数×耦合度，R1）                                     | 结论                  |
| ------------------------------------------------------ | --------------------------------- | -------------------------------------------------- | -------------------------------------------------------- | ------------------- |
| **A（采纳）**：去掉两个勾选框；只读展示全部自动根（来源/路径/状态）；修 `get_config()` | 语义一致、无"能勾/不能勾"误解；门控原因可见；UI 代码反而减少 | 两个 `.agents` 开关从 UI 移至仅 YAML 可改；用户需手改 profile YAML | 上游 3 个源码文件（约 +160/−90 行）+ locales + 2 个上游测试文件；业务逻辑全在定制模块 | 责任人 2026-12-22 拍板采纳 |
| B：保留两个 `.agents` 开关并移到独立"自动加载选项"区，目录列表只读               | 保留 UI 内切换                         | 仍然只有两个开关可点、其余不可点；工作目录开关仍受隐藏全局门约束，误解未消除；UI 更复杂      | 与 A 同量级，另需保留/重排开关区块与 tooltip                             | 否决（责任人选 A）          |
| C：保留勾选框，仅在下方追加只读目录列表                                   | 改动最小                              | 勾选框误导问题原样保留；列表与勾选框两处信息重复且可能矛盾                      | 同 A                                                      | 否决                  |
| D：把四个 `auto_load_*` 开关全部做成 UI 控件                       | 所有开关可点                            | 超出需求；暴露 profile 契约全部开关；上游改动最大（含 schema 联动）         | 更大                                                       | 否决（非目标）             |

唯一合理路径说明：展示数据必须与 `_collect_skill_paths` 的次序/门控一致，且面板是上游文件，因此"定制模块算数据 + 上游面板最小渲染接线"是 R1 下的最优形态。

## 上游改动清单（R2；无上游改动则删除本节）

| 文件                                                            | 改什么                                                                                                                                                                                                                      | 预估行数        | 标记注释位置                                                                                     |
| ------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------- | ------------------------------------------------------------------------------------------ |
| `src/chrys/app/tui/screens/agents/panels/skills.py`           | 删除两个 `.agents` 勾选框及其 tooltip/路径 Label/CSS/旧 msg 常量；新增只读自动根区（标题、说明、行列表，渲染 `skill_root_entries` 结果）；新增来源/状态/门控 msg 常量；构造参数增 `workspace_roots`/`workdir_skills_enabled`；`get_config()` 保留四个自动加载开关；`_AUTO_LOAD_COVERED` 文案更新 | 约 +160/−90  | 改动处 `# AIxCoding skills: ...` 单行标记（3 个语义点：自动根区、get_config 保留开关、预览文案）                       |
| `src/chrys/app/tui/screens/agents/config.py`                  | `AgentsConfigScreen.__init__` 新增 `skills_workspace_roots: list[str] | None = None`（Skills 专用根，共享 `workspace_roots` 语义不变——ACP 面板 cwd 校验与草稿校验消费完整边界）与 `workdir_skills_enabled: bool = False`；`_mount_skills_tab` 传 `skills_workspace_roots` 与 `workdir_skills_enabled` 给 `SkillsConfigPanel` | 约 +18/−2    | `# AIxCoding skills: auto-root context wiring`（挂载处）+ `# AIxCoding skills: separate skills-only roots`（构造存储处） |
| `src/chrys/app/tui/screens/main/config_actions.py`            | `_open_agent_config_at_tab` 读取 `settings_handle.settings.workdir_skills_enabled`（None 安全）；共享 `workspace_roots` 原样传完整 `workspace.roots`，另计算 Skills 专用根（已注册工作区 `roots[1:]`，未注册空）并传 `AgentsConfigScreen`                                                                                  | 约 +12/−1    | `# AIxCoding skills: workdir skills gate wiring (src/chrys/service/aixcoding/skill_paths)`（相邻同特性共用） |
| `locales/chrys.pot`                                           | i18n extract/update：删 4 个旧 id（`load_user_folder`、`load_user_folder_tooltip`、`load_working_folder`、`load_working_folder_tooltip`），增新 id，更新 `auto_load_covered`                                                            | 生成产物（机械）    | 已在 `_common.MARKER_EXEMPTIONS`（生成产物）                                                       |
| `locales/zh-Hans/LC_MESSAGES/chrys.po`                        | 新条目中文翻译；删旧条目；更新 `auto_load_covered` 中文                                                                                                                                                                                   | 生成/登记产物（机械） | 已在 `_common.MARKER_EXEMPTIONS`（登记产物）                                                       |
| `tests/foundation/i18n/_profile_config_catalog_oracle_ids.py` | 固定 id 集合同步（删旧增新）                                                                                                                                                                                                         | 约 +20/−4    | `# AIxCoding skills: catalog ids`                                                          |
| `docs/{en,zh-Hans}/guides/extensions/skills.md`、`docs/{en,zh-Hans}/reference/settings.md` | 操作说明同步：指南第 2 步改为查看"Auto-loaded Directories / 自动加载目录"只读列表并指向 profile YAML 开关；settings 参考 `workdir.skills_enabled` 行不再引用已移除勾选框，改为指向 `auto_load_cwd_agents_skills` | 4 文件约 +14/−8 | `<!-- AIxCoding skills: ... -->`（HTML 注释，4 处） |
| `tests/app/tui/screens/test_agent_config.py`                  | 如需要：验证只读模式与新只读区共存（现有 `test_agent_config_read_only_hides_mutations_and_disables_controls` 断言 `#sk-add-btn`/`#sk-ext-py`，预计不变；仅当实现触及则改）                                                                                    | 约 +0–15     | `# AIxCoding skills: ...`（若改）                                                              |
| `tests/app/tui/screens/main/test_config_actions.py`           | 新增转发断言：`settings_handle` 的 `workdir_skills_enabled=True` 传到 `AgentsConfigScreen`                                                                                                                                         | 约 +25       | `# AIxCoding skills: ...`（若改）                                                              |

R1 自查（必答）：业务逻辑（根枚举、次序、门控、状态判定）全部外置到定制模块 `src/chrys/service/aixcoding/skill_paths.py`；上游只留无法避免的接线——面板渲染（面板本身是上游文件）、构造参数透传（`config.py` 参数与存储 + `_mount_skills_tab` 1 处、`config_actions.py` 1 处）。`adapter.py` 与 `schema.py` 零改动（开关契约与扫描逻辑均不变）。上游测试文件零改动（面板行为回归全部落在 `aixcoding/tests/tui/`，含本地化 harness 副本）；展示组件/标签映射外置到 `src/chrys/app/aixcoding/` 属后续批次评估项——本批不重构已签认的 3 个 marker 语义点。上游扩展点本身在面板内部（compose/get_config），跟随其结构落点，不强行集中。

## 对上游隐式行为的假设

1. `adapter._collect_skill_paths` 的自动根次序、去重与门控语义（私有函数）：定制模块按同一语义生成展示条目，并由行为锚定测试直接调用该真实函数做序列一致性断言；上游改变次序/门控时测试变红。
2. `adapter.user_agents_dir()` 返回 `~/.agents`：展示条目通过该函数取 agents 路径，使测试 monkeypatch 与真实扫描一致。
3. `PlatformInfo.config_dir` 即 `~/.chrys`（Windows `%APPDATA%\chrys`），始终加载根为 `config_dir / "skills"`。
4. 生产路径中 `AgentsConfigScreen` 仅由 `config_actions._open_agent_config_at_tab` 构造（已 grep 确认）；新 kwarg 带默认值，不影响测试与其它调用方。
5. `MainScreenServices.settings_handle` 可为 `None`（单测/未注入场景）；为 `None` 时按 `workdir.skills_enabled` 默认值 `False` 处理。
6. `workdir.skills_enabled` 为用户级设置（`Apply.RELOAD`，默认 `False`）；在打开配置弹窗时读取一次即可，弹窗期间改设置不在本批范围。
7. 删除/新增 `msg()` 必须同步 pot/po/oracle；`scripts/i18n.py check` 之后工作区不再变化。
8. 工作区根分两组传递：共享 `workspace_roots` 保持 `AgentsConfigScreen` 既有完整语义（`workspace.roots` 全量，ACP 面板 cwd 校验 `panels/acp.py::_validate_cwd` 与草稿校验 `agent_draft_store.validate_acp_draft` 以其为完整工作区边界，主目录必须在内）；Skills 专用 `skills_workspace_roots` 由 `config_actions._open_agent_config_at_tab` 按加载器口径单独计算——仅已注册工作区传其 `working_dirs`（`roots[1:]`，`roots[0]` 是主目录，已由 AGENTS_CWD 根覆盖），未注册（Unspecified）工作区传空（加载器的 `runtime.workspace_folders` 对未注册工作区恒为空）。`AgentsConfigScreen` 既有"共享列表空时以 `workspace_cwd` 补齐"的回退保留不变，只作用于共享组。


## 定制点登记预告

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
| --- | --- | --- | --- | --- | --- | --- |
| skills-config-dirs:panel-auto-roots | src/chrys/app/tui/screens/agents/panels/skills.py | AIxCoding skills: auto-loaded roots section | 1 | `chrys.service.aixcoding.skill_paths.skill_root_entries`；`SkillsConfigPanel.compose`；镜像上游 `chrys.service.skills.adapter._collect_skill_paths` 次序/门控与 `adapter.user_agents_dir()` | 中：上游重排 Skills 面板 compose/CSS 时需跟随；自定义数据入口为定制模块 | 〔上游等价〕上游 Skills 面板原生展示全部自动搜索目录与门控状态 |
| skills-config-dirs:panel-preserve-flags | src/chrys/app/tui/screens/agents/panels/skills.py | AIxCoding skills: preserve auto-load flags | 1 | `SkillsConfigPanel.get_config` | 低：上游重写 get_config 时单块漂移 | 〔上游等价〕上游 get_config 原生保留未展示的自动加载开关 |
| skills-config-dirs:panel-preview-note | src/chrys/app/tui/screens/agents/panels/skills.py | AIxCoding skills: working-folder preview note | 1 | `SkillDirCard._preview_extra_note` | 低：单句文案 | 〔上游等价〕上游卡片提示不再引用已删除的勾选框 |
| skills-config-dirs:agents-config-wiring | src/chrys/app/tui/screens/agents/config.py | AIxCoding skills: auto-root context wiring | 1 | `AgentsConfigScreen._mount_skills_tab` | 低：上游改面板构造签名时跟随 | 〔上游等价〕上游面板原生接收工作区根与工作目录技能门状态 |
| skills-config-dirs:agents-config-roots-split | src/chrys/app/tui/screens/agents/config.py | AIxCoding skills: separate skills-only roots | 1 | `AgentsConfigScreen.__init__`（共享 `workspace_roots` 完整边界 vs Skills 加载器口径根的分组存储） | 低：上游改构造签名时跟随 | 〔上游等价〕上游面板原生区分共享边界与加载器口径根 |
| skills-config-dirs:config-actions-gate | src/chrys/app/tui/screens/main/config_actions.py | AIxCoding skills: workdir skills gate wiring | 1 | `MainScreenServices.settings_handle` | 低：上游改配置弹窗打开路径时跟随 | 〔上游等价〕上游原生传递全局工作目录技能门状态 |
| skills-config-dirs:i18n-oracle-ids | tests/foundation/i18n/_profile_config_catalog_oracle_ids.py | AIxCoding skills: catalog ids | 1 | 纯注释 marker（i18n id 固定集） | 低：随面板 msg 变更 | 随 `panel-auto-roots` |
| skills-config-dirs:docs-guide-en | docs/en/guides/extensions/skills.md | AIxCoding skills: auto-root list replaces checkboxes | 1 | 纯注释 marker（用户指南第 2 步改为只读列表 + YAML 开关） | 低：纯文档 | 随 `panel-auto-roots` |
| skills-config-dirs:docs-guide-zh | docs/zh-Hans/guides/extensions/skills.md | AIxCoding skills: 自动加载目录列表取代勾选框 | 1 | 纯注释 marker（随 guide-en） | 低：纯文档 | 随 `panel-auto-roots` |
| skills-config-dirs:docs-settings-en | docs/en/reference/settings.md | AIxCoding skills: workdir.skills_enabled row names the agent's auto_load_cwd_agents_skills | 1 | 纯注释 marker（表格后就近放置） | 低：纯文档 | 随 `panel-auto-roots` |
| skills-config-dirs:docs-settings-zh | docs/zh-Hans/reference/settings.md | AIxCoding skills: workdir.skills_enabled 行改为指向智能体的 auto_load_cwd_agents_skills | 1 | 纯注释 marker（随 settings-en） | 低：纯文档 | 随 `panel-auto-roots` |

## 风险与最坏情况

- 展示次序与真实扫描漂移：行为锚定测试用同一 `SkillsConfig` / 工作区 / 门控对比 `skill_root_entries` 的"已搜索"序列与 `_collect_skill_paths` 自动根序列，漂移即红。
- 用户找不到 `.agents` 开关：面板说明写明开关在 profile YAML（字段名在状态文案/说明中给出）；全局工作目录门状态在列表行显式展示；用户手册同步由另一位同事负责。
- 最坏情况（i18n 产物或测试误改）：纯 UI 展示 + 保存字段保留，无数据迁移；回滚 = 还原本批 diff，不影响 profile 文件与扫描逻辑。

## ADR 判定

1. 有被认真考虑但否决的备选方案？**是**——方案 B/C/D（见备选对比表，责任人 2026-12-22 选 A）。
2. 撤销代价高？**否**（纯 UI 展示与传参，无数据格式/依赖方向变化）。
3. 约束未来工作模式，后来者会问"为什么"？**是**——四个自动加载开关仅 YAML 可配、Skills 页统一只读，后续新增搜索根必须同时更新展示数据源与一致性测试。
4. 依赖上游非公开接口或行为？**是**——展示次序/门控对齐 `adapter._collect_skill_paths`（私有）与 `adapter.user_agents_dir()`，已在登记表 anchor 与假设中登记。

→ 出全局 ADR：`standards/adr/skills-config-dirs--remove-auto-load-checkboxes.md`。
