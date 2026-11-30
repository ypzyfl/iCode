# 任务清单：LLM 网关统一状态码适配

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**批次完成，待提 PR**——全部代码与文档就绪：双 AI 自审收敛（self-review.md 已签认）、R2 四行清单
全部批准（含 manifest 生成物，已刷新，架构测试 57 passed）、非流式范围调整已追认、design.md
确认意见已由责任人更新（2026-11-30）。待办仅剩：git 提交/push/PR（按逐条授权执行），
交付报告按 §7 固定格式组装进 PR 描述。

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
- [x] 提交并推送：commit `2c407a1f`（19 files, +1312/−22）→ `origin/feat/llm-status-code-adaptation`（2026-11-30；gh 未安装，PR 由责任人在网页创建：https://github.com/ypzyfl/iCode/pull/new/feat/llm-status-code-adaptation ，PR 描述文本见 `.workbuddy/pr-body-llm-status-code-adaptation.md`）
- [ ] `desktop-integration.md` 随 PR 交付，桌面团队对接确认（零改动）

## 挂起与备忘

- **R2 增补（已闭环）**：manifest 已刷新（diff 仅 +1 行：网关分支 `_notify` 条目，规则与既有
  3 条一致）；design.md R2 表已增补第 4 行；剩余动作 = 责任人在 design.md"确认意见"补一句
  二次确认（R10：签认字段须本人编辑，AI 不得代填）。
- **非流式 httpStatus 范围收缩**：责任人已追认（2026-11-30），requirements.md 已更新。
- **升级核对项（F6）**：`gateway_status/codes.py` 的 `_FINAL_KINDS` 镜像上游
  `foundation/errors/provider.py` 的 `_FINAL_IN_BAND_KINDS`——上游升级时按
  UPGRADE-RUNBOOK 核对该私有集合是否变化（anchor：in_band_failure_retryable 语义）。
- 需求原文档（网关团队统一状态码规范）**不入库**：本地副本在批次目录 `reference/`
  （原件在微信接收目录），仅本机开发参考；提交时排除该目录。
- 桌面端（agent_studio_new）为独立仓库，本批次不含其任何代码改动；交接说明见
  `desktop-integration.md`（可选增强仅建议，不要求）。
- 并行批 precautions：`llm_queue`/`client.py` 归 model-queue-client 批次，本批次对 queue_frames.py
  的扩展在该文件内追加，不改其既有逻辑分支。
- 环境注记：本机缺 pwsh（27 个 internal_installer 定制测试红）与 WorkBuddy 沙箱
  safe-delete 守卫（上游若干临时文件类测试红）为存量环境限制，与本批次无关；
  另 verify.py 经管道调用时 tail 会吃掉真实退出码，以 Summary 为准。
