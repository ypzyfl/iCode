# 测试方案：0.38.2 内网版手册裁剪为 23 章并同步 F8（user-manual-v0.38.2-intranet）

> 活文档：随时更新、不签认；其质量由双 AI 自审（SELF-REVIEW-HOWTO）与门禁本身保障。

## 测试范围与策略

纯文档内容批次，无代码改动，不新增测试文件。测试主体是**内容门禁链**（全部已有工具化），逐条对应 requirements.md 的验收标准：

1. 链接与锚点：skill `check_links.py`，覆盖定稿与 zh-Hans、en 两目录的全部页面（内锚失效、跨文件死链、第三方外链）；
2. 一致性：skill `audit_manual.py --root C:/work/iCode --pdf <定稿 md>`，`BASELINE_MAP` 改为 23 章后覆盖检查 A（逐章一致）、B（锚点）、C（外链）、D（品牌）、E（index ↔ zh / en）、G（定稿链接写法）、H（skill 拷贝）；
3. PDF：`add_bookmarks.py` 内置自校验（书签条数 = 7 部 + 23 章 + 节；链接注释全部为文档内跳转），再用 pypdf 抽页确认目录 23 条、章首页在位；
4. 英文侧对等：沿用 0.38.2 批次 `PARITY` 口径的自写脚本，按标题、围栏、列表、表格行计数比较 zh 与 en；对已删 9 章的标题与文件名做全树 grep；
5. 结构与签认：`uv run python aixcoding/tools/check_docs.py --closure`；
6. 定制点：`uv run python aixcoding/tools/gen_customizations.py --strict`（本批次零上游改动）；
7. 文档测试：`uv run pytest tests/foundation/test_documentation.py -n0`；
8. 应用加载器实测：`load_guide_index` 遍历 23 个叶子 × 两语言目录，缺失必须为 0（沿用 0.38.2 批次做法）；
9. 推送前自检：`uv run python aixcoding/tools/verify.py --smart --paths aixcoding/manual`（阶段 B 强制）。

## 覆盖矩阵

| 验收标准（对应 requirements.md） | 验证手段 | 证据落点 |
|---|---|---|
| 定稿 check_links PASS，已删章节引用全部处理 | `check_links.py <定稿>` | verification.md |
| PDF / HTML 由定稿重出，书签自校验通过 | `add_bookmarks.py` 输出 + pypdf 页数、书签、链接类型 | verification.md |
| zh-Hans 删 9 页、其余 23 页逐章一致 | 删除清单（`git status`）+ `audit_manual.py` 检查 A | verification.md |
| en 删 9 页、19 章差异等价 | 删除清单 + 结构对等计数 + 标题与文件名 grep | verification.md |
| index.yaml 23 个叶子，两语言目录一致 | audit 检查 E + 应用加载器遍历 | verification.md |
| 全树无指向已删页面的链接 | `check_links.py` 全部页面 + audit 检查 B | verification.md |
| closure / strict / test_documentation / verify --smart | 各命令真实输出 | verification.md |

## 异常与降级路径

- PDF 目标文件被阅读器占用：重试仍失败则另存 `-new.pdf` 并告知（skill 踩坑 3）；
- Edge 无头打印静默失败（僵尸进程占用 user-data-dir）：每次用全新临时 `--user-data-dir`，以文件大小稳定确认 PDF 真被写入（skill 踩坑 2）；
- 书签脚本映射与 md 章标题不符：脚本整体报错退出，不静默漏挂；
- 审计脚本 `BASELINE_MAP` 与定稿不一致：报"映射表含基准中已不存在的章"，先核实再改映射。

## 手工验证步骤（若需）

- 重启 TUI → F8 → 目录 7 组 23 章，逐页可打开（责任人验收）。
