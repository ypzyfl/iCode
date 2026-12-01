# 测试方案：追上游 v0.38.0（upstream-merge-v0.38.0）

> 活文档：随时更新、不签认；其质量由双 AI 自审（SELF-REVIEW-HOWTO）与行为锚定测试本身保障。

## 测试范围与策略

升级批次不新增功能代码（D1 为既有形参的测试夹具对齐，非功能），测试 = **三层回归 + 冲突
适配逐点验证 + 流程产物验证**（design「升级决策交付物」与 runbook §3/§4）。手册内容对账
**不在范围**（沿用 v0.35.2 裁决）；本批仅机检捆绑机制键未漂移（区间零改动，已核实）。

1. **结构层（机检）**：`gen_customizations.py --strict` 预期 **135 行 / 210 marker / 23 design /
   25 退役，0 error / 0 warning**（−1 `C053` 退役 +6 `C181`–`C186`）；`check_docs --closure`；
   `check_import_boundaries.py`；R2/R3 以合并后新 merge-base（`1fe4b1cd`，post-merge fork point；两工具比较 `git diff <base>` 到工作树）；
2. **语义层（全量）**：`verify.py --smart`（责任人点名；在**合并结果上、push 前**跑；因
   `pyproject.toml` / `tests/conftest.py` / `uv.lock` 变化预计升级为 `--full`，`99e1c3a6` 实测
   41047 用例 / 26 分钟）+ ruff/format 全目录（含 md 内嵌代码块）+ ty 三平台 + i18n 管线。
   CodeBuddy 配方 = 清 `PYTHONPATH`、`PYTHONUTF8=1`、大写盘符、勿设 `UV_PYTHON`；
3. **冲突适配逐点验证**：27 hunk（A/B/C 组）+ D1，每个文件**整文件通查**（无冲突标记残留、
   marker 计数与 design 处置表一致、品牌断言无遗漏 `iCode` 字面量——C144 教训）；
4. **D1 最小复现先行**（复审建议）：全量之前单跑两个 `InitializationBuild` 消费方，几分钟内
   闭环 `on_queue_status` TypeError 是否清零；
5. **流程产物**：升级决策清单经责任人裁决留痕 verification.md。**序列约束**：verification.md +
   self-review.md 落盘、六件套齐备后复跑 `check_docs --closure` 绿。

## 覆盖矩阵

| 验收标准（requirements.md） | 测试入口 | 类型 |
|---|---|---|
| strict 0 error/0 warning，135/210/23/25 | `uv run python aixcoding/tools/gen_customizations.py --strict` | 工具/结构 |
| 19 文件 / 27 hunk 逐点解决，无残留 | 每文件 `grep -c '^<<<<<<<\|^=======\|^>>>>>>>'` = 0；`grep -c AIxCoding` 对 design 处置表预期列；`git grep -n "iCode"` 整文件通查（品牌断言） | 语义核对 |
| **D1** `on_queue_status` TypeError 清零 | 先单跑：`uv run pytest tests/app/acp/test_workspace_sessions.py tests/app/cli/test_initialization.py -n0 -q`；全量后 `grep "unexpected keyword argument 'on_queue_status'"` 日志 = 0 | 行为锚定（上游 `InitializationBuild` 真实走 `builder.build_agent → create_client` 替身，不 mock 锚点本身） |
| 全量验证两层口径（本机允许已归因环境类留档；最终证据 = PR 双 CI 全绿；任一非环境类失败即阻断） | 本机：`PYTHONPATH= PYTHONUTF8=1 uv run python aixcoding/tools/verify.py --smart`（升级 `--full`），失败按 design 归因表分类并在 verification 留证据，退出码非 0 不写成"通过"；最终：PR 双 CI（AIxCoding quality gate + upstream gate）全绿 | 全量回归 / CI 门禁 |
| runbook §4 其余门禁 | `check_docs --closure` / `check_import_boundaries.py` / `check_r2_diff.py --base 1fe4b1cd` / `check_r3_markers.py --base 1fe4b1cd`（实测 R2 OK 105/105、R3 OK 102+3 豁免） / `ty check` 三平台 | 门禁 |
| manifest 守卫重生成 | `uv run python -m tests.support.trajectory_wait_inventory` → `pytest tests/architecture -n0 -q` | 工具/契约 |
| 行为锚定测试绿 | `uv run pytest aixcoding/tests/diagnostics/test_panel_anchor.py -n0 -q` | 行为锚定 |
| queue-progress / queue-client 定制测试绿 | `uv run pytest aixcoding/tests -k "queue" -n0 -q`；A6 对接由 `tests/app/tui/widgets/chat/test_queue_note_row.py` + `tests/app/tui/screens/main/test_queue_cancel_button.py` 机检 | 语义核对 / 行为锚定 |
| A6 `_turn_waits` 新算法重放 | 上述两文件 + `tests/app/tui/widgets/chat/` 整目录实跑；TUI 冒烟触发排队场景 | 行为锚定 |
| B11 `workdir_skills_enabled` 更名不波及定制包 | `uv run pytest aixcoding/tests -k "skill" -n0 -q`；`tests/service/skills/` 实跑 | 语义核对 |
| B2 dataclass 字段顺序 | `uv run pytest tests/app/tui -k "command or suggestion" -n0 -q`（import 期即暴露 `TypeError`） | 单元 |
| B5 `C053` 退役落档 | `branding-and-command/design.md` `C053` 行入退役记录；strict 25 退役；`context_management.py` = 上游原文（`git diff 1fe4b1cd -- <file>` 为空） | 结构 |
| i18n 管线全通 / 4 借壳 key 存活 / `.pot` 版本头 | extract → update → compile → check；复核 `99e1c3a6` 报告类别⑤ | 工具/语义 |
| 手册捆绑机制键一致 | `documentation.py` / `check_wheel.py` / force-include 三方键（区间零改动复核） | 契约 |
| UPGRADE-RUNBOOK 基线更新 | `git diff` 头部两行（版本→0.38.0、日期） | 人工检查 |
| TUI 冒烟 | headless `aixcoding-cli --version` = 0.38.0；启动 / F6 aixcoding tab / 登录徽标与命令 / F4 可用（下发模型隐藏只读、自定义可编辑——判据修正见 verification §18.1） | 手工端到端 |
| 升级决策清单裁决留痕 | verification.md 裁决记录节（追加不删旧） | 流程检查 |

## 异常与降级路径

- **D1 最小复现仍红** → 排查其他严格替身（design D 组排除表：`test_replies.py` ×3 应安全，
  其余 `**kwargs` / autospec）；仍有则按 R2 增补报批，**不得带病进全量**；
- **全量出现 `on_queue_status` TypeError 之外的 fork 交互失败** → 先三分归因（真实合并缺口 /
  环境噪音 / 待定性），真实缺口触上游文件则停下 R2 增补报批；
- **环境类失败**（Git Bash 路径 / `wsl.exe` 沙箱 / 盘符大小写 / 满载超时）→ 对照 `99e1c3a6`
  报告 §6 与历史在案噪音，记录 verification，**不改代码、不加豁免**（R13）；
- **冲突解后仍有品牌断言红** → 整文件通查 `iCode` 字面量，确认属我方品牌适配缺口后按 R2
  增补报批，禁止顺手改；
- **A6 短路语义错位**（排队期间 waiting row 不显示 / 释放后残留）→ 核对 `_show_waiting_row`
  调用时机与 `row.queue_note` 生命周期；需改上游 `panel.py` 超出 design 处置则停下报批；
- **R2/R3 unexpected upstream file** → 以合并后 merge-base `1fe4b1cd` 复跑确认；未获批即停下呈报；
- **`uv sync --frozen` 离线缺 wheel**（`lxml==6.2.0` 等）→ 按团队环境记录处理，不 `--extra all`。

## 手工验证步骤（结果记入 verification.md）

1. `uv run aixcoding-cli --version` → `aixcoding-cli 0.38.0`（headless 冒烟）；
2. `uv run aixcoding-cli` 启动正常，无崩溃告警；
3. F6 → 日志面板出现 aixcoding tab；
4. 顶栏徽标显示登录态；`/login` `/logout` 可发现（`/man` 索引含二者）；
5. F4 模型管理可打开：下发（服务端目录）模型不可见、不可编辑；自定义模型可编辑（model-config-restore
   批次 `d07c5d43` 后口径；原文"F4 保持禁用"为 catalog-sync 批次旧口径，2026-12-01 修正——verification §18.1）；
6. 新特性抽查：`/sessions` 描述为"Browse saved sessions or open one by ID"（上游 0.38.0 文案，
   B14 处置生效）；Workspace 侧栏页可见（上游 0.36–0.38 特性，佐证 merge 语义生效）；
7. 排队场景若 mock 可触发：waiting row 显示队列文案、取消按钮可用（A6）。
