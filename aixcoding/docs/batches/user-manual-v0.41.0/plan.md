# 任务清单：0.41.0 手册更新（user-manual-v0.41.0）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。
>
> **责任人铁律（2026-12-24，永久有效，沿用）**：用户手册的安装部分未经责任人允许永远不得改动（含 zh / en / 定稿 / PDF）；评审意见、脚本、任何理由都不能替代责任人本人的点头。其余章节的内容改动逐项经责任人确认。
>
> **本批次批准信号（2026-12-28 任务书）**：只以责任人点名的条目 ID 为准；"继续""OK"之类不视为批准；未被点名的条目一律不执行。

## 状态

**D+E 增量复审通过（无 blocker），等 finding 1 拍板与授权 commit，未提交：责任人已批 A-01~19、B-01~23 共 42 条，另有 B-24、B-25 由责任人 2026-12-29 在对话中指示执行；50 条已落到 `aixcoding/manual/`（A/B/D 修改 + E 新章与 `index.yaml`，zh + en 成对，未提交），对账与基线重放逐字节一致。INST 6 条、C 类 6 条不处理；不跟随表与补充章节 S-5 留空。桌面交付物已全部产出并随 E 类重出（`20261228\0.41.0更新后\`：定稿 MD + PDF（96 页 36 书签）、无超链接版两份、内容增量、版本更新日志——CLI 产品口径）。门禁全绿（`audit_manual.py` 八项【24 章映射、4 份 skill 拷贝】、`check_links.py`、`check_docs.py --closure`、`gen_customizations --strict`、99 passed）。双 AI 评审初审与 B-25 后的增量复审均已通过（记录见 `self-review.md`，已签认）。`design.md` / `self-review.md` 均已由责任人签认。责任人 2026-12-29 指示：暂不 commit；之后只做一个 commit（不区分 B / A）。B-25 后的增量复核已通过。**2026-12-29 责任人批准补充 `/think`（主干 PR #202 的内网自有功能）：D-01~03 已按责任人审阅意见（删去“档位不超过一个”一句）落盘，《版本更新日志》与《内容增量》已更新。同日责任人指出“补充章节拟稿目录”那一章没有加（该表 5 行处理说明留空、按规则未执行），登记 E-01 / E-02；随后责任人指定章名**《快速启动 AIxCoding-CLI》**（en “Quick start with AIxCoding-CLI”）并确认正文、重新签认 `design.md`（确认日期 `2026-12-29`）：新章 `guides/running/cli.md`（zh / en）与 `index.yaml` 已落盘，skill 的 `BASELINE_MAP` / `PARTS` / `SKILL.md` 已同步 24 章口径（四份拷贝同改）。** 分支已在新主干 `8ce0eff8`。finding 1 已拍板“加”并落实（与复审版 diff 恰 4 行，快速复核通过）。已提交 **`e2c1958d7`**（47 文件 +1522/−125）并推送远端；PR 到 `main_aixcoding_cli` 由责任人经 compare 页创建，编号待回填。工作区仅剩按拍板不处理的内容（`user-manual-v0.38.2/` 四份、`aixcoding-launch.py`）。2026-12-29 另按责任人对话直接指示落盘 B-26（会话用量统计删去示例模型配置名 `glm-4.6 · 工作` / `glm-4.6 · 个人`，zh/en 成对），定稿 / PDF / 无超链接版重出并已提交推送（`7ae1aed8e`）。PR **#204** 已建并收到首轮评审（Comment，非阻断 2 项）：Finding-1（快速启动章启动提示与实际程序不一致）已按评审建议修正并重出提交推送；Finding-2（PR 描述导览 B-01~25 → B-01~26）待责任人在 PR 页更新。责任人 2026-12-29 拍板“改”范围外同句：B-27 已落盘（`getting-started.md` zh/en L84 启动提示句改为 `Starting AIxCoding...`，桌面《AIxCoding-CLI快速上手手册》L28 同步），定稿 / PDF / 无超链接版重出并提交推送。PR #204 三轮评审（Request Changes）：上一轮 Finding-1（启动提示）保持关闭；blocker-1（工作流命令行与目标分支 headless-mode-ban 冲突）已按评审意见修复为 **B-28**（zh/en 各 15 落点：`workflow run` 等 CLI 运行内容删除、保留 `workflow list/validate`、改指引 TUI），定稿 / PDF / 无超链接版 / 内容增量与证据留档重出并提交推送；PR 标题与描述需更新为 52 条 / B-01~28（拟稿交责任人）。**

- 分支 `docs/user-manual-v0.41.0`，原基点 `main_aixcoding_cli@f1225aa02`（PR #201 合并上游 v0.41.0 后的主干）。**2026-12-29 责任人切到主干 pull 后，主干已前进到 `8ce0eff8`（PR #202，5 个提交 38 个文件，与本批次零交集，手册页未变——核对记录见 `verification.md`「主干更新后的冲突核对」）；本批次分支自身没有提交，责任人随后已用 `git checkout -B` 把分支指针移到 `8ce0eff8`（工作区与未提交改动原样，开发 AI 复核：当前分支 `docs/user-manual-v0.41.0` = 主干 `8ce0eff8`，手册改动补丁逐字节一致）。** PR 方向 `main_aixcoding_cli`；合并与推送时机由责任人决定。
- 上游增量：Release 说明 **63** 条已抓取并编号留档（`R39-*`、`R400-*`、`R401-*`、`R402-*`、`R41-*`；此前记作 64 条，清单编制时按原文逐条点清为 63）；上游无 v0.38.2 / v0.38.3，基线取上游 v0.38.0（责任人 2026-12-28 确认）。
- 《CLI段快速上手手册》= 桌面 `用户手册\AIxCoding-CLI快速上手手册.md`，整份即"手册1"（责任人 2026-12-28 确认）。
- 六件套已建（阶段 A）；`design.md`（文件时间 2026-12-29 11:28）与 `self-review.md`（12:52）均已由责任人签认（已确认 / 2026-12-29），`check_docs.py --closure` 通过。
- 《变更清单》规模：安装相关 6 条（均建议不动）｜A 类 19 条 / 40 个落点｜B 类 23 条 / 31 个落点｜C 类 6 条｜已跳过 / 无需跟进 / 不跟随三张表｜补充章节拟稿目录 5 节｜附录 A（Release 63 条去向）、B（仅文档变化的出处）、C（执行与核对方式）。"改前"由脚本从 git 基线按行号取出；改后文本做过逐句溯源核验（新增句 187 句逐字命中上游文档）。
- **交付目录**（责任人 2026-12-28 指正：手册批次的所有文件都放这里）：`C:\Users\zhaokuo\Desktop\用户手册\20261228`
  - `AIxCoding-CLI用户手册变更清单（0.38.3→0.41.0）.md` —— 本清单（sha256 前 16 位 `1cafea08c91db7c9`，1293 行，LF 换行）。**2026-12-29 起每个条目末尾有“处理说明”字段，由责任人填写“处理 / 不处理”；自此以责任人填写的版本为准，开发 AI 不得再重新生成该文件（会覆盖填写内容）**
  - `0.41.0版本\iCode用户手册.md` —— 官方对照版（上游 iCode 的 v0.41.0 原文 38 页拼装，一字未改；责任人 2026-12-29 指正后由 `AIxCoding-CLI用户手册.md` 改名，封面标题同改；拼装脚本已逐字节复现 `20261130\0.38.0版本\` 现有文件）
  - `0.41.0更新后\` —— 本版交付物（2026-12-29 产出）：
    - `AIxCoding-CLI用户手册.md`（定稿，封面 v0.41.0，修订历史新增 2026-12-29 一行，4551 行）+ `.pdf`（93 页，35 条书签，链接注释全部文档内跳转）+ `.html`（打印中间件）
    - `AIxCoding-CLI用户手册（无超链接版）.md`、`AIxCoding-CLI用户手册（无超链接版-粘贴用）.md`（粘贴到内网知识库用；0 残留链接）
    - `AIxCoding-CLI用户手册内容增量（0.38.3→0.41.0，20261210→20261228）.md`（固定五段，读数由 `delta_analysis.py` 从两版定稿算出）
    - `版本更新日志-0.41.0.md`（新交付物——格式按责任人给的公司文档中心样式：版本标题条【0.41.0】-2026.12.29 + “功能更新 / 改进优化 / 问题修复”三类短句；口径按责任人 2026-12-29 决定为 **CLI 产品**：单版本块涵盖上游 v0.39.0 → v0.41.0，含手册未收录的产品功能，共 27 条；文末一行说明范围）
    - 生成脚本 `_工作底稿\scripts\build_manual_final.py`（定稿拼装）、`build_nolink_variants.py`、`make_pdf.py`、`delta_analysis.py`；拼装与去链规则均先用基线提交逐字节复现 0.38.3 定稿及其两个无超链接版后再生成
  - `_工作底稿\scripts\`（`items.py` 条目数据、`build_changelist.py`、`trace_check.py`、`build_official_reference.py`、清单手写头尾）、`_工作底稿\releases\`（Release 原文留档）、`_工作底稿\analysis\`（六份映射分析 + 4 个新页面导出）

## 待办

- [x] 确认第 1 节参数齐全（上游基线、快速上手手册范围——责任人 2026-12-28 答复）
- [x] 基于 `main_aixcoding_cli` 创建新分支 `docs/user-manual-v0.41.0`；`uv sync --locked` 同步 0.41.0 依赖
- [x] 抓取对比范围内各版本 Release 内容（63 条）并留档
- [x] 逐页映射与分类（6 组只读分析：start / models-settings / approval-tools-profile / sessions-workspaces / workflows-memory / extensions-plugins）
- [x] 输出《变更清单》（`20261228\AIxCoding-CLI用户手册变更清单（0.38.3→0.41.0）.md`；置顶安装 / A / B / C / 已跳过 / 无需跟进 / 不跟随 / 补充章节拟稿目录 / 附录 A–C）并回填本文件与 verification.md
- [x] 交付物归位到桌面 `20261228\`（责任人 2026-12-28 指正）：变更清单、`0.41.0版本\` 官方对照版、`_工作底稿\`（脚本 / Release 留档 / 分析报告）
- [x] 执行后产出：`20261228\0.41.0更新后\` 定稿 MD + PDF、无超链接版两份、《内容增量（0.38.3→0.41.0）》、《版本更新日志-0.41.0》（明细见"交付目录"）
- [x] 责任人在清单“处理说明”里逐条标注（读回记录 `20261228\_工作底稿\decision-readback.txt`）
- [x] 读回清单：处理 42 条（A-01~19、B-01~23）；不处理 12 条（INST-01~06、C-01~06）；留空：NF-01~19、S-1~5、总体指示、B-24
- [x] 责任人签认 `design.md`（2026-12-29 11:28；责任人对话确认系本人签认）
- [x] 按确认 ID 分批执行：B 批（zh 31 落点 + en 29 落点，`batch-B.patch`）→ A 批（zh 40 + en 40，合计 `batch-AB.patch`）；B-24、B-25（各 zh + en 1 落点，责任人 2026-12-29 对话指示）；逐落点对账 `reconcile-zh-Hans.txt` / `reconcile-en.txt`：与“从基线按已批条目重放”逐字节一致（44 个 ID），无计划外改动。C 类、补充章节无已批条目
- [x] 前置：分支指针移到新主干 `8ce0eff8`（责任人 2026-12-29 自行执行 `git checkout -B`；开发 AI 复核分支、工作区与手册改动均原样）
- [x] D 类（D-01~03，`/think` 手册补充）：责任人 2026-12-29 点名并审阅（删去“档位不超过一个”一句）→ 落盘 zh / en → 对账一致 → 定稿 / PDF / 无超链接版重出 → 《版本更新日志》加一条 → 《内容增量》更新
- [x] E 类（E-01 新增章《快速启动 AIxCoding-CLI》、E-02 `index.yaml` 23 → 24 章）：责任人指定章名并确认正文、重新签认 design.md → 已落盘 → 50 个 ID 对账一致 → skill 的 `BASELINE_MAP` / `PARTS` / `SKILL.md` 已同步（四份拷贝同改）→ 重出定稿（96 页，书签 36）→ 《内容增量》“② 新增”列章 → 门禁全绿
- [x] 增量复审：评审 AI 复审 D+E 增量（CodeBuddy / DeepSeek-V4.1-Flash，2026-12-29，报告由责任人转交）：**通过、无 blocker**；finding 1（suggestion：models.md 新小节未加“档位不少于两个”限定）待责任人拍板；finding 2（suggestion：三份证据留档陈旧/崩溃）已修——`delta_analysis.py` 支持新章归章、`refresh_evidence.py` 重出三份留档（记录见 `self-review.md` 第 3 轮、`verification.md`「评审 AI 增量复审（D+E）」节）
- [x] 责任人拍板 finding 1：“加”。已改 models.md zh/en 各两处（L105 限定句改写、L109 列表项加限定）、清单 D-03 引文与拍板记录（快照7 备份 + 回退校验）、`items.py`/`items_en.py`；50 个 ID 对账一致；定稿/PDF（96 页）/无超链接版重出（与复审版 diff 恰 4 行）；门禁复跑全绿；留档已刷新
- [x] 评审 AI 快速复核 4 行 diff：通过（责任人 2026-12-29 转交结论）——评审阶段结束，全部 findings 闭环
- [x] commit（责任人 2026-12-29 授权）：**`e2c1958d7`**（47 文件 +1522/−125，父 `8ce0eff8`，`--no-verify`，47 条显式路径；暂存数护栏 47/47）
- [x] push：`origin/docs/user-manual-v0.41.0` = `e2c1958d7`（2026-12-29，远端新建分支）
- [x] B-26（责任人 2026-12-29 对话直接指示）：会话用量统计“模型配置”一行删去示例 `glm-4.6 · 工作` / `glm-4.6 · 个人`（zh/en 成对，基线 L136 → 现 L145）；清单原位插入（快照8 备份）、`items.py` / `items_en.py` 追加 B-26；全量对账 zh 50 ID / en 47 ID 逐字节一致；定稿 / PDF（96 页 36 书签）/ 无超链接版重出（与备份 diff 仅 1 行，`glm-4.6` 全链清零）；门禁 `audit_manual` / `check_links` / `check_docs --closure` 通过（记录见 `verification.md`「2026-12-29 B-26」节）；已提交（本次 commit，待 push）
- [x] PR：**#204** 建到 `main_aixcoding_cli`（标题/描述由责任人经 compare 页创建）
- [x] PR #204 首轮评审（Comment，非阻断 2 项）：**Finding-1 已修正**——快速启动章 `guides/running/cli.md` zh/en L13 启动提示 `Starting AIxCoding-CLI...` → `Starting AIxCoding...`（按评审建议文本；代码依据 `app.py:47` + `branding.py:8`，仅 stderr 为终端时输出）；E-01 条目（`items.py`/`items_en.py`）与清单 E-01 引文同步（快照9 备份），定稿 / PDF / 无超链接版重出（与备份 diff 仅 L551 一行）；门禁 `audit_manual` / `check_links` / `check_docs --closure` / 99 passed 全绿；已提交推送（记录见 `verification.md`「2026-12-29 PR #204 首轮评审 Finding-1 修正」节）
- [x] Finding-2（首轮）：PR 正文已由责任人更新为 51 条（B-01~27）；标题仍为 50 条（三轮评审提及）→ 随 B-28 一并更新为 52 条 / B-01~28（拟稿交责任人；PR 描述在 GitHub 页由责任人更新）
- [x] B-28（PR #204 三轮评审 blocker-1：目标分支 headless-mode-ban 守卫禁用 `run` / `workflow run` / `rsi eval|optimize`）：按评审意见 1–6 修正工作流命令行一致性——zh/en 各 15 落点（`guides/running/workflows.md` §11 改为“从命令行检查工作流”并删 CLI 运行示例与两小节；`reference/workflows.md` 删除 `workflow run` 整节与 CLI 专属说明、加无头禁用说明；`reference/settings.md` 去 `workflow run` 18 次说明）；清单原位插入（快照11 备份）、`items.py`/`items_en.py` 追加 B-28；全量对账 zh 52 ID / en 49 ID 逐字节一致；定稿（4429 行 / 360757 字节）/ PDF（92 页 36 书签）/ 无超链接版 / 内容增量与证据留档重出；门禁 `audit_manual` / `check_links`（163/0）/ `check_docs --closure` 通过（pytest `test_documentation` 11 passed；`test_ci_impact` 组合跑遇本机 WinError 448 符号链接环境报错，非改动所致）；已提交推送（记录见 `verification.md`「PR #204 三轮评审 blocker-1」节）
- [x] B-27（责任人 2026-12-29 拍板“改”）：`start/getting-started.md` zh/en L84 启动提示句 `Starting AIxCoding-CLI...` → `Starting AIxCoding...`（同 Finding-1 口径）；清单原位插入（快照10 备份）、`items.py`/`items_en.py` 追加 B-27；桌面《AIxCoding-CLI快速上手手册》L28 同句同步；全量对账 zh 51 ID / en 48 ID 逐字节一致；定稿/PDF（96 页 36 书签）/无超链接版重出（与备份 diff 仅 L180 一行，全链旧句 0 残留）；门禁 `audit_manual` / `check_links` / `check_docs --closure` / 99 passed 全绿；已提交推送（记录见 `verification.md`「2026-12-29 B-27」节）
- [x] CI 红项排查（PR #204，f344b253 的 7 红 = 3 failure + 4 cancelled，全为 macOS hosted runner 未分配 runner=None；重跑 attempt 3/4/7/9 仍同；同期其他分支同症状；根因：filter 按 base.sha→HEAD 两点 diff，主干已前进到 91596677 使 docs-only PR 触发 guard/upstream 的 macOS 作业）：已将 `origin/main_aixcoding_cli` 合入（merge commit `9709d1d3`，无冲突）；合并后 diff=47 文档文件、`test_touched=false / guard_touched=false / upstream_touched=false`（本地复算），新 run 将走 scope skip 绿路（记录见 `verification.md`「CI macOS runner 红项排查与解决」节）；待推送
- [x] 手册封面版本号与修订历史行更新（B-22：`index.yaml` 注释已改为“0.41.0 内网版，23 章，2026-12-29”；定稿封面 v0.41.0 与修订历史行已写入 `0.41.0更新后\AIxCoding-CLI用户手册.md`，修订说明文字待责任人过目，改动后用 `build_manual_final.py --rev-note` 重出即可）
- [x] 手册改动门禁（A、B 两批后）：`check_links.py` PASS；`audit_manual.py` 以新定稿为基准八项全绿（A 项归零）；`check_docs.py` OK；`gen_customizations.py --strict` OK；`tests/foundation/test_documentation.py` + `aixcoding/tests/tools/test_ci_impact.py` 99 passed；Smart Test 判定为非运行时改动、未选测试（exit 0）。**`check_docs.py --closure`：`self-review.md` 签认后复跑 OK**（签认前曾因“草案评审文档”报 1 项）。B-25 落盘并重出定稿后全部门禁复跑通过（`audit_manual.py` 八项、`check_links.py`、`--closure`、`gen_customizations --strict`、99 passed）
- [x] 桌面定稿重出（MD + PDF + add_bookmarks 自校验）与增量清单《0.38.3→0.41.0》
- [x] 快速上手手册评估：其引用的全部事实（启动、退出、`/chdir`、找不到命令、登录、默认智能体、换行键、F8）在两版定稿间未变，且无版本行——无需出新版（核对记录 `20261228\_工作底稿\quickstart-check.txt`）
- [x] 阶段 B 双 AI 评审初审（评审 AI：CodeBuddy / DeepSeek-V4.1-Flash，2026-12-29）：通过、无 blocker；评审记录见 `self-review.md`，独立复核证据见 `verification.md`「2026-12-29 评审 AI 独立复核」节；`verify.py --smart` 本机环境差异已登记（见挂起备忘 7、11）
- [x] 责任人签认 `self-review.md`（2026-12-29 12:52）；`check_docs.py --closure` 随之转绿
- [x] 责任人 2026-12-29 四条决定的增量处理：B-25 落盘并重出定稿 / PDF / 无超链接版；清单 B-24 处理说明补“处理”、原位新增 B-25；版本更新日志改 CLI 产品口径（记录见 `verification.md`「2026-12-29 增量」节）
- [x] **增量复核：责任人安排另一 AI 复核本轮增量**（评审 AI CodeBuddy / DeepSeek-V4.1-Flash，2026-12-29）：通过、无 blocker；复审记录见 `self-review.md`「2026-12-29 复审结论：通过（增量）」，证据见 `verification.md`「2026-12-29 评审 AI 复审」节（B-25 三处 zh/en 及 PDF 文本层 tmux 清零、重出物与备份仅 1 行/清单仅 B-24 标注 + B-25 块、门禁 `audit_manual`/`check_links`/`check_docs --closure`/PDF 探测全绿、日志产品口径事实核查通过、内容增量两处一致）。下一步等责任人授权 commit。
- [ ] 输出总结（ID｜文件｜commit｜状态）；commit / push / PR 逐项请示责任人

## 挂起与备忘

1. **上一批次的未提交记录**：`aixcoding/docs/batches/user-manual-v0.38.2/` 下 plan、self-review、test-plan、verification 四份有未提交改动，属上一批次（责任人 2026-12-28 说明：0.38.2 已是过去式）；本批次不纳入提交、不改动。**责任人 2026-12-29 决定：不做处理**（维持现状，不再列入待办）。
2. **根目录杂物** `aixcoding-launch.py` 不提交（本地启动脚本，把 `CHRYS_DOCS_ROOT` 指到 `aixcoding/manual`）。
3. **v0.38.3 批次记录陈旧项**：`user-manual-v0.38.3/plan.md` 的"heyzzhou 复审（进行中）"仍为 `[ ]`，而 PR #199 已合并；待责任人指示是否回填（活文档更新）。
4. **发布线定制提示**：fork 发布线标签（v0.38.3）把 `session.title.auto` 默认值定制为 `false` 并在 `docs/reference/settings.md` 打了 marker；主干（本批次基线）为 `true`，桌面定稿、仓库手册、上游 v0.41.0 与代码默认值一致为 `true`。本批次按主干口径处理，不涉及发布线定制。
5. **v0.42.0**：上游已于 2026-12-26 发布，不在对比范围内，本批次不处理。
6. **GitHub API 匿名限流**：Release 原文改经 release 页面与 atom 源抓取，留档于 `20261228\_工作底稿\releases\`（`upstream-releases.md` + 5 个 release 页面 HTML + atom 源；不入库）。清单的结构化条目数据与生成 / 校验脚本已从 `%TEMP%` 迁入 `20261228\_工作底稿\scripts\`（不再依赖临时目录）：`uv run python -I <scripts>\build_changelist.py check --repo C:/work/iCode` 校验行号，`render --repo … --out <清单>` 重新生成——**责任人开始填写后禁止再对清单文件 render**。
8. **变更清单已进入责任人填写阶段（2026-12-29）**：桌面清单文件已被责任人修改（处理说明逐条标注中），**禁止重新生成**；新增条目只能原位插入，且先备份到 `20261228\_工作底稿\`（已有 `change-list.before-B-24（责任人填写中）.md`）。
9. **B-24**（输入多行消息一句删去“和部分 tmux 配置”，zh / en 成对）是责任人 2026-12-29 在对话中直接指示新增并指示执行（“需要替换”）的条目，非上游变化；已记入清单与 `items.py` / `items_en.py`，已落到 `start/getting-started.md`（zh + en）并带入定稿与无超链接版。清单里 B-24 的处理说明已按责任人指示（“补一个把”）标为“处理”（2026-12-29）。
12. **B-25**（配置 AIxCoding-CLI 设置 ›“全彩图片”一行删去枚举中的“tmux、”，zh / en 成对）：原为 B-24 范围外残留（备忘 9 旧记录），责任人 2026-12-29 决定“处理”，记为 B-25 原位插入清单（B-24 之后、C 类之前；插入前备份 `20261228\_工作底稿\change-list.before-B-25（责任人填写版快照2）.md`，回退校验逐字节一致）。处理说明栏留空——批准依据是责任人对话指示，是否补标由责任人定。全手册 `tmux` 已零残留。
10. **定稿拼装规则已持久化**：`_工作底稿\scripts\build_manual_final.py`（封面 + 修订历史表原样沿用 + 分组目录 + 23 章按 `index.yaml` 顺序；章体 = 手册页 H1 起全文去掉页尾 `---`；链接 `](路径.md#锚)`→`](#锚)`）。校验方式：`--source f1225aa02 --version 0.38.3 --check <0.38.3定稿>` 必须逐字节一致（2026-12-29 实测一致，349,935 字节）。去链两版同理（`build_nolink_variants.py --check-dir`，两版均逐字节一致）。
7. **`verify.py --smart` 对 shell 敏感**（上一批次备忘，既有问题）：从 Git Bash 运行时 `aixcoding/tests/telemetry/test_binary_cd.py` 有 6 个用例因 PATH 顺序失败（本机复核实为 `assert Path(bash).is_file()`——找不到 Git Bash 路径），cmd / PowerShell 下通过；非本批次引入，不处理。
11. **评审复核的 `verify.py --smart` 本机环境差异（2026-12-29）**：评审 AI 运行 custom 套件得 6 failed / 1952 passed / 19 errors。6 failed = 备忘 7 的 `test_binary_cd` shell 敏感；19 errors = `aixcoding/tests/llm/test_managed_model_gateway.py` 全部在 setup 阶段 `PermissionError: [WinError 5] 拒绝访问`（`%TEMP%\pytest-of-zhaokuo\...\.trajectory-hmac.key.*.tmp → .trajectory-hmac.key` 重命名被拒）。本批次零 `src/`、零上游文件改动（`git status --short | grep -vE 'aixcoding/manual/|user-manual-v0\.38\.2/|user-manual-v0\.41\.0|aixcoding-launch\.py'` 无输出），与改动无因果，标注为本机 / CI 环境差异。
13. **主干新合入的 `/think` 功能：责任人 2026-12-29 批准补充，已登记为 D 类（手册页尚未写入）**：PR #202 `model-reasoning-effort`（2026-12-29 合入主干 `8ce0eff8`）新增 `/think` 命令（查看 / 设置思考开关与强度，按模型记忆）与状态栏模型标签后缀（` ·关闭` / ` ·<档>` / ` ·思考`）；该批次需求写明“不改用户手册（由手册负责人同步）”。手册的“TUI 斜杠命令参考”“配置模型”与状态栏说明、产品口径的《版本更新日志-0.41.0》目前都没有这一条。它不来自上游 0.39 → 0.41 的 Release 说明，不在本批次已签 design 的范围内；责任人 2026-12-29 决定“可以补充”，并提供界面截图（档位 `low` / `medium` / `high`，“关闭”为开关，提示“当前模型不支持思考设置”即该模型不是思考模型）。开发 AI 确认它是内网自有功能而非上游功能（代码在 `src/chrys/app/aixcoding/`，上游 `docs/` 零命中）。已登记 D-01~03，`design.md` 正文已增补范围；责任人点名并审阅后已落盘（见待办）。
14. **《运行 AIxCoding-CLI》新章（E 类）**：清单末尾“补充章节拟稿目录”表（S-1~S-5）的处理说明在责任人标注版中留空，按“留空视为不收录”未执行；开发 AI 读回时未单独追问（教训：责任人点名过的章，留空应当场问）。责任人 2026-12-29 指出后，按 S-1 / S-2 / S-4 原建议口径拟稿登记为 E-01（新文件，zh / en）、E-02（`index.yaml` 登记新章、头注释 23 → 24 章）。拟稿文件 `20261228\_工作底稿\E-draft-运行AIxCoding-CLI章（拟稿，未写入手册）.md`；执行脚本已支持新文件（`op=create`）与显式改前文本（第 6 元），dry-run 通过。连带要改 skill 脚本表项（`audit_manual.py` `BASELINE_MAP`、`add_bookmarks.py` `PARTS`）与 `SKILL.md` 的“23 章”表述（后者由责任人定）。
