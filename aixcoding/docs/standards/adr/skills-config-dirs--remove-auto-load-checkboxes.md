# ADR-skills-config-dirs--remove-auto-load-checkboxes：Skills 页去除自动加载勾选框并只读展示全部搜索目录

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认；被取代时由新 ADR 回指，本文状态行改为：被取代（被 ADR-<batch-slug>--<decision-slug> 取代）——括号内即后继 ID（check_docs 按此格式校验）。
校验：uv run python aixcoding/tools/check_docs.py
-->

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-22
- 确认意见：尽量少改上游文件，如果必须要改，要少而集中的改，尽量新增定制包，然后通过导入的形式修改上有文件。除非必须要改动上游，涉及到修改上游文件方案要多方面进行评估，是否存在不修改也能达到同样效果的方案。

> 本文为决策时点快照；现行规则以 `DEVELOPMENT.md` / `DIRECTORY.md` 为准。

## 背景

F2 智能体配置的 Skills 标签页长期只展示两个 `.agents` 自动加载勾选框（`auto_load_user_agents_skills`、`auto_load_cwd_agents_skills`）与 profile `skills.paths` 卡片，而真实扫描根已有八类（含 aixcoding 共享树、桌面端安装存储、工作区文件夹等）。两个勾选框的生效条件并不对等：用户目录勾选框无条件生效；工作目录勾选框还受全局设置 `workdir.skills_enabled`（默认关）约束，未开全局门时勾选/取消均不影响搜索。其余目录在界面中不可见，导致用户无法判断技能为何未加载，也容易误以为"勾上就会搜"。另 `get_config()` 未保留 `auto_load_aixcoding_*` 两个 YAML 开关，保存会静默重置为默认 `true`。

## 决策

Skills 页**统一去掉自动加载勾选框**，改为按真实扫描次序只读展示全部自动搜索目录（来源 + 路径 + 状态：已搜索 / 未找到 / 未搜索及原因）；profile `skills.paths` 卡片保持可编辑；`get_config()` 原样保留四个 `auto_load_*` 开关（含 YAML 中的 `false`）。四个自动加载开关仅在 profile YAML 中配置，字段与默认值不变；全局 `workdir.skills_enabled` 门控不变。展示数据由定制服务层 `skill_root_entries` 计算，与 `adapter._collect_skill_paths` 同次序、同去重、同门控，并有行为锚定测试守护。

## 理由

- 方案 A 让"界面显示什么"与"实际搜索什么"一致，勾选框语义不对称造成的误解消失；门控原因显式可见（如"未搜索 — 设置中未开启加载工作目录技能"）。
- 否决方案 B（保留两个开关并移到独立区）：仍只有两个来源可点、其余不可点，且工作目录开关的全局门隐藏问题未消除，误解仍在。
- 否决方案 C（保留勾选框 + 追加列表）：勾选框误导与两处信息矛盾原样保留。
- 否决方案 D（把四个开关都做成 UI）：超出需求并扩大上游契约面。
- 业务逻辑（根枚举、次序、门控、状态）落在定制包 `src/chrys/service/aixcoding/skill_paths.py`，上游仅保留面板渲染与两处参数透传（R1）。

## 后果

- 用户若要在 UI 中关闭 `~/.agents/skills` 或 `<cwd>/.agents/skills`，需改 profile YAML 的 `auto_load_user_agents_skills` / `auto_load_cwd_agents_skills`；用户手册（上游 `docs/` 与定制手册 `aixcoding/manual/`）由另一位同事负责同步，本批不改 `docs/`（手册中引用已删勾选框的操作说明由手册负责人更新）。
- 后续新增自动搜索根时，必须同时更新 `skill_root_entries` 与一致性行为锚定测试，否则展示与扫描漂移。
- 上游若重写 `_collect_skill_paths` 次序/门控，锚定测试会暴露差异；上游若重排 Skills 面板，登记表各点按 marker 锚提示跟随。
