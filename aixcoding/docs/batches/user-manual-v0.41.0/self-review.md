# 自评审记录：0.41.0 手册更新（user-manual-v0.41.0）

<!--
签认规则（R10 · 记录档）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认一次后，后续追加评审记录不触发重签。
双 AI 规则：评审 AI 必须与主力开发 AI 不同（不同工具或不同模型），如实记录标识。
完整操作见 SELF-REVIEW-HOWTO.md。
-->

- 责任人：赵阔
- 状态：已确认
- 确认日期：2026-12-29
- 确认意见：（可选）
- 开发 AI：ZCode（Fable，主控）；逐页映射分析由同一工具的 6 个只读子代理并行完成（同源，结果经主控逐条复核引用）
- 评审 AI：CodeBuddy（DeepSeek-V4.1-Flash），独立评审 AI，与开发 AI 不同工具且不同模型

## 2026-12-29 评审结论：通过

- 轮次：1 轮（评审 AI 独立复核初审，无 blocker）
- 方案与实现评估（技术评审摘要）：
  - 大方向表态：方向对——以责任人逐条填写的变更清单为唯一批准信号（A-01~19、B-01~23 共 42 条 + 对话指示的 B-24），只叠加不覆盖，桌面定稿由基线可逐字节复现的脚本生成；符合内网手册既有管线。
  - 关键决策逐条意见：①C 类（插件与 Bundle / 配置沙箱 / 文件访问沙箱 / Shell Pre-Judge / MCP 导入）不收录——同意，插件依赖内网已删的 Python 扩展与脚本 hook，沙箱依赖内网不提供的后端，与 0.38.3 裁剪口径自洽；②安装章冻结、INST 6 条不处理——同意，符合责任人铁律；③B-24 对话指示后补记清单并 zh/en 成对落实——同意，定稿 L233、manual zh L138 / en L138 三处均验证；④不跟随表（NF）留空维持不跟随——符合"只叠加不覆盖"。
  - T1-T4 要点：T1 需求重述与官方 0.41.0 增量 63 条、内网 23 章口径对齐；T2 未发现拍脑袋值（数值/阈值均为上游原文转述）；T3 实现正确性抽查 A-01 四落点 zh/en 成对一致、index.yaml 版本注释 0.41.0、23 章集合与官方对照版差集仅为责任人批准的 C 类裁剪；T4 风险：零源码/上游文件改动，升级冲突面维持既有手工同步流程。
  - 临时项与例外：无新增例外；范围外残留（settings.md L62「全彩图片」行 tmux 字样）已登记 plan.md 挂起备忘 9，未擅动。
- blocker 处置：无 blocker。独立复核门禁全绿：audit_manual（新定稿为基准）八项通过、check_links PASS（158 内锚 0 失效 0 外链）、PDF 93 页/35 书签/PageMode=/UseOutlines/目录 23 链接、禁用词与旧版本号横扫 0 命中、check_docs OK、gen_customizations --strict OK、test_documentation 11 passed；证据见 verification.md「2026-12-29 评审 AI 独立复核」节。`verify.py --smart` custom 套件 6 failed / 19 errors 为本机环境差异（Git Bash 路径缺失、%TEMP% WinError 5），非本批次引入（零源码改动）。
- 未修项（次要问题，责任人拍板 / 待定）：
  - `aixcoding/manual/zh-Hans/guides/configuration/settings.md` L62 | 「全彩图片」行 tmux 字样（终端图片显示兼容性说明，与 B-24 无关） | 范围外残留，批次已登记待责任人确认是否处理
  - `user-manual-v0.38.2/` 四份批次文档未提交改动 | 跨批次遗留（12-23 裁决记录） | 批次明确不纳入本提交，归属责任人
  - 变更清单 B-24 处理说明留空 | 决策留痕在条目出处（责任人 2026-12-29 对话直接指示） | 非手册缺陷，责任人填写版清单禁再生成，不动

本评审为独立第二 AI 评审，与开发 AI 不同源；仍可能共盲，终裁在责任人。

## 2026-12-29 复审结论：通过（增量）

- 轮次：第 2 轮（同一评审 AI 复审增量；增量范围 = 责任人四条决定〔2026-12-29〕：`design.md` / `self-review.md` 签认、版本更新日志改 CLI 产品口径、B-25 落盘并重出定稿与两个无超链接版、清单 B-24 补标注 + 新增 B-25、内容增量两处同步）
- 增量审查（评审 AI 实测）：
  - B-25：`settings.md` zh L62「在 screen 或 Zellij 中」/ en L62「inside screen or Zellij」与清单 B-25 改后逐字一致；`tmux` 在 manual zh/en、定稿 MD、两个无超链接版、PDF 文本层（逐页 extract_text）均 0 命中
  - 重出物对账：定稿 MD 相对 `_工作底稿\backup-before-B-25（初审复核过的那版）\` 仅 1 行差异（L1933「全彩图片」行）；清单相对 `change-list.before-B-25（责任人填写版快照2）.md` 仅 B-24 处理说明 1 行改写 + B-25 块（15 行新增），无其他变动
  - 门禁复跑（新定稿基准）：`audit_manual.py` 八项通过；`check_links.py` PASS（158 内锚 0 失效 0 外链）；`check_docs.py --closure` OK（两处签认齐备后 closure 通过）；PDF 93 页 / 35 书签 / `/PageMode /UseOutlines` / 目录 p3 23 链接
  - 版本更新日志（CLI 产品口径，责任人决定）：事实核查通过——`aixcoding-cli` 为 `pyproject.toml` console script；`approval baseline` 见 `src/chrys/app/cli/approvals.py:201`；`.icode-plugin.zip` 为 `src/chrys/app/cli/plugin.py:368` 真实扩展名；`/settings safety`、`process` / `jiuwenbox` 与官方 `docs/zh-Hans/guides/configuration/sandbox.md` 一致；日志含手册 C 类未收录功能（插件与 Bundle / 沙箱 / Shell Pre-Judge / MCP 导入）属产品发布口径、经责任人授权，不构成与手册的不一致
  - 内容增量：五段齐全 + 删除节；B-24 / B-25 两处已列入
- blocker 处置：无 blocker。上一轮未修项：① settings.md L62 tmux → 已由 B-25 处置清零；② `user-manual-v0.38.2/` 四份文档 → 责任人 2026-12-29 决定不做处理；③ 清单 B-24 处理说明 → 已补填「处理」（B-25 处理说明同口径留空，决策在对话留痕，非缺陷）。
- 开发 AI 核对项确认：`design.md` 签认先于初审（11:28）——责任人 2026-12-29 对话确认为本人签认；初审摘要中「zh/en 30 文件」以实测更正（39 文件：zh 19 + en 19 + `index.yaml`）。

本评审为独立第二 AI 评审，与开发 AI 不同源；仍可能共盲，终裁在责任人。

## 2026-12-29 复审结论：通过（D+E 增量）

- 轮次：第 3 轮（同一评审 AI 复审增量；增量 = D 类 `/think` 三处 + E 类新章《快速启动 AIxCoding-CLI》与 `index.yaml`、skill 四份拷贝同步、交付物重出、清单 D/E 区块、工具脚本扩展）。评审报告由责任人转交（评审 AI 本轮未写文件），开发 AI 核对后登记。
- 评审方式：全部本机独立只读执行；未修改任何文件、未执行 git 写操作。
- 结论：**通过，无 blocker**。A–E 各项核验与门禁复跑全部通过（git 状态与越界、D 类落点/删句/代码一致性、E 类逐行一致/链接/`index.yaml`/F8 loader 实测 24 叶话题、skill 四份拷贝 sha256 一致、定稿相对备份仅 3 处 hunk、PDF 96 页 36 书签、对账 zh 21/21 en 20/20、audit / check_links 48 页 / closure / strict / 99 passed）。
- findings（2 条 suggestion，无 blocker）：
  - finding 1（suggestion）｜`models.md` zh L105/L109（en 同名段）｜新小节未像斜杠命令表那样限定“档位不少于两个的模型”；代码 `_option_entries` 对 ≤1 档模型只给关闭/开启。→ 待责任人拍板（加限定 / 维持现状留注）。
    - 处置（责任人 2026-12-29 拍板“加”）：models.md zh L105/L109、en L105/L109 已加限定，与命令表口径一致；交付物重出（与复审版 diff 恰 4 行），50 个 ID 对账一致，门禁复跑全绿；两行 diff 待评审 AI 快速复核。
  - finding 2（suggestion）｜`_工作底稿\delta-analysis-0.41.0.txt` 为崩溃留档（新增章使旧断言失败），final-diff / heading-diff 停留在 D/E 之前；**《内容增量》读数经评审 AI 独立重算正确**。→ 已修：`delta_analysis.py` 支持章集合变化并按新章归章（difflib 可能把插入点对齐到前一章末尾，已加新章区间优先）；新增 `refresh_evidence.py` 一键重出三份留档（delta 136 行 / heading-diff 32 行 / final-diff 389 行，均含 D+E）。
- 信息项（不计 finding）：产品 `/man think` 文案（`think_actions.py` MAN_THINK_BODY）仍含“档位数不超过一个时只有关闭与开启”，属 PR #202 产品代码，不在手册批次范围。
- 开发 AI 对报告的核对：finding 1 两处落点、finding 2 三份留档陈旧性均属实（见 verification.md 同名节）。
- 复审收敛：无 blocker，两轮增量复审 + 初审共 3 轮，收敛。
- finding 1 修复的快速复核（4 行 diff，责任人 2026-12-29 转交评审结论）：**通过**。至此全部 findings 闭环，评审阶段结束。
