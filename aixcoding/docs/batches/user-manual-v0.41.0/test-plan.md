# 测试方案：0.41.0 手册更新（user-manual-v0.41.0）

> 活文档：随时更新、不签认；其质量由双 AI 自审（SELF-REVIEW-HOWTO）与门禁本身保障。

## 测试范围与策略

纯内容批次，不涉及代码与上游 anchor，不新增测试代码。验证手段全部为既有门禁脚本 + 可复跑的核对命令（结果记入 verification.md）：

- 手册审计：skill `scripts/audit_manual.py`（A 基准逐章比对、B 锚点、C 外链、D 品牌、E index.yaml ↔ 文件清单、G 定稿链接写法、H skill 拷贝一致）。
- 链接：skill `scripts/check_links.py`（定稿与 zh-Hans / en 全部页面）。
- 文档闭环：`uv run python aixcoding/tools/check_docs.py --closure`；定制清单：`uv run python aixcoding/tools/gen_customizations.py --strict`；文档测试：`uv run pytest tests/foundation/test_documentation.py`。
- 统一入口：`uv run python aixcoding/tools/verify.py --smart --paths <本批次改动路径>`。
- ID 对应核对：对分支相对基准（`f1225aa02`）的 `git diff` 逐文件逐块核对，每块对应一个已确认 ID（脚本化：从 `20261228\_工作底稿\scripts\items.py`（清单的结构化数据；清单本身为 `20261228\AIxCoding-CLI用户手册变更清单（0.38.3→0.41.0）.md`）读取已确认 ID 的"改前 / 改后"，断言改后文本存在于对应文件、改前文本已不存在）。

## 覆盖矩阵

| 验收标准（对应 requirements.md） | 验证入口 | 类型 |
|---|---|---|
| 《变更清单》结构固定六区 | 人工核对 `20261228\AIxCoding-CLI用户手册变更清单（0.38.3→0.41.0）.md` 目录；`grep -n "^## "` 六个二级标题 | 结构断言 |
| Release 63 条每条有去向 | 变更清单（桌面 `20261228\`）附录"Release 条目去向表"63 行；行数 = 63 的计数核对 | 计数断言 |
| 每条变更含 ID / 位置 / 类型 / 出处 / 改前 / 改后 | 清单模板逐条字段齐全；脚本检查每个 `### <ID>` 块含六个字段行 | 结构断言 |
| C 类覆盖网络 / Claude·ChatGPT / 外部服务 | 清单 C 区按三类分组，逐条有原因 | 人工核对 |
| 确认前未修改手册文件；未点名条目未执行 | 确认时点 `git status -- aixcoding/manual` 为空；执行后 ID 对应核对 | git 状态 + 脚本 |
| zh / en 成对修改，index.yaml 同步 | `git status` 中 `aixcoding/manual/en` 在改动列表；`audit_manual.py` A / B / E | 门禁 |
| 已删内容未加回、改定表述未改回 | `audit_manual.py` D + 禁用词 grep（ACP / OpenTelemetry / `otel.` / Hooks / Python 扩展 / `chrys` 命令）；清单外零改动（ID 对应核对） | 门禁 + 脚本 |
| 安装内容除 INST 已确认条目外零改动 | `git diff f1225aa02 -- aixcoding/manual/*/start/getting-started.md` 及其他页安装相关小节逐块核对 | git diff 核对 |
| 《运行 AIxCoding-CLI》三步确认并挂入 index.yaml | plan.md 记录三次确认；`audit_manual.py` E（index.yaml ↔ zh/en 文件双向一致） | 门禁 |
| 版本号更新为 0.41.0 | `grep -n "版本 v" <定稿>`；修订历史表末行版本号列 = 0.41.0 | 文本断言 |
| 门禁全绿 | 上述各门禁命令退出码 0 | 门禁 |
| 桌面定稿与仓库手册一致、增量清单产出 | `audit_manual.py --pdf <定稿>` A 全绿；`add_bookmarks.py` 自校验全绿；增量清单文件存在 | 门禁 |
| 总结与清单一一对应 | 总结表行数 = 已确认 ID 数；每个 ID 有文件 / commit / 状态 | 计数断言 |

## 异常与降级路径

- "改前"原文逐字匹配失败（工作区在报批后被改动）：停下报告，不替换、不模糊匹配。
- 新增门禁先证明能报红：ID 对应核对脚本先对"未执行任何条目"的基准跑一次，应报全部未落地；再对执行后的树跑，应全绿。
- `verify.py --smart` 对 shell 敏感（上一批次备忘 7：从 Git Bash 运行时 `aixcoding/tests/telemetry/test_binary_cd.py` 有 6 个用例因 PATH 顺序失败）：如复现，如实标注"既有问题、非本批次引入"，不在本批次处理。

## 手工验证步骤

- 重启 TUI，按 F8 核对内置指南目录树出现《运行 AIxCoding-CLI》且中英文都在位。
- 桌面 PDF：目录可点击（首页链接注释数 ≈ 章节数）、书签树条数与章节数一致、全部链接为文档内跳转。
