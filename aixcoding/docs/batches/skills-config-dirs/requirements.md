# 需求：F2 智能体 Skills 面板展示全部搜索目录（skills-config-dirs）

> 活文档：随时更新、不签认（git 留痕）；意图确认由 design 签认承载。

## 背景与问题

F2（`/agents skills`）的 Skills 标签页当前只展示两个 `.agents` 自动加载勾选框（`~/.agents/skills`、`<cwd>/.agents/skills`）与 profile `skills.paths` 的可编辑卡片。实际技能扫描根由 `src/chrys/service/skills/adapter.py::_collect_skill_paths` 生成，还包括：

- `~/.chrys/skills`（始终加载）
- `<cwd>/.aixcoding/skills`（profile 开关 `auto_load_aixcoding_cwd_skills`）
- `~/.aixcoding/{skills,market-skills,team-skills/<team>}`、`~/.aixcoding_intellij/**`、桌面端安装存储（profile 开关 `auto_load_aixcoding_user_skills`）
- 工作区文件夹（reference folders）的 `.agents/skills`（与 `<cwd>/.agents/skills` 同门控）

这些目录在 F2 界面中完全不可见。并且两个勾选框并不等价：

- `Load skills from user folder` 只控制 `~/.agents/skills`，无条件生效；
- `Load skills from working folder` 还要叠加全局设置 `workdir.skills_enabled`（`Settings → Safety → Working directory trust`，默认关），全局门关闭时勾选框看起来是开着的但目录不会被搜索，取消勾选也不改变结果；
- 其余已搜索目录没有勾选框或只能整组控制（YAML 开关）。

此外，`SkillsConfigPanel.get_config()` 构造 `SkillsConfig` 时未带 `auto_load_aixcoding_user_skills` / `auto_load_aixcoding_cwd_skills`，用户在 profile YAML 中显式设为 `false` 的开关会在 F2 保存后被重置回默认 `true`（`skills-aixcoding-dirs` design 风险 3 已备案）。

## 目标与非目标

- **目标**
  1. F2 Skills 页按真实扫描次序只读展示全部自动搜索目录，标注来源、路径与状态（已搜索 / 未找到 / 未搜索及原因）。
  2. 按责任人 2026-12-22 拍板的**方案 A**：统一去掉两个 `.agents` 勾选框，避免"有的目录能勾、有的不能勾"的误解；profile `skills.paths` 卡片保持可编辑。
  3. 修复 `get_config()` 丢失 aixcoding 开关的问题：保存 profile 不改变未在 UI 编辑的四个自动加载开关。
  4. 只读展示数据与真实扫描逻辑保持一致（次序、去重、门控），并有行为锚定测试防漂移。
- **非目标**
  - 不改变技能扫描逻辑本身（`adapter._collect_skill_paths` 与 `skill_paths.py` 既有根解析语义不变）。
  - 不新增/删除 profile YAML 开关字段，不改默认值（配置契约不变）。
  - 不改上游 `docs/` 与定制手册 `aixcoding/manual/`（用户手册由另一位同事负责，不在本批范围）。
  - 不展示目录内的技能清单，不新增目录增删能力（`skills.paths` 卡片既有能力除外）。

## 用户场景

1. 用户排查某技能为何未加载：在 F2 Skills 页的自动加载目录列表中看到 `<cwd>/.agents/skills` 显示"未搜索 — 设置中未开启加载工作目录技能"，从而前往 Settings 打开全局门。
2. 用户在 profile YAML 中把 `auto_load_aixcoding_user_skills` 设为 `false` 后打开 F2 保存其它配置：开关保持 `false`，列表对应行显示"未搜索 — 配置文件已关闭"。
3. 用户通过 `+ Add` 添加自定义技能目录：卡片编辑、工作区相对路径、重复校验与保存行为不变。

## 验收标准

- [ ] 1. Skills 页不再出现 `#sk-auto-load-agents` / `#sk-auto-load-cwd` 勾选框；`skills.paths` 卡片仍可增删改并校验。
- [ ] 2. 自动加载目录区按 `_collect_skill_paths` 的扫描次序展示全部自动根（含 team 子目录与桌面端安装存储），每条含来源标签、路径与状态；同路径去重。
- [ ] 3. 状态正确反映门控：全局 `workdir.skills_enabled` 关闭时 `<cwd>/.agents/skills` 及工作区文件夹根显示"未搜索（设置关闭）"；profile 开关关闭时对应来源显示"未搜索（配置文件关闭）"；启用但目录不存在显示"未找到"；存在显示"已搜索"。
- [ ] 4. 打开/保存 F2 后四个自动加载开关（`auto_load_user_agents_skills`、`auto_load_cwd_agents_skills`、`auto_load_aixcoding_user_skills`、`auto_load_aixcoding_cwd_skills`）保持 profile 原值（含 `false`）。
- [ ] 5. 自动目录列表的次序与门控有行为锚定测试：同门控下，列表中"已搜索"的路径序列（不含 profile paths）与上游真实 `_collect_skill_paths` 输出一致。
- [ ] 6. 门禁全绿：ruff check/format、ty 三平台、i18n 检查、`check_docs.py --closure`、`gen_customizations.py --strict`、`verify.py --smart`。

## 开放问题

- 无（方案 A 已由责任人 2026-12-22 拍板；批次目录 `skills-config-dirs`，分支 `feat/skills-config-dirs`）。
