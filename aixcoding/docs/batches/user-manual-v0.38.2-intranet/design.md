# 设计：0.38.2 内网版手册裁剪为 23 章并同步 F8（user-manual-v0.38.2-intranet）

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认。校验：uv run python aixcoding/tools/check_docs.py
-->

- 责任人：赵阔
- 状态：已确认
- 确认日期：2026-12-23
- 确认意见：无

## 方案概述

纯内容批次，零代码改动。以桌面定稿（23 章，2026-12-23）为唯一基准，把 F8 内置手册（`aixcoding/manual`，中英文）与桌面 PDF / HTML 同步到同一内容。承接 user-manual-v0.38.2（PR #191）：分支 `docs/user-manual-v0.38.2-intranet` 自 `docs/user-manual-v0.38.2` 切出，PR 方向 `main_aixcoding_cli`，在 PR #191 合并之后合并。

```
桌面定稿 MD（23 章，已定稿）
  ├─ md2html → Edge 打印 → add_bookmarks（PARTS / SUBS 改为 23 章）→ PDF
  └─ 逐章同步 → aixcoding/manual/zh-Hans/*.md（删 9 页；19 页对齐；#锚 → 跨文件相对链接）
               └─ 等价修改 → aixcoding/manual/en/*.md（删 9 页；19 页等价）
                            └→ index.yaml 删 9 个主题
门禁：audit_manual.py（BASELINE_MAP 改 23 章）/ check_links / check_docs --closure /
      gen_customizations --strict / test_documentation / verify --smart
```

## 备选方案对比

| 方案 | 优点 | 缺点 | 升级冲突面（文件数×行数×耦合度，R1） | 结论 |
|---|---|---|---|---|
| A. 扩当前批次 user-manual-v0.38.2（同分支、同 PR） | 少一套批次文档 | 已签 design 的范围是 6 页手册，构建信息章还在交付物里，改正文须重签；PR #191 已评审八轮，增量过大会让评审重来；32 章与 23 章两个口径混在一个批次 | 零上游接触，三方案相同 | 否决（责任人 2026-12-23 选定 B） |
| B. 新批次，分支自当前批次切出，叠在 PR #191 之上 | 范围清楚：0.38.2 内容更新与内网版裁剪各自签认追溯；PR #191 的评审结论不受影响 | 多一套六件套；须等 PR #191 先合并 | 零上游接触 | **采用** |
| C. 新批次但独立于 PR #191（自 main 切出） | 不依赖 PR #191 的合并时点 | 定稿内容建立在 0.38.2 的 6 页更新之上，独立分支会与 PR #191 冲突，须二次解决 | 零上游接触 | 否决 |

## 对上游隐式行为的假设

- 上游行为：F8 指南加载器在运行时读取 `index.yaml` 与两种语言目录下的页面 → 我方依赖方式：只改数据文件，不改加载器 → 假设失效时的表现：`index.yaml` 指向不存在的文件时指南报缺页；由 audit 检查 E（index ↔ zh / en 文件清单双向一致）与应用加载器实测把关。
- 上游行为：wheel 以 `force-include` 整目录打包 `aixcoding/manual`；`scripts/check_wheel.py` 用 `git ls-files aixcoding/manual` 取已跟踪清单逐字节比对 → 我方依赖方式：删除的页面须以 git 记录删除，不能只删工作区文件 → 假设失效时的表现：`check_wheel.py` 报 bundled 文件与清单不符。
- 上游行为：`tests/foundation/test_documentation.py` 只断言 `force-include` 映射与文档根解析，不引用具体页面；`tests/app/tui/screens/guides/` 下的测试只引用 mcp、tools、workspaces、sessions 页 → 我方依赖方式：不改这些测试 → 假设失效时的表现：若将来有测试引用被删页面会红（已核对当前无此引用）。

## 定制点登记预告

不适用：本批次全部改动位于 `aixcoding/manual/`、`aixcoding/docs/batches/`（定制目录，R4 落点）以及仓库外的 skill 脚本，零上游接触，无 marker。

## 风险与最坏情况

- **英文侧失真**：19 章差异里没有上游英文原文的部分由开发 AI 翻译，可能词不达意。处置：结构对等计数，加禁用词与已删章节引用的 grep，由评审 AI 复核英文；责任人抽查安装章英文。
- **文字提及无处可点**：保留章里对已删 9 章的文字提及已去链接、文字保留（如"Python 扩展中的工具"），在 F8 里没有可跳转的目标。这是定稿的既定口径（责任人 2026-12-23 选定"删指向的半句，其余去链接保留文字"），不是缺陷；audit 检查 B 把关链接不坏。
- **与 PR #191 的时序**：PR #191 若再改动 getting-started 等页面，本分支须 rebase 并重跑同步。处置：实施前确认 PR #191 的 head。
- **仓库外工具**：`audit_manual.py` 的 `BASELINE_MAP` 与 `add_bookmarks.py` 的 `PARTS` / `SUBS` 由 32 章改为 23 章，skill 四份拷贝须同改（audit 检查 H 把关）。此后 32 章版定稿再用这两个脚本会被拒（映射不符即报错），这是脚本既有的防呆行为。
- **最坏情况回滚**：`git restore aixcoding/manual/ aixcoding/docs/batches/user-manual-v0.38.2-intranet/` 即还原；桌面定稿与旧 PDF 有备份（`%TEMP%\manual-backup\`）。

## ADR 判定

按 DEVELOPMENT.md §6 的判定 checklist 逐项过：

1. 有被认真考虑但否决的备选方案——批次组织方式（A / B / C）是流程选择，不是设计备选；章节取舍依据既有裁决"定稿没有的章不上 F8"（`index.yaml` 头注释，责任人 2026-11-10 裁决）与责任人 2026-12-23 的指示，没有产生新的设计备选。否。
2. 撤销代价高——否，git restore 即回。
3. 约束未来工作模式——否，沿用"桌面定稿为唯一基准"的既有规则，本批次只是基准换了内容。
4. 依赖上游非公开接口或行为——否。

反面清单命中"唯一合理路径的照规范执行、纯文档修正"。**不出 ADR**。
