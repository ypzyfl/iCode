# 需求：0.38.2 内网版手册裁剪为 23 章并同步 F8（user-manual-v0.38.2-intranet）

> 活文档：随时更新、不签认（git 留痕）；意图确认由 design 签认承载。
> 来源：责任人 2026-12-23 将桌面定稿《AIxCoding-CLI 用户手册》裁剪为内网版（23 章），指示"以 MD 为准，更新 PDF 与项目中的文件；本次删除的章节在 PDF 和项目中一并删除"。
> 本批次为**先行立项**：桌面定稿的内容调整已完成，仓库侧待 design 签认后实施。承接 user-manual-v0.38.2（PR #191，评审中），本批次叠于其上。

## 背景与问题

桌面定稿是 F8 内置手册的唯一基准（`aixcoding/manual/index.yaml` 头注释、skill `manual-version-update` §八.1 一致性铁律）。该定稿已由责任人裁剪为 23 章，而仓库与 PDF 仍停在 32 章：

1. **删 9 章**（内网版不提供的能力）：构建信息查询、使用 AIxCoding-CLI run 执行无界面任务、在浏览器中运行 AIxCoding-CLI、在终端中显示 AIxCoding-CLI 的状态、配置网络工具、自定义主题、Python 扩展、配置和编写 Hooks、Hooks 配置参考。
2. **保留章内容有调整**：以定稿为基准跑 `audit_manual.py`，23 章中 19 章的中文内容与仓库 `aixcoding/manual/zh-Hans` 不一致，只有「创建和运行工作流」「配置上下文压缩」「主题文件参考」「FAQ」四章一致。例如安装章 Windows / macOS 步骤改为实发安装包的向导写法，技能章补充 AIxCoding 各技能目录，各章对已删章节的引用去链接或删半句。
3. **仓库与 PDF 未跟上**：F8 内置指南目录树仍是 32 个主题；桌面 PDF / HTML 为 2026-12-22 生成。

## 目标与非目标

- 目标：
  - 桌面交付物与定稿一致：PDF（含书签）与 HTML 由 2026-12-23 定稿重出；
  - `aixcoding/manual/zh-Hans`：删 9 页，其余 23 页与定稿逐章逐字一致（文内 `#锚` 链接按 skill 规则改写为跨文件相对链接）；
  - `aixcoding/manual/en`：删 9 页，对 19 章差异做等价英文修改（有上游英文原文的移植，没有的翻译）；
  - `aixcoding/manual/index.yaml`：删 9 个主题，头注释的基准说明更新；
  - 门禁全绿：`audit_manual.py`（基准 23 章）、`check_links.py`（定稿与 zh/en 页面）、`check_docs.py --closure`、`gen_customizations.py --strict`、`tests/foundation/test_documentation.py`、`verify.py --smart --paths aixcoding/manual`。
- 非目标：
  - 不动上游文件（`docs/` 纯官方镜像、`src/`、`tests/`、`pyproject.toml`），R2 不触发；
  - 不改程序行为：F8 指南加载器与打包 force-include 都是运行时整目录读取，无需改代码；
  - 不处理 PR #191 的评审与合并（本批次在其之后合并，分支基于当前 `docs/user-manual-v0.38.2`）；
  - 不新增第三方依赖（PDF 管线的 `markdown` 库用 `uv run --with` 临时环境运行，不进任何依赖清单）；
  - 技能章另外两处不一致按定稿现状同步、不在本批次修改（第一张表未列市场 / 团队 / IDE / 桌面端安装存储几行；"桌面端安装存储(共享)"的半角括号与名称）——责任人 2026-12-23 只指示把引言改为"技能目录"。

## 用户场景

- 场景 1：内网用户打开 PDF——目录 23 章，没有指向已删章节的死链，书签与正文一致。
- 场景 2：用户在 TUI 按 F8——目录树与 PDF 的 23 章一致，点开的页面内容与 PDF 对应章相同。
- 场景 3：英文界面用户按 F8——英文目录树同为 23 章，页面内容与中文等价。

## 验收标准

- [x] 定稿 `check_links.py` PASS（内锚失效 0、第三方外链 0），指向已删章节的引用全部处理；
- [x] PDF / HTML 由定稿重出：PDF 书签自校验通过（7 部 / 23 章），链接全部为文档内跳转；
- [x] zh-Hans：9 页删除，其余 23 页 `audit_manual.py` 检查 A 逐章一致；
- [x] en：9 页删除，19 章差异与中文等价（结构对等计数一致；已删 9 章的标题与文件名在 en 树中 grep 为 0）；
- [x] `index.yaml` 23 个叶子主题，zh / en 两目录文件清单与之一致（audit 检查 E）；
- [x] 全树无指向已删页面的链接（audit 检查 B 双语 0 容忍）；
- [x] `check_docs.py --closure` OK、`gen_customizations.py --strict` 不劣于开工前基线、`test_documentation.py` 11 passed、`verify.py --smart --paths aixcoding/manual` 通过。

验收证据见 verification.md（2026-12-23 仓库侧实施、2026-12-24 门禁收尾与提交范围核对）。

## 开放问题

- en 侧无上游原文的新增英文（如关闭智能应用控制那一步）由开发 AI 翻译，是否需要责任人逐句复核——归属：责任人。
- PR #191 的合并时点，以及本分支是否需要随其 rebase——归属：责任人。
