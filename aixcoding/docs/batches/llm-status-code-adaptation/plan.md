# 任务清单：LLM 网关统一状态码适配

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**2026-12-02：独立评审后的整改进行中，等责任人签认**——v1.8（`f8ac5cf8` / `fdbbc824`）已随特性分支
经 `164a6c76` 并入 `main_aixcoding_cli_0.38.0_zb_1_lhc_errorCode`（合并后替身补齐 `532695ec`）。
独立评审（CodeBuddy / GLM-5.4）的结论经第三方核查属实；责任人裁决见 design.md 文末 B 节。
design.md 的 v1.8 增补节与新 ADR 已备好，**待责任人重签后才开始改代码**（铁律①）。

此前（2026-11-30）：PR #157 已建（open），带外观察增补已实施——主交付（commit `2c407a1f`）+ CI govern 修复
（`45b9f6ba`，登记表锚去反引号）均已推送。2026-11-30 责任人复核确认流式路径解析/透传/日志
全齐后，口头批准方案 A 增补：带外 HTTP 错误观察（纯定制零上游，`OutbandGatewayObserver`
+ 启动任务接线），已实施并通过全部门禁（见 verification.md §9）。

## 待办

- [x] 责任人审阅并签认 design.md + ADR（R2 批准落盘，2026-11-30）
- [x] test-plan.md（覆盖矩阵：design 行为锚定测试清单 + requirements 验收标准逐行）
- [x] 实施：定制模块 `src/chrys/service/aixcoding/gateway_status/`（codes/carrier/translate + detail 日志）
- [x] 实施：`llm_queue/queue_frames.py` except 分支扩展 + docstring 职责放宽
- [x] 实施：上游三点（failures.py / facts.py / acp/errors.py，R3 标记按 design 登记预告）
- [x] 行为锚定测试（aixcoding/tests，真实 SDK/facts/failure_fields，禁 mock 锚点）
- [x] 验证：verify.py --smart（红因均为存量环境：pwsh 缺失 ×27 + 沙箱 safe-delete ×44，已取证）
- [x] verification.md 落盘验证证据（R7）
- [x] 双 AI 自审 2 轮收敛 → self-review.md（已签认）
- [x] R2 增补批准 + trajectory_wait_manifest.json 刷新（架构测试复绿 57 passed）
- [x] design.md"确认意见"由责任人更新（签认覆盖含 manifest 增补行的 R2 清单）
- [x] 提交并推送：commit `2c407a1f`（19 files, +1312/−22）→ `origin/feat/llm-status-code-adaptation`（2026-11-30）；PR #157 已由责任人网页创建
- [x] CI govern 修复：登记表锚单元格去反引号（commit `45b9f6ba`，`--strict` 复核 OK）
- [x] 带外 HTTP 错误观察增补（方案 A，口头批准）：`gateway_status/outband.py` + 启动任务接线
      + `get_http_policy` 导出 + 8 个锚定测试；21 passed / ruff / ty 三平台 / --strict 全绿
- [x] 守卫测试更新（PR #153 三个"默认零触碰拦截"守卫按新契约反转，见 verification.md §10）
- [ ] 带外观察增补的提交推送（逐条授权）
- [ ] PR #157 CI 全量复核（govern 修复后的重跑结果）
- [ ] `desktop-integration.md` 随 PR 交付，桌面团队对接确认（零改动）
- [x] **P1** 责任人重签 design.md（v1.8 增补节 + 登记表后 5 行），2026-12-02 已签；新 ADR 经责任人裁决不出（草稿已删，裁决记在 design.md 文末 E 节）
- [ ] 实施整改（签认后）：F5 三层行为测试、F2 契约锁定测试、F1 未知 408 锁定测试、S2 表述更正、S3 对接文档更正
- [ ] **P3** verification.md / test-plan.md / implementation-notes.md 补 v1.8 与整改记录
- [ ] **P2** v1.8 增量由另一独立 AI 评审，记录追加 self-review.md
- [ ] 提交并推送（git 写操作逐条授权）

## 挂起与备忘

- **R2 增补（已闭环）**：manifest 已刷新（diff 仅 +1 行：网关分支 `_notify` 条目，规则与既有
  3 条一致）；design.md R2 表已增补第 4 行；剩余动作 = 责任人在 design.md"确认意见"补一句
  二次确认（R10：签认字段须本人编辑，AI 不得代填）。
- **非流式 httpStatus 范围收缩**：责任人已追认（2026-11-30），requirements.md 已更新。
- **升级核对项（F6）**：`gateway_status/codes.py` 的 `_FINAL_KINDS` 镜像上游
  `foundation/errors/provider.py` 的 `_FINAL_IN_BAND_KINDS`——上游升级时按
  UPGRADE-RUNBOOK 核对该私有集合是否变化（anchor：in_band_failure_retryable 语义）。
- 需求原文档（网关团队统一状态码规范）**已入库**：批次目录 `reference/llm-telemetry-status.md`
  （随 `f8ac5cf8` 入库，2026-12-02 责任人追认；此前"不入库、提交时排除"的约定作废）。
- **已裁决不改**（2026-12-02，勿重复提议）：`terminal_queue_rejection` 保留为防御性回退（与 self-review
  一致）；排队通知"同键以网关为准"不变（评审的"路由键恒胜出"否决，只补契约锁定测试）；未知 errCode 遇 408
  保守不重试。详见 design.md 文末 B 节。
- 桌面端（agent_studio_new）为独立仓库，本批次不含其任何代码改动；交接说明见
  `desktop-integration.md`（可选增强仅建议，不要求）。
- 并行批 precautions：`llm_queue`/`client.py` 归 model-queue-client 批次，本批次对 queue_frames.py
  的扩展在该文件内追加，不改其既有逻辑分支。
- 环境注记：本机缺 pwsh（27 个 internal_installer 定制测试红）与 WorkBuddy 沙箱
  safe-delete 守卫（上游若干临时文件类测试红）为存量环境限制，与本批次无关；
  另 verify.py 经管道调用时 tail 会吃掉真实退出码，以 Summary 为准。
