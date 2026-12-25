# 任务清单：F2 智能体 Skills 面板展示全部搜索目录（skills-config-dirs）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

实施完成，本地门禁与双 AI 自审（1 轮）完成，已签认 `self-review.md` 并提交 PR（`3aef3b39`）。PR 评审提出 P1 ×1 + P2 ×3，已全部修复并补验证（待追加提交与更新 PR 描述）；P3 建议按 self-review 第 2 轮记录处置。2026-12-25：按责任人决定撤回上游 `docs/` 手册改动，并同步批次文档与 ADR（见挂起与备忘）。

## 待办

- [x] 分支核对：当前分支 `feat/skills-config-dirs`（`023d5b6b`，基于 `main_aixcoding_cli` 最新）；相关源码与 `main_aixcoding_cli_0.38.1` 无差异，方案适用
- [x] 起草 requirements.md / design.md（含 R2 清单与定制点登记预告）/ test-plan.md / plan.md / ADR 草案
- [x] **责任人签认 design.md 与 ADR**（2026-12-22 已确认）
- [x] 实施定制服务层：`skill_paths.py` 新增 `SkillRootSource` / `SkillRootGate` / `SkillRootEntry` / `skill_root_entries`
- [x] 实施上游面板改造：`panels/skills.py` 去勾选框 + 只读自动根区 + `get_config()` 保留四开关
- [x] 上游接线：`agents/config.py` 传 `workspace_roots` / `workdir_skills_enabled`；`config_actions.py` 读 `settings_handle`
- [x] i18n：`scripts/i18n.py extract → update → 翻译 → check`，同步 oracle ids
- [x] 测试：定制 `aixcoding/tests/skills/test_skill_root_entries.py` + `aixcoding/tests/tui/test_skills_config_wiring.py` + 上游 `tests/app/tui/screens/test_skills_config.py`
- [x] 验证与门禁：`verify.py --smart --paths ...`、ruff/format、ty 三平台、`gen_customizations.py --strict`、`check_docs.py --closure`，记入 verification.md
- [x] 双 AI 自审 + `self-review.md` + 交付 PR
- [x] PR 评审修复：P1 工作区文件夹根口径（未注册工作区传空）、P2-1 identity 仅对已扫描根生效、P2-2 枚举失败可见占位行 + i18n、P2-3 docstring 例外与 profile paths 锚定用例；同步 design 假设 8 / test-plan / verification / self-review / plan
- [x] PR 评审（第 3 轮 B1）：定制测试改用本地 `_symlinks.py`，`check_import_boundaries` 纳入 test-plan 门禁清单
- [x] peer review（第 4 轮）：共享 `workspace_roots` 恢复完整边界（ACP 校验与草稿校验回归修复），新增 `skills_workspace_roots` 仅 Skills 消费；上游测试新增行迁回 `aixcoding/tests/tui/`（上游测试文件回到 pristine）；docs 四处操作说明曾同步，2026-12-25 按责任人决定撤回（见下一条）；design R2 表变更（责任人 2026-12-25 已重签）
- [x] 2026-12-25 撤回上游 docs 改动：4 个 `docs/{en,zh-Hans}` 手册文件恢复为基线内容（对 `main_aixcoding_cli` 零差异）；design R2 表与登记表删除 docs 行（登记回到 7 行），ADR 后果一节同步，self-review / verification 追加记录
- [x] 责任人 2026-12-25 重签 design.md / self-review.md / ADR（撤回 docs 行后的 R2 清单、追加记录、后果一节）
- [ ] 更新 PR 描述（文件数、定制点登记数、docs 说明）

## 挂起与备忘

- 责任人 2026-12-22 已拍板方案 A（统一去掉勾选框、只读展示全部搜索目录）；批次名 `skills-config-dirs`。
- 用户手册（`aixcoding/manual/`）由另一位同事负责，不在本批范围；本批只改代码层面。
- 方案 A/C 切换评估：A 与 C 共同部分占 85%–90%，差异集中在 `panels/skills.py` 约 100 行 + 4 个 i18n 旧 id + 约 30 行测试；当前未写代码，切换成本为零。责任人 2026-12-22 维持方案 A。
- 仓库根未跟踪文件（`NUL`、`$null`、`.workbuddy/`、`SKILL名称校验与来源优先级梳理.md` 等）属既有/用户资产，不动；它们会造成 `gen_customizations --strict` / `check_r3_markers` 本地噪声（CI 无这些目录），已在 verification.md 记录过滤后的通过结果。
- 登记表三列反引号已按既有 design.md 约定去除（`gen_customizations` 只对落点去反引号）；非 R2 清单变更，不触发 R10 重签。
- 双 AI 自审 1 轮：blocker 1 项（verification.md 空白）已补；suggestion 已修 F2/F3/F5/F6/F7/F9；F4（抽取共享根枚举 helper）按 R5 不修，理由见 self-review.md。
- PR 评审（第 2 轮）：P1 + P2-1/2/3 已修；P3-1/2 不修留档，P3-3/4/5/6 已处理，P3-7 留待验收手工核对；详见 `self-review.md` 第 2 轮与 `verification.md` 末节。
- peer review（第 4 轮，2026-12-24）：P1 ACP 边界回归已修（共享 roots 完整 + `skills_workspace_roots` 分组）；P2 docs 四处曾同步（2026-12-25 撤回，见下条）；P2 上游缩减——测试迁移已做，展示组件外置评估为后续批次（不重构已签 marker 语义点）；CI 失败（quality gate / upstream gate / Test macos）待推送后按最新 CI 归因。
- 2026-12-25 责任人决定：用户手册（`docs/`）由另一位同事维护，本 PR 不修改、不提交手册改动——撤回 `4c8184fa` 的 4 个 docs 文件改动；design R2 表 / 登记表删除 docs 行，ADR 后果一节同步；design.md、self-review.md 与 ADR 已由责任人 2026-12-25 重签。
