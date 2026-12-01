# 需求：追上游 v0.38.0（upstream-merge-v0.38.0）

> 活文档：随时更新、不签认（git 留痕）；意图确认由 design 签认承载。

## 背景与问题

上游 iCode 已发布 v0.38.0（release tag `v0.38.0` = `1fe4b1cd01b2e56f049db39d16af2ba4aad381fe`，
2026-11-30）。本 fork 主线 `main_aixcoding_cli` 基线为 0.35.2（UPGRADE-RUNBOOK.md 头部
「当前基线」节，2026-11-11 完成追平）。区间跨越 0.36.0 / 0.37.0 / 0.38.0 三个 release。

责任人 2026-11-30 开工裁决（背景与分支定位）：

1. 主线 `main_aixcoding_cli` **不含**以直改上游代码方式实现的定制化 telemetry 改动
   （有意隔离，避免追上游时过多冲突）；其他少量改上游的实现方式仍在调研。
2. 本次在 **`main_aixcoding_cli_with_icode_0.38.0`** 分支上完成升级尝试（该分支自
   `main_aixcoding_cli @a0529a56` 拉出，与 `origin/main_aixcoding_cli` 0/0 对齐）。
   升级结果的要求**对齐 `main_aixcoding_cli`**（纯主线定制面）。
3. 后续计划（非本批次范围）：再从 `main_aixcoding_cli_0.35.2`（含直改 telemetry）拉分支，
   把本分支合并进去；若合并代价可接受，本分支将取代并重命名为 `main_aixcoding_cli`。
4. **不需要与 `origin/main_aixcoding_cli_0.38.1` 对齐**：该分支（zzz18621142490-creator，
   merge commit `8a38dd15`）基于更早的 `main_aixcoding_cli_0.35.2`。按 `src/chrys/*/aixcoding/`
   包文件清单实测：其分支缺少当前主线的 `llm-call-interception` / `model-queue-client` /
   `model-queue-progress` 三个批次（14 个文件），却多出 17 个 `telemetry` 包文件（直改上游
   telemetry 路线）。其冲突解法**可参照但不得盲目照搬**。
5. 按完整升级管线开工（微改动豁免不适用）；merge 目标 ref = release commit `1fe4b1cd`
   （= `v0.38.0` = `main_iCode` 头，本次三者同一）；批次目录 `upstream-merge-v0.38.0`；
   手册解耦口径沿用 v0.35.2 裁决。
6. 合并完成后须跑 **smart test**（`verify.py --smart`）：此前其他同事合并后发现测试失败。

区间 `v0.35.2(2fd777f6)..v0.38.0(1fe4b1cd)` 共 241 提交（163 非合并）、**1235 文件、
+132013/−16294**；`merge-tree` 干跑实测文本冲突 **19 文件 / 27 hunk**（见 design）。
规模对比上次升级（v0.35.2：149 文件、1 处冲突）约 8 倍。

## 目标与非目标

- 目标：在 `main_aixcoding_cli_with_icode_0.38.0` 上把基线追至 **v0.38.0**，全部在册定制点
  存活、验证全绿，产出可评估"合并代价是否可接受"的实证数据（冲突清单、处置工时、测试结果）。
- 非目标：
  - 不借升级顺手做定制功能开发、不做定制点淘汰（淘汰候选只呈报，裁决权在责任人）；
  - 不同步 `aixcoding/manual/` 内容（手册跟进另立批次）；
  - 不把 `main_aixcoding_cli_0.38.1` 的解法直接搬入——逐 hunk 对照实际情况独立判定；
  - 不处理"telemetry 直改分支合入本分支"的二次合并（后续独立事项）。

## 用户场景

1. 内部用户获得上游 0.36–0.38 的修复与新特性（TUI 消息队列 steer/cancel、Workspace 侧栏页、
   依赖精确钉版等 241 提交内容）。
2. 开发者在追平后的基线上继续定制开发，降低三层冲突累积债务。
3. 责任人依据本批次 verification 实证，裁决"直改 telemetry 路线"是否可据此继续追上游。

## 验收标准

- [x] merge 后 `gen_customizations.py --strict` 0 error / 0 warning；登记口径以升级前基线
      **130 行 / 205 marker / 22 design / 24 退役** 为参照。终态（已裁决路径：`C053` 退役 + 新增
      `C181`–`C186`）：**135 行 / 210 marker / 23 design / 25 退役**；任何其他增删须同步登记并重签对应 design。
      实测终态（2026-12-01，head `d0cccb75`）：**135 行 / 210 marker / 23 design / 27 退役**（`C057`/`C058`
      退役由 peer review 触发，见 verification §17.7）。
- [x] 19 个冲突文件 / 27 hunk 按 design 处置表逐点解决，每个文件整文件通查无 `<<<<<<<` 残留、
      我方 marker 计数与处置表预期一致。
- [x] **D1 语义适配**：`tests/support/initialization_build.py` `_client()` 补 `on_queue_status` 形参
      （`99e1c3a6` 回归报告 ~95 个失败的根因）；合并后上游 `tests/` 中**零** `unexpected keyword
      argument 'on_queue_status'` 失败。
- [x] **全量验证分两层（责任人 2026-12-01 裁决选项 B，与 v0.35.2 批次"OS 级证据留 verification，
      实跑验证归 PR 双 CI"先例一致）**：
      1. **本机**：`uv run python aixcoding/tools/verify.py --smart`（上游 smart test + 定制全套；在合并
         结果上、push 前跑；因 `pyproject.toml` / `tests/conftest.py` / `uv.lock` 变化升级为 `--full`）
         **允许已归因环境类失败留档**——每个失败须按 design 归因表分类并在 verification 记录证据
         （上游同提交 CD 结果 / 单跑复核 / 在案环境缺陷），**不得以豁免掩盖**；
      2. **最终验收证据 = PR 双 CI 全绿**（AIxCoding quality gate + upstream gate），**任一非环境类
         失败即阻断**。本机全量退出码非 0 不构成验收失败，但不得写成"通过"。
      实测：本机四轮 exit 1，终态 22 失败全为环境类（verification §11.1）；PR 双 CI 全绿（verification §18）。
- [x] runbook §4 其余门禁：`check_docs --closure`、`check_import_boundaries.py`、
      R2/R3 以合并后新 merge-base（`1fe4b1cd`，post-merge fork point）、`ty check` 三平台。
      实测：closure OK；import boundaries OK（1348 文件）；R2 `105/105` OK；R3 `102 检查 / 3 豁免` OK；ty 三平台通过。
- [x] `tests/architecture/trajectory_wait_manifest.json` 不手工合并，由守卫
      `uv run python -m tests.support.trajectory_wait_inventory` 在解完其余冲突后重新生成。
      实测：C1 重生成 + `f96823c1` 刷新 1 行，终态守卫 `0 reopened`。
- [x] 行为锚定测试 `aixcoding/tests/diagnostics/test_panel_anchor.py` 绿；`model-queue-progress`
      / `model-queue-client` 定制测试绿（本次最高风险面）。
- [x] UPGRADE-RUNBOOK.md 头部「当前基线」节更新：上游版本 → 0.38.0、升级完成日期。
- [x] 升级决策交付物（冲突点全清单+处理意见、定制化改变清单、淘汰检查逐组结论）已产出，
      全部决策经责任人裁决并留痕 verification.md。
- [x] TUI 冒烟：`uv run aixcoding-cli` 启动正常，F6 可见 aixcoding tab，登录徽标/命令可用，
      ~~F4 模型管理保持禁用（catalog 定制预期）~~ → **F4 模型管理可用：下发（服务端目录）模型不可见不可编辑、
      自定义模型可编辑**（判据修正：原"F4 禁用"口径来自 catalog-sync 批次，model-config-restore 批次
      `d07c5d43` 已改，本批次文档沿用旧口径——见 verification §18.1）。
      机检覆盖见 plan.md；手工 7 步（test-plan「手工验证步骤」）责任人路径 A 实际观察（2026-12-01）：
      第 1–5、6a、6b 步 ✅；第 7 步（排队场景）mock 不发 queue 帧**未执行**，如实记录（verification §18.1）。

## 开放问题

- 「合并代价是否可接受」的裁决标准（冲突数 / 工时 / 测试通过率）由责任人在 verification
  实证产出后裁定；本批次只负责产出实证，不预设阈值。

## 升级前基线状态（2026-11-30 实测）

- 工作树干净，分支头 `a0529a56` = `origin/main_aixcoding_cli`；
- `gen_customizations --strict`：**130 登记行 / 205 marker / 22 design / 24 退役，
  0 error / 0 warning**；
- `check_docs --closure`：OK（32 ADR / 53 design / 52 self-review；时点 = 本批次目录创建前）；
- 环境：`.venv` Python 3.14.10、uv 0.13.7；`uv sync --frozen` 后与 `uv.lock` 对齐
  （此前 `.venv` 残留 `chrys==0.28.1`，已由 sync 卸载）；
- `main_iCode` = `origin/main_iCode` = 上游 `refs/tags/v0.38.0` = `1fe4b1cd`（已核实三者同一）；
  本地与 `origin` 均无 `v0.38.0` tag（通过 `git ls-remote` 上游仓库核实）。
