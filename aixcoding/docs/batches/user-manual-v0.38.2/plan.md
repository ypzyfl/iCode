# 任务清单：0.38.2 手册更新（user-manual-v0.38.2）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**事后补录（实施 2026-12-18）**：手册内容已在分支 `docs/user-manual-v0.38.2` 实施并提交（12 个提交，0376c40e…c31b89d1），桌面定稿已重出并通过 audit；本轮按责任人指示把内容落地到发布分支 `main_aixcoding_cli_0.38.2`，并新建本批次六件套。

**签认后增量（2026-12-21）**：d9cf0085（启动章切换目录改 `/chdir`、验证安装段按平台列点、chrys 命令提法清零）；两轮独立评审（ZCode/GLM-5.4）findings 全部处置——B1/B2/B3 重写三段、S1-S8 修、K1 skill 修正、QS1-QS8 快速手册修、R2-1 提交重出；见 self-review.md 与 verification.md。

## 待办

- [x] 安装章修正（zh/en）：12-08 结构恢复 + 包名 `AIxCoding-cli-*`/x64-arm64/无 setup + 六行表 + 下载页新址；图形化步骤与验证/卸载小节完整（7d5db441、113882b8）
- [x] 启动章话术简化（zh/en）：删 Git 建议段、三步话术、删两段耗时显示说明（0d9c4cba、f9f88c9f、55c2fd15）
- [x] 构建信息章（zh/en）：0.38.2 新包名示例、占位符段三平台、悬空引用改指安装章锚（5a41b3e4、a73eea2b、c31b89d1）
- [x] settings.md（zh/en）：`session.title.auto` 默认值 `false`（1fc28563，同步 0.38.1 发布分支文档改动）
- [x] 版本号修正 0.38.1→0.38.2（c31b89d1，责任人 2026-12-18 裁决）
- [x] 桌面定稿重出：`20261210\0.38.2更新后\`（md+pdf，50 书签，audit 全绿）
- [x] 快速上手手册产出：桌面《AIxCoding-CLI快速上手手册.md》（桌面交付物，不进仓库）
- [x] 手册内容落地到 `main_aixcoding_cli_0.38.2` 并提交（fc46c386，4 文件对齐）
- [x] 批次六件套提交（5cc1c31f，事后补录）
- [x] `check_docs.py --closure` / `gen_customizations.py --strict` 门禁——closure 2 个草案错误（design/self-review 待签认，签认后转绿）；strict **7 个** error 全部为同事 skip_ci 批次 cd.yml marker 未登记（既有问题，非本批次；逐字输出见 verification.md）
- [x] `verify.py --smart --paths` 推送前自检——custom 段失败属本机环境差异（pytest 临时目录装入点 WinError 448），upstream 段通过且无适用测试；本批次纯文档，内容门禁全绿
- [x] 责任人签认 design.md / self-review.md（2026-12-21，本人编辑；落 59fc35df/c88c3565）
- [ ] 双 AI 评审（评审 AI 与开发 AI 不同工具或不同模型）
- [ ] push 与 PR（等责任人明确指令；发布分支的推送/合并口径由责任人定）

## 责任人裁决记录（2026-12-18）

| # | 事项 | 裁决 | 落地 |
|---|---|---|---|
| 1 | 版本号 | 手册版本定 **0.38.2**（上周定的 0.38.1 错误） | c31b89d1 + 桌面定稿 0.38.2更新后 |
| 2 | 安装章写法 | 恢复 12-08 结构，只修实际发布出入（AIxCoding/x64-arm64/无 setup/六行/占位符） | 7d5db441 |
| 3 | 下载页地址 | `aicoding.s.bocsys.cn/#/homeDown/index`（去 homepage） | 7d5db441 |
| 4 | 启动章话术 | 删 Git 建议段；打开终端（Windows 的 PowerShell，删 CMD 与"等"字）→ 进入目录 → 输入启动命令；删两段耗时显示说明 | 0d9c4cba、f9f88c9f、55c2fd15、0e239d85、7486b1cd |
| 5 | 快速上手手册 | 按系统分节、去 AI 化文风，桌面交付不进仓库 | 桌面《AIxCoding-CLI快速上手手册.md》 |

## 挂起与备忘

- **第三轮复核 findings（2026-12-21，不挡交付，待领导拍板）**：①macOS 卸载漏删 `/usr/local/bin` 下两个命令；②Windows 升级安装的"替换旧命令"确认框未覆盖；③增量清单格式与三处内容待校准；④零碎处（应用显示名 "AIxCoding CLI"、Get-FileHash 示例截断列、快速手册与批次文档零碎处）。明细见 self-review.md 第三轮复核节。

- **发布分支与 main 的手册分叉**：本批次落在 `main_aixcoding_cli_0.38.2`；main 的手册（PR #171 版）与本批次的差异将在发布分支合回 main 时收敛（settings.md 已同态，其余即本批次净变更）。
- **0.38.1 tag**：在发布分支 `main_aixcoding_cli_0.38.1`（219c20a8）——历史记录，批次文档（upstream-merge-v0.38.0）中对 `main_aixcoding_cli_0.38.1` 分支名的引用不改。
- **pyproject.toml**：已随发布分支更新为 version="0.38.2"（8fd3b763），与手册版本一致（评审 S6/第四轮更正）。
