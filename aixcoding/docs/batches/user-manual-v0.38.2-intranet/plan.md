# 任务清单：0.38.2 内网版手册裁剪为 23 章并同步 F8（user-manual-v0.38.2-intranet）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**实施与两轮收尾修复完成（2026-12-24）**：

- 首次提交 `a920d367` 已推送：67 个文件（18 删 + 43 改 + 6 新增），推送后核对远端分支头与本地一致。
- 责任人指示"剩下的都做掉"及其后对四项待定的答复，已全部落地：定稿删改遗留问题修复 21 处（第一轮 15 处、第二轮 6 处），PDF / HTML 重出，仓库 zh-Hans / en 同步，全部门禁通过（含 wheel 校验与 `verify.py --smart`）。明细见 verification.md「删改遗留修复」「责任人对四项待定的答复与第二轮修改」。
- 本轮改动按责任人指示"提交"提交为第二个提交（手册树 21 个文件 + plan.md、verification.md，共 23 个）。**尚未推送**——责任人只说了"提交"，推送待另行指示。提交号在下一次更新时补记。
- 双 AI 评审未做；评审提示词已交责任人（SELF-REVIEW-HOWTO §二 模板 + 本批次信息，副本在 `%TEMP%\manual-backup\intranet-sync\review-prompt.md`）。PR 未建（本机 shell 无 `gh`）。

分支 `docs/user-manual-v0.38.2-intranet`，基点 `9316d031`，PR 方向 `main_aixcoding_cli`。立项时按"叠在 PR #191 之上"规划；2026-12-24 推送时发现本地的远端跟踪记录 `origin/main_aixcoding_cli`（`68e9e76e`）已包含 `9316d031`，即 PR #191 的提交已在主干的记录中。远端主干头现为 `94acea8b`，未 fetch 核对祖先关系；本机 shell 无 `gh`，PR #191 的状态未确认。若 PR #191 已合并，本分支的 PR 相对主干只有本批次的提交。

## 待办

- [x] 桌面定稿定稿：14 处指向已删章节的链接处理、技能章引言改"技能目录"、修订历史 2026-12-23 行（责任人 2026-12-23 确认）
- [x] PDF / HTML 由定稿重出；新 PDF 改名为 `AIxCoding-CLI用户手册.pdf`
- [x] 责任人签认 design.md（2026-12-23）
- [x] 切出分支；`audit_manual.py` 的 `BASELINE_MAP` 改 23 章（skill 四份拷贝同改）
- [x] zh-Hans：删 9 页，其余 23 页按定稿生成；en：删 9 页，等价英文修改；`index.yaml` 叶子 32 → 23
- [x] 首次门禁全跑；提交范围核对；提交 `a920d367` 并推送（责任人 2026-12-24 指示"推送文件吧，确认好文件数量"）
- [x] 第一轮收尾修复 15 处（2026-12-24，责任人指示"剩下的都做掉"）；PDF / HTML 重出；门禁全跑，含 `uv build` + `check_wheel.py`
- [x] 第二轮修改 6 处（责任人 2026-12-24 对四项待定的答复）：设置窗口标签页总览表 5 行与正文对齐、修订历史新增 2026-12-24 行；PDF / HTML 重出；门禁重跑
- [x] 评审提示词交付责任人
- [x] 本轮提交（责任人指示"提交"）：23 个文件
- [ ] 推送本轮提交（待责任人指示）
- [ ] 建 PR（推送后 GitHub 给出的入口：`https://github.com/ypzyfl/iCode/pull/new/docs/user-manual-v0.38.2-intranet`）；建之前确认 PR #191 是否已合并
- [ ] 双 AI 评审（SELF-REVIEW-HOWTO），记录入 self-review.md；评审 AI 须与开发 AI（ZCode / GLM-5.4）不同工具或不同模型

## 挂起与备忘

1. **定稿遗留问题的处置结果（2026-12-24）**
   - 已修复 21 处：技能表路径加反引号、`### 工具` 标题、审批章 2 处悬空指引、3 处"参阅通过命令获取 API 密钥"、`llm.retry.max_transient` 断句、5 处残句、快捷指令章空行、`shell` 行标点（第一轮）；设置窗口标签页总览表 5 行（第二轮）。逐项见 verification.md。
   - **不恢复**：配置审批模式第 4 节"按 Y 批准 / N 拒绝""拒绝时可填原因"两条在定稿中已删。责任人对这类事项的口径是"只要不影响我审批过的，你随意弄"；恢复会改动已定稿的内容，故不恢复。原文在备份 `%TEMP%\manual-backup\repo-manual-before-sync-20261223-232123\manual\zh-Hans\guides\configuration\approval.md`，责任人如要恢复可取。
   - 仍未处理：技能章此前已知的另外两处不一致（第一张表未列市场 / 团队 / IDE / 桌面端安装存储几行；"桌面端安装存储(共享)"的半角括号与名称）。责任人未指示修改。
2. **SKILL.md 的事实同步**（12 处，四份拷贝一致，`a01123938608d9a3` → `cd464472ab5472ab`）不在 design.md 点名的范围内（design 只列了两个脚本）。理由：SKILL.md 的"章节新增 / 保留"清单仍把构建信息查询列为必须保留、映射表仍列着 9 个已删章，不改会把已删章重新带回。责任人 2026-12-24 指示"剩下的都做掉"，按保留处理；如不认可，按备份 `%TEMP%\manual-backup\SKILL.md.before-23ch.20261223-234736` 还原。
3. **范围数字更正**：requirements.md / design.md 按"19 章差异"立项，那是定稿收尾前的审计数；实施时实为 20 页内容差异（主题文件参考章末句经确认删除）。两份文档未改（design 签认后改正文需重签），更正记在 verification.md。另：requirements.md 第 4 条字面写"已删 9 章的标题与文件名在 en 树中 grep 为 0"，与 design 记录的裁决（文字提及去链接保留）冲突，按 design 打勾，条文未改。
4. **PR #191 时序**：见"状态"。建 PR 前由责任人确认 PR #191 是否已合并；未合并则本 PR 的差异会连带 PR #191 的提交。归属：责任人。
5. **上一批次的未提交记录**：`aixcoding/docs/batches/user-manual-v0.38.2/` 下 plan、self-review、test-plan、verification 四份有 2026-12-23 的改动，尚未提交，属上一批次；本批次提交时不纳入。归属：责任人决定提交时点。
6. **en 新增英文**：没有上游原文的部分（安装章 Windows 四步、macOS 第 2 步、技能目录表）由开发 AI 翻译，待评审 AI 与责任人抽查。
7. **`verify.py --smart` 对 shell 敏感**：`aixcoding/tests/telemetry/test_binary_cd.py` 用 `shutil.which("git")` 推算 Git Bash 路径，从 Git Bash 运行时 6 个用例失败，cmd / PowerShell 的 PATH 顺序下通过。既有问题，不在本批次范围，未改动。归属：责任人决定是否另立批次。
8. **PDF 修订历史表列宽**：日期与"修改人""版本号"表头在 PDF 里折行；12-22 版 PDF 即如此，非本批次引入。修复需改 `md2html.py` 的 CSS（skill 四份拷贝同改）。归属：责任人决定是否处理。
9. **包版本与手册版本**：`pyproject.toml` 的包版本是 `0.38.0`（wheel 与 `aixcoding-cli` 报告 0.38.0），手册封面写 v0.38.2。责任人 2026-12-24 说明：只负责用户手册，不在处理范围。
10. **根目录杂物** `aixcoding-launch.py` 不提交（它把 `CHRYS_DOCS_ROOT` 指到 `aixcoding/manual`，所以本地 `aixcoding-cli` 按 F8 直接读工作区的手册树）。
