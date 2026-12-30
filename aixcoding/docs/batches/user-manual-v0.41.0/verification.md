# 验证记录：0.41.0 手册更新（user-manual-v0.41.0）

> 活文档（不签认）。交付证据（R7）：实际执行的命令与输出摘要。每次验证追加一节，**不删旧记录**；真实性由双 AI 自审与评审抽查保障。

## 2026-12-28 准备阶段：分支、环境与上游增量抓取

### 1. 分支与基线

命令：

```
git fetch origin main_aixcoding_cli:main_aixcoding_cli
git switch -c docs/user-manual-v0.41.0 --no-track main_aixcoding_cli
git for-each-ref --format='%(refname:short)  %(objectname:short)' refs/heads/docs/user-manual-v0.41.0 refs/heads/main_aixcoding_cli refs/remotes/origin/main_aixcoding_cli
git diff --stat 35efb0f8 HEAD -- aixcoding/manual/
```

结果：本地主干快进 `023d5b6b6..f1225aa02`（纯快进，0 个本地独有提交）；新分支从更新后的主干切出，三个引用均为 `f1225aa02`（"Merge pull request #201 from ypzyfl/main_aixcoding_cli_upgrade_0.41.0"）；`pyproject.toml` 版本 `0.41.0`；`aixcoding/manual/` 在 PR #199 分支头（`35efb0f8`）与 HEAD 之间零差异，即当前手册 = 0.38.3 定稿。工作区原有 4 个 v0.38.2 批次记录文件的未提交改动与未跟踪的 `aixcoding-launch.py` 原样保留、未纳入本分支。

### 2. 依赖环境

命令：

```
uv sync --locked
git status --short | grep -v "user-manual-v0.38.2\|aixcoding-launch.py"
```

结果：退出码 0（依赖切到 0.41.0 锁定集）；`--locked` 保证 `uv.lock` 未改写；无新增的已跟踪文件改动。

### 3. 上游 Release 清单与基线核实

命令：

```
curl -s "https://api.github.com/repos/openJiuwen-ai/iCode/releases?per_page=40" | grep -E '"(tag_name|published_at)"'
git tag --list 'v0.38*' 'v0.39*' 'v0.4*'
git diff --stat v0.38.2 v0.38.3 -- docs/
git diff --stat v0.38.0 v0.38.3 -- docs/
```

结果：上游发布序列 v0.38.0（2026-11-30）→ v0.39.0（12-07）→ v0.40.0（12-16）→ v0.40.1（12-17）→ v0.40.2（12-17）→ v0.41.0（12-21）→ v0.42.0（12-26）；**上游没有 v0.38.2 / v0.38.3**（这两个号是本产品发布线与手册的版本号），因此上游增量按 v0.38.0 → v0.41.0 计（责任人 2026-12-28 确认）。fork 标签 v0.38.2 与 v0.38.3 之间 `docs/` 零差异；v0.38.0 与 v0.38.3 之间 `docs/` 差 2 个文件（发布线对 `session.title.auto` 默认值 `true`→`false` 的定制，带 `AIxCoding session titles` marker），不在本批次基线内。

### 4. 官方文档镜像核实（抽样 sha256）

命令：

```
curl -s "https://raw.githubusercontent.com/openJiuwen-ai/iCode/<tag>/<path>" | sha256sum
git show <ref>:<path> | sha256sum
```

结果：v0.38.0 端 `docs/index.yaml`、`zh-Hans/start/getting-started.md`、`zh-Hans/reference/settings.md`、`en/guides/daily-use/sessions.md` 与 fork 标签 v0.38.0 **全部一致**；v0.41.0 端同 4 个文件与 HEAD **全部一致**（`zh-Hans/reference/settings.md` 首次抓取返回空、复核后一致）。结论：工作区 `docs/` 可作为上游 v0.41.0 官方原文的只读来源。

### 5. 官方文档差异规模

命令：

```
git diff --stat v0.38.3 HEAD -- docs/
git diff --name-status v0.38.3 HEAD -- docs/
git diff v0.38.3 HEAD -- docs/index.yaml
```

结果：`docs/` 共 77 个文件变化（+6661 / −7352）；`docs/index.yaml` 新增 4 个页面：`guides/configuration/prejudge.md`、`guides/configuration/file-sandbox.md`、`guides/configuration/sandbox.md`（"配置"分组）、`guides/extensions/plugins.md`（"扩展"分组）；内网版 23 章对应的 21 个上游页面全部有修改。

### 6. Release 原文抓取

命令：

```
curl -s "https://api.github.com/repos/openJiuwen-ai/iCode/releases/tags/<tag>"
curl -s -L -o releases.atom "https://github.com/openJiuwen-ai/iCode/releases.atom"
curl -s -L -o <tag>.html "https://github.com/openJiuwen-ai/iCode/releases/tag/<tag>"
```

结果：匿名 API 返回 `HTTPError 403: rate limit exceeded`（共享出口 IP 配额耗尽）；改经 release 页面逐份读取（webReader）并用 atom 源与 5 个 release 页面 HTML 留档核对，得到 v0.39.0 12 条、v0.40.0 20 条、v0.40.1 13 条、v0.40.2 5 条、v0.41.0 14 条，合计 **64 条**，逐条编号后留档（`%TEMP%\manual-v0.41.0\upstream-releases.md`，`__粗体__` 转为标准 Markdown 粗体，文字未改）。

## 2026-12-28 阶段 A：六件套建立后的门禁

命令：

```
uv run python aixcoding/tools/check_docs.py --closure
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：

```
check_docs:
  ERROR aixcoding/docs/batches/user-manual-v0.41.0/design.md: draft decision/review document is forbidden by closure
  ERROR aixcoding/docs/batches/user-manual-v0.41.0/self-review.md: draft decision/review document is forbidden by closure
check_docs: FAILED with 2 error(s)
check_docs: scanned 43 ADR(s), 70 design(s), 69 self-review(s) under aixcoding/docs
exit=1
gen_customizations: check OK — 183 registration row(s) / 270 marker(s) across 32 design(s), 31 retired id(s), 0 warning(s)
exit=0
```

结论：`--closure` 仅报本批次两份签认栏留白的草案（阶段 A 预期状态；责任人签认 `design.md`、评审完成后签认 `self-review.md` 即消除），其余 69 个批次无错误；定制清单严格检查全绿，开工前基线未被污染（本批次零上游接触，不新增登记行）。

## 2026-12-28 阶段 A：《变更清单》输出

### 1. Release 条数更正

前文"Release 原文抓取"一节把 v0.40.1 记为 13 条、合计 64 条，有误。按留档原文逐条点清：

```
grep -c "^- \*\*R" %TEMP%\manual-v0.41.0\upstream-releases.md   →  63
```

v0.39.0 12 条、v0.40.0 20 条、v0.40.1 **12** 条（I1、M1–M3、A1–A3、IF1–IF5）、v0.40.2 5 条、v0.41.0 14 条，合计 **63 条**。`change-list.md` 附录 A 的去向表为 63 行，与之一致。

### 2. 清单生成方式（改前文本不手抄）

条目先写成结构化数据（`%TEMP%\manual-v0.41.0\analysis\items.py`：文件 + 基线行号 + 操作 + 改后文本），渲染脚本 `gen_changelist.py` 用 `git show HEAD:aixcoding/manual/zh-Hans/<file>` 取基线行，"改前"逐字来自 git 基线。行号校验（`check` 模式，打印每个落点的改前行及其上下相邻行）70 处全部落在预期句子上；校验中发现并修正了 3 处：`index.yaml` 版本注释行号（8 → 10）、同一行双操作的顺序依赖（合并为一次替换）、B-21 覆盖了我方原措辞（改为保留原句追加）。

### 3. 改后文本溯源核验

`trace_check.py` 把每个落点的改后文本按句切开，归一化（去标点 / 空白、品牌词与"词元 / token"归一）后在 上游 v0.41.0 `docs/zh-Hans/` 全文中做子串匹配：

```
found=187 missed=149
```

未命中的 149 句逐条复核，全部属于：①我方 0.38.3 保留原句（上游已改写但我方不动）；②链接语法与标题；③编者括注；④依据 Release 原文的句子（A-03 的四句，出处 R39-N1 / R400-C3）。复核中按上游原文修正了 2 处措辞（A-02"系统会弹窗二次确认"、A-07"词元数"）与 1 处出处行号（A-16 `$` 句在上游 agents.md L93）。

### 4. 清单结构自检

脚本检查（对拼装后的 `change-list.md`）：章节顺序 0 → ⚠️安装 → A → B → C → 已跳过 → 无需跟进 → 不跟随 → 补充章节 → 附录 A/B C；INST 6 / A 19 / B 23 / C 6，ID 无重复；附录 A 63 行，Release ID 无缺、无多、无重复；条目引用的 Release ID 与附录引用的 A/B ID 全部存在；改后文本无品牌禁用词（唯一命中为配置键名 `tools.result.ceiling_tokens`）。拟稿引用的页内 / 跨页锚点（`#5-记住审批`、`#管理已记住的审批`、顺延后的 `#7-了解自动放行与安全保护`、`#开启自动学习`、`sessions.md#8-查找会话-id-和会话保存位置`）逐一在我方手册标题中核实存在。

### 5. 手册文件未改动

```
git diff --stat HEAD -- aixcoding/manual/        → （空）
```

### 6. 门禁（含新增的 change-list.md）

输出留档 `gate-output-change-list.txt`：`check_docs.py` 默认模式 OK（exit=0）；`--closure` 仍只报本批次两份未签署草案（exit=1，预期）；`gen_customizations.py --strict` OK（183 行 / 270 标记 / 0 警告，exit=0）。新文件未引入新错误。

## 2026-12-28 阶段 A：交付物归位到桌面交付目录

责任人指正（2026-12-28）：手册批次的所有文件——变更清单、官方对照版、定稿 MD / PDF、内容增量——都放在 `C:\Users\zhaokuo\Desktop\用户手册\<日期>\` 下（与 `manual-version-update` SKILL "输入与路径约定"一致：按日期建文件夹，内含 `<新版本>版本\`、`<新版本>更新后\`）。此前清单只写进了仓库批次目录，属放错位置。

### 1. 交付目录布局（`C:\Users\zhaokuo\Desktop\用户手册\20261228\`）

```
AIxCoding-CLI用户手册变更清单（0.38.3→0.41.0）.md   变更清单（已生成）
0.41.0版本\AIxCoding-CLI用户手册.md                  官方对照版（已生成）
0.41.0更新后\                                        空；执行后放定稿 MD + PDF + 内容增量
_工作底稿\scripts\  releases\  analysis\             条目数据与脚本 / Release 原文留档 / 六份映射分析
```

### 2. 官方对照版：拼装脚本先验证后使用

按 `docs/index.yaml` 声明顺序把各页原文一字不改地拼成单文件，页间以 `---` 分隔，封面沿用 `20261130\0.38.0版本\` 的写法。先用脚本从 git 标签 `v0.38.0` 重拼并与该现有文件比对：

```
uv run python -I <scripts>\build_official_reference.py --repo C:/work/iCode --ref v0.38.0 --version 0.38.0 --date 2026年11月30日 --check <…>\20261130\0.38.0版本\AIxCoding-CLI用户手册.md
CHECK OK: byte-identical to …\20261130\0.38.0版本\AIxCoding-CLI用户手册.md (34 pages, 319485 chars)
```

再生成 0.41.0（来源：仓库工作树 `docs/`。本地无 `v0.41.0` 标签，拉取属 git 写操作未执行；`docs/` 与上游 v0.41.0 发布页抽样 sha256 一致见前文"官方文档镜像核实"，且 `grep -rln "AIxCoding\|aixcoding" docs/` 为空，即无本 fork 改动）：

```
uv run python -I <scripts>\build_official_reference.py --repo C:/work/iCode --worktree --version 0.41.0 --date 2026年12月28日 --out <…>\20261228\0.41.0版本\AIxCoding-CLI用户手册.md
wrote … (38 pages, 278713 chars, 7987 lines)
```

38 页 = 0.38.0 的 34 页 + 4 个新页面（结构化 Shell Pre-Judge、文件访问沙箱、配置沙箱、插件与 Bundle，即 C 类四页）。

### 3. 变更清单迁移

- 生成脚本改为不依赖临时目录的单入口 `build_changelist.py`（`check` 校验行号，`render` 出清单；手写头尾与 `items.py` 同目录），`check` 结果 `items=42 locs=71 A=19 B=23`。
- 输出：`20261228\AIxCoding-CLI用户手册变更清单（0.38.3→0.41.0）.md`，1236 行，sha256 前 16 位 `66a0fd76bdfc1a26`，LF 换行（旧仓库副本含 953 个 CR，为 `write_text` 在 Windows 上的换行转换所致）。
- 与迁移前仓库副本比对（CR 归一化后 `diff`）：仅 4 处不同，均为本次刻意改动——首页交付目录说明、§0 新增"官方原文对照件"一条、附录 C 第 2 条（脚本路径）与第 6 条（定稿 / 增量的落点）。条目内容零变化。
- 迁移后复跑：`trace_check.py --repo C:/work/iCode` → `found=188 missed=152`（较此前 +3，为后补的 B-23）；结构自检（`_工作底稿\changelist-selfcheck.txt`）：12 个章节顺序正确、INST 6 / A 19 / B 23 / C 6 无重复、附录 A 63 行无重复、附录引用无悬空、改后文本无品牌禁用词。
- 仓库批次目录中的暂存副本 `change-list.md` 已删除（未跟踪文件，内容完整迁移）；`requirements.md` / `plan.md` / `test-plan.md` 中指向旧路径的引用已改为桌面路径。

### 4. 手册文件仍未改动

`git status --short aixcoding/` 只剩上一批次的 4 个旧改动与本批次目录（未跟踪）；`git diff --stat HEAD -- aixcoding/manual/` 为空。

### 5. 更正（2026-12-29）：官方对照件改名

责任人指正：对照件是上游 iCode 的官方文档，不是我们的手册，不应以 `AIxCoding-CLI用户手册.md` 命名（该名称此前的来源是照搬 `20261130\0.38.0版本\` 旧对照件的命名）。处理：

- `build_official_reference.py` 增加封面产品名参数 `--brand`（默认 `iCode`）；复现旧文件时传 `--brand "AIxCoding-CLI"`，重跑 `--check` 仍为 `CHECK OK: byte-identical … (34 pages, 319485 chars)`。
- 重新生成为 `20261228\0.41.0版本\iCode用户手册.md`（38 页，278705 字符，7987 行）；与错名文件 `diff` 仅封面两行不同（标题、生成日期 12-28 → 12-29），正文一致。错名文件已删除。
- 变更清单 §0"官方原文对照件"一条随改并重新生成：1236 行不变，sha256 前 16 位 `66a0fd76bdfc1a26` → `36362062e31b6b12`，条目内容不变；`plan.md` 的记录同步。

### 6. 变更清单增加“处理说明”字段（2026-12-29，责任人要求）

责任人在清单里逐条写“处理 / 不处理”作为点名方式。改动：生成脚本 `build_changelist.py` 在每个 A / B 条目末尾输出字段行并去掉原“状态：待确认”行；手写头部为安装相关 6 条加字段，尾部为 C 类 6 条加字段，“不跟随”表（19 行）与“补充章节拟稿目录”表（5 行）各加“处理说明（填写）”列；§0 的确认规则改为按字段填写，并在 §0 末尾留“总体指示”一行。重新生成前先核对桌面文件校验值未变（`36362062e31b6b12`，责任人尚未填写）。

核验：54 个条目（INST 6 / A 19 / B 23 / C 6）各恰好一个字段且位于条目末尾；两张表列数整齐（4 列 / 5 列；首次生成时表头漏了竖线、C-01 字段位置偏前，均已修正后重出）；旧“状态”行为 0；附录 A 仍为 63 行。输出 1293 行，sha256 前 16 位 `1cafea08c91db7c9`。自此以责任人填写的版本为准，不再重新生成。

### 7. 新增条目 B-24（2026-12-29，责任人对话指示）

责任人在对话中给出一句修改（`start/getting-started.md` L138 删去“和部分 tmux 配置”），记录为 B-24（非上游变化，我方口径；上游 v0.41.0 同类句子仍含“部分 tmux 配置”）。因桌面清单已由责任人修改（校验值 `8df33e033937e48f` ≠ 生成值 `1cafea08c91db7c9`，已含 52 处标注），未重新生成：先把责任人文件备份为 `20261228\_工作底稿\change-list.before-B-24（责任人填写中）.md`，再从临时渲染结果取出 B-24 整块（16 行）原位插入 B-23 之后、C 类标题之前；回读校验“去掉插入块后与原文件逐字节一致”通过。`items.py` 同步加入 B-24（zh 落点 L138；en 成对删去 “and some tmux setups”）。手册文件未改动，B-24 待责任人标记后执行。

## 2026-12-29 执行：按责任人标注落盘 A-01~19、B-01~23

### 1. 审批读回

清单文件（责任人 2026-12-29 10:22 保存，sha256 前 16 位 `eb409c8085c6513a`，快照 `_工作底稿\change-list.approved-20261229（责任人填写版快照）.md`）逐条读回（`decision-readback.txt`）：**处理 42 条**（A-01~19、B-01~23；B-01 高亮未带红点，仍为单一“处理”高亮）；**不处理 12 条**（INST-01~06、C-01~06）；**留空**：不跟随 NF-01~19、补充章节 S-1~5、总体指示、B-24。无“两个都标”或无法判定的条目。B-24 系责任人对话中提及但文件未标注，按“留空不执行”处理。

### 2. 落盘方式与结果

执行脚本 `_工作底稿\scripts\apply_items.py`：改前文本取自基线提交 `f1225aa02` 的行 a..b，须在当前文件中“整行恰好出现一次”才替换；任何一处对不上即整批中止、不写文件。落盘前 dry-run：zh 42 条 71 落点、en 40 条 69 落点（B-04 en 原文已是目标表述、B-22 的 `index.yaml` 两语言共用），0 错误。

| 批 | zh | en | 文件数 | 留档 |
| --- | --- | --- | --- | --- |
| B（B-01~23） | 23 条 31 落点 | 21 条 29 落点 | 33（含 `index.yaml`） | `batch-B.patch` |
| A（A-01~19） | 19 条 40 落点 | 19 条 40 落点 | 累计 39 | `batch-AB.patch` |

`git diff --shortstat HEAD -- aixcoding/manual/`：39 files changed, 387 insertions(+), 121 deletions(-)。

### 3. 对账（每处改动对应已确认 ID）

`verify_items.py` 从基线提交按已批条目重放每个文件的完整内容，与工作区实际文件比对（换行符归一化）：zh 20/20、en 19/19 逐字节一致；本语言下无“无法由已批条目解释的改动文件”。逐文件对应的 ID 见 `reconcile-zh-Hans.txt` / `reconcile-en.txt`。

### 4. 落盘过程中发现并修正的问题（均在门禁阶段、定稿重出之前）

1. **A-14 锚点不唯一**：原以表头“字段｜类型｜默认值｜说明”为插入锚点，该表头在智能体配置参考中出现 9 次，dry-run 报 `old-found=9` 中止；改为“第 5 节标题 + 空行 + 表头”三行整体替换（zh、en 同）。
2. **组字母选择误含 B-24**：`--ids B` 会选中未获批的 B-24，dry-run 即发现；改为逐个 ID 指定（B-01~B-23）。
3. **A-10 新节内链接路径错误**：指向会话章写成 `../guides/daily-use/sessions.md#…`，审批章位于 `guides/configuration/`，正确为 `../daily-use/sessions.md#…`。`check_links.py` 未报，`audit_manual.py` 检查 B 报 2 条死链（zh、en）；已改正并同步条目数据。
4. **多余空行**：整节文本末尾多留一个换行，zh/en 审批章新节之后、斜杠命令表注意事项块之后各多出一个空行（共 4 处）；已收掉，条目数据同步。
5. **en 独有的顺延**：en 审批章第 21 行页内链接 `#6-understand-automatic-approval-and-safety-protections` 随第 6 节顺延改为 `#7-`（zh 对应行为纯文字无链接）；该行同时是 A-12 的插入锚点，合并为一次替换。

### 5. 门禁（A、B 两批落盘后）

- `check_links.py`（全部手册页）：PASS。
- `audit_manual.py --pdf <0.38.3 定稿 md>`：19 项问题全部为检查 A“zh 内容与基准不一致”（手册已改、桌面定稿尚未重出，预期）；检查 B（锚点）、C（外链）、D（品牌残留）、E（index.yaml）、F（en/zh 标题结构、ACP / Model support / DeepSeek 对平）均为 0 问题。
- `check_docs.py`：OK。`gen_customizations.py --strict`：OK（183 行 / 270 标记 / 0 警告）。`uv lock --check`：OK。
- `pytest tests/foundation/test_documentation.py aixcoding/tests/tools/test_ci_impact.py -n0`：99 passed。
- `scripts/chrys_test.py --smart --paths <39 个改动文件>`：exit 0，结论“Smart Test found no applicable pytest tests for these non-runtime changes”（未选用例，不构成测试证据；以上一行直接运行的 99 个用例为准）。

### 6. 未执行 / 待办（截至本节；后续见下一节）

INST-01~06、C-01~06 未动；不跟随表未动；补充章节未新增（`index.yaml` 注释按 B-22 写为 23 章）。手册改动尚未 commit（等责任人授权）。

## 2026-12-29 交付：B-24 落盘、定稿重出、无超链接版、内容增量、版本更新日志

### 1. B-24 落盘（责任人对话指示“需要替换”）

`apply_items.py --ids B-24`：zh `start/getting-started.md` L138、en 同句（删去 “and some tmux setups”），各 1 落点。`git diff --shortstat HEAD -- aixcoding/manual/`：39 files changed, 389 insertions(+), 123 deletions(-)（B-24 前 387 / 121）。

对账重跑（43 个 ID 全量：A-01~19 + B-01~24）：`verify_items.py` zh 20/20、en 19/19 逐字节一致，两语言下均无“无法由已批条目解释的改动文件”（`reconcile-zh-Hans.txt` / `reconcile-en.txt` 已刷新；`batch-AB.patch` 同步刷新，39 个文件）。注意 `verify_items.py` 按精确 ID 选条目，不认组字母（`--ids A` 匹配 0 条）——首次重跑误传组字母，显示 12 个文件不一致，属调用错误而非改动问题，改为显式 ID 列表后全绿。

门禁（B-24 落盘后重跑）：`check_links.py`（`git ls-files aixcoding/manual` 全部页面）PASS；`audit_manual.py` 以新定稿为基准“审计通过：内容与基准逐章一致，锚点/外链/品牌/目录全绿”（检查 A 归零）；`check_docs.py` OK；`gen_customizations.py --strict` OK（183 / 270 / 0）；`pytest tests/foundation/test_documentation.py aixcoding/tests/tools/test_ci_impact.py -n0` 99 passed。

范围外残留（未动，待责任人确认）：`guides/configuration/settings.md` L62“全彩图片”一行仍含一处 tmux 字样（VS Code 经 tmux passthrough 显示图片的能力说明，与 Shift+Enter 兼容性无关；zh、en 各一处）。

### 2. 定稿拼装：规则先复现旧定稿，再生成新定稿

从 0.38.3 定稿与基线手册页反推拼装规则（`_工作底稿\assembly-rule-analysis.txt`），固化为 `_工作底稿\scripts\build_manual_final.py`：封面 + 修订历史表（原样沿用既有行，新行按最后一条的写法追加）+ 按 `index.yaml` 分组的目录 + 23 章按声明顺序；章体 = 手册页 H1 起全文，去掉页尾空行与页脚分隔线 `---`，章间以 空行/`---`/空行 分隔；正文唯一改动是链接 `](路径.md#锚)` → `](#锚)`，`](路径.md)` → `](#目标章标题)`（`posixpath.normpath(join(页目录, 目标))` 解析），围栏内不改。

复现校验（规则可信的证明）：

```
uv run python -I build_manual_final.py --repo C:\work\iCode --source f1225aa02 --version 0.38.3 --prev <0.38.3定稿> --check <0.38.3定稿>
groups=7 chapters=23 revision rows=7 lines=4417 bytes=349935
CHECK OK: 逐字节一致
```

首轮校验暴露并修正两处规则细节：每页末尾的页脚 `---` 须去掉（否则章间出现双分隔线）；修订历史表最后一条是后补的、没有对齐补位，因此表头与既有行原样沿用而不是重排（重排会让整张表在两版定稿 diff 里全部变色）。

生成本版：

```
uv run python -I build_manual_final.py --repo C:\work\iCode --source worktree --version 0.41.0 --prev <0.38.3定稿> --rev-date 2026-12-29 --rev-note "<修订说明>" --out <20261228\0.41.0更新后\AIxCoding-CLI用户手册.md>
groups=7 chapters=23 revision rows=8 lines=4551 bytes=366291
```

修订说明全文（**待责任人过目**；改动后用同一命令重出即可，其余部分不受影响）：

> 更新至 0.41.0 版：审批新增“允许直接修改 Git 仓库内的文件”开关、个性化审批基线，以及工作目录之外的文件写入须人工确认；设置章新增文件备份闲置清理；顺便问支持追问，撤回规则与 `/rollback` 同步；记忆改为随对话发送；开始使用新增“在内置终端中运行命令”小节；斜杠命令、工作流、智能体配置与设置参考同步官方更新

### 3. PDF

`_工作底稿\scripts\make_pdf.py`（`uv run --with markdown --with pypdf python …`；项目环境没有 `markdown`，用临时环境）：`md2html.py` → HTML（241,008 字节，保留）→ Edge `--headless=new` + 全新 `--user-data-dir` + `--no-pdf-header-footer` 打印 → `add_bookmarks.py` 补书签并自校验。结果：`书签写入完成：35 条（7 部 / 23 章 / 5 节），页数 93`；链接注释 165 条全部为文档内 `/Dest`（`/URI` 为 0）；`/PageMode /UseOutlines`。上一版同为 93 页 / 35 条书签（159 条链接注释）。`add_bookmarks.py` 的 `SUBS` 五个节标题在更新后的页面中均仍存在，无需改动。

### 4. 无超链接版两份：规则先复现旧版，再生成

`_工作底稿\scripts\build_nolink_variants.py`：无超链接版 = 空行/`---`/空行 + 定稿正文（从第一章 H1 起，不含封面、修订历史、目录），`[文字](#锚)` → `**文字**`；粘贴用版再把代码围栏内的空行改成 ` ``` ` + ` ```<原语言> `（紧贴结束围栏前的空行删除，紧贴开始围栏后的保持原样）。复现校验：以 0.38.3 定稿为输入，与 `20261210\0.38.2更新后\` 两个既有文件逐字节一致（344,148 / 344,958 字节）。

校验过程中修正两处：链接文字含成对 `[]`（如 `` [`sub_agents.agents[].tool_name`](#13-sub_agents) ``）时简单正则会在第一个 `]` 截断；而放宽方括号配对又会让表格里 `` `/btw [question]` `` 这种代码片段内的 `[` 跨到后面的真链接上——改为从 `](#` 反向找配对的 `[`，反引号内的方括号不参与配对。空行拆分须按“原文的下一行是否为结束围栏”判断，不能看已输出的末行。

本版结果：无超链接版 4481 行 / 359,889 字节，粘贴用版 4543 行 / 360,699 字节；`grep -c '](#'` 两份均为 0；B-24 修订已带入；`部分 tmux` 无残留。

### 5. 内容增量（固定五段）

读数脚本 `_工作底稿\scripts\delta_analysis.py`（逐章 `difflib` 统计）+ 标题集合比对（围栏标记感知，`heading-diff-0.41.0.txt`）；两版定稿的完整 unified diff 留档 `final-diff-0.38.3-to-0.41.0.diff`（334 行）。读数：行数 4417 → 4551（+134，+3.03%）；正文二级小节 124 → 125；全部标题 261 → 267；章数 23 不变；书签 35 不变；页数 93 不变。有变化的章 19/23，未变：什么是 AIxCoding-CLI、登录与登录状态、工具类别和名称、FAQ。新增小节：`## 6. 个性化审批基线`（含 3 个三级节，原 6–8 节顺延为 7–9）、`### 在内置终端中运行命令`、`#### 文件备份`；改名：`### 列举和运行工作流` → `### 列出、校验和运行工作流`，`#### 工作区通知` → `#### 文件变更`。输出 `0.41.0更新后\AIxCoding-CLI用户手册内容增量（0.38.3→0.41.0，20261210→20261228）.md`（①–⑤ + 删除一节齐全）。

### 6. 版本更新日志（新交付物）

`0.41.0更新后\版本更新日志-0.41.0.md`。首版按“基本信息表 + 新增 / 修改 / 删除 / 版本信息四张表”逐条列了 43 条；责任人 2026-12-29 指正：参考公司文档中心的版本更新日志样式（截图：VSCode端 3.1.x、桌面端 2.0.0、Web端），不要全部写上，只写重要和有代表性的总结。重写为：标题“AIxCoding-CLI 用户手册版本更新日志 / CLI 端”+ 版本标题条 `【0.41.0】-2026.12.29` + “功能更新 / 改进优化 / 问题修复”三类短句（8 / 10 / 3，共 21 条；重要项用加粗引导词 + 冒号），文末一行注明“重点摘录，共 43 条，完整条目见变更清单与内容增量”。每条短句均取自已落到定稿的内容（对照 `final-diff-0.38.3-to-0.41.0.diff` 逐条核过），未收录项、待确认项不再写进日志（保留在 plan.md 与本文）。

### 7. 快速上手手册评估

`quickstart_check.py` 把快速上手手册引用的 10 组事实（启动方式、退出、启动画面、`/chdir`、找不到命令、登录、默认智能体、换行键、F8、主目录）在两版定稿中逐行比对：9 组完全一致；“换行键”一组的新增行只是 B-24 那句本身与顺便问新增的一段——快速上手写的是“按 Shift+Enter 换行，部分终端不支持时改用 Ctrl+J”，从未提 tmux，仍然正确。该手册无版本行。结论：**无需出新版**（记录 `_工作底稿\quickstart-check.txt`）。

### 8. 交付目录最终状态

```
20261228\
  AIxCoding-CLI用户手册变更清单（0.38.3→0.41.0）.md      责任人填写版（未动）
  0.41.0版本\iCode用户手册.md                              官方对照版（未动）
  0.41.0更新后\
    AIxCoding-CLI用户手册.md / .pdf / .html                定稿（4551 行 / 93 页 / 35 书签）
    AIxCoding-CLI用户手册（无超链接版）.md                  4481 行
    AIxCoding-CLI用户手册（无超链接版-粘贴用）.md            4543 行
    AIxCoding-CLI用户手册内容增量（0.38.3→0.41.0，20261210→20261228）.md
    版本更新日志-0.41.0.md                                  新交付物（格式提案）
  _工作底稿\scripts\                                       新增 build_manual_final / build_nolink_variants / make_pdf / delta_analysis / quickstart_check
  _工作底稿\                                               新增 delta-analysis / heading-diff / final-diff / quickstart-check 留档
```

### 9. 当前待办

- 责任人过目：修订历史行文字、`settings.md` L62 残留 tmux 字样是否处理。
- commit（责任人指示：暂不 commit；之后一个 commit，不区分 B / A）、push / PR：逐项等授权。
- `design.md` / `self-review.md` 签认：等责任人；双 AI 评审初审已于 2026-12-29 完成（见下节）。

## 2026-12-29 评审 AI 独立复核（CodeBuddy / DeepSeek-V4.1-Flash）

评审 AI 与开发 AI（ZCode / Fable）不同工具且不同模型。以下命令均由评审 AI 在本机独立执行，输出为实测摘要。

### 1. 审计门禁与链接校验

```
python <skill>/scripts/audit_manual.py --pdf "C:\Users\zhaokuo\Desktop\用户手册\20261228\0.41.0更新后\AIxCoding-CLI用户手册.md"
→ 基准章数: 23  映射: 23；skill 拷贝: 4 份已核对；=== 审计通过：内容与基准逐章一致，锚点/外链/品牌/目录全绿 ===（exit 0）

python <skill>/scripts/check_links.py <0.41.0定稿.md>
→ 内锚引用: 158 | 失效: 0 | 第三方外链: 0 | 裸 URL: 5；结论: PASS

python aixcoding/tools/check_docs.py
→ check_docs: scanned 43 ADR(s), 70 design(s), 69 self-review(s)；check_docs: OK

python aixcoding/tools/gen_customizations.py --strict
→ check OK — 183 registration row(s) / 270 marker(s) across 32 design(s), 31 retired id(s), 0 warning(s)

.venv/Scripts/python.exe -m pytest tests/foundation/test_documentation.py -q
→ 11 passed in 49.30s
```

### 2. PDF 结构探测（pypdf 独立脚本）

```
页数 93；书签 35 条（7 部 / 23 章 / 5 节，部页码 = 首章页码：快速开始 p4、日常使用 p9、运行 p15、配置 p25、扩展 p43、参考 p52、常见问题 p93）
/PageMode = /UseOutlines；目录页（p3）链接注释 23 条（= 章数）；封面 p1、修订历史 p2 无链接注释
```

### 3. 内容合规横扫（grep，定稿 + manual zh/en）

```
禁用词（\biCode\b|\bicode\b|\bACP\b|\bacp\b|OpenTelemetry|otel\.|Chat 选项|\buv (install|pip|run --with|tool|upgrade)）→ 0 命中
chrys 命令提法（或 `chrys` / chrys.exe / uninstall chrys / 历史命令名）→ 0 命中；`.chrys` 等合法保留 60 处
定稿 `](…*.md` 链接残留 → 0；`## words` 疑点经查为工作流输出示例代码块内文本，非标题（误报排除）
manual zh/en 旧版本号（0.38.0~0.38.3、0.28.0）与旧命令残留 → 0；en 侧 iCode/icode/ACP → 0
定稿 23 章标题集合（围栏感知）与内网口径逐章一致；官方 0.41.0 新增的插件/沙箱/Pre-Judge/RSI 等未收录（= 责任人批准的 C 类不处理）
```

### 4. 执行范围对账与落点抽查

```
decision-readback.txt：A-01~19 + B-01~23 = 42 条处理；INST-01~06 + C-01~06 = 12 条不处理；NF 留空不跟随；S 留空不新增章节；B-24 由责任人 2026-12-29 对话直接指示
B-24：定稿 L233、zh-Hans/start/getting-started.md L138、en/start/getting-started.md L138 三处均已删“和部分 tmux 配置”/“and some tmux setups”
A-01 抽查：定稿 L1735/L1967/L3970 + approval/settings/agent-profile 四落点 zh/en 成对一致
aixcoding/manual/index.yaml L10 注释 = “0.41.0 内网版，23 章，2026-12-29”
无超链接版 / 粘贴用版：`](http` / `](#` / `](…*.md` 均 0 命中
交付物齐全：定稿 MD+PDF+HTML、无超链接版×2、内容增量（①–⑤ + 删除节）、版本更新日志、变更清单、官方对照版、批次六件套
```

### 5. 第 3 步自检：`verify.py --smart`（本机环境差异，非本批次引入）

```
uv run python aixcoding/tools/verify.py --smart --paths aixcoding/manual aixcoding/docs/batches/user-manual-v0.41.0
→ upstream  passed  exit 0（Smart Test found no applicable pytest tests for these non-runtime changes）
→ custom    failed  exit 1；6 failed, 1952 passed, 58 skipped, 19 errors in 114.34s
```

失败原因甄别（均为本机环境，与改动无因果）：

- `aixcoding/tests/telemetry/test_binary_cd.py::test_resource_package_preserves_binary_and_build_facts[binary-windows]`
  → `assert Path(bash).is_file(), "Use Git Bash explicitly, avoiding the Windows WSL launcher"`（本机测试环境找不到 Git Bash 路径）；
- `aixcoding/tests/llm/test_managed_model_gateway.py`（19 errors，setup 阶段）
  → `PermissionError: [WinError 5] 拒绝访问`：`%TEMP%\pytest-of-zhaokuo\...\ .trajectory-hmac.key.*.tmp → .trajectory-hmac.key`（临时目录重命名被拒，本机沙箱/权限所致）。

因果核对：本批次工作区改动仅为 `aixcoding/manual/` 39 个文件（+389/−123）与 `aixcoding/docs/` 批次文档（+ `aixcoding-launch.py` 未跟踪、不提交），**零 `src/`、零上游文件改动**（`git status --short | grep -vE 'aixcoding/manual/|user-manual-v0\.38\.2/|user-manual-v0\.41\.0|aixcoding-launch\.py'` 无输出）。标注：属本机环境差异 / CI 环境差异，非本批次引入。

## 2026-12-29 开发 AI 补记：closure 门禁、签认状态核对、提交范围

### 1. `check_docs.py --closure`（`design.md` 签认后首跑）

```
uv run python aixcoding/tools/check_docs.py --closure
  ERROR aixcoding/docs/batches/user-manual-v0.41.0/self-review.md: draft decision/review document is forbidden by closure
check_docs: FAILED with 1 error(s)
check_docs: scanned 43 ADR(s), 70 design(s), 69 self-review(s) under aixcoding/docs
```

唯一报错项是 `self-review.md` 仍为草案（closure 禁止草案评审文档）；`design.md` 已通过（头部“已确认”，确认日期 2026-12-29，文件时间 11:28:34）。评审 AI 的门禁清单未含 `--closure`（其运行时 `design.md` 尚未签认或未计入），此项由责任人签认 `self-review.md` 后复跑转绿，AI 不得代签。

### 2. 对评审记录的核对

- 评审 AI 三份文档（`self-review.md` 评审记录、本文上一节、`plan.md` 回填）逐条读过，与本文件此前各节的证据一致，未覆盖开发 AI 已写内容。
- 一处状态过时：评审 AI 汇总把 `design.md` 列为“待签认”，而文件在评审落笔（12:36）前一个多小时（11:28）已是“已确认”。评审 AI 与开发 AI 均声明未填写该头部，按 R10 应为责任人本人签认，待责任人一句确认。`plan.md` 相应条目已理顺（原“签认 design.md”与新加的“签认 design.md / self-review.md”两条重复，合并为仅剩 `self-review.md`）。
- 评审 AI 第一份摘要写“zh/en 30 文件 + index.yaml”，其详录已更正为 39 个文件；实测 `git diff --name-only HEAD -- aixcoding/manual/`：zh-Hans 19 + en 19 + `index.yaml` 1 = 39。

### 3. 提交范围（待授权；一个 commit）

工作区现状：43 个已修改文件 = 手册 39 + `user-manual-v0.38.2/` 4（不纳入）；未跟踪 2 项 = `user-manual-v0.41.0/`（六件套，纳入）与 `aixcoding-launch.py`（不纳入）。

纳入（45 条路径，逐个显式 stage，不用 `git add -A` / 目录级 add）：

- `aixcoding/manual/index.yaml`
- `aixcoding/manual/zh-Hans/`：`start/getting-started.md`；`guides/configuration/{agents,approval,compaction,memory,models,settings,tools}.md`；`guides/daily-use/{sessions,workspaces}.md`；`guides/extensions/{mcp,shortcuts,skills}.md`；`guides/running/workflows.md`；`reference/{agent-profile,settings,themes,tui-slash-commands,workflows}.md`（19 个）
- `aixcoding/manual/en/`：与 zh-Hans 同名的 19 个文件
- `aixcoding/docs/batches/user-manual-v0.41.0/{requirements,design,test-plan,plan,verification,self-review}.md`（6 个）

不纳入：`aixcoding/docs/batches/user-manual-v0.38.2/` 四份（跨批次遗留，归属责任人）；`aixcoding-launch.py`（本地启动脚本）。

## 2026-12-29 增量（责任人四条决定）：签认与 closure、B-25、清单 B-24 标注、定稿重出、版本更新日志改产品口径

### 1. 责任人决定（2026-12-29 对话）

1. `design.md` 签认系本人，已确认；`self-review.md` 随后签认。
2. 版本更新日志口径：CLI（产品）。
3. `settings.md` 第 62 行的 tmux 字样：处理（删去）；`user-manual-v0.38.2/` 四份文档的未提交改动：不做处理；变更清单 B-24 的处理说明：补“处理”。
4. 暂不 commit；开发 AI 处理完后，由责任人安排另一 AI 复核增量。

### 2. 签认与 closure

`self-review.md` 头部由责任人填写（责任人：赵阔 / 状态：已确认 / 确认日期：2026-12-29，文件时间 12:52:22）。`check_docs.py --closure` 复跑：`check_docs: OK`（上一节记录的唯一报错项已消除）。

### 3. 变更清单（责任人填写版，只做两处原位操作，不重新生成）

脚本 `_工作底稿\scripts\add_b25.py`，先备份后改动，改动后做回退校验：

- 备份：`_工作底稿\change-list.before-B-25（责任人填写版快照2）.md`，sha256 前 16 位 `eb409c8085c6513a`、126,454 字节——与责任人 10:22 保存版相同，说明责任人在那之后未再改动清单。
- B-24 的处理说明行改为责任人标注“处理”项的同一写法（`==🔴处理==`）。
- 新增 B-25 整块，插在 B-24 之后、C 类标题之前；改前 / 改后句由基线 L62 程序生成。与备份 `diff` 实测：**+16 行、0 行删除**（B-24 处理说明那一行与新块合计；此前记作“17 行”是把块首换行也数了进去，以 diff 实测为准）。
- 回退校验：去掉 B-25 块、还原 B-24 那一行后，与备份逐字节一致。改后 sha256 前 16 位 `76f00589d8932150`，1325 行。
- `items.py` / `items_en.py` 追加 B-25（改后整行由基线 L62 程序生成，替换片段断言“恰好出现一次”）；`build_changelist.py check --repo C:\work\iCode`：`items=44 locs=73 A=19 B=25`。

### 4. B-25 落盘

| | 改前 | 改后 |
|---|---|---|
| zh `guides/configuration/settings.md` L62 | 在其他终端中、在 tmux、screen 或 Zellij 中，或关闭此设置时，图片以彩色色块绘制…… | 在其他终端中、在 screen 或 Zellij 中，或关闭此设置时，图片以彩色色块绘制…… |
| en `guides/configuration/settings.md` L62 | In other terminals, inside tmux, screen or Zellij, or with this setting off, … | In other terminals, inside screen or Zellij, or with this setting off, … |

`apply_items.py --ids B-25`：dry-run 与落盘 zh、en 各 1 落点，0 错误。`grep -rn tmux aixcoding/manual/` 无输出（全手册零残留）。对账（44 个 ID：A-01~19 + B-01~25）：zh 20/20、en 19/19 逐字节一致，无计划外改动。`git diff --shortstat HEAD -- aixcoding/manual/`：39 files changed, 391 insertions(+), 125 deletions(-)；`batch-AB.patch` 已刷新（39 个文件）。

### 5. 定稿重出

- 初审复核过的那版交付物先备份到 `_工作底稿\backup-before-B-25（初审复核过的那版）\`（定稿 md / pdf / html、两个无超链接版）。
- `build_manual_final.py`（参数与上次完全相同）：lines=4551 bytes=366284（比上版少 7 字节，即“tmux、”）；与备份版 `diff` 仅 1 行；修订历史行文字未变。
- 无超链接版：4481 行 / 359,882 字节；粘贴用版：4543 行 / 360,692 字节；两份 `](#` 均为 0。
- `make_pdf.py`：`书签写入完成：35 条（7 部 / 23 章 / 5 节），页数 93`；定稿 md 中 `tmux` 0 次。

### 6. 门禁（B-25 落盘并重出定稿之后）

`audit_manual.py`（自动探测最新基准 = 新定稿）：审计通过；`check_links.py`：定稿 PASS，`git ls-files aixcoding/manual` 全部页面 PASS；`check_docs.py --closure`：OK；`gen_customizations.py --strict`：OK（183 / 270 / 0）；`pytest tests/foundation/test_documentation.py aixcoding/tests/tools/test_ci_impact.py -n0`：99 passed。

### 7. 版本更新日志改为 CLI 产品口径

- 结构依据：本地标签止于 `v0.38.3`（2026-12-25），其后 0.41.0 是 2026-12-28 一次合并上游（主干 `main_aixcoding_cli_upgrade_0.41.0`，`pyproject.toml` 0.41.0），没有 0.39 / 0.40 的内网版本——所以是**一个版本块** `【0.41.0】-2026.12.29`，涵盖上游 v0.39.0 → v0.41.0，而不是逐版本五块。
- 事实来源：`_工作底稿\releases\upstream-releases.md`（上游 Release 原文 63 条）与已落到手册的内容；每条短句逐条对照原文。
- 内容：功能更新 11 条、改进优化 8 条、问题修复 8 条。相比上一版（手册口径 21 条）：新增手册未收录的产品功能（插件与 Bundle、沙箱、Shell Pre-Judge、MCP 从其他应用导入）；删去纯手册措辞类条目（终端兼容提示删 tmux、移除过时说明等）与不是本区间新增的功能（内置终端）；补入上游纯修复里用户能感知的条目（DeepSeek Responses 400、回滚预览卡住、Markdown 链接范围等）。
- 未列入：仅涉及 PyPI 安装方式的条目（0.40.1 的 PyPI 依赖固定、0.40.2 的 Python 3.15 支持），文末一行已注明；Python 扩展、Hooks、ACP 等内网版已删能力的更新也未列入。
- 日期：内网 0.41.0 尚无发布标签，版本块日期沿用定稿日期 2026.12.29；若产品实际发布日不同，请责任人改这一处。

### 8. 内容增量同步

`0.41.0更新后\AIxCoding-CLI用户手册内容增量（0.38.3→0.41.0，20261210→20261228）.md`：③ 表“配置 AIxCoding-CLI 设置”一行补“全彩图片”删 tmux；“删除”节补一条。规模读数不变（仍为 +134 行、19/23 章有改动）。

### 9. 当前待办

- 责任人安排另一 AI 复核本轮增量：B-25 的 zh / en 改动、清单两处原位操作、重出的定稿与两个无超链接版、版本更新日志、内容增量两处。
- commit（范围不变：45 条路径）、push / PR：等授权。
- `user-manual-v0.38.2/` 四份文档：责任人 2026-12-29 决定不做处理，不再列入待办。

## 2026-12-29 评审 AI 复审（同一评审 AI：CodeBuddy / DeepSeek-V4.1-Flash，增量）

复审范围 = 责任人四条决定的增量：B-25 zh / en 落盘、清单两处原位操作、重出定稿与两个无超链接版 + PDF、版本更新日志改 CLI 产品口径、内容增量同步、两处签认。以下均为评审 AI 本机独立执行。

### 1. 增量落点与清扫

```
grep -rn 'tmux' aixcoding/manual/zh-Hans/guides/configuration/settings.md aixcoding/manual/en/guides/configuration/settings.md
→ 无输出（zh「在 screen 或 Zellij 中」/ en「inside screen or Zellij」）

grep -n 'tmux' <定稿.md>；grep -c 'tmux' <无超链接版>.md <无超链接版-粘贴用>.md；pypdf 逐页 extract_text（93 页）
→ 定稿无输出；两份变体 0 / 0；PDF 文本层 0 命中页

diff <_工作底稿\backup-before-B-25（初审复核过的那版）\AIxCoding-CLI用户手册.md> <定稿.md>
→ 仅 L1933 一行差异（「全彩图片」行删「tmux、」），其余逐字节一致

diff <_工作底稿\change-list.before-B-25（责任人填写版快照2）.md> <变更清单>
→ 仅 B-24 处理说明 1 行改写（==🔴处理==）+ B-25 块新增，无其他变动

变更清单：B-25 块在位（章节位置 / 类型 / 官方出处=责任人对话 / en 处理 / 改前改后）；B-24 处理说明 = 处理
```

### 2. 门禁复跑（新定稿基准）

```
audit_manual.py --pdf <新定稿.md> → 基准章数 23 映射 23；skill 拷贝 4 份已核对；=== 审计通过：内容与基准逐章一致，锚点/外链/品牌/目录全绿 ===
check_links.py <新定稿.md> → 内锚引用 158 | 失效 0 | 第三方外链 0 | 裸 URL 5；结论 PASS
check_docs.py --closure → check_docs: OK（43 ADR / 70 design / 69 self-review）
pypdf 探测 → pages 93 | PageMode /UseOutlines | bookmarks 35 | TOC p3 annots 23
```

### 3. 版本更新日志（CLI 产品口径）事实核查

```
pyproject.toml L157-158 → [project.scripts] aixcoding-cli = "chrys.app.cli.app:main"（日志命令名正确）
src/chrys/app/cli/approvals.py L201 → if actual[:1] == ["baseline"]（approval baseline 存在）
src/chrys/app/cli/plugin.py:368 → f"{...}.icode-plugin.zip"（扩展名真实，非品牌残留）
docs/zh-Hans/guides/configuration/sandbox.md → /settings safety、process / jiuwenbox 与日志一致
覆盖 C 类未收录功能（插件与 Bundle / 沙箱 / Shell Pre-Judge / MCP 从其他应用导入）：责任人 2026-12-29 决定「版本更新日志口径：CLI（产品）」，属授权范围
```

### 4. 内容增量

```
^## 计数 6（①–⑤ + 删除节）；tmux 两处：③ 表「配置 AIxCoding-CLI 设置」行 + 删除节一条，与定稿一致
```

### 5. 复审结论

通过，无 blocker。上一轮 3 条未修项：① 已由 B-25 清零；② 责任人决定不做处理；③ 已补填。经验证 `design.md`（11:28）与 `self-review.md`（12:52）签认均系责任人本人（责任人 2026-12-29 对话确认）。

## 2026-12-29 主干更新后的冲突核对（责任人切到 `main_aixcoding_cli` 执行 pull 之后）

责任人 2026-12-29 切到 `main_aixcoding_cli` 执行 `git pull`，要求核对本批次改动有无冲突。以下全部为只读命令，未做任何 git 写操作。

### 1. pull 带来的提交

`f1225aa02..HEAD` 共 5 个提交（PR #202 `feat/model-reasoning-effort`，按模型的思考模式开关与思考强度选择），38 个文件：`src/chrys/app` 7、`src/chrys/service` 2、`aixcoding/docs/batches` 7（另一批次 `model-reasoning-effort`）、`aixcoding/docs/standards` 2（`UPGRADE-RUNBOOK.md`、新 ADR）、`aixcoding/docs/madr` 1、`aixcoding/tests` 16、`aixcoding/mock` 2、`tests` 2、`locales` 2。HEAD = `8ce0eff8`。无进行中的合并或变基。

### 2. 与本批次的交集：零

- pull 的 38 个文件与本批次 45 条路径（手册 39 + 批次六件套 6）**无交集**，也未碰 `aixcoding/manual/`、`docs/`（官方镜像）与 `aixcoding/docs/batches/user-manual-v0.41.0/`。
- 工作区改动原样带到了新主干上：`git diff HEAD -- aixcoding/manual/` 与 pull 前留存的 `_工作底稿\batch-AB.patch` 逐字节一致（`cmp` 通过），即主干的手册页在 `f1225aa02..8ce0eff8` 之间没有变化，本批次条目的“改前文本取自 `f1225aa02`”仍然成立。
- `git status --short` 仍为 43 个已修改（手册 39 + `user-manual-v0.38.2/` 4）+ 2 个未跟踪（本批次目录、`aixcoding-launch.py`），暂存区为空。

### 3. 门禁在新主干上复跑

| 门禁 | 结果 |
|---|---|
| `check_docs.py --closure` | OK（44 ADR / 71 design / 70 self-review——比 pull 前各多 1，来自新合入批次） |
| `gen_customizations.py --strict` | OK（191 行 / 284 标记 / 33 design / 0 警告——行数与标记数随新批次增加） |
| `audit_manual.py`（自动探测新定稿） | 审计通过 |
| `pytest tests/foundation/test_documentation.py aixcoding/tests/tools/test_ci_impact.py -n0` | 99 passed |

### 4. 对后续提交的两点影响（均需责任人决定）

1. **提交前须回到本批次分支，且分支指针应移到新主干。** 现在工作区在 `main_aixcoding_cli` 上，带着未提交改动；本批次分支 `docs/user-manual-v0.41.0` 仍指向旧主干 `f1225aa02`（自身没有提交）。直接提交会落在主干上（违反“不碰主干”）；切回旧指针再提交，PR 会叠在旧基点上。建议一条命令：`git checkout -B docs/user-manual-v0.41.0`——把分支指针移到当前 HEAD（`8ce0eff8`），工作区与未提交改动不动。属 git 写操作，等责任人授权或由责任人自行执行。
2. **PR #202 的功能未入手册，不在本批次范围。** 该批次需求写明“不改用户手册（`docs/` 与 `aixcoding/manual/` 由手册负责人同步）”。用户可见面：新增 `/think` 命令（查看 / 设置思考开关与强度，按模型记忆）、状态栏模型标签后缀（` ·关闭` / ` ·<档>` / ` ·思考`）。手册的“TUI 斜杠命令参考”“配置模型”与状态栏说明目前没有这些内容；产品口径的《版本更新日志-0.41.0》也没有这一条。是否补、以什么形式补（本批次追加条目并重新评审，或另立批次），待责任人裁决。

## 2026-12-29 D 类登记：`/think` 手册补充（责任人批准；已登记，手册页尚未写入）

### 1. 功能归属的核实（责任人问：官方的还是我们新增的）

PR #202 `feat/model-reasoning-effort`：`6bbe624d`（12-28，`lihaichao_wb`）→ 两次修正 → 合并提交 `8ce0eff8`（12-29 13:32，Alex Zhou）。代码全部在定制目录：`src/chrys/app/aixcoding/tui/think_actions.py`、`src/chrys/app/aixcoding/acp/reasoning.py`、`src/chrys/service/aixcoding/models/reasoning.py`；命令表注册行带标记 `# AIxCoding tui: /think`；批次文档 `aixcoding/docs/batches/model-reasoning-effort/`（责任人李海潮，开发方 WorkBuddy AI）与 ADR `model-reasoning-effort--sync-composed-chat-options.md`。上游官方文档镜像 `docs/` 与官方对照版手册中 `/think`、`思考强度` 均 0 命中；该批次需求写明“上游 iCode 没有‘思考强度’概念”。结论：内网自有功能，不来自上游，也不是开发 AI 拟造。

### 2. 拟写依据

代码 `think_actions.py`（可选项规则 `_option_entries`、后缀 `_SUFFIX_OFF` / `_SUFFIX_EFFORT` / `_SUFFIX_THINKING`、提示 `_UNSUPPORTED_TOAST` / `_USAGE_TOAST` / `_BUSY_TOAST`、`set_think` 写入模型 YAML 并触发重载）、`commands.py`（`allow_while_running=False`、`man_page`）、界面文案（`aixcoding.tui.commands.description.think`、`aixcoding.tui.man.think.body`）；档位 `low` / `medium` / `high` 取自责任人 2026-12-29 提供的界面截图。手册现有页面中“思考模式 / 思考强度 / reasoning_effort / `/think`”0 命中，即手册完全没有该功能。

### 3. 登记（不落盘）

- 清单：先备份 `_工作底稿\change-list.before-D（责任人填写版快照3）.md`（sha256 前 16 位 `76f00589d8932150`，与 13:03 改后一致，即责任人此后未再改动）；在 B-25 之后、C 类之前原位插入“🔵 D 类”区块（62 行：D-01 斜杠命令表新增 `/think` 行、D-02 配置模型补状态栏思考状态一段、D-03 新增小节“设置思考模式与强度”，每条含章节位置 / 类型 / 依据 / en 处理 / 落点 / 改前 / 改后 / 处理说明）；回退校验：去掉插入块后与备份逐字节一致。改后 sha256 前 16 位 `1e664d1a4aac182c`，1387 行。脚本 `_工作底稿\scripts\add_d.py`。
- 条目数据：`items.py` / `items_en.py` 追加 D-01~03（锚点为基线 `f1225aa02` 的行：两语言斜杠表 L69 `/models` 行、`models.md` L96 与 L100；主干 `8ce0eff8` 的手册页与 `f1225aa02` 相同，基线仍有效）。`build_changelist.py check --repo C:\work\iCode`：`items=47 locs=76 A=19 B=25`。
- `apply_items.py --ids D-01,D-02,D-03 --dry-run`：zh、en 各 3 个落点全部 `OK`（锚点在当前文件中恰好出现一次），未写任何手册文件。
- 模拟落盘预览：`_工作底稿\D-preview（模拟落盘后的上下文，未写入手册）.md`（内存中套用后截取的 diff，zh / en 各两处）。
- `design.md` 正文追加“2026-12-29 范围增补”一节（已签认设计改了正文，待责任人重新签认；头部签认字段未动）。

### 4. 待责任人

点名 D 类 ID；重新签认 `design.md`。之后：落盘 → 对账 → 重出定稿 / PDF / 无超链接版 → 《版本更新日志》加一条 → 《内容增量》补读数 → 门禁 → 评审 AI 复审增量 → 等授权 commit。

## 2026-12-29 D 类落盘与 E 类登记

### 1. 责任人审阅意见（2026-12-29）

① 删去“档位不超过一个的模型只有关闭和开启”一句（D-01、D-03，zh / en），其余处理；② `design.md` 已重新签认（确认日期一栏填的是 `2026-12-29 14:21`）；③ 指出《运行 AIxCoding-CLI》章没有加。

### 2. D 类收尾与落盘

- 清单：备份 `_工作底稿\change-list.before-D-final（责任人填写版快照4）.md`（sha256 前 16 位 `1e664d1a4aac182c`）；删句两处、D-03“依据”一句改写、D 类说明追加责任人审阅意见、D-01~03 处理说明按责任人点名标为“处理”；回退校验一致。改后 sha256 前 16 位 `465008934051eed5`，1387 行。脚本 `finalize_d.py`（首版断言写错、在写任何文件之前中止，修正后重跑）。
- `apply_items.py --ids D-01,D-02,D-03 --apply`：zh、en 各 3 个落点，0 错误；对账 47 个 ID（A-01~19 + B-01~25 + D-01~03）：zh 20/20、en 19/19 逐字节一致。`git diff --shortstat HEAD -- aixcoding/manual/`：39 files, +423 / −125；`batch-AB.patch` 刷新。
- 落点：`zh-Hans/reference/tui-slash-commands.md` L72、`en/reference/tui-slash-commands.md` L72（`/think` 行，紧跟 `/models`）；`zh-Hans/guides/configuration/models.md` L103、`en/guides/configuration/models.md` L103（新小节标题）。
- 重出前备份：`_工作底稿\backup-before-D（增量复审过的那版）\`（定稿 md / pdf / html、两个无超链接版、版本更新日志）。
- 定稿：lines=4567 bytes=368057（修订历史行补“配置模型新增‘设置思考模式与强度’一节”）；无超链接版 4497 行 / 361,567 字节，粘贴用版 4559 行 / 362,377 字节；PDF 95 页、35 条书签；PDF 文本层 `/think` 4 次、`tmux` 0 次。
- 《版本更新日志-0.41.0》“功能更新”加“思考模式与强度”一条（共 12 条功能更新）。《内容增量》更新：行数 +150（+3.40%）、全部标题 261 → 268、页数 93 → 95，②③④⑤ 各补 `/think`。

### 3. 门禁（D 类落盘并重出定稿后）

`audit_manual.py`（自动探测新定稿）审计通过；`check_links.py` 定稿 PASS、全部手册页 PASS；`gen_customizations.py --strict` OK（191 / 284 / 33 / 0）；`pytest …test_documentation.py …test_ci_impact.py -n0` 99 passed。**`check_docs.py --closure` FAILED 1 项**：`design.md: 确认日期 '2026-12-29 14:21' does not match YYYY-MM-DD`——责任人重新签认时在确认日期里带了时间；签认字段 AI 不得代填，待责任人改为 `2026-12-29` 后复跑。

### 4. E 类登记（未落盘）

- 起因核对：清单“补充章节拟稿目录”表 5 行的处理说明在责任人 10:22 保存版中均为空（`decision-readback.txt` 记为“留空：…S-1~5”），按该表规则“留空视为不收录”未执行；F8 目录“运行 AIxCoding-CLI”分组下仍只有《创建和运行工作流》（责任人截图）。
- 清单：备份 `_工作底稿\change-list.before-E（责任人填写版快照5）.md`（`465008934051eed5`）；在 D 类之后、C 类之前原位插入“🟢 E 类”区块（98 行：E-01 新增章 zh / en 全文、E-02 `index.yaml` 两落点、连带事项）；回退校验一致；现 1485 行，sha256 前 16 位 `541534d085d49319`。处理说明留空（等责任人确认正文）。
- 拟稿另存：`_工作底稿\E-draft-运行AIxCoding-CLI章（拟稿，未写入手册）.md`。
- 条目数据与脚本：`items.py` / `items_en.py` 追加 E-01（`op=create`，新文件）、E-02（`insert_before` 基线 L40；第 2 个落点用显式改前文本——该行已被 B-22 改过，不在基线里）；`apply_items.py` / `verify_items.py` 扩展支持 `create` 与第 6 元显式改前文本。回归：47 个已落盘 ID 对账仍为 zh 20/20、en 19/19。`apply_items.py --ids E-01,E-02 --dry-run`：zh 3 个落点、en 1 个落点全部 OK，未写文件；`guides/running/cli.md` 两语言均仍不存在。
- 链接锚点核对（拟稿内 6 个跨页链接）：zh / en 的 `getting-started.md`、`workspaces.md`、`login.md`、`faq.md` 目标标题与锚点逐一对照现有页面标题，全部存在。
- 测试与门禁是否钉死章数：`grep` 未见测试引用手册章数或 `running` 分组；`SKILL.md` 有 5 处“23 章”、`audit_manual.py` 与 `add_bookmarks.py` 的注释各 1 处，新增章后需同步（脚本表项必须改，否则审计报“md 中有未建部映射的章”）。
- `design.md` 追加“范围增补二：新增章《运行 AIxCoding-CLI》（E 类）”，待责任人签认。

## 2026-12-29 E 类落盘：新增章《快速启动 AIxCoding-CLI》（24 章）

### 1. 责任人指示（2026-12-29）

① 章名定为**《快速启动 AIxCoding-CLI》**（en “Quick start with AIxCoding-CLI”）；② `design.md` 已重新签认（确认日期 `2026-12-29`，closure 恢复 OK）。

### 2. 章名落实与登记收尾

清单（先备份 `_工作底稿\change-list.before-E-rename（责任人填写版快照6）.md`，sha256 前 16 位 `541534d085d49319`）：6 处章名改为《快速启动 AIxCoding-CLI》/ “Quick start with AIxCoding-CLI”，E 类引言补记章名指定；回退校验一致，改后 sha256 前 16 位 `ea928a872bbf5392`。`items.py` / `items_en.py` 的 H1 同步改名。`build_changelist.py check --repo C:\work\iCode`：`items=49 locs=79 A=19 B=25`。`_工作底稿\E-draft…拟稿.md` 保留作记录（其中章名仍是旧拟名，以清单与手册页为准）。

### 3. 落盘与对账

`apply_items.py --ids E-01,E-02 --apply`：zh 3 落点（新文件 `guides/running/cli.md` + `index.yaml` 两处）、en 1 落点（新文件），0 错误。全量对账 50 个 ID（A-01~19 + B-01~25 + D-01~03 + E-01~02）：zh 21/21、en 20/20 逐字节一致，无计划外改动。`git diff --shortstat HEAD -- aixcoding/manual/`：39 files changed, 425 insertions(+), 125 deletions(-)——新文件未计数（未跟踪），两个新文件已 `git add -N` 标记 intention-to-add（开发 AI 报备：这是使 `git diff` 能展示新文件的标记，未暂存任何内容；正式 stage 仍逐条请示），留存补丁 `batch-AB.patch` 41 个文件。F8 目录核验：`index.yaml` `running.children` 首项 `cli`，其后 `workflows`；新章首行 `# 快速启动 AIxCoding-CLI` / `# Quick start with AIxCoding-CLI`。

### 4. 重出与读数

- 备份：`_工作底稿\backup-before-E（D类复审后的那版）\`（定稿 md / pdf / html、两个无超链接版）。
- 定稿：lines=4598 bytes=370090（修订历史行补“新增《快速启动 AIxCoding-CLI》章，……配置模型新增‘设置思考模式与强度’一节”）；无超链接版 4527 行 / 363,354 字节；粘贴用版 4589 行 / 364,164 字节；PDF 96 页、**36 条书签**（7 部 / 24 章 / 5 节）。
- 《内容增量》：行数 +181（+4.10%）、二级小节 124 → 128、全部标题 261 → 271、章数 24、书签 36、页数 96；② 新增列出该章（内网自有内容，非上游章）；③ 补配置模型两处；⑤ 口播更新。《版本更新日志》“功能更新”加“新增《快速启动 AIxCoding-CLI》章”一条。

### 5. skill 表项同步（E 类连带）

`audit_manual.py` `BASELINE_MAP` 加 `"快速启动 AIxCoding-CLI": "guides/running/cli.md"`（排在“工作目录”之后、“创建和运行工作流”之前）；`add_bookmarks.py` `PARTS` 的“运行 AIxCoding-CLI”部加该章（书签 35 → 36，自校验期望数同步）。**skill 规则要求所有拷贝同改**——首次运行 audit 即报 `.codebuddy` 副本不一致（检查 H 起效），已把两个脚本与 `SKILL.md` 同步到 `.codebuddy` / `.claude` / `.chrys` 三份副本（逐文件 sha256 一致；`__pycache__` 不参与树哈希）。`SKILL.md` 的“23 章”提法共 5 处改为 24 章口径（裁剪规则补注、书签条数、BASELINE_MAP 说明、一致性铁律、快速上手来源），其中“23 章裁剪（2026-12-23 裁决）”保留历史表述、只补注新章。

### 6. 门禁（E 类落盘并重出后，全套）

| 门禁 | 结果 |
|---|---|
| `audit_manual.py`（自动探测新定稿，24 章映射，4 份 skill 拷贝） | 审计通过（此前一次 FAILED 为检查 H 抓到 `.codebuddy` 副本未同步，同步后转绿——门禁有效性的实例） |
| `check_links.py` | 定稿 PASS（内锚 165 / 失效 0 / 第三方外链 0）；全部手册页（含两个新文件）PASS |
| `check_docs.py --closure` | OK（责任人改正确认日期后） |
| `gen_customizations.py --strict` | OK（191 / 284 / 33 / 0） |
| `pytest …test_documentation.py …test_ci_impact.py -n0` | 99 passed |
| PDF | 96 页、36 书签、`/PageMode /UseOutlines`（add_bookmarks 自校验通过） |

### 7. 当前待办

评审 AI 复审 D+E 增量（责任人安排）→ 等授权 commit（范围 47 条路径 = 手册 41【含 2 个新文件】+ 批次六件套 6）→ push / PR。

## 2026-12-29 评审 AI 增量复审（D+E）：通过，无 blocker；finding 1 待拍板、finding 2 已修

评审报告由责任人转交（评审 AI 本轮未写文件），全文要点如下；结论已由开发 AI 登记 `self-review.md`「2026-12-29 复审结论：通过（D+E 增量）」（第 3 轮，收敛）。

### 1. 评审 AI 独立核验（全部通过）

- A：git 状态与越界——分支/HEAD 正确；2 A（intent-to-add 新章文件，blob 均为空 `e69de29…`，`git diff --cached --numstat` 空）+ 43 M + 2 ??；`docs/` 零改动；reflog 无新 commit；patch 41 条。
- B：D 类——落点结构正确；删句 grep 0 命中（唯一命中在清单 D 类引言的说明里，非改后文本）；与代码一致（`commands.py` `allow_while_running=False`、`think_actions.py` 后缀/提示/选项分支、`reasoning.py:264` 仅 `synced_from_server=True` 视为思考模型）；“运行期间可用命令”段未改。
- C：E 类——新章 zh/en 各 29 行与清单 E-01 改后全文**逐行一致**；三条事实与快速上手手册同源；跨页链接 5 处全存在；`index.yaml` L10“24 章”、`running.children` 首项 cli；用 F8 实际 loader 实测 24 个叶话题、顺序 cli→workflows；guide 测试未钉死章数；skill 四份拷贝（SKILL.md + 5 脚本）sha256 全一致。
- D：交付物——定稿相对 `backup-before-E` 仅 3 处 hunk（修订历史行、目录行、新章 30 行）；PDF 96 页 / 36 书签 / UseOutlines，文本层“快速启动 AIxCoding-CLI”×2、`/think` ×4、tmux 0；无超链接版三残 0；日志 13/8/8 条；**内容增量读数经独立重算正确**（+181 / +4.10%、124→128、261→271、章 24、书签 36、页 96）。
- E：对账与门禁——zh 21/21、en 20/20（`items_en.py` 合法地少 B-04/B-22）；audit 24 章映射 / 4 拷贝 / 通过；check_links 定稿 + 48 页全 PASS；closure OK；strict OK（191/284/33/0）；99 passed；清单备份快照 2~6 均在，现清单 vs 快照6 仅 7 对替换（6 处章名 + 引言补记），无越界。

### 2. Findings 与处置

- **finding 1（suggestion，待责任人拍板）**：`models.md` zh L105/L109（en 同名段）——新小节未像斜杠命令表那样限定“档位不少于两个的模型”；代码 `_option_entries` 对 ≤1 档模型只给“关闭/开启”（`think_actions.py:245-254`）。恢复被删句不在建议之列；建议加范围限定，或由责任人确认当前仅存在 ≥2 档思考模型、维持现状并在清单留注。**未处置，等责任人。**
- **finding 2（suggestion，已修）**：`delta-analysis-0.41.0.txt` 是崩溃留档（E 类新增章使 `delta_analysis.py` 的“章集合相等”断言失败，Traceback 覆盖了留档），`final-diff` / `heading-diff` 停留在 D/E 之前。**处置**：`delta_analysis.py` 改为支持章集合变化并新增“新章区间优先”归章（difflib 可能把插入点对齐到前一章末尾，此前新章被误标为未变）；新增 `refresh_evidence.py` 一键重出三份留档——delta 136 行（`[快速启动 AIxCoding-CLI] (新章) +30 -0`，未变章回到 4 章）、heading-diff 32 行、final-diff 389 行，均含 D+E 内容。
- 信息项（不计 finding）：产品 `/man think` 文案仍含“档位数不超过一个时只有关闭与开启”，属 PR #202 产品代码，不在手册批次范围。

### 3. 开发 AI 对报告的核对

finding 1 两处落点（L104 段首句、L108 列表项，报告记 L105/L109 指内容行）、finding 2 三份留档陈旧性（heading-diff 22 行 0 命中 / final-diff 334 行 0 命中 / delta 13 行 Traceback）均属实；评审报告其余数字与本地留档一致。

### 4. 当前待办

- 责任人拍板 finding 1。
- 等授权 commit（范围 47 条路径）、push / PR。

## 2026-12-29 finding 1 处置（责任人拍板“加”）与交付物重出

### 1. 拍板与落实

责任人 2026-12-29 拍板“加”（选项 A）。脚本 `amend_d03.py`（先断言“恰好出现一次”再写盘；首版因清单 D-03 块无“本地改定备注”行在写盘前安全中止，改用“en 处理”行锚点后重跑）：

| 文件 | 改动 |
|---|---|
| `zh-Hans/guides/configuration/models.md` L105 | 管理员下发的思考模型可以关闭思考，或选择思考强度；…… → 管理员下发的思考模型可以关闭思考；**档位不少于两个的模型**还可以选择思考强度。 |
| `zh-Hans/guides/configuration/models.md` L109 | ：可选项为“关闭”“默认”和具体档位， → ：**档位不少于两个的模型**可选“关闭”“默认”和具体档位， |
| `en/guides/configuration/models.md` L105/L109 | …can turn thinking off**; models with two or more levels can also** choose an effort level. / …options with ● marking the current one**: models with two or more levels offer** "关闭" (off), "默认" (default) and the levels. |
| 变更清单 | D-03 引文同步两处；D-03 块新增“拍板记录”一条；改前备份 `_工作底稿\change-list.before-F1fix（责任人填写版快照7）.md`（sha256 前 16 位 `ea928a872bbf5392`），回退校验一致，改后 1486 行 |
| `items.py` / `items_en.py` | D-03 改后文本同步两处（对账重放的依据） |

### 2. 对账与重出

50 个 ID 全量重放：zh 21/21、en 20/20 逐字节一致（条目数据与实际文件互证）。定稿重出：与复审通过版（已备份 `_工作底稿\backup-before-F1fix（复审通过的那版）\`）**diff 恰 4 行**（zh/en 各 2 行）；PDF 96 页 / 36 书签；无超链接版 4527 行 / 粘贴用版 4589 行；三份证据留档经 `refresh_evidence.py` 刷新（final-diff 389 行，含本处改动）。

### 3. 门禁（重出后全套复跑）

audit（24 章映射 / 4 拷贝）通过；check_links 定稿 PASS（165 内锚 0 失效）、全部手册页 PASS；closure OK；strict OK（191/284/33/0）；99 passed。

### 4. 快速复核结果

评审 AI 对 4 行 diff 的快速复核（2026-12-29，责任人转交结论）：**通过**。至此 D/E 两轮 findings 全部闭环，评审阶段结束。

### 5. 当前待办

等授权 commit（范围 47 条路径）、push / PR。

## 2026-12-29 提交与推送（责任人授权）

- 暂存：47 条显式路径（手册 41 = 39 改 + 2 新章文件；批次六件套 6），护栏校验暂存数恰为 47；未纳入项（`user-manual-v0.38.2/` 四份、`aixcoding-launch.py`）原样未动。
- 提交：**`e2c1958d7`**（父 `8ce0eff8`，`--no-verify`），说明 = "docs(user-manual): 手册更新至 0.41.0——A-01~19、B-01~25、D-01~03、E-01~02 共 50 条经三轮评审通过（zh/en 成对，24 章，新增《快速启动 AIxCoding-CLI》）；批次六件套含评审记录（user-manual-v0.41.0）"。47 files changed, +1522 / −125。
- 推送：`origin/docs/user-manual-v0.41.0` = `e2c1958d7`（远端新建分支，已设跟踪）。
- PR：经 GitHub compare 页由责任人创建（base `main_aixcoding_cli`），标题与描述由开发 AI 拟稿；**PR 号待回填本节**。
- 本节及 plan.md 的回填本身以小额记录 commit 提交（仓库惯例，如 0.38.3 批次的"批次记录补推送"提交）。

## 2026-12-29 B-26：会话用量统计删去示例模型配置名（`glm-4.6 · 工作` / `glm-4.6 · 个人`）

### 1. 责任人指示与登记

- 责任人 2026-12-29 对话直接指示（“文档中包含这个内容了：，例如 `glm-4.6 · 工作` 和 `glm-4.6 · 个人` 请帮我删掉”）。原句自 0.35 轮起即在手册（0.38.3 基线 zh/en `guides/daily-use/sessions.md` L136），非上游 0.39–0.41 新增，属我方口径。
- 清单：先备份 `_工作底稿\change-list.before-B-26（责任人填写版快照8）.md`；在 B-25 之后、D 类之前原位插入 B-26 块（处理说明留空，与 B-25 同口径——批准依据是责任人对话直接指示）。
- 条目数据：`items.py` / `items_en.py` 追加 B-26（zh/en 各 1 落点：基线 L136 整行 `replace`；当前文件该行位于 L145）。

### 2. 落盘与对账

```
apply_items.py --ids B-26 --dry-run（zh-Hans / en）→ 各 1 落点 OK replace
apply_items.py --ids B-26 --apply（zh-Hans / en）→ 各写入 guides/daily-use/sessions.md 1 行
git diff --stat -- aixcoding/manual/ → 2 files changed, 2 insertions(+), 2 deletions(-)
grep -c 'glm-4\.6' aixcoding/manual/{zh-Hans,en}/guides/daily-use/sessions.md → 0 / 0
verify_items.py（全量重放）→ zh-Hans: ids=50 files=21 identical=21 different=0；en: ids=47 files=20 identical=20 different=0；unexplained: none
（zh ID = A-01~19 + B-01~26 + D-01~03 + E-01~02；en 无 B-04 / B-22，含 B-26）
```

### 3. 重出（备份 `_工作底稿\backup-before-B-26（删 glm-4.6 示例）\`：定稿 md/html/pdf + 两个无超链接版）

- `build_manual_final.py`：先以 `--source e64b50cb --version 0.41.0 --prev <备份> --check <备份>` 复现逐字节一致（CHECK OK）；再以 `--source worktree --version 0.41.0 --prev <备份> --out <定稿>` 生成：`groups=7 chapters=24 revision rows=8 lines=4598 bytes=370097`；与备份 `diff` 仅 L435 一行（sessions 章“模型配置”行），其余零差异。
- `build_nolink_variants.py --out-dir <0.41.0更新后>`：无超链接版 4527 行 / 363361 字节；粘贴用版 4589 行 / 364171 字节；两份 `glm-4.6` 0 命中。
- `make_pdf.py`：md2html → HTML 243315 字节；**Edge 无头打印在脚本进程退出后才异步落盘**，脚本即时 `exists()` 检查报“PDF 未生成”，稍候文件实际出现且稳定（4,876,188 字节、96 页、尚无书签）——这是 `make_pdf.py` 的竞态（未改脚本，按文件稳定后补书签处理；可作后续脚本改进点）。`add_bookmarks.py` 补书签并自校验通过：**96 页、36 条书签（7 部 / 24 章 / 5 节）、`/PageMode /UseOutlines`**；文本层 `glm-4.6` 0、`tmux` 0、`/think` 4、`快速启动 AIxCoding-CLI` 2。

### 4. 门禁

- `audit_manual.py`（新定稿为基准）：基准章数 24 / 映射 24、4 份 skill 拷贝已核对一致、审计通过。
- `check_links.py`（定稿）：内锚引用 165 / 失效 0 / 第三方外链 0 / 裸 URL 5，PASS。
- `check_docs.py --closure`：OK（44 ADR / 71 design / 70 self-review）。

### 5. 提交

- 显式路径提交：`aixcoding/manual/zh-Hans/guides/daily-use/sessions.md`、`aixcoding/manual/en/guides/daily-use/sessions.md`、本批次 `plan.md`、`verification.md`；未纳入 `user-manual-v0.38.2/` 四份与 `aixcoding-launch.py`；**未 push**（等责任人授权）。
- 后续：责任人 2026-12-29 授权 push——`origin/docs/user-manual-v0.41.0` = `7ae1aed8e`；PR **#204** 建立。

## 2026-12-29 PR #204 首轮评审 Finding-1 修正（快速启动章启动提示）

### 1. 评审输入与事实核实

PR #204 首轮评审（Comment，建议修正后合并；评审版本 `7ae1aed8`，目标基线 `2ec36910`）：

- **Finding-1**：`aixcoding/manual/{zh-Hans,en}/guides/running/cli.md:13` 的 `Starting AIxCoding-CLI...` 与实际程序不一致——`src/chrys/app/cli/app.py:47` 写 `Starting {APP_DISPLAY_NAME}...`，`src/chrys/foundation/branding.py:8` 定义 `APP_DISPLAY_NAME = "AIxCoding"`；且该提示仅当 `sys.stderr.isatty()` 时输出（`app.py:45`，`--help/--version` 与 `TEXTUAL_DRIVER` 时跳过）。
- **Finding-2**（非手册）：PR 正文变更导览仍列 `B-01~25`，应为 `B-01~26`（合计 19+26+3+2=50）。

### 2. 改动（Finding-1）

- zh `guides/running/cli.md` L13：`屏幕先显示 \`Starting AIxCoding-CLI...\`，随后进入加载界面。看到输入栏和顶栏，就说明启动成功了。` → `启动时，终端可能短暂显示 \`Starting AIxCoding...\`。看到输入栏和顶栏，就说明启动成功了。`（评审建议文本）
- en `guides/running/cli.md` L13：`The screen first shows \`Starting AIxCoding-CLI...\` and then the loading screen. When you see the input field and the top bar, AIxCoding-CLI has started.` → `When it starts, the terminal may briefly show \`Starting AIxCoding...\`. When you see the input field and the top bar, AIxCoding-CLI has started.`
- 条目与清单：`items.py` / `items_en.py` 的 E-01 全文同步；清单先备份 `_工作底稿\change-list.before-PR204-F1（责任人填写版快照9）.md`，E-01 的 zh / en 引文各改 1 行并加“评审处置”1 行。
- 对账：`verify_items.py` 全量重放——zh `ids=50 files=21 identical=21`；en `ids=47 files=20 identical=20`；无未解释改动。

### 3. 重出（备份 `_工作底稿\backup-before-PR204-F1（评审 Finding-1 修正）\`）

- `build_manual_final.py --source worktree --version 0.41.0 --prev <备份定稿> --out <定稿>`：`groups=7 chapters=24 revision rows=8 lines=4598 bytes=370087`；与备份 `diff` 仅 L551 一行。
- 无超链接版：4527 行 / 363351 字节；粘贴用版 4589 行 / 364161 字节。
- PDF：`make_pdf.py` 仍现 Edge 异步落盘（脚本即时检查报“PDF 未生成”，5 秒后文件出现，4,876,166 字节、96 页、无书签）；`add_bookmarks.py` 补书签自校验通过：96 页、36 书签（7 部 / 24 章 / 5 节）、`/PageMode /UseOutlines`。文本层：`Starting AIxCoding...` 1（新句）、`Starting AIxCoding-CLI...` 1（**`start/getting-started.md` L84 旧句，基线既有，不在 Finding-1 范围，未擅改——待责任人定**）、`glm-4.6` 0、`tmux` 0。

### 4. 门禁

`audit_manual.py`（新定稿为基准）：24 章映射、4 份 skill 拷贝一致、审计通过；`check_links.py` 定稿 PASS（165 / 0 / 0）；`check_docs.py --closure` OK；`pytest tests/foundation/test_documentation.py aixcoding/tests/tools/test_ci_impact.py -n0 -q` → **99 passed**。

### 5. 提交与待办

- 显式路径提交（zh/en `cli.md` + 批次 `plan.md` / `verification.md`）并推送；PR 描述更新（Finding-2）由责任人在 GitHub 页执行（本机无 gh CLI）。
- 范围外同句提示：`aixcoding/manual/{zh-Hans,en}/start/getting-started.md` L84（`AIxCoding-CLI 会先显示 \`Starting AIxCoding-CLI...\`…`）与桌面《AIxCoding-CLI快速上手手册》L28 同句——待责任人拍板是否一并修正。

## 2026-12-29 B-27：开始使用章启动提示句同口径修正（Finding-1 范围外同句）

### 1. 起因与核实

- PR #204 Finding-1 范围外同句：`start/getting-started.md` zh/en L84 与桌面《AIxCoding-CLI快速上手手册》L28 仍写 `Starting AIxCoding-CLI...`（0.38.3 基线既有）；责任人 2026-12-29 拍板“改”。
- 口径同 Finding-1：`src/chrys/app/cli/app.py:47` + `src/chrys/foundation/branding.py:8`（`APP_DISPLAY_NAME = "AIxCoding"`），仅 `sys.stderr.isatty()` 时输出。

### 2. 改动与登记

- zh `start/getting-started.md` L84：`AIxCoding-CLI 会先显示 \`Starting AIxCoding-CLI...\`，并在准备期间显示加载界面。进入主界面后，主界面会继续显示加载状态，直到智能体准备就绪。` → `启动时，终端可能短暂显示 \`Starting AIxCoding...\`，并在准备期间显示加载界面。进入主界面后，主界面会继续显示加载状态，直到智能体准备就绪。`
- en `start/getting-started.md` L84：`AIxCoding-CLI first prints \`Starting AIxCoding-CLI...\` and shows a loading screen while it gets ready. When the main screen appears, it keeps showing that it is loading until the agent is ready.` → `When AIxCoding-CLI starts, the terminal may briefly show \`Starting AIxCoding...\`, and a loading screen appears while it gets ready. When the main screen appears, it keeps showing that it is loading until the agent is ready.`
- 桌面 `AIxCoding-CLI快速上手手册.md` L28：`屏幕先显示 \`Starting AIxCoding-CLI...\`，随后进入加载界面。看到输入栏和顶栏，就说明启动成功了。…` → `启动时，终端可能短暂显示 \`Starting AIxCoding...\`。看到输入栏和顶栏，就说明启动成功了。…`（先备份 `_工作底稿\backup-before-B-27（快速上手提示同句修正）\AIxCoding-CLI快速上手手册.md`）。
- 清单：先备份 `_工作底稿\change-list.before-B-27（责任人填写版快照10）.md`；B-26 之后、D 类之前原位插入 B-27 块。`items.py` / `items_en.py` 追加 B-27（GS L84 整行 replace；基线 L84 与当前 L84 逐字一致）。
- `apply_items.py --ids B-27 --dry-run / --apply`：zh/en 各 1 落点、0 错误；`grep -rn 'Starting AIxCoding-CLI' aixcoding/manual/` → 0。

### 3. 对账与重出（备份 `_工作底稿\backup-before-B-27（快速上手提示同句修正）\`）

- `verify_items.py` 全量重放：zh `ids=51 files=21 identical=21 different=0`；en `ids=48 files=20 identical=20 different=0`；无未解释改动。
- `build_manual_final.py --source worktree --version 0.41.0 --prev <备份> --out <定稿>`：lines=4598 bytes=370093；与备份 `diff` 仅 L180 一行。
- 无超链接版：4527 行 / 363357 字节；粘贴用版 4589 行 / 364167 字节。
- PDF（`make_pdf.py` Edge 异步落盘——约 7 秒后出现，4,876,072 字节；`add_bookmarks.py` 补书签自校验）：96 页、36 书签（7 部 / 24 章 / 5 节）、`/PageMode /UseOutlines`；文本层 `Starting AIxCoding...` 2、`Starting AIxCoding-CLI...` 0、`glm-4.6` 0、`tmux` 0、`/think` 4。

### 4. 门禁与提交

- `audit_manual.py`（新定稿为基准）：24 章映射、4 份 skill 拷贝一致、审计通过；`check_links.py` 定稿 PASS（165 / 0 / 0）；`check_docs.py --closure` OK；`pytest tests/foundation/test_documentation.py aixcoding/tests/tools/test_ci_impact.py -n0 -q` → 99 passed。
- 显式路径提交（zh/en `start/getting-started.md` + 批次 `plan.md` / `verification.md`）并推送。

## 2026-12-29 CI macOS runner 红项排查与解决（合并主干使分支不落后）

### 1. 现象

PR #204 提交 `f344b253` 的 23 个 check-run 中 7 项红：3 failure（`AIxCoding quality gate`、`AIxCoding upstream gate`、`ci / Test (macos)`）+ 4 cancelled（`Guard hooks (macos-latest)`、`ci / Unix shard (macos/core|1/tui|2/tui)`）。多次 Re-run failed jobs（attempt 3/4/7/9）仍同。

### 2. 定位（API 数据实测）

- 所有 macOS job 从未获得 runner（`runner=None`，结论 cancelled）；run #537 annotations：`The job was not acquired by Runner of type hosted even after multiple attempts`、`Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times`、`Internal server error. Correlation ID: …`。同一提交非 macOS job 全部 success（govern、Custom tests ubuntu/windows、Guard hooks ubuntu/windows、ci linux/windows 各 shard、Architecture and lint、Build、filter）——与改动无因果。
- 同期其他分支同症状：`feat/headless-mode-ban`（runs 52480456169 / 52480456226）、`main_aixcoding_cli`（run 52480472552）同样因 macOS runner 缺失红 → 仓库/平台级 macOS runner 容量问题。
- **为何 docs-only PR 会触发 macOS**：workflow filter 用 `git diff "${{ github.event.pull_request.base.sha }}" HEAD`（取 base 分支当前 tip，非 merge-base）。本分支基点 `8ce0eff8` 之后主干已前进到 `91596677`（#203/#200/#205 等改了源码/工作流），两点 diff = 104 文件（含源码）→ `test_touched=true`、`guard_touched=true`、`upstream_touched=true` → 触发 guard(macos) 与 upstream ci 的 macOS 分片；而 macOS runner 无法分配 → fail-closed gate 红。

### 3. 解决：将主干合入分支

- `git merge --no-edit origin/main_aixcoding_cli`（基线 `91596677`）：无冲突，merge commit `9709d1d3`。
- 合并后 `git diff --name-only origin/main_aixcoding_cli HEAD` = **47 文件**（仅 `aixcoding/manual/` + 本批次文档）；本地复算分类器：`ci_impact.py --domains` → `test_touched=false / guard_touched=false`；`ci_impact.py <files>` → `upstream_touched=false` → test / guard / upstream 矩阵按 scope skip，两个 gate 走 `skipped` 绿路，不再依赖 macOS runner；`govern`（ruff / check_docs --closure / gen_customizations --strict / R2-R3）照常运行。
- 说明：filter 的 base.sha 口径属既有设计；本次不改 workflow/工具（不属于手册批次）。后续如主干再前进，保持分支合入最新主干即可。

### 4. 推送

- 推送 `9709d1d3` + `8918cb7a` 至 `origin/docs/user-manual-v0.41.0`（责任人确认后已推送）；新 run 52548512301（Tests）/ 52548512395（Upstream）按 scope skip 全绿：`filter` / `govern` / `AIxCoding quality gate` / `AIxCoding upstream gate` success，Custom tests / Guard hooks / ci skipped；8 个 check-run 无红项。

## 2026-12-30 PR #204 三轮评审 blocker-1 修正（工作流命令行一致性，B-28）

### 1. 评审输入与事实核实

PR #204 三轮评审结论 Request Changes（评审版本 `8918cb7a`，实际目标基线 `91596677`）：blocker-1 工作流手册与目标分支行为冲突——目标分支已并入 headless-mode-ban 启动守卫，明确禁止 `workflow run`；评审实测 `workflow list/validate --help` exit=0、`workflow run --help` 与执行 exit=2（输出“无头模式已禁用。”）。代码：`src/chrys/app/aixcoding/startup/command_guard.py:60-75`（拒绝 `run`、`workflow run`/`workflows run`/`workflow -- run`、`rsi eval|optimize`，退出码 2）。建议 1–6：保留 list/validate；明确不支持 workflow run；指引至 TUI；删除/标注 CLI 运行示例并同步信任确认、会话加载、JSON 输出与重试配置说明；zh/en 成对并重出定稿/PDF；复跑链接与一致性校验。非阻断建议：PR 标题仍写 50 条（正文已 51 条）、plan.md Finding-2 勾选项未更新。

### 2. 改动与登记（B-28，zh / en 各 15 落点）

- `guides/running/workflows.md`：`ctx.ask` 句去“不支持通过无人值守的 CLI 运行”；第 11 节整节替换为“从命令行检查工作流”（说明无头模式已禁用、`workflow run` 输出“无头模式已禁用。”退出码 2、请在 TUI 运行；保留 `workflow list` / `workflow validate` 示例；删除“保存文本结果”“获取 JSON 结果”与全部 `workflow run` 示例）。
- `reference/workflows.md`：信任确认去 CLI 段（改 TUI 段落，“后续运行无需再次确认”）；模型选择去 CLI 加载会话句；`tools.builtins` 行去 CLI 句（保留“不支持待办跟踪（`todo_write`）”）；`NodeContext.emit` / `NodeContext.ask` 去 CLI 句；删除 CLI 文本模式限额段与 CLI 手动重试段；会话设置去 CLI `bypass` 句；运行结果去 `workflow run --json` 句；第 6 节加无头禁用说明；validate 句改为 TUI 信任确认；删除 `### aixcoding-cli workflow run` 整节（参数 / 多行输入 / 文本输出 / JSON 输出 / 节点诊断 / 错误处理与退出码）。
- `reference/settings.md`：`llm.retry.max_transient` 去“`aixcoding-cli workflow run` 为 `18` 次”说明（保留 TUI `10` 次）。
- 清单：先备份 `_工作底稿\change-list.before-B-28（责任人填写版快照11）.md`，在 B-27 之后、D 类之前原位插入 B-28 块。`items.py` / `items_en.py` 追加 B-28（15+15 落点，显式改前文本）。
- `apply_items.py --ids B-28 --dry-run / --apply`：zh/en 各 15 落点 0 错误。全量重放 `verify_items.py`：zh `ids=52 files=21 identical=21 different=0`；en `ids=49 files=20 identical=20 different=0`；无未解释改动。残留清扫：`--trust`/`--input`/`ask_unavailable`/旧锚点 0 命中；`workflow run` 仅保留于禁用说明。

### 3. 重出（备份 `_工作底稿\backup-before-B-28（PR204 三轮 blocker-1 工作流 CLI 修正）\`）

- 定稿：`build_manual_final.py --source worktree --version 0.41.0 --prev <备份> --out <定稿>` → `lines=4429 bytes=360757`（-169 行）；与备份 diff 203 行（含删除 110/123 行等）。
- 无超链接版：4358 行 / 354026 字节；粘贴用版：4420 行 / 354836 字节。
- PDF（`make_pdf.py` Edge 异步落盘约 4 秒后出现，4,726,386 字节；`add_bookmarks.py` 自校验）：**92 页**、36 书签（7 部 / 24 章 / 5 节）、`/PageMode /UseOutlines`；文本层 `workflow run` 2（均为禁用说明）、`--trust` 0、`无头模式已禁用` 2、`Starting AIxCoding...` 2、`/think` 4。
- 《内容增量》更新（读数经独立重算一致）：行数 4417→4429（+12，+0.27%）、二级小节 124→128、全部标题 261→262、章 23→24、书签 35→36、页数 93→92；改“改名”说明、③ 工作流两行、④ 工作流参考行、⑤ 口播与「删除」节（新增 3 条 CLI 运行删除说明）。三份证据留档以 `refresh_evidence.py` 刷新（delta-analysis 160 行 / heading-diff 38 行 / final-diff 611 行）。

### 4. 门禁与提交

- `audit_manual.py`（新定稿为基准）：24 章映射、4 份 skill 拷贝一致、审计通过；`check_links.py` 定稿 PASS（163 内锚 / 0 失效 / 0 外链）；`check_docs.py --closure` OK。
- pytest：`test_documentation.py` **11 passed**（`--basetemp=C:/work/pytest_tmp_b28`）；`test_ci_impact.py` 组合跑在本机 `WinError 448 无法遍历该路径（不受信任的装入点）` 报错于测试创建的符号链接（环境问题，非改动引入；同一命令此前 99 passed）。
- 显式路径提交（zh/en 3 文件共 6 个 + 批次 `plan.md` / `verification.md`）并推送；PR 标题/描述（52 条 / B-01~28）拟稿交责任人更新。
