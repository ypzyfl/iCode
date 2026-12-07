# 自评审记录：安全护栏（guard hooks）迁入

<!--
签认规则（R10 · 记录档）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认一次后，后续追加评审记录不触发重签。
双 AI 规则：评审 AI 必须与主力开发 AI 不同（不同工具或不同模型），如实记录标识。
完整操作见 SELF-REVIEW-HOWTO.md。
-->

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-11-05
- 确认意见：无意见
- 开发 AI：主力开发会话（CodeBuddy）
- 评审 AI：Kimi（CodeBuddy 会话，独立第二 AI）

> 记录档：签认一次，后续追加评审记录不触发重签。

## 2026-11-05 评审结论：通过（待责任人签认）

- 轮次：2 轮（第 1 轮全量评审 + 修复；第 2 轮增量复审 + 全量护栏验证）
- 第 1 轮 findings：7 blocker、6 次要项。

- blocker 处置：
  - F1（规则包落点违反 R4）→ 已修复：迁入
    `src/chrys/kernel/aixcoding/guard/pack/`；测试/工具/文档按 R4 分流；撤销 force-include，
    仓库根不保留副本。验证：`test_packaging.py`、wheel 构建与隔离安装冒烟通过。
  - F2（R2 清单待确认）→ 已处置：design 正文回写最终落点，状态按责任人裁决保持已确认；
    plan 同步。AI 未代填签认字段。
  - F3（合法 flow-style YAML 丢配置）→ 已修复：hooks/settings 均保留无关项；新增
    `test_flow_style_hooks_keep_unrelated_entries` 与 `test_flow_style_settings_keep_unrelated_keys`。
  - F4（MCP 规则无正例）→ 已修复：新增 T-MCP-01/02/03 正例与必需规则 ID 集断言；
    selftest 由 63 条增至 70 条。
  - F5（block 决策写失败仍退出 0）→ 已修复：写入失败返回非零；新增子进程故障用例。
  - F6（非法规则结构静默放行）→ 已修复：加载时严格校验规则、检测器、disposition 和
    settings 枚举，非法配置抛 `GuardError`；新增结构错误与枚举错误用例。
  - F7（T-SHELL-05 写入范围静态解析边界）→ 已修复：拆分紧贴参数的重定向；`zip` 检查
    归档目标；`Copy-Item`/`Move-Item` 检查目的地参数；范围判定解析 native
    symlink/junction。selftest 增加对应正例，`test_guard_core.py` 以真实 junction/symlink
    覆盖 Shell 与文件系统双入口。

- 未修项（次要问题，责任人拍板保留）：
  - S1 | `aixcoding/tools/guard_install_merge.py` 半安装修复仅按 prompt ID 判断 | 手工
    应急通道，正常启动自装器覆盖；本批不改。
  - S2 | 部署验证直调 Python，不经过真实 PowerShell 启动器/HookRunner | 启动器与上游
    runner 契约由锚定测试覆盖；真实端到端归 CI/真机手工。
  - S4 | path/extension 检测的部分旧匹配行为偏宽 | 属旧规则逻辑，保持旧行为。
  - S5 | 敏感命中证据完整写入本地 audit；`audit: false` 旧行为未生效 | 旧设计有意留痕，
    后续安全批次评估。

- 增量复审证据：
  - `aixcoding/tests/guard`：24 passed（含 2 个真实 junction/symlink 写入范围用例）
  - `guard_pack_selftest.py`：70 tests OK（新增重定向/zip/PowerShell 目标命令组）
  - 部署验证：64 条，失败 0
  - F7 定向验证：`echo x>../tight.txt`、`zip ../outside.zip src`、
    `Copy-Item a.txt ../outside.txt`、workspace junction 均命中 T-SHELL-05/T-FS-01
  - ruff / format：全仓通过；ty：linux/darwin/win32 通过
  - 架构守卫：270 passed；定制全套：483 passed / 4 skipped
  - `uv build` 成功；wheel 内 6 个运行时资产齐全，隔离安装 `WHEEL_GUARD_SMOKE_OK`
  - 本地全量上游套件未取得通过结论：Windows `LongPathsEnabled=0` 与默认 GBK 导致环境性
    失败，已记录于 `verification.md`；不把该结果冒充为本批通过证据。

- 未验证事项与已知风险：
  - 三平台 CI guard job 尚未在远端执行；PR 后以 checks 为准。
  - 全量本地套件的长路径/编码失败需在启用 Windows 长路径且 UTF-8 的环境或 CI 复验。

## 2026-12-07 第二 AI 评审：`rm` 按删除目标判定（commit 2f8a11ff + 文档追补 c423b3d6）

- 评审 AI：GLM（CodeBuddy 会话，独立第二 AI，与主力开发 AI 不同模型）
- 评审范围：`git diff origin/main_aixcoding_cli...HEAD`（6 文件，+203/−12），
  对照 design.md（guard-hooks 批次）、`_guard_core.py` 既有公共设施源码、selftest 新增用例。

### 技术评审摘要

- **大方向表态**：方向对。`rm` 的风险由删除目标决定而不是命令形态决定——旧正则连
  `rm -rf build` 工作区内清理都拦（打扰），却拦不住 `rm ../x`（漏）。按目标范围判定
  是误报/漏报同降的正确路径，且复用了 T-SHELL-05 已验证的 workspace 判定设施。
- **关键决策逐条意见**：
  - 摘掉 3 条命令形态正则、改挂 `shell_delete_target` 检测器 | 同意——形态正则与语义
    判定并用会双计证据，改挂即口径单源（`rules.json` 289-294）。
  - `--no-preserve-root` 无条件询问 | 同意——该旗标只在删根场景有意义，无合法日常用法。
  - 目标含 `$`/反引号/花括号/`%` 不解析即询问 | 同意——fail-safe 方向；代价是
    `rm -rf "50%off"` 这类含 `%` 的合法文件名会误问（nit 级，见 F4）。
  - 通配目标按第一个通配符前的静态前缀判定 | 方向同意，**实现有缺口**（见 F1）。
  - 裸 `rm -rf`（缺目标）不命中 | 同意——删不了东西，弹框纯打扰。
- **T1-T4 要点**：
  - T1：问题复述无偏差——护栏打扰工作区日常清理 vs 出界删除仍要拦；边界（脚本内部删除、
    alias、`Remove-Item` 不在范围）在 OPERATIONS.md 2.5 已如实声明。
  - T2：值依据——证据上限 4、递归一次（内联 shell）与写目标解析口径一致（docstring
    明示），非拍脑袋；被放弃做法（继续加正则白名单/黑名单）我独立重评：同意放弃，
    正则无法表达"目标在工作区内"这一路径语义。
  - T3：主路径数据流核对无误——`_shell_tokens` 剥引号 → `_split_segments` 拆段 →
    wrapper/env 前缀跳过（与 `_segment_write_targets` 同构，`_guard_core.py:1206-1218`）
    → `--` 后全目标。`~` 经 `_posix_abs:1341-1342` expanduser 判为工作区外 ✓；
    `..` 逃逸经 normpath/native resolve 均判出界 ✓；非通配目标经
    `_canonical_scope:1396-1401`（`Path.resolve(strict=False)`）解析 symlink/junction ✓。
  - T4：检测器在 before_tool_call 热路径，纯词法 + 常量正则，开销可忽略；上游升级冲突面
    为零（无上游文件），follow 既有检测器模式，无第 N 种写法。
- **缺陷模式扫描**：无新增 import（`re` 既有）、无吞错路径、无上报字段；
  vacuous test 核验——把 `_delete_target_risky` 改成无条件 `return True`，
  `test_ts01_rm_inside_workspace_allowed` 与 `test_tool_hook_allows_rm_inside_workspace`
  均会红，锚定的是行为不是 mock ✓。
- **流程合规**：

| 检查项 | 结论 | 证据 |
|---|---|---|
| R2 上游文件 | 过 | diff 全集 6 文件均在 `src/chrys/*/aixcoding/`、`aixcoding/`，零上游 |
| R11 依赖 | 过 | 无 pyproject/uv.lock 变化，无新第三方 import |
| R13 豁免 | 过 | 无新增豁免；`gen_customizations.py --strict` 0 warning（C140/C141 未动） |
| closure | 过 | `check_docs.py` OK（35 ADR / 57 design / 56 self-review） |
| 测试义务 | 过 | selftest +14（117 OK）、pytest guard 92 passed、hook 端到端放行用例在位 |

### findings

- **F1 | blocker | `_guard_core.py:1267-1271`（glob 分支）**：`_delete_target_risky`
  docstring 声称"工作区内的 symlink/junction 按真实路径判定，指向外部时询问"，但通配
  分支用 `_resolve_workspace(cwd, prefix)`（纯词法，`_guard_core.py:1353-1366`）判前缀，
  不经 `_canonical_scope` 的 native resolve——`build` 是指向工作区外的 symlink/junction 时，
  `rm -rf build/*` 被词法判入工作区而放行，shell 展开后实际删除出界内容（非通配的
  `rm -rf build` 反而会被拦，行为不对称）。文档说 A 实现做 B。处置建议：glob 分支
  前缀先走 `_canonical_scope`（返回 None 时回落词法，保持跨平台 selftest 语义），或
  修改 docstring/OPERATIONS 明示该边界——二选一，倾向前者（一行改动）。
- **F2 | suggestion | `MANUAL_TESTS.md:35`、`OPERATIONS.md:533/577`**：自检条数口径
  漂移（写"107"，现实际 117；同文件 `OPERATIONS.md:481` 已是 117）。建议统一为 117
  或改为不含数字的表述，避免下次加用例再漂移。
- **F3 | suggestion | 行为面变化未单列**：非通配判定不看 rm 选项，`rm ../x`（无
  -r/-f）现在也询问，旧正则不命中。方向是收紧（fail-safe），与"按删除目标判定"
  一致，但 MANUAL_TESTS S 组未给该形态用例，读者可能误以为仅 `-rf` 受控。建议补一行。
- **F4 | nit | `_guard_core.py:1248`**：`%` 入不可解析集合导致 Windows 合法文件名含
  `%` 时误问；fail-safe 方向、频率低，可接受，不改。
- 未发现幻觉 API；未发现更优做法（F1 修复属既有模式内的补齐，非换路）。

### 结论

- 发现 blocker 1 项（F1）、suggestion 2 项、nit 1 项。**F1 修复并复审通过前，本增量
  不满足"主要问题清零"收敛条件**；修复后由本 AI 复审增量，主要问题清零即通过。
- 本评审为独立第二 AI 评审，与开发 AI 不同源；仍可能共盲，终裁在责任人。
  签认字段按 R10 留待责任人本人操作，AI 不代填。

## 2026-12-07 修复复审（增量）：F1/F2/F3 已处置，收敛

- 评审 AI：GLM（同上一节，复审只针对增量 diff）
- 责任人拍板：F1、F2、F3 一并修复（2026-12-07）；F4 不修（已留理由）。
- blocker 处置：
  - F1（glob 前缀未走 native 解析）→ 已修复：`_delete_target_risky` 通配分支改为
    `_canonical_scope(cwd, prefix) or _resolve_workspace(cwd, prefix)`（`_guard_core.py`
    glob 分支），docstring 同步；新增真实 junction/symlink 用例
    `test_workspace_symlink_glob_cannot_escape_delete_target`（`rm -rf link/*` 命中
    T-SHELL-01，修复前该用例红）与工作区内对照
    `test_workspace_inside_glob_delete_target_still_allowed`（锁住通配不刀切回询问）。
- suggestion 处置：
  - F2 → 已修复：`MANUAL_TESTS.md:35`、`OPERATIONS.md` 两处 107 → 117。
  - F3 → 已修复：MANUAL_TESTS S 组补 S01d（`rm ../outside` 无 `-rf` 也按目标判定）
    并同步脚注。
- 复审证据（增量只验，不重跑全量）：
  - `uv run python -m aixcoding.tests.guard.guard_pack_selftest`：`Ran 117 tests ... OK (skipped=1)`（词法回落路径无回归）
  - `uv run python -m pytest aixcoding/tests/guard -n0 -q`：`94 passed, 2 skipped`（+2 新用例，junction 实跑通过）
  - `ruff check --no-fix` / `format --check`（改动路径）：通过 / `13 files already formatted`
  - `ty check --error-on-warning` linux/darwin/win32：三平台 `All checks passed!`
  - `gen_customizations.py --strict`：`0 warning(s)`；`check_docs.py`：`OK`
- 结论：blocker 清零，主要问题已全部处置——**收敛，通过**（按记录档规则，不触发重签）。
- 本评审为独立第二 AI 评审，与开发 AI 不同源；仍可能共盲，终裁在责任人。
