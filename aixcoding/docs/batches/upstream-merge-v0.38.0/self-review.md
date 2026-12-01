# 自评审记录：追上游 v0.38.0（upstream-merge-v0.38.0）

- 责任人：周彬
- 状态：已确认
- 确认日期：2026-12-01
- 确认意见：无特别意见
- 评审 AI：Deepseek-V4-Pro（独立第二 AI，由责任人在会话外启动；与开发 AI 不同源）
- 开发 AI：CodeBuddy（BM:GLM-5.4）

> 记录档：签认一次，后续追加评审记录不触发重签。

## 2026-12-01 评审结论：**技术收敛**（第 1 位评审 AI 1 轮收敛；第 2 位评审 AI 3 轮：4 blocker + 2 suggestion 全部修复，第 3 次复审"技术复审通过"）

- 轮次：**1 轮**（评审 + 修复 + 增量复审）；另含**方案阶段 2 轮**文档评审（design 草案评审 + 复审，
  均由同一评审 AI 完成，处置见 plan.md「评审记录」与 verification §2）
- 方案与实现评估（技术评审摘要）：
  - 大方向表态：**方向正确**——merge release commit `1fe4b1cd` + "接受上游新结构、原位重放我方
    marker 行"逐点处置 27 hunk，是升级批次冲突面最小的路径；评审 AI 独立结论一致（"实现方向正确、
    验证扎实"，T1）。
  - 关键决策逐条意见：
    - merge 停冲突态、解完验证后再单独请示 commit | **同意**：升级批次的主要失败面是语义冲突
      （`99e1c3a6` 实证 ~95 个失败在 git 判"无冲突"下产生），commit 前留出全量验证窗口是必要的
    - `C053` 退役而非保留 0.35.2 旧文案 | **同意**：上游压缩后 `_INSTRUCTIONS` 既无 `iCode` 也无
      自引用句，我方替换失去落点；同事分支保留旧文案等于静默回退上游有意的 token 压缩
    - D1 登记改旧式 `C181`（非新式 `<batch>:<point>`） | **同意**：工具正则不接受点号且强制前缀
      ==目录名，升级批次目录按惯例带版本点号——新式 id 结构性不可用，前 4 个升级批次全用 `C###`；
      规范缺口已留档待另立决策记录
    - E5 对上游新测试加 helper `_isolated_skills_config()` 关闭 cwd 级 aixcoding 根 | **有保留**：
      这是 `skills-aixcoding-dirs` 批次"上游测试不因定制变红"承诺在上游侧的一处例外；备选 (b)
      让定制包读 `config_dir` 重定向状态属语义耦合、(c) 加 platform 字段属过度设计，三者中 (a)
      最小且不改变产品语义；边界补记已追加至该 design（责任人李海潮）
    - E6 `installer.py` 显式透传 `follow_redirects`/`enable_hooks` | **有保留**：修法保留了"签名
      漂移守卫"测试的有效性，但只透传不改变 `_install_client_hooks` 无条件装拦截的行为——上游
      `model_list.py` discovery 以 `enable_hooks=False` 直接调用工厂时，我方拦截是否应豁免属
      `llm-call-interception` 批次的产品策略问题，已呈报责任人，本批次不扩大范围
    - `test_c053` 改为负向锚定而非删除 | **同意**（责任人已确认）：零成本的退役回归守卫，上游若
      把自引用句加回来会变红提示重评
  - T1-T4 要点：
    - T1：复述——把 fork 基线从上游 0.35.2 升到 0.38.0，保留全部在册定制，暴露面 = 19 文件文本
      冲突 + auto-merge 带入的语义冲突；不解决手册内容同步（独立批次）。评审独立表态方向正确
    - T2：关键权衡 = "停冲突态"换"验证窗口"（代价：merge 中间态持续数小时）；"旧式 id"换"零工具
      改动"（代价：规范缺口留档）；评审重新独立评估了 E5 的三个备选，未发现更优做法
    - T3：实现深读发现 2 blocker（见下），均为方案保真问题——B9 未按 design 目标句落地、A6 误删
      上游行；修复后"上游侧新增方法/调用点逐方法比对"已作为教训留痕（verification §12.1）
    - T4：演进风险 = 升级批次的语义冲突不可由 git 预警，每次升级都须在合并结果上跑全量；
      `C181`–`C186` 均为上游 `tests/` 对既有定制的新消费面，上游再动这些测试时会再次暴露
  - 临时项与例外：无临时方案（无写死/绕行/降级）；规范缺口（§5 新 id 规则 vs 升级批次目录带点号）
    与 E5 承诺边界均已留档，分别指向 design「D1 登记口径」与 `skills-aixcoding-dirs/design.md`
    边界补记
- blocker 处置：
  - **Blocker 1** `src/chrys/service/skills/adapter.py` B9 丢 "variables"（上游 `most environment
    variables` 被写成 `most of the {app} process environment`，语义不通；测试弱子串迁就）→ **已修复**：
    恢复 `…process\nenvironment variables.`；测试改正则 `most of the AIxCoding process\s+environment
    variables\.` 锁完整子句。验证：渲染实证 `'most of the AIxCoding process\nenvironment variables.'`；
    `pytest aixcoding/tests/branding/test_branding_runtime.py -k c057` → 1 passed；
    `pytest tests/service/skills/ -n0` → **191 passed / 10 skipped**
  - **Blocker 2** `src/chrys/app/tui/widgets/chat/panel.py` `apply_transcript_order` 末尾误删上游
    `self._sync_waiting_row()`（解 A6 时误判为已重放方法体的重复行；上游 27 处调用 merge 后 26 处）
    → **已恢复**：现 28 处 = 上游 27 + 我方 `on_queue_note_changed` 1。验证：
    `pytest tests/app/tui/widgets/chat/ -n0` → **1089 passed**；A6 对接 + queue 全套 88 passed；
    全量复核 22 个冲突/E 组文件相对上游的 29 条删除行，该误删为**唯一**无依据删除
  - 修复后增量复审（同一评审 AI）：**两个 blocker 修复正确、根因留痕彻底，达到收敛**
- 未修项（次要问题，责任人拍板不修）：
  - `C181` 与 `model-queue-progress:test-double` 同文本 marker | 跨文件同文本，人工阅读易混淆 |
    不修理由：`gen_customizations` 按 (落点, 锚) 逐文件匹配不冲突，改文本会使两处语义相同的适配点
    产生无谓差异（评审 AI 自评 nit，建议可不改）
- 收尾验证（评审 AI 遗留项处置）：
  - diff 包已按修复后工作区重新生成（`fork/temp/2026-11-30-upstream-merge-v0.38.0-selfreview-diff.txt`，
    1096 行，含两处修复，零冲突标记）
  - 修复后第三轮全量 `verify.py --smart`（合并结果上，2026-12-01 07:49–08:12，23 分钟）：上游
    16 failed / 41544 passed，定制 6 failed / 1111 passed；失败集合与第二轮**逐项完全一致**
    （统一排序后 diff 为空，22 个环境类原样，零新增零消失）——评审修复未引入回归

## 2026-12-01 第 2 位独立评审（CodeBuddy / Kimi-K3.1-Pro）：不通过 → 4 blocker 已修复，待增量复审

- 轮次：**第 2 位评审 AI 第 1 轮**（评审 + 修复；增量复审待责任人启动）。该评审在第 1 位评审宣布
  收敛之后进行，发现两类第 1 位评审与三轮全量均未覆盖的运行时语义缺口——现有测试全绿不覆盖缺陷。
- 方案与实现评估（技术评审摘要）：
  - 大方向表态：**方向正确**（评审独立结论：接受上游新结构、原位重放定制钩子是合理路径；缺失的一环
    是"对上游新增参数和目标对象不只检查签名兼容，还必须检查其语义契约"——两个运行时 blocker 均
    产生于该盲区）。
  - 关键决策逐条意见：
    - merge 后重放钩子 | **同意**，但 auto-merge 后须逐个检查定制闭包绑定的对象（blocker 1 即此）
    - 停在未提交合并态验证 | **同意**，但 R2/R3 基线须随合并后 HEAD 重算（blocker 3 即此）
    - 退役 `C053` / manifest 重生成 | **同意**
    - E6 显式透传 `enable_hooks` | **方向同意、实现不完整**：该参数携带"禁用全部 hooks"的行为契约，
      不只是签名（blocker 2 即此）。**AI 此前把它留作"产品策略问题呈报"是判断错误**——上游 docstring
      已给出明确答案
    - `C186` 关闭 cwd 根 | **有保留**：HOME 根隔离此前依赖 `AttributeError` 被宽带降级吞掉（非设计
      意图），helper 应显式关闭两级根（suggestion 5，已采纳）
  - T1-T4 要点：T1 复述一致；T2 重新评估"照搬同事解法"与"rebase"仍同意放弃；T3 两个运行时 blocker
    均有独立运行时证据（探针输出）；T4 演进风险——后续升级应把"新增 target/owner 对象"和"布尔开关
    的行为契约"列为定制闭包专项核对项，只比 marker 数和签名不足以防回归。
  - 临时项与例外：无新增。
- blocker 处置（全部已修复，验证命令与结果）：
  - **Blocker 1** `construction.py` 队列 publisher 绑定旧 `session.session_id`：上游 0.38.0 新增
    `target = staged.restore_session or session`，同函数所有 session_id 用法已改 `target.session_id`，唯独
    我方 auto-merge 保留的行仍绑 `session`；TUI `event_handlers.py:2414` 按当前 chat_session_id 过滤 →
    恢复会话/`/sessions` 切换后排队提示静默丢弃 → **已修复**：绑定 `target.session_id`。新增接线契约
    测试 `test_publisher_is_bound_to_the_build_target_session`（vacuous 自证：改回 `session.session_id`
    即红）。验证：`pytest aixcoding/tests -k queue -n0` → **85 passed**；
    `pytest tests/orchestration/engine/build/ -n0` → **163 passed / 3 skipped**
  - **Blocker 2** `installer.py` `enable_hooks=False` 仍安装定制 hooks：探针实证
    `UPSTREAM enable_hooks=False -> hooks=[]` vs `WRAPPED enable_hooks=False -> aixcoding hooks
    installed=True` → **已修复**：`if not enable_hooks: return client`。新增
    `test_disabled_hooks_stay_empty_under_a_live_policy`（非空策略下断言 hooks 为空）。验证：
    `pytest aixcoding/tests/llm_call_interception/ -n0` → **148 passed**；修复后探针
    `WRAPPED enable_hooks=False -> installed=False`
  - **Blocker 3** R2/R3 基线写错：design/test-plan/plan/verification 写"以旧分叉点 `2fd777f6` 跑、须
    commit 后复跑"——**双重错误**：两工具比较 `git diff <base>` 到**工作树**（commit 与否无关）；
    base 应为合并后 merge-base `1fe4b1cd`。AI 未读 `check_r2_diff.py` docstring（明写 "the upgrade
    runbook passes the new merge-base (the post-merge fork point)"）→ **已修复**：6 处文档修正。
    实测 base `1fe4b1cd`：**R2 OK（105 上游净差文件全在授权池）/ R3 OK（102 检查 / 3 豁免）**
  - **Blocker 4** `self-review.md` "通过"缺乏证据（评审读取时第三轮结果尚未填入；且两个新运行时
    blocker 推翻"fork 交互缺口 = 0"）→ **已修复**：本文件结论改为"未收敛"；verification 追加 §13；
    requirements/test-plan 旧 strict 数字 `130/205` → `135/210`；"退出码 0" 验收口径经责任人
    2026-12-01 裁决改为选项 B（本机允许已归因环境类留档 / 最终证据 = PR 双 CI 全绿 / 任一非环境类
    失败即阻断），四处文档同步
- suggestion / nit 处置：
  - **5** `C186` HOME 根隔离依赖 `AttributeError` 降级 | **采纳**：helper 同时设 `auto_load_aixcoding_user_skills=False`；
    `skills-aixcoding-dirs/design.md` 边界补记与 `C186` 登记描述（锚缩为稳定前缀
    `AIxCoding skills: the product-owned .aixcoding roots`，退役条件随 C161）同步修正。
    验证：`pytest tests/service/skills/ aixcoding/tests/skills/ -n0` → **219 passed / 10 skipped**；
    `--strict` 135/210/23/25
  - **6a** `adapter.py:213` docstring 仍写 `project_skills_enabled` | **采纳**：AI 此前误判为"上游自身漏改"——
    实为**我方** `C163-C166` docstring 扩写段，上游原文无此行。改为 `workdir_skills_enabled`
  - **6b** design B6 "4 处替换、+11/−5" | **采纳**：实测 5 处、净差 `+6/−3`，R2 表按实测修正
- 未修项：无（评审 4 blocker + 2 suggestion 全部处置；suggestion 6 的两项均已采纳）。
- 修复引入的新 diff 交同一评审 AI（Kimi-K3.1-Pro）增量复审；评审建议顺序"修复 → 修正文档 → 重跑定向及
  全量 → 增量复审 → 再签认"——定向已全绿；**第四轮全量**（2026-12-01 08:28–08:50）：上游
  16 failed / 41544 passed，定制 6 failed / 1113 passed，失败集合与第三轮逐项一致（22 环境类原样，
  零新增），定制通过 +2 恰为本轮新增两个行为测试。增量 diff：`fork/temp/2026-12-01-upstream-merge-
  v0.38.0-kimi-fix-delta.txt`。

## 2026-12-01 第 2 位评审增量复审（Kimi-K3.1-Pro）：不通过 → 剩余 3 项处置

- 轮次：第 2 位评审 AI 第 2 轮（增量复审 + 处置；待第 3 次复审）
- 复审确认：Blocker 1/2 产品修复成立（评审独立探针 `OUTBOUND session-1 / CLIENT restored-session /
  BUS restored-session / TUI_SHOWN [(2,5)]`）；Blocker 3（R2/R3 基线）解决；suggestion 5/6 解决。
- 剩余项处置：
  - **1 队列永久测试仍为字符串断言** → **已修复**：替换为真实行为测试
    `test_restored_session_queue_events_reach_the_chat`（真实 `construction.build_agent` → 真实 publisher →
    真实 `EventBus` → 真实 `BackendEventHandler.on_queue_status` TUI 过滤 → presenter）。缺陷回放
    `assert [] == [(2, 5)]` FAILED；等价重构 passed。文件 27 passed；queue 全套 85 passed。
    AI 自查：上一轮用字符串断言是因 `build_agent` 依赖面深而选择了省力路径，违反了"测试数据实际穿过
    的边界"要求——哨兵中断法（替身捕获后抛异常，`except BaseException` 路径零依赖）可低成本构造，
    本应首轮就采用。
  - **2 验收口径自相矛盾** → `plan.md` "全量通过"事实错误已纠正；**责任人 2026-12-01 裁决选项 B**
    （本机允许已归因环境类失败留档 / 最终验收证据 = PR 双 CI 全绿 / 任一非环境类失败即阻断），
    requirements / test-plan / plan / self-review 四处已同步（requirements 为活文档不签认，验收意图由 design 签认承载）
  - **3 design 三处 R2 明细不符** → **已修正**（construction +6 / E5 +8−2 关两级 / E6 +8 含跳过 hooks），
    design.md 头部已确认 2026-12-01。
- 收敛判定：第 2 轮后未收敛；**第 3 次复审技术通过（见下节）**。

## 2026-12-01 第 2 位评审第 3 次复审（Kimi-K3.1-Pro）：技术复审通过

- 轮次：第 2 位评审 AI 第 3 轮（增量复审）。结论原文：**"技术复审通过：上一轮 3 项问题全部关闭，
  未发现新的产品代码或测试 blocker。"**
- 复审独立验证：
  - 队列行为测试真实驱动 `construction.build_agent → 捕获 on_queue_status → 真实 publisher →
    真实 EventBus → 真实 BackendEventHandler.on_queue_status → TUI presenter`；出站/恢复会话不同 ID
    （`session-1` / `restored-session`）；只替换 approval-judge 等非锚点依赖；未导入上游测试夹具；
    旧字符串断言已移除。**评审独立缺陷变异回放**：强制绑回 `session-1` → `OLD_BINDING_MUTANT_REJECTED
    AssertionError`，证明非自证式覆盖。回归 190 passed / 3 skipped
  - 验收口径四处（requirements:61-68 / test-plan:32 / plan:13-16 / self-review:116-118）已统一为选项 B
  - design 三处 R2 明细与独立实测完全一致（`6 0` / `8 2` / `8 0`）
  - 门禁：strict 135/210/23/25；导入边界 1348 OK；R2 OK；R3 102/3 OK；ruff check/format 全过；
    `git diff --check` 通过；`check_docs` OK；`--closure` 仅剩本文件草案态
- 复审提出的交付前文档问题 → **已处置**：
  - **A** "requirements 重签"表述错误（`requirements.md:3` / `DEVELOPMENT.md:108`：requirements 活文档
    不签认，验收意图由 design 签认承载）→ verification / plan / self-review 共 6 处已纠正
  - **B** design 第三次重签状态未同步 → design.md 头部为「已确认 / 2026-12-01」，plan 第 79 行已勾选并
    注明依据；**请责任人确认该头部即第三次重签**
  - 非阻塞简化：`asyncio.sleep(0.05)` 冗余（`EventBus.publish` 第 62 行逐个 `await handler`）→ 已删除，
    `asyncio` import 一并移除；27 passed，变异回放仍红
- 未修项：无。
- 收敛判定：**两位评审 AI 均已收敛**（第 1 位 1 轮；第 2 位 3 轮）。待责任人签认本文件 → `--closure`
  转绿 → PR 双 CI 全绿为最终验收证据。

## 2026-12-01 品牌化专项复盘增补（E8/E9，`C187`/`C188`）+ C057/C058 退役——定向评审已通过

- 来源：责任人提问"上游 0.35.2→0.38.0 有无新增需品牌化的点"。复盘见 verification §17.1：上游单源
  `APP_DISPLAY_NAME` 自动覆盖区间 +8 引用；硬编码 20 行逐行分类后唯一用户可见遗漏 =
  `prompt_migration.py:101` 的 `raise OSError` 消息；核查发现上游 0.36–0.38 新增测试
  `test_builtin_prompts.py:537` 精确断言该文本，须同步（与 E1–E4 同性质）。
- 裁决：责任人选 (a) 作为 PR #158 追加 commit 现在补（R2 增补 + design 重签 + 定向复审）。
- 实施：R2 先登记 → design 第四次重签（2026-12-01）→ 落码。`--strict` 137/212/23/25；R2/R3 OK；
  品牌 27 passed；上游 50 passed；新锚定 `test_c187_…` 真实触发 `OSError`，vacuous 自证通过。
- AI 自查：design 阶段的"`-G iCode` 全区间筛查"实际只做了粗筛，本处因无品牌断言覆盖而漏到复盘；
  系统性对策已留痕（verification §17.2），是否纳入 UPGRADE-RUNBOOK §3 待责任人裁决。
- 收敛判定：**待定向复审**（增量包 `fork/temp/2026-12-01-upstream-merge-v0.38.0-e8e9-delta.txt`）。
- 后记（二轮 peer review 非阻塞发现）：定向复审结论与逐项处置见 verification §17.3（已通过），本节标题
  "定向评审已通过"为补写；上行"待定向复审"为复审前时点记录，保留原文。

## 2026-12-01 PR #158 peer review 与 C057/C058 退役（记录档追加，不触发重签）

- 两位 peer reviewer（head `452fa7c1`）均 Request changes，唯一阻塞 B1 = manifest 漂移，已由 `f96823c1`
  修复；两位均确认 6 个 self-review blocker 修复成立、19 冲突文件处置正确、治理门禁通过。
- reviewer 2 发现 2：**B9 与 C053 判断标准不一致**——上游 0.38.0 两处都已无产品自引用，C053 退役而 B9
  却重新插回产品名。**成立**。责任人选 (a) 退役 C057/C058，并确立原则"退役即回退到零上游改动"。
- 落码后：三退役点零上游改动核对通过；`--strict` 135/210/23/27；品牌 27 passed（新增负向守卫，vacuous
  自证通过）；skills 191 passed；R2/R3 OK；manifest 守卫 0 reopened。
- AI 自查：B9 处置时按品牌替换惯性执行，未重新审视"上游是否仍有自引用"这一前提——与 §17.2 品牌化
  复盘发现 `prompt_migration.py` 遗漏同源：**对上游改动过的文案，须先判断前提是否仍成立，再决定替换或退役**。
- 遗留（责任人已裁决）：`extensions.py:495` 随 branding 后续批次；C5 分发身份不立项（不走 pip/PyPI）。

## 2026-12-01 验收收尾（记录档追加，不触发重签）

- 双 CI 全绿（head `d0cccb75`）：Tests #323 重跑 success（首跑 1 个计时型 flaky，留档见 verification §18）；
  Upstream CI #235 success。
- `requirements.md` 验收项全部勾验；TUI 手工冒烟：二轮 peer review 发现 1 指出 AI 曾据责任人确认勾为完成但
  无 7 步实际观察记录（AI 自查：未核对 test-plan 手工步骤粒度即勾选）→ 回退待验 → 责任人选路径 A 补观察
  （verification §18.1：6 步 ✅，第 7 步 mock 不发 queue 帧未执行，如实记录）。
- 第 5 步"F4 保持禁用"判据过期：model-config-restore 批次 `d07c5d43` 已改为下发隐藏只读 / 自定义可编辑，
  本批次三处文档沿用 catalog-sync 旧口径（AI 自查：沿用上游批次冒烟清单时未核对前序批次对同一入口的改动）；
  已修正 requirements / test-plan，责任人按修正判据观察 ✅。
- 二轮 peer review 非阻塞发现（self-review 标题"定向评审已通过"与末尾"待定向复审"矛盾）：已补后记指向
  verification §17.3。
- 遗留（不并入本 PR）：`security-prompt-guard` exit_code=5 修复草稿已就位并本机验证，待 guard 批次同事确认后
  另行提交（verification §18）。
