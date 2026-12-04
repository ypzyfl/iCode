# 任务清单：追上游 v0.38.0（upstream-merge-v0.38.0）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**E8/E9 + C057/C058 退役已落码，strict 收敛 135/210/23/27，停等 git 授权（2026-12-01）**：
PR #158 两位 peer review 阻塞项 B1（manifest 漂移）已由 `f96823c1` 修复；非阻塞项已处置（plan/design/
哈希口径修正）。reviewer 2 指出 B9 与 C053 判断标准不一致 → 责任人选 (a) 退役 C057/C058，落码后
三退役点全部回退到零上游改动（`context_management.py` / `provider.py` 零净差，`adapter.py` 品牌定制 0）。
E8/E9（C187/C188）+ 退役后：`--strict` 135/210/23/27，R2/R3 OK，品牌 27 passed，skills 191 passed，
manifest 守卫 0 reopened。两份 design 已重签。
待办：git add / commit / push（逐条授权）→ 更新 PR 描述（需求完成情况 / 回滚 / 证据留档说明）→ 双 CI 终验。

## 评审记录

- **2026-11-30 第一轮：Deepseek-V4-Pro 独立评审**（方案三件 + git 状态只读核查）。正面：7 项关键
  事实断言全部复核属实（HEAD/tag/merge-base/19 冲突/C053/A6），流程合规。
  - 发现 1【严重】`tests/support/initialization_build.py` 语义冲突遗漏 → **采纳**：实证
    `create_client` 7 个调用方仅 `builder.py` 传 `on_queue_status`，该夹具严格签名必 `TypeError`；
    新增 D 组 + D1 进 R2 清单；全仓排查同类替身（`test_replies.py` ×3 严格但 buddy 路径不传该参，
    安全；其余 `**kwargs` 吞参或 autospec 复制真实签名）。
  - 发现 2【重要】参照对象错（应参照含 queue-progress 的 `99e1c3a6` 而非 `8a38dd15`）→ **采纳**：
    已核实 `99e1c3a6` 父 2 = `a5eaba94` 含 queue 三批次；回归报告
    `fork/temp/2026-11-30-smart-test-0.38.0-merge-regression-analysis.md` 存在，其 §3.1 根因与
    128 失败分类已纳入 design 风险节与归因表。
  - 发现 3【次要】smart 将升级 `--full`（41047 用例 / 26 分钟）→ **采纳**：plan 阶段 3 与 design
    风险节预置升级预期与归因分类表。
  - AI 自查修正：D1 **不能**并入 `model-queue-progress:test-double` 孪生组（工具按文件匹配），
    改为本批次新定制点登记，避免跨责任人（李海潮）重签。
- **2026-11-30 复审（同一评审 AI，只审增量）**：**通过**。独立复核 7 项关键论证全部成立
  （D1 处置与证据链 / 登记口径匹配机制 / 新增 id 理由 / `test_replies.py` 排除 / strict 终态
  计数自洽 / 围栏做法有先例 / D1 行为锚定满足 §5）。两条非阻塞建议：①补最小复现步骤
  → **采纳**（阶段 3 首行，先跑 `test_workspace_sessions.py` 再全量）；②D 组"带后缀"表述
  细节 → **采纳**（改为"归属提示，非匹配必需"）。方案具备签认条件。
- **2026-11-30 签认后 AI 自查发现（两轮评审均未捕获）**：解除登记表围栏后 `--strict` 报
  `malformed id upstream-merge-v0.38.0:queue-double`——`SEMANTIC_ID_RE` 不接受点号，且工具
  强制 batch 前缀 == 目录名，升级批次目录按惯例带版本点号 → 新式 id 结构性不可用；前 4 个
  升级批次全用旧式 `C###`（C133/C139/C143/C144）。呈报责任人裁决选项 A/B/C → **选 A**
  （旧式 `C181`）。已改 id + 去 marker 批次后缀，13 处引用同步。规范缺口留档 design。

## 待办

### 阶段 0：开工与基线

- [x] 核实 `main_iCode` HEAD = 上游 `v0.38.0` tag（`1fe4b1cd`，`ls-remote` 上游仓库）
- [x] 核实当前分支 = `origin/main_aixcoding_cli`（`a0529a56`，0/0），工作树干净
- [x] 开工判定单呈报（ADR-0012）：A 完整管线；责任人 2026-11-30 裁决
- [x] 升级前基线：strict 130/205/22/24/0w；check_docs OK（32/53/52）；`uv sync --frozen` 对齐
- [x] 干跑 merge-tree：19 文件 / 27 hunk（树 `c2c16406`）
- [x] 上游区间分析：241 提交 / 1235 文件 / +132013/−16294；依赖精确钉版 + `lxml==6.2.0`
- [x] 同事 `8a38dd15` 解法对照：11 共享文件可参照，2 处不采纳（提示词压缩回退、manifest 手工合并）
- [x] A 组（queue-progress 7 文件）淘汰检查预判：上游 "queue" 均为 TUI 消息队列，非等价
- [x] B5 实证：上游 0.38.0 `_INSTRUCTIONS` 无 `iCode`、无自引用句 → `C053` 退役候选
- [x] requirements.md / design.md（草案）/ plan.md
- [x] 第一轮外部评审（Deepseek-V4-Pro）三项发现处置：D1 纳入 / 参照对象修正 / full 预期
- [x] D1 同类替身全仓排查：`create_client` 7 个调用方仅 `builder.py` 传 `on_queue_status`；
      严格替身 `test_replies.py` ×3 不经 builder 路径，安全
- [x] 核实 `99e1c3a6`（`origin/main_aixcoding_cli_0.38.0`）含 queue 三批次 + 回归报告存在

### 阶段 1：签认与测试方案

- [x] 责任人审阅 design.md 并签认（2026-11-30；裁决：`C053` 退役；D1 新增定制点批准；
      anchor 文字漂移按 v0.35.2 B3(a) 先例不修订源 design）
- [x] D1 登记改用旧式 `C181`（责任人裁决选项 A：新式 id 在带点号升级批次目录下结构性不可用），
      marker 锚去批次后缀；design 登记表变更 → 责任人重签
- [x] 责任人**重签** design.md（登记行 id 变更属 R2 清单变更；2026-11-30）
- [x] §8 四项裁决实施：E1–E4 品牌断言（`C182–C185`）/ E5 `test_adapter.py` helper（`C186`）/
      E6 `installer.py` 签名透传 / E7 定制锚定测试 3 处 + B9 换行点调整
- [x] `skills-aixcoding-dirs/design.md` 边界补记（李海潮批次，未动登记表）
- [x] 责任人**再次重签** design.md（登记表 +5 行、R2 表 +E1–E7，2026-11-30 第二次 R2 变更）——已签
- [x] 责任人**第三次重签** design.md——design.md 头部「状态：已确认 / 确认日期：2026-12-01」（正文修正：
      strict 终态 ×2、A6 实施核对引注、B5 已裁决、需新增 6 处、R2/R3 基线 2 处、B6 实测数字、C186 登记行、
      construction/E5/E6 三处 R2 明细实测数字；验收口径选项 B 由 design 签认承载）
- [x] test-plan.md（27 hunk + D1 验证矩阵：每文件对应机检测试 + 整文件通查口径）

### 阶段 2：合并与冲突处置（每条 git 写操作逐条申请）

- [x] 申请授权：`git merge 1fe4b1cd`（预期停在冲突态，19 文件 UU）
- [x] 核对 `git merge-base HEAD 1fe4b1cd` = `2fd777f6`
- [x] A 组 7 文件 / 8 hunk（queue-progress）按 design 处置表解决
- [x] B 组 11 文件 / 17 hunk 按 design 处置表解决（B5 按裁决）
- [x] 整文件通查 19 文件：无 `<<<<<<<`/`=======`/`>>>>>>>` 残留；`grep -c AIxCoding` 与
      处置表预期一致
- [x] **D1**：`tests/support/initialization_build.py` `_client()` 补 `on_queue_status: Any = None`
      + `from typing import Any` + marker（解除登记表围栏）
- [x] C1：`uv run python -m tests.support.trajectory_wait_inventory` 重新生成 manifest
- [x] `uv sync --frozen` 对齐 `uv.lock`
- [x] i18n 管线（extract → update → compile → check）；4 个借壳 key 存活；复核 `.pot` 版本头

### 阶段 3：验证（runbook §4）

- [x] **D1 最小复现（复审建议，先于全量）**：`uv run pytest tests/app/acp/test_workspace_sessions.py
      -m "" -n0 -q`——回归报告 §3.1 的典型失败点，几分钟内确认 `on_queue_status` TypeError 清零；
      同口径再跑 `tests/app/cli/test_initialization.py`（另一 `InitializationBuild` 消费方）。
      仍红 → 排查其他严格替身（design D 组排除表），不得带病进全量
- [x] **`uv run python aixcoding/tools/verify.py --smart`**（首轮，2026-11-30 22:13；见 verification §7）。
      预期：因 `pyproject.toml` / `tests/conftest.py` / `uv.lock` 变化升级为 `--full`
      （`99e1c3a6` 实测 41047 用例 / 26 分钟）。失败按 design 归因表分类：
      `on_queue_status` TypeError 应清零（否则 D1 未覆盖全）；环境类（Git Bash 路径 / `wsl.exe`
      沙箱 / 盘符大小写）记录在案不改代码
- [x] `gen_customizations --strict`（预期 130/205/23/25 若 `C053` 退役）
- [x] `check_docs --closure` / `check_import_boundaries.py`
- [x] R2/R3 以合并后新 merge-base（`1fe4b1cd`）：`check_r2_diff.py --base 1fe4b1cd` → OK（105/105）；`check_r3_markers.py --base 1fe4b1cd` → OK（102 检查 / 3 豁免）。注：评审 Kimi-K3.1-Pro blocker 3 纠正——此前误写为旧分叉点 `2fd777f6` 且误以为须 commit 后才能跑；两工具比较的是工作树，commit 与否无关
- [x] `ruff check` + `ruff format --check`（全目录口径，含 md 内嵌代码块）
- [x] `ty check` 三平台
- [x] `test_panel_anchor.py` + `model-queue-progress` / `model-queue-client` 定制测试
- [x] TUI 冒烟（机检覆盖：`test_tui_startup` 18 / `test_command_suggestions_i18n` 8 / 定制徽标·F6·F4 18 passed；headless `--version` 0.38.0；可见窗口启动被工具策略拦截，人工目视待责任人）（原清单：`uv run aixcoding-cli`；F6 aixcoding tab / 登录徽标 / `/man` 含 `/login`
      `/logout` / F4 保持禁用；排队场景若可触发则核对 waiting row 文案）

### 阶段 4：收尾与交付

- [x] verification.md（命令 + 输出摘要；升级决策交付物：冲突全清单 / 定制化改变清单 /
      22 组淘汰检查结论 / 裁决记录）
- [x] `gen_customizations --report` 时点快照存档 `customizations-snapshot-2026-11-30.md`
- [x] UPGRADE-RUNBOOK.md 头部基线 0.35.2 → 0.38.0 + 升级完成日期
- [x] 各定制点 anchor/risk 重评（预期 A6 / B11 两处文字漂移，符号未变）
- [x] 双 AI 自审（Deepseek-V4-Pro 独立评审 2 轮：方案评审 + 实现评审 1 轮收敛）→ self-review.md 草案已落盘
- [x] 责任人签认 self-review.md（2026-12-01；`check_docs --closure` OK）
- [x] "该做未做"复查（2026-12-01，8 项全过）→ 逐条授权完成：merge commit `452fa7c1`、manifest 刷新
      `f96823c1`（修 Upstream CI architecture 失败）已推送，PR #158 已建 → 合并代价实证见 verification
      §4/§11/§13，待 PR 双 CI 全绿终验

## 挂起与备忘

- **`C053` 退役（已裁决，2026-11-30）**：上游 0.38.0 压缩 `_INSTRUCTIONS` 后无 `iCode` 字面量、无产品
  自引用句，我方 `{APP_DISPLAY_NAME}` 替换失去落点。removal_condition「随 C050」；责任人裁决退役，
  已在 `branding-and-command/design.md` 退役记录落档并重签（2026-11-30）。
- **同事解法不采纳项（留档）**：①`context_management.py` / `documentation.py` 保留我方旧长文案
  = 回退上游有意的提示词压缩；②`trajectory_wait_manifest.json` 手工合并 = 违反守卫生成契约。
- **D1 新增定制点 `C181`**（旧式编号，升级批次先例）：上游 0.37 新增
  `tests/support/initialization_build.py` 的 `_client()` 严格签名不含 `on_queue_status`，与
  `builder.py` 透传组合必 `TypeError`（`99e1c3a6` 回归报告 ~95 个失败的根因）。随
  `model-queue-progress:factory-passthrough` 退役。
- **`99e1c3a6` 回归报告待定项（非本批次范围，供责任人知悉）**：①`test_install_ps1_rejects_
  invalid_version` exit code；②`.pot` 版本头（本批次 i18n 重走后复核）；③版本分支无 ruleset
  可直推（报告建议补 `main_aixcoding_cli_*` ruleset）；④runbook 固化"全量须在合并结果上、
  push 前跑"。
- **手册跟进（独立批次，不阻塞本升级）**：上游 0.36–0.38 `docs/` 变更（28 zh-Hans + 28 en 文件）
  未同步到 `aixcoding/manual/`。
- **telemetry 直改分支二次合并**：后续从 `main_aixcoding_cli_0.35.2` 拉分支合入本分支，
  非本批次范围。
- **本机环境配方**（团队记录）：清 `PYTHONPATH`、`PYTHONUTF8=1`、大写盘符、勿设 `UV_PYTHON`、
  `--deselect tests/app/test_install_scripts.py`（满载 flaky 在案）。
