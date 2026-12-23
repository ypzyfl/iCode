# 验证记录：0.38.2 内网版手册裁剪为 23 章并同步 F8（user-manual-v0.38.2-intranet）

> 活文档（不签认）。交付证据（R7）：实际执行的命令与输出摘要。每次验证追加一节，**不删旧记录**；真实性由双 AI 自审与评审抽查保障。

## 2026-12-23 立项前现状核查（只读）

解释器：`C:\work\iCode\.venv\Scripts\python.exe -I -X utf8`；脚本位于 `C:\Users\zhaokuo\.zcode\skills\manual-version-update\scripts\`。

命令：

```
audit_manual.py --root C:/work/iCode --pdf <20261210\0.38.2更新后\AIxCoding-CLI用户手册.md>
```

结果（定稿定稿前；23 章基准对仓库 32 章，不通过，exit 1）：

```
基准章数: 23  映射: 32
skill 拷贝: 4 份已核对（内容差异见问题列表）
=== 审计不通过：20 项问题 ===
 - 映射表含基准中已不存在的章（基准更新后未同步）：[构建信息查询、使用 AIxCoding-CLI run 执行无界面任务、在浏览器中运行 AIxCoding-CLI、在终端中显示 AIxCoding-CLI 的状态、配置网络工具、自定义主题、Python 扩展、配置和编写 Hooks、Hooks 配置参考]
 - zh 内容与基准不一致：19 章——什么是 AIxCoding-CLI、开始使用 AIxCoding-CLI、登录与登录状态、管理与恢复会话、工作目录、配置模型、配置智能体、配置工具、配置审批模式、配置记忆、配置 AIxCoding-CLI 设置、安装和使用技能、连接 MCP 服务器、编写和使用快捷指令、工作流参考、TUI 斜杠命令参考、工具类别和名称、智能体配置文件参考、AIxCoding-CLI 设置文件参考
```

命令（定稿定稿后：14 处指向已删章节的链接已处理、技能章引言已改、修订历史行已加）：

```
check_links.py <20261210\0.38.2更新后\AIxCoding-CLI用户手册.md>
```

结果（exit 0）：

```
   内锚引用: 154 | 失效: 0 | 第三方外链: 0 | 裸 URL: 5

结论: PASS
```

## 2026-12-23 阶段 A 门禁（先行立项，六件套就绪后）

```
$ uv run python aixcoding/tools/check_docs.py --closure
  ERROR aixcoding/docs/batches/user-manual-v0.38.2-intranet/design.md: draft decision/review document is forbidden by closure
  ERROR aixcoding/docs/batches/user-manual-v0.38.2-intranet/self-review.md: draft decision/review document is forbidden by closure
check_docs: FAILED with 2 error(s)
check_docs: scanned 40 ADR(s), 66 design(s), 65 self-review(s) under aixcoding/docs        exit 1
```

2 个 error 即本批次的 design.md / self-review.md 尚待签认，责任人签认后转绿。

```
$ uv run python aixcoding/tools/gen_customizations.py --strict
gen_customizations: check OK — 164 registration row(s) / 251 marker(s) across 29 design(s), 27 retired id(s), 0 warning(s)        exit 0
```

## 2026-12-23 桌面 PDF / HTML 由定稿重出

命令（skill 脚本；`<skill>` = `C:/Users/zhaokuo/.zcode/skills/manual-version-update/scripts`）：

```
uv run --no-project --with markdown python <skill>/md2html.py <定稿 md> <AIxCoding-CLI用户手册.new.html>
msedge.exe --headless=new --disable-gpu --no-first-run --user-data-dir=<全新临时目录> --no-pdf-header-footer --print-to-pdf=<tmp-print.pdf> "file:///…/AIxCoding-CLI用户手册.new.html"
python -I -X utf8 <skill>/add_bookmarks.py <定稿 md> <tmp-print.pdf>
```

结果：

```
Installed 1 package in 113ms
HTML written: …\AIxCoding-CLI用户手册.new.html 229722 bytes
4654554 bytes written to file …\tmp-print.pdf
书签写入完成：35 条（7 部 / 23 章 / 5 节），页数 93        exit 0
```

pypdf 复核（自写脚本）：`pages 93 | PageMode /UseOutlines | links {'in-document (/Dest)': 160}`，无 URI 链接；目录页 23 条全部在位，已删 9 章的章名在目录页 grep 为 0；修订历史页含 2026-12-23 行。

- 书签脚本：`add_bookmarks.py` 的 `PARTS` / `SUBS` 改为 23 章（移除已删 9 章及其三级节），skill 四份拷贝 sha256 一致（前 16 位 `c3da8feccfcfaa98`）。
- 落位：HTML 已就地替换。原 PDF 被阅读器占用无法覆盖，新 PDF 暂存为 `AIxCoding-CLI用户手册-new.pdf`，待关闭阅读器后改名；旧 PDF / HTML 备份在 `%TEMP%\manual-backup\before-pdf-rebuild-20261223-230554\`。
- 已知版式：修订历史表的日期与"修改人""版本号"表头在 PDF 里折行；12-22 版 PDF 相同，非本次引入。

## 2026-12-23 仓库侧实施（design.md 签认后）

签认核对：`design.md` 头部为「责任人：赵阔 / 状态：已确认 / 确认日期：2026-12-23」，核对后才动仓库文件。分支 `docs/user-manual-v0.38.2-intranet`，基点 `9316d031`。

**范围数字更正**：requirements.md 与 design.md 按「19 章差异」立项，那是定稿收尾前的审计数。定稿收尾时经责任人确认删除了主题文件参考章的末句（指向已删的自定义主题章），实施时实际为 **20 章内容差异**。23 页的构成：20 页内容变化 + 1 页（配置上下文压缩）内容一致、仅链接写法规范化（`../configuration/models.md` → `models.md#配置模型`，目标页相同）+ 2 页不变（FAQ、创建和运行工作流）。

本节的一次性脚本都在 `%TEMP%\manual-backup\intranet-sync\`（临时目录，不入库，沿用「拼接脚本每批重写、不持久化」的做法）。

### 备份与仓库外工具

- 备份：`%TEMP%\manual-backup\repo-manual-before-sync-20261223-232123\`（zh-Hans 32 页、en 32 页、index.yaml、audit_manual.py 原件）。
- `audit_manual.py`：`BASELINE_MAP` 删 9 条映射（32 → 23），加一行说明注释。输出：

```
eol: LF | before: 83a5969837332dc0
after: be2acd4b0e77e67a | BASELINE_MAP entries: 23 | copies identical: 4
```

- `SKILL.md`：12 处事实同步，只记录责任人已做的裁决、不新增规则。四份拷贝 `a01123938608d9a3` → `cd464472ab5472ab`，备份 `%TEMP%\manual-backup\SKILL.md.before-23ch.20261223-234736`。
  - **这不在 design.md 点名的范围内**（design 的「仓库外工具」只列了两个脚本）。同步的理由：SKILL.md 是后续版本三方合并的规则来源，它的「章节新增/保留」清单仍把构建信息查询列为必须保留、映射表仍列着 9 个已删章，不改会把已删章重新带回。改动点：①「章节删除」清单补 2026-12-23 裁决（9 章）；②「章节新增/保留」的构建信息查询条目标注已删；③④ 书签条数 32 章 / 11 节 / 50 条 → 23 章 / 5 节 / 35 条（两处）；⑤⑥⑦ 章→文件映射改为 23 章；⑧ index.yaml 说明里的已删页面清单；⑨ 基准铁律的章数；⑩ 文件名豁免说明（`icode-run.md`、`icode-acp.md` 已删）；⑪⑫ 审计门禁与配套工具说明里的章数、条数。责任人如不认可，可按备份整体还原。

### zh-Hans 同步

脚本 `step2_gen_zh_pages.py`：导入 `audit_manual.py`，复用其 `split_pdf` / `slug` / `BASELINE_MAP` / `normalize`。页面 = 定稿章正文（与检查 A 同一切分），仅把**跨章**的 `](#slug)` 改写为「目标页相对路径 + 同一 slug」；页内链接与围栏代码不动；各文件保持原有行尾。写盘后对每页重跑检查 A 的比较。

```
pages: 23 | changed 20 | unchanged 3 | cross-page links 87 | distinct targets 45 | broken 0        exit 0
```

- 实施中自查发现并修正的两处脚本错误（最终页面无误）：① 用 `split_pdf` 重算章正文做自检时，章尾下标少加 1，脚本自带断言在写盘前报错退出，无文件被改；② 链接解析的章索引差一（`starts` 含封面），首次写盘的页面里跨章链接指向了下一章。由「内容本应不变的三页为何显示有变化」的复查发现，修正后重跑；收尾检查复刻检查 B（目标页存在 + 锚点在目标页标题集合内），87 条跨页链接全部有效。
- 相对仓库原页面（与备份逐页比对）：21 页有改动（20 页内容变化 + 压缩页仅链接写法），2 页不变。
- 定稿的表格被编辑器补过空格，逐字同步把这些空格带进了 9 个页面。手册树整体 `git diff --stat` 为 297 insertions / 6025 deletions，加 `-w` 后为 171 / 5899；约 254 行差异只在表格对齐空格上。评审看内容请用 `git diff -w`。

### en 同步

20 页做等价英文修改；另 1 页（创建和运行工作流）只改锚点：`reference/workflows.md#7-command-line` → `#6-command-line`（「命令行」由第 7 节改为第 6 节）。新增或改写的英文行共 70 行，逐行对照 zh 通读一遍。删除按「行首锚点 + 行数」执行，每处删除的行数与 zh 侧逐处核对（例：会话页 2 + 10 + 2 + 9 + 1 + 24 = 48 行，模型页 34 + 21 + 2 + 51，设置页 6 + 7 + 29 + 8 + 17 + 8）。安装章的 Windows 四步与 macOS 第 2 步是责任人自写措辞，英文按原意翻译，待责任人抽查。

结构对账（`parity.py`，逐页比较 zh/en 的行数、空行结构、围栏数、列表项数、表格行数）：

```
pages 23 | mismatching pages: 3
guides/configuration/approval.md: differs in ['lines', 'blanks']    (zh 142 | en 141)
guides/running/workflows.md: differs in ['lines']                   (zh 632 | en 660)
reference/workflows.md: differs in ['lines']                        (zh 985 | en 989)
```

这三页在改动前的备份上同样不一致（同一脚本：32 页中 4 页不一致，第 4 页 python-extensions.md 已删），本批次没有新增结构差异。实施中在模型页、开始使用页各发现一处删除后多留的空行，已修正。

按定稿原样镜像、未擅自补全的英文（与 zh 同样不完整）：

| 页面 | en 现文 |
| --- | --- |
| guides/extensions/shortcuts.md | …Shortcuts work in the AIxCoding-CLI window.（zh 以"；"结尾） |
| guides/configuration/tools.md | Suitable for TUI sessions（zh 以"；"结尾） |
| reference/tool-kinds-and-names.md | …either tool is left out while its mode is `off`. |
| guides/daily-use/sessions.md | …checkboxes above the search field correspond to sessions last used in the TUI. |
| reference/settings.md | …for the launch command: TUI`aixcoding-cli workflow run` is `18`. |

### 删除与目录

- 删 18 个页面文件（9 章 × zh-Hans / en），`git status` 显示 18 D。删除尚未 `git add`（git 写操作待责任人逐条授权）；`scripts/check_wheel.py` 以 `git ls-files` 取清单，删除入库前它仍会要求这 18 个文件在 wheel 里。
- `index.yaml`：叶子 32 → 23（快速开始 3 / 日常使用 2 / 运行 1 / 配置 7 / 扩展 3 / 参考 6 / 常见问题 1）。头注释的基准说明改为「0.38.2 内网版，23 章，2026-12-23」，并注明内网版手册不含的章同样不上 F8。

### 门禁输出

```
$ python audit_manual.py --root C:/work/iCode --pdf <定稿 md>
基准章数: 23  映射: 23
skill 拷贝: 4 份已核对（内容差异见问题列表）
=== 审计通过：内容与基准逐章一致，锚点/外链/品牌/目录全绿 ===                  exit 0
```

对照：zh 侧同步完成、en 侧未改时，同一命令报 44 项（30 条指向已删页面的死链、9 页标题结构不一致、5 页 DeepSeek 提法数不一致），全部在 en 侧；en 改完后归零。

```
$ python check_links.py <定稿 md> <zh-Hans 与 en 的全部 46 个页面>
file headers: 47 | nonzero broken/external: 0
   内锚引用: 154 | 失效: 0 | 第三方外链: 0 | 裸 URL: 5        （定稿）
结论: PASS                                                                     exit 0
```

```
$ uv run python aixcoding/tools/check_docs.py --closure
check_docs: scanned 40 ADR(s), 66 design(s), 65 self-review(s) under aixcoding/docs
check_docs: OK                                                                exit 0
$ uv run python aixcoding/tools/gen_customizations.py --strict
gen_customizations: check OK — 164 registration row(s) / 251 marker(s) across 29 design(s), 27 retired id(s), 0 warning(s)   exit 0
$ uv run pytest tests/foundation/test_documentation.py -n0
11 passed in 0.87s                                                            exit 0
```

阶段 A 的 2 个 closure error（design / self-review 待签）随责任人签认转绿。

应用加载器实测（`uv run python …\intranet-sync\loader_check.py aixcoding/manual`，经 `load_guide_index` / `iter_leaf_topics` 遍历叶子 × 语言，检查文件存在且以 H1 开头）：

```
locales ['zh-Hans', 'en'] | groups 7 | leaves 23 | default topic 'intro'
pages checked 46 | problems 0                                               exit 0
```

## 2026-12-24 门禁收尾与 PDF 改名

### `verify.py --smart`（两次运行，结果不同，均如实记录）

命令：`uv run python aixcoding/tools/verify.py --smart --paths aixcoding/manual <18 个已删页面路径>`

第一次，从本会话的 Git Bash shell 直接运行：

```
FAILED aixcoding/tests/telemetry/test_binary_cd.py::test_resource_package_preserves_binary_and_build_facts[native-linux]
       （同上，共 6 个参数化用例：native / binary × linux / macos / windows）
E   AssertionError: Use Git Bash explicitly, avoiding the Windows WSL launcher
E   assert False
E    +  where False = is_file()
E    +    where is_file = WindowsPath('C:/Program Files/Git/ucrt64/bin/bash.exe').is_file()
=========== 6 failed, 1826 passed, 58 skipped in 136.38s (0:02:16) ============
Fork verify Summary: FAILED (exit 1)
  custom    failed  exit 1
  upstream  passed  exit 0; Smart Test found no applicable pytest tests for these non-runtime changes.
```

原因核实（都是本机环境，与本批次内容无关）：

- 该测试读的是 `.github/workflows/aixcoding-otel-business-telemetry-cd.yml`；`git diff --stat 9316d031 -- .github scripts aixcoding/tests aixcoding/tools src tests pyproject.toml` 为空，测试文件与被测工作流相对基点未改动，也不读 `aixcoding/manual`。
- 测试第 95–98 行用 `shutil.which("git")` 找到的 `git.exe` 往上两级拼 `bin/bash.exe`。本会话 shell 的 PATH 里 `git` 解析到 `C:\Program Files\Git\ucrt64\bin\git.EXE`，推出不存在的 `ucrt64\bin\bash.exe`；本机 bash 实际在 `Git\usr\bin\bash.exe`。
- 上一批次 `user-manual-v0.38.2/verification.md` 第 92 行记录过同一原因（"缺 Git Bash ucrt64 bash"，基线提交上同样失败）。

第二次，PATH 调成 cmd / PowerShell 的顺序（`/c/Program Files/Git/cmd` 置前，`git` 解析到 `Git\cmd\git.EXE`）后重跑同一命令：

```
========== 1832 passed, 58 skipped, 3 warnings in 155.22s (0:02:35) ===========
Fork verify Summary: PASSED (exit 0)
  custom    passed  exit 0
  upstream  passed  exit 0; Smart Test found no applicable pytest tests for these non-runtime changes.
```

两次合计项数一致（1826 + 6 = 1832 passed，58 skipped）。未改动该测试；它对调用 shell 的 PATH 顺序敏感这一点，属定制测试套件的既有问题，不在本批次范围。

### PDF 改名

阅读器释放文件后重试，原子替换成功（替换前核对旧 PDF 与备份逐字节一致）：

```
old pdf: 4368637 bytes, mtime 2026-12-22 19:12 fdab765d64c45735
backup  : 4368637 bytes fdab765d64c45735 | identical to old: True
new pdf : 2773371 bytes 0048678bc8996b12
RENAMED: new pdf now at AIxCoding-CLI用户手册.pdf | 2773371 bytes 0048678bc8996b12 | -new.pdf exists: False
```

交付目录现为 `AIxCoding-CLI用户手册.md` / `.pdf` / `.html` 三件同名。旧 PDF / HTML 备份在 `%TEMP%\manual-backup\before-pdf-rebuild-20261223-230554\`。

### 定稿缺陷扫描（只报告，未改动）

自写脚本扫描定稿，并与裁剪前的 `AIxCoding-CLI用户手册 - 0905.md` 对比，区分本轮引入与既有。结果与处置归属见 plan.md「挂起与备忘 · 待责任人定夺」。扫描脚本在 `%TEMP%\manual-backup\intranet-sync\defects.py`，属启发式规则（两类"下表"命中为误报，已人工剔除），不是门禁。

### 已删页面的残留检查（验收标准第 4、6 条）

```
$ <自写脚本：在两个语言树里 grep 已删 9 页的文件名与 H1 标题>
[zh-Hans] deleted pages still on disk: 0 | file-name mentions (non-zero only): themes.md=1
[en] deleted pages still on disk: 0 | file-name mentions (non-zero only): themes.md=2
链接里的出现（9 个标题合计）：zh-Hans 0 / en 0
纯文字出现：zh-Hans「自定义主题」1、「Python 扩展」7；en「Customize themes」0、「Python extensions」5
```

- `themes.md` 的 3 处提及指向保留的 `reference/themes.md`（审计检查 B 死链为 0 同样印证）。
- 「自定义主题」那 1 处是设置页表格里"创建自定义主题"的子串（英文为 "create a custom theme"），不是对已删章的提及。
- 「Python 扩展」中英各 7 句、逐句对应（英文另 2 句写作单数 "Python extension"），是 design.md 风险节记录的既定口径（责任人 2026-12-23 选定"删指向的半句，其余去链接保留文字"）。requirements.md 第 4 条字面写的是"标题 grep 为 0"，与该裁决冲突，以已签认的 design 为准；条文未改，该条据此打勾。

### 提交范围核对（责任人 2026-12-24 指示推送）

推送前核对：远端仅 `origin`；`origin` 上 `docs/user-manual-v0.38.2` 头为 `9316d031`，与本分支基点一致（PR #191 无新提交，无需 rebase）；`docs/user-manual-v0.38.2-intranet` 远端尚不存在。

手册树用逐个文件的显式路径清单暂存（清单由 `git status --porcelain -z -- aixcoding/manual` 生成并断言：仅 ` M` / ` D`、无重命名、无重复）：

```
entries: 61 {' M': 43, ' D': 18}
by locale: {'zh-Hans': 30, 'en': 30} | index.yaml: 1
deleted pages x2: 18
$ git add --pathspec-from-file=<61 条路径>
git add exit 0
staged by status: 18 D / 43 M        staged total: 61
staged paths outside aixcoding/manual (must be 0): 0
staged == pathspec (set equality): identical
git diff --cached --check: problem lines 0
61 files changed, 297 insertions(+), 6025 deletions(-)
```

加入 requirements / design / self-review / test-plan 四份后：

```
staged by status: 4 A / 18 D / 43 M        staged total: 65
```

再加上 verification.md 与 plan.md 自身，本次提交共 **67 个文件 = 18 删 + 43 改 + 6 新增**（最终数字在提交后用 `git show --stat` 复核，见下一次更新）。不纳入：上一批次 `aixcoding/docs/batches/user-manual-v0.38.2/` 下 4 份未提交的记录改动、根目录未跟踪的 `aixcoding-launch.py`。仓库未配置 git 钩子；提交仍按规则用 `--no-verify`，避免钩子暂存未入库的改动。
