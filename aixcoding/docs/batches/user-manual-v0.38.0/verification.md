# 验证记录：0.38.0 手册内容同步（user-manual-v0.38.0）

> 活文档（不签认）。交付证据（R7）：实际执行的命令与输出摘要。每次验证追加一节，**不删旧记录**；真实性由双 AI 自审与评审抽查保障。
> 合并/汇编/自检脚本为一次性临时脚本（`%TEMP%\rebuild_*_step*.py`、`assemble_manual_v038.py`、`validate_tree_v038.py`），不入库；下文保留可复跑的最小命令。

## 2026-11-30 官方来源取得

命令：

```
curl.exe -L --retry 2 --connect-timeout 15 -o %TEMP%\icode-v0.38.0.tar.gz https://api.github.com/repos/<上游>/tarball/v0.38.0
tar -xzf %TEMP%\icode-v0.38.0.tar.gz -C %TEMP%\icode-v038
git archive v0.35.2 docs | tar -x -C %TEMP%\icode-v0352
```

结果：归档 12.6 MB，解出归档目录（名称含提交短哈希 1fe4b1c）下的 `docs\`。`git fetch` 上游 tag 时本机连接被重置（报 RPC 失败），改用归档。
官方改动范围（中文侧）：`28 files changed, 843 insertions(+), 212 deletions(-)`；`index.yaml` 新增 `rsi` 叶子。

## 2026-11-30 三方合并与冲突分类

命令：`git merge-file --diff3 -p <定制版> <官方0.35.2> <官方0.38.0>`（逐文件），再按"定制版相对基线是否只做了品牌/术语替换"分类冲突块。

结果：diff3 共 **104 个冲突块**，其中 46 个被标为"定制版差异不止品牌替换"；逐块人工复核后，真正需保留的定制口径 5 类（`.env` 段、`otel.sensitive_data` 键数、审批超时只留 TUI、"模型配置"窗口名加引号、开始使用删"配置模型"节），其余取官方后重放规则。

## 2026-11-30 首版定稿的独立评审（驱动重建）

结果（评审 AI，责任人转述）：首版"不建议直接交付"——客户可见 8 类、内容丢失或未跟上官方 10 处、小节编号乱 9 处、段落粘连 53 处。根因定位 4 个：
1. 正则解冲突块时吞掉块尾换行（45 处粘连的来源）；
2. 关键字整行删除（10 处内容丢失的来源）；
3. 品牌替换无词边界（`Unicode` 被改错）；
4. 合并后收尾未做全（重编号、版本号、修订历史行位置、链接转换）。

## 2026-11-30 管线重建后的定稿树自检

命令：`python %TEMP%\validate_tree_v038.py %TEMP%\manual-v038-final2 zh-Hans`（及 `en`）

结果（围栏感知；检查项：ACP/OTel/品牌残留、`## N.` 编号连续、标题/表格前后空行、相邻正文行、表格结尾竖线、空代码框、未闭合方括号、必含内容 10 项）：

```
zh-Hans  problems 0
en       problems 3  → 其中 2 处为文件名例外 icode-run.md 的链接目标，1 处为顶格代码块的相邻围栏误报（补空行后 0）
```

【2026-12-01 勘误】对仓库树复跑，第 3 处实为英文 `start/login.md` 缺章末分隔符（已补），见「2026-12-01 六件套自检复跑」节。

## 2026-11-30 汇编与链接断言

命令：`python %TEMP%\assemble_manual_v038.py` + `check_links.py <定稿md>`

结果：

```
written AIxCoding-CLI用户手册-v0.38.0.md chars 270132 chapters 32 lines 7272
   内锚引用: 266 | 失效: 0 | 第三方外链: 0 | 裸 URL: 43
结论: PASS
```

汇编脚本内置断言：无 `.md` 链接残留、无失效锚点、修订历史行恰插在 2026-11-19 行之后（计数 1）。

## 2026-11-30 PDF 与书签

命令：`md2html.py` → Edge `--headless=new` 无头打印 → `add_bookmarks.py` → pypdf 抽验

结果：

```
书签写入完成：50 条（7 部 / 32 章 / 11 节），页数 150
pages 150 | toc_links 32 | outline 14 | pagemode /UseOutlines
```

文本层复检：`Unaixcoding-cli` 0、`####` 0、` || ` 0、`rsi_optimizer` 0、`uv tool` 0、`ACP` 0、`OpenTelemetry` 0、`0.35.2` 3（均为修订历史行）；目录页不含修订历史行；"句号后紧跟步骤编号"粘连样例 0。
渲染抽查：第 2、3、16、42、44、56、69、72、75、114、150 页——修订历史 4 行在表内、工作区命令表两行恢复、"配置记忆"步骤 4 独立、路由表无 `rsi_optimizer`、5 个代码块均为代码框。

## 2026-11-30 manual 与 docs 同步范围

命令：

```
git diff --shortstat -- aixcoding/manual
git diff --shortstat -- docs
git diff --no-index --stat <官方归档>/docs docs
```

结果：

```
manual: 57 files changed, 1305 insertions(+), 789 deletions(-)   （zh-Hans 32 章 + en 32 章，index.yaml 不变）
docs:   55 files changed, 896 insertions(+), 420 deletions(-)    （另新增 docs/{zh-Hans,en}/guides/running/rsi.md 未跟踪）
tarball-vs-repo docs diff lines: 0                               （镜像与官方 v0.38.0 归档零差异）
```

## 2026-11-30 手册门禁

命令：`audit_manual.py --root <仓库根> --pdf <定稿md>`、`check_docs.py`、`gen_customizations.py --strict`、`pytest tests\foundation\test_documentation.py`

结果：

```
=== 审计通过：内容与基准逐章一致，锚点/外链/品牌/目录全绿 ===
check_docs: OK
gen_customizations: check OK — 106 registration row(s) / 154 marker(s) across 20 design(s), 24 retired id(s), 0 warning(s)
11 passed
```

## 2026-11-30 第二轮独立评审与处置

结果：评审 AI 把首版 md 原样还原后与重建版逐行对比（138 个改动块全部读过），上一轮清单各项核实为 0；`audit_manual.py`、`check_links.py`（266 / 0）复核通过。新报 2 处：
- Python 扩展「安装扩展」只剩一种安装方式 → 补回"作为 Python 包安装"条，只删 uv 命令与说明（中英）；
- 5 个列表内缩进代码块在 PDF 中未排成代码框（0.35.2 版即存在）→ 顶格并补空行（中英），PDF 渲染核对第 72、75、150 页。
增量清单两处小出入（二级小节计数口径、会话章改动未逐项列）已修正。

## 2026-11-30 桌面交付

- `Desktop\用户手册\20261130\0.38.0更新后\`：MD + PDF（中间 HTML 已清）
- `Desktop\用户手册\20261130\0.38.0版本\`：官方汇编基线
- `Desktop\用户手册\20261130\AIxCoding-CLI用户手册内容增量（0.35.2→0.38.0）.md`
- 首版有缺陷 PDF 的备份：`%TEMP%\flawed-v038-before-rebuild.pdf`

## 2026-12-01 批次门禁（六件套回写后）

命令：

```
uv run python aixcoding/tools/check_docs.py
uv run python aixcoding/tools/check_docs.py --closure
uv run python aixcoding/tools/gen_customizations.py --strict
uv run python aixcoding/tools/docs_report.py
```

结果：

```
check_docs: scanned 27 ADR(s), 49 design(s), 48 self-review(s) under aixcoding/docs
check_docs: OK
  ERROR aixcoding/docs/batches/user-manual-v0.38.0/design.md: draft decision/review document is forbidden by closure
  ERROR aixcoding/docs/batches/user-manual-v0.38.0/self-review.md: draft decision/review document is forbidden by closure
check_docs: FAILED with 2 error(s)
gen_customizations: check OK — 106 registration row(s) / 154 marker(s) across 20 design(s), 24 retired id(s), 0 warning(s)
docs_report: 已列出 user-manual-v0.38.0 六件
```

`--closure` 的 2 个错误是预期内的：两份签认文档仍为草案，closure 是合并前检查，责任人签认后转绿。

环境副作用：`uv run` 发现 `.venv` 与锁文件不一致，自动删除并重建了 `.venv`（`Installed 115 packages`）。重建后复跑手册契约测试 26 passed，见下节。

## 2026-12-01 推送前自检（verify.py --smart）

命令：

```
uv run python aixcoding/tools/verify.py --smart --paths aixcoding/manual aixcoding/docs/batches/user-manual-v0.38.0 docs
```

结果：**FAILED（exit 1）**。

```
custom    failed  exit 1; =========== 1 failed, 761 passed, 56 skipped, 147 errors in 58.23s ============
upstream  passed  exit 0; Smart Test found no applicable pytest tests for these non-runtime changes.
```

失败明细：`FAILED aixcoding/tests/auto_update/test_dialog.py::test_force_upgrade_is_single_option_and_holds_shut`；97–147 个 ERROR 分布在 `auto_update`、`auth`、`internal_installer`、`llm`、`mock`、`tools` 八个测试文件（两轮并跑数量不同），报错均为

```
UnicodeDecodeError: 'utf-8' codec can't decode byte 0xc4 in position 1942: invalid continuation byte
```

原因定位（本机环境，非本批次引入）：

- xdist 并行时，工作子进程的输出里混入了非 UTF-8 字节——本机 safe-delete 钩子清理 pytest 临时目录的提示（`[safe-delete][SAFE_DELETE_BULK_CONFIRM_REQUIRED] {"count":1919,...}`），以及 mock 更新服务器的 `ConnectionAbortedError: [WinError 10053]`（系统错误文本为 GBK 编码的中文）；xdist 按 UTF-8 解码失败，这些用例即记为 ERROR。
- 交叉验证 1：上述 FAILED 用例与一个 ERROR 用例（`tools/test_verify.py::test_smart_forwards_paths`）各自单跑，**均通过**。
- 交叉验证 2：定制套件串行运行（`-n0`）**835 passed, 56 skipped in 253.65s**，无失败。
- 失败用例所在模块（更新对话框、安装脚本、鉴权、工具测试）不读取 `aixcoding/manual/` 与 `docs/`，与本批次改动无因果；两轮并跑的 ERROR 数量不同（147 / 97）也说明是时序性输出污染。

结论：**本批次未改任何 Python 文件，定制套件串行全绿；`verify.py --smart` 在本机因并行输出污染为红，属本机环境差异。** 该自检未取得"全绿"，不据此报告"可提交"，由责任人裁决是否据此放行。

## 2026-12-01 手册契约测试（.venv 重建后复跑）

命令：

```
uv run pytest tests/foundation/test_documentation.py tests/orchestration/invoker/test_documentation.py tests/orchestration/workflows/test_documentation.py tests/service/context/providers/test_documentation.py -q --basetemp=%TEMP%\pt-doc-v038
```

结果：`26 passed in 29.14s`（basetemp 置于 TEMP，仓库树无残留）。

## 2026-12-01 工作区范围核对

命令：`git status --short`

结果：改动 = `aixcoding/manual/`（57 文件）、`docs/`（55 修改 + 2 新增）、`aixcoding/docs/batches/user-manual-v0.38.0/`（6 新增）；此外只有未跟踪的 `aixcoding-launch.py`（本地启动器，不提交）。无 `src/`、`tests/`、`pyproject.toml`、`uv.lock` 改动。

## 2026-12-01 六件套自检复跑（勘误、修复与可复跑命令）

开发 AI 自查（非独立评审），发现与处置：

| # | 问题 | 处置 |
|---|---|---|
| 1 | 批次文档含品牌字样：本文件 3 处（归档目录全名、绝对路径 2 处） | 改为"归档目录（含提交短哈希）"与相对/占位路径 |
| 2 | 自检结论只靠 `%TEMP%` 一次性脚本，证据不可复跑 | 补本节"最小可复跑命令"，输出均为本日实跑 |
| 3 | 英文 `start/login.md` 缺章末分隔符 `---`（上一版即如此；中文侧有） | 补 `---` 对齐中文侧；英文树自检由 3 降为 2（仅剩文件名例外 `icode-run.md` 的链接目标） |
| 4 | 记录不准：渲染抽查页多列第 130 页（未实际查看）；英文自检第 3 处归因写错；test-plan 必含内容清单写"7 项"（实为 10 项）；design 未注明 104 个冲突块为中文侧口径；`git fetch` 报错为非逐字引文 | 均已更正（旧记录加【勘误】指针，不删节） |
| 5 | `git status` 文件数与 `git diff --shortstat` 不一致 | 定位为换行符差异，见本节第 4 条命令 |

保留的品牌子串（不可避，承接上一批次先例）：`Unicode` / `UnicodeDecodeError`（单词子串）、`\bicode\b` 规则文本、临时文件名 `%TEMP%\icode-*`、文件名例外 `icode-run.md` 与 `what-is-icode.md`（仅出现在换行符差异清单里）。

### 最小可复跑命令（仓库根执行）

1. manual 树品牌/禁用词计数（PowerShell，默认不区分大小写）：

```
Get-ChildItem aixcoding/manual -Recurse -Filter *.md | Select-String -Pattern '<模式>' -AllMatches | % { $_.Matches.Count } | Measure-Object -Sum
```

```
\biCode\b（区分大小写）   0        \botel\.        0
\bICODE_[A-Z]+\b          0        uv tool         0
\bACP\b                   0        rsi_optimizer   0
OpenTelemetry             0        Unaixcoding     0
```

不区分大小写的 `\bicode\b` 命中 2 处，均为链接目标 `../running/icode-run.md`（文件名例外）。

2. 小节编号（围栏外未编号的 `##` 标题数；Select-String 会把代码框内的 `## words` 等误报，须围栏感知）：

```
python -c "import pathlib,re
for lang in ('zh-Hans','en'):
    bad=[]
    for p in sorted(pathlib.Path('aixcoding/manual',lang).rglob('*.md')):
        f=False
        for i,l in enumerate(p.read_text(encoding='utf-8').splitlines(),1):
            if l.startswith('```'): f=not f; continue
            if not f and re.match(r'## (?!#)(?!\d+\. )',l): bad.append(l)
    print(lang,len(bad))"
```

结果：`zh-Hans 0` / `en 0`。

3. 修改后复跑门禁三件（`audit_manual.py` 未传 `--root` 时默认取仓库根）：

```
=== 审计通过：内容与基准逐章一致，锚点/外链/品牌/目录全绿 ===   exit 0
   内锚引用: 266 | 失效: 0 | 第三方外链: 0 | 裸 URL: 43   结论: PASS   exit 0
check_docs: OK   exit 0
```

4. 工作区范围（`git status --short` 共 135 行）：

| 位置 | `git status` 标 M | 有内容差异（`git diff --numstat`） | 仅换行符差异 |
|---|---|---|---|
| `aixcoding/manual/` | 64 | 58（zh 27 + en 31） | 6 |
| `docs/` | 67 | 55 | 12 |
| 未跟踪 | 4：`aixcoding-launch.py`、批次目录、`docs/{zh-Hans,en}/guides/running/rsi.md` | — | — |

仅换行符差异的 18 个文件：工作区为 LF、`core.autocrlf=true`，规范化后与索引内容相同，`git diff` 无输出；manual 侧 6 个 = `en/start/what-is-icode.md`、`zh-Hans/start/{login,what-is-icode}.md`、`zh-Hans/guides/configuration/themes.md`、`zh-Hans/guides/running/terminal-status.md`、`zh-Hans/reference/tool-kinds-and-names.md`；docs 侧 12 个 = 中英各 6 个：`guides/configuration/themes.md`、`guides/running/terminal-status.md`、`reference/opentelemetry.md`、`reference/themes.md`、`reference/tool-kinds-and-names.md`、`start/what-is-icode.md`。暂存时不会产生内容变更，本批次不做 git 写操作，留待提交时自然消除。

5. 修复后的改动量：`aixcoding/manual` 58 files changed, 1307 insertions(+), 789 deletions(-)（比上节多英文 `login.md` 的 +2 行）；`docs/` 不变；`docs/` 与官方归档 `git diff --no-index` 仍为 0 行。

## 2026-12-01 wheel 重建与捆绑校验

前置：`check_docs.py --closure` 在 design.md / self-review.md 签认（2026-12-01，赵阔）后复跑转为 **OK**（此前 2 个草案错误消除）。

命令与结果：

```
.venv python -m hatchling build           （uv build 与 check_wheel.py 子进程被本机 SAC 拦 WinError 4551，0.35.1 批次已知；hatchling 临时 uv pip 装、用完即卸）
  → dist\icode_tui-0.35.2-py3-none-any.whl  6,988,273 bytes   MD5 AEC2C18825EE44B6E47868A50B2DA332
  → dist\icode_tui-0.35.2.tar.gz            15,007,132 bytes
产物已复制 C:\work\产物\（发布制品统一存放路径）
```

捆绑校验（wheel 内 `chrys/app/tui/screens/guides/_docs/`，源 = `aixcoding/manual`，定制点 C154）：**65 = 65 逐文件 MD5 一致，diff 0**（64 篇 md + index.yaml）。内容抽查（zh 侧拼接文本）：`在终端中使用工作区命令` 2、`rsi_optimizer` 0、`RSI 实验` 0、`0.38.0` 5、`bypass` 10。

实装校验（`C:\work\icode-wheel-test\.venv` 重装 0.35.1→0.35.2）：实装 `_docs` 64 md + index.yaml 存在，0.38.0 标记同上全命中；`aixcoding-cli --version` 烟测输出 `0.35.2`（exe 直跑被 SAC 拦，经 python 入口执行）。`check_wheel.py` 的正式输出仍以 Linux CI 为准（承接 0.35.1 批次遗留，不改 CI 桥接）。`dist/` 为 gitignored，不入工作区改动。

## 2026-12-01 F8 实机验证（责任人自测）

方法：重启 TUI 按 F8，目录树导航核对（F8 界面无搜索框，`test-plan.md` 原步骤写"搜索"已修正为目录树导航）。

结果（责任人 2026-12-01 逐项确认）：

| 检查点 | 结果 |
|---|---|
| 目录 32 章、无「RSI 实验」章 | ✓（未找到 RSI 为预期——裁决 #3 不收录） |
| 「工作目录」章小节「在终端中使用工作区命令」 | ✓ 存在 |
| 「构建信息查询」章示例版本号 | ✓ 0.38.0 |
| 模型配置章路由表无 `rsi_optimizer` 行 | ✓ 无 |

**结论：F8 实机验证通过。** 本地 F8 经 `CHRYS_DOCS_ROOT`（`aixcoding-launch.py`）读 `aixcoding/manual`，与安装版 wheel 捆绑文档同源。

## 2026-12-01 提交与推送（责任人授权）

流程：先 `git pull --ff-only` 快进 `main_aixcoding_cli`（`bfaf57fb → a0529a56`，67 个新提交，与工作区改动零重叠，拉取后 `check_docs --closure` / `gen_customizations --strict` 复跑 OK）；从最新基线建分支 `docs/user-manual-v0.38.0`（命名规范 `docs/xxx`，承接上一批 `fork/user-manual` 违规命名的纠正要求）。

暂存核验：显式 `git add` 三个路径，**121 文件 = manual 58（en 31 + zh 27）+ docs 57（55 改 + 2 新增 rsi.md）+ 批次 6**，与登记范围一致；`aixcoding-launch.py` 未暂存；18 个仅换行符差异文件的幻影改动随暂存消失。

```
commit 2c0958b7 docs(user-manual): 手册同步官方 0.38.0——三方合并定稿、docs/ 镜像追平与批次文档（user-manual-v0.38.0）
121 files changed, 3601 insertions(+), 1209 deletions(-)
push → origin/docs/user-manual-v0.38.0（新建分支，已设跟踪）exit 0
```

提交后工作区仅剩未跟踪的 `aixcoding-launch.py`（本地启动器，永不提交）。

待办：建 PR（base=`main_aixcoding_cli`）与 CI 复核。

## 2026-12-03 安装章节修订（补登）

- commit 9bf7f8ed docs(user-manual): 安装章节瘦身、下载地址更新为现行域名并补回 macOS 在线安装指引
- commit e321a336 docs(user-manual): 安装节删去不可浏览的根地址行，地址随安装命令自带（中英同步）

两次修订各 2 文件（zh-Hans/en 的 `start/getting-started.md`），中文安装章节与桌面 `20261203\0.38.0更新后\AIxCoding-CLI用户手册.md` 逐字一致（2026-12-09 复核）。

## 2026-12-09 PR 瘦身与评审处置（PR #171）

- **docs/ 剥离**：责任人裁决 PR 不携带 `docs/` 镜像变更（main 侧已由 upstream-merge-v0.38.0 批次追平至官方 0.38.0，`pyproject.toml` version="0.38.0"）。commit 3119ca5d 将分支 docs/ 整目录还原为分叉点 `a0529a56` 版本；剥离后分支 vs 分叉点 docs/ 差异 = 0，PR diff = 64 文件（manual 58 + 批次 6），上游文件数 = 0。
- **独立评审**（CodeBuddy 子代理 GLM，同模型族不同会话）：裁决 Request changes——B-1/B-2/B-3 须合并前处置，S-1～S-4 交责任人裁决；无 blocker 级缺陷。
- **修复落地（2026-12-09 责任人选定范围：B-1/B-2/S-1/S-2）**：
  - B-1：中英 `start/getting-started.md` 测试包安装命令改为管道式 `curl -fsSL http://aicoding.s.bocsys.cn/…/install.sh | bash -s -- --channel test`（原 `bash install.sh --channel test` 在管道式安装后必失败）
  - S-1：5 个 en 文件共 15 处 `Skill`/`Skills` 句首/标题/`"Skills" tab` 大写还原（官方 v0.38.0 原文均大写，属品牌机械替换事故）
  - S-2：en `start/getting-started.md` "working directory managed with Git" 还原为 "project managed with Git"（与中文"项目"对齐）
  - B-2：批次文档回写（requirements 目标/验收项、plan 状态与待办、design R2 剥离备注与两条风险加注；design 不重签，重签事宜待责任人裁定）
  - B-3：PR 描述修正——#308 系上游 openJiuwen-ai/iCode 编号（镜像机器人），主干追平载体为 upstream-merge-v0.38.0 批次；补变更导览与回滚方式（由责任人网页更新）
  - S-3：中文 `reference/settings.md` Buddy 键对齐官方——表格行改 `model.role.buddy`/`CHRYS_MODEL_PROFILE_BUDDY` 并补迁移说明段（英文侧此前已是新键，评审“英文同”表述有误）；S-4：中英 `start/getting-started.md` 补 `install.sh --from` 离线安装用法（2026-12-09 责任人裁决：两项均修）。获取地址：初稿曾借用 12-08 版（已撤回）的下载页 `aicoding.s.bocsys.cn/homepage/#/homeDown/index`，经责任人指认该版本已撤回且实测 HTTP 502，已撤销该地址句（12-10）；离线包获取渠道口径待责任人给出后补充

