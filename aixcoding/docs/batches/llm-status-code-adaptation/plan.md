# 任务清单：LLM 网关统一状态码适配

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**2026-12-10：8 位错误码适配残余修复（v1.10，责任人已签认并实施）**——责任人裁决不新开管线，归入本批次。
design v1.10 / requirements / test-plan 已落盘：可重试排队拒绝保留重试卡，但清除失效排队横幅与取消按钮。
已实施上游 +2 行修复及回归测试；针对性回归 46 passed，最终门禁结果见 verification.md。

**2026-12-03：新需求进入并获裁决（排队帧时间落盘 + 排队拒绝收到即推）**——分支 `feat/queue_datelog_disk`（责任人指令创建）。
已呈开工判定单；责任人同日裁决：**QUEUE_TIMEOUT 与 QUEUE_FULL 收到即经 ACP 推送桌面端**（否则桌面拿不到状态会误判卡死）。
按裁决起草 v1.9：requirements / design 增补节 / test-plan / 本清单；**责任人已签认 design v1.9（2026-12-03，确认日期落盘）**，
含 R2 扩面 1 行（`event_handlers.py::on_queue_status` 守卫）与 ADR 裁决（A3 wire 词表扩面**不出 ADR**，随签认生效）。
已实施：登记 2 行、QUEUE_FULL 收到即推、接收/转发两侧时间戳、TUI 防闪烁守卫、行为锚定测试（3 文件 9 例）、
等待清单刷新（重开 1 wait，`unresolved` 与既有 `_notify` 条目同规）、wire 交接文档升版 3 份。
门禁：ruff / format / ty 三平台全绿；verify.py --smart 见 verification.md。
**提交推送待逐条授权**；v1.8 整改（F5/F2/F1/S2/S3/P2/P3）仍按 2026-12-02 签认排队执行。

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
- [x] **v1.10** 责任人签认 design.md 增补节与 R2 语义修正（2026-12-10）
- [x] **v1.10** 实施 `on_queue_status` 清理排队状态、保留重试卡（上游 +2 行）
- [x] **v1.10** 补 QUEUE_FULL / QUEUE_TIMEOUT / 取消按钮显隐 / 重新入队回归测试
- [ ] 带外观察增补的提交推送（逐条授权）
- [ ] PR #157 CI 全量复核（govern 修复后的重跑结果）
- [ ] `desktop-integration.md` 随 PR 交付，桌面团队对接确认（零改动）
- [x] **P1** 责任人重签 design.md（v1.8 增补节 + 登记表后 5 行），2026-12-02 已签；新 ADR 经责任人裁决不出（草稿已删，裁决记在 design.md 文末 E 节）
- [x] 实施整改（签认后）：F5 三层行为测试、F2 契约锁定测试、F1 未知 408 锁定测试、S2 表述更正、S3 对接文档更正
      ——2026-12-03 完成，含一轮范围调整：F5 的全链路层（真实 ChrysApp）按责任人指令（"尽快出测试包"）
      收缩，先落 ChatPanel 级 + handler 级两层（`aixcoding/tests/tui/test_queue_status_retry_card_chain.py`），
      全链路层挂后续补齐；F2/F1/S2/S3 全量完成（85 passed / ruff / ty 三平台绿）
- [ ] **P3** verification.md / test-plan.md / implementation-notes.md 补 v1.8 整改证据（部分：test-plan 已记收缩，verification 证据随测试包验证补）
- [ ] **P2** v1.8 增量由另一独立 AI 评审，记录追加 self-review.md —— 2026-12-03 快速评审已记（见 self-review.md 追加节，完整评审待测试包联调后补）
- [ ] 提交并推送（git 写操作逐条授权）
- [x] **v1.9** 责任人签认 design.md「增补（v1.9，草案待签认）」节（含 R2 扩面 1 行 + A3 的 ADR 裁决呈请），2026-12-03 确认日期落盘
- [x] **v1.9** 登记：design 登记预告表 + R2 表加 `tui-keep-retry-card-on-retryable-rejection`（event_handlers.py）
- [x] **v1.9** 实施·接收侧时间戳：`queue_cancel.py` tracker 三类行 + `queue_frames.py` 心跳行追加 `接收时间=<ISO>`
- [x] **v1.9** 实施·转发侧时间戳：`queue_notify.py` 新增 detail logger（`aixcoding.detail.llm_queue`）+
      `confirm_queue_status` 记 `转发时间=<ISO>`
- [x] **v1.9** 实施·QUEUE_FULL 收到即推：`queue_frames.py` 翻译分支 raise 前发 `rejected` 事件（与 QUEUE_TIMEOUT 同构）
- [x] **v1.9** 实施·TUI 防闪烁：`event_handlers.py::on_queue_status` 可重试拒绝守卫（`verdict_for` 判定）
- [x] **v1.9** 行为锚定测试（test-plan v1.9 矩阵：时间戳 4 项 + 收到即推 5 项）+ 既有回归（3 文件 59 passed）
- [x] **v1.9** wire 交接文档升版：desktop-wire-reference.md（§0/§1④/§4/§5.2/§6/§7.6/§10）+ 透传说明 v1.9 节 +
      协议规范 §4.7 时机修订
- [x] **v1.9** 验证（verify.py --smart）与 verification.md 补记——Summary FAILED (exit 1)，失败全部取证为
      存量环境族（Windows 路径分隔符守卫 ×7、缺 pwsh ~30、Git Bash 路径/zip ×10）与 xdist 并行偶发 ×2
      （单跑复绿），与本批零交集；本批直接证据全绿（59 passed / 清单守卫 57 passed / ruff / ty 三平台）
- [ ] **v1.9** 提交并推送（git 写操作逐条授权）
- [x] **PR #162 评审整改（方案 B：只修文档与登记表，代码层 finding 挂后续）**——B1 登记表
      `tui-keep-retry-card-on-retryable-rejection` 预期计数 1→2（twin group：`:139` import 载体行
      + `:2419` 守卫块，`--strict` 复跑 0 error）；B3 统一 v1.9 签认表述（本节标题、requirements:84）
      并给 design §A1「严格识别」加口径变更注（现契约在 model-queue-client 2026-12-04 假设 6）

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
- 环境注记：本机缺 pwsh（internal_installer `[pwsh]` 定制测试红，数量随参数化漂移）、Git Bash 工具链缺口
  （telemetry binary_cd 路径探测 + `test_cd_release_versions` 的 `zip: command not found`，2026-12-03 取证）
  与 WorkBuddy 沙箱 safe-delete 守卫（上游若干临时文件类测试红）为存量环境限制，与本批次无关；
  另上游守卫 `test_screen_wait_guard_rejects_a_type_only_wait`（7 例）在 Windows 因报错信息用 `\` 而正则
  期望 `/` 恒红（合成 tmp 文件，2026-12-03 单跑复现）；`test_entrypoints` 的 restore/fork 遥测两例在
  xdist 满载下偶发红、单跑复绿（观察记录，未设隔离）。verify.py 经管道调用时 tail 会吃掉真实退出码，以 Summary 为准。

## 待办（PR #162 评审挂起项）

- **B2 待责任人追认（R10 本人落盘）**：`0861c2cb` 在 v1.9 签认落盘前已改上游 `event_handlers.py`
  （A3 守卫 + import）；确认日期 2026-12-03 随 `dd993001` 落盘，属事后签认。剩余动作 = 责任人在
  design.md「确认意见」补一句对 v1.9/A3 上游改动的追认，并在 PR 评论明确追认（AI 不得代填签认字段）。
- [x] **F1（中）已修·横幅悬挂**（2026-12-07 责任人裁决本 PR 修）：守卫加 `event.rejected in
  KNOWN_ERR_CODES` 前置条件——只有映射表已知可重试的码才保留卡片，未知码走既有撤卡/撤横幅路径。
  可达性核实：拒绝事件仅由 `QUEUE_TIMEOUT`/`QUEUE_FULL` 分支与 `TERMINAL_QUEUE_CODES` 产生，
  均在表内，故本次为防御性收紧（未来新增生产者不再误判）；测试见
  `test_queue_status_retry_card_chain.py` 三例（未知码撤 / QUEUE_FULL 保留 / QUEUE_TIMEOUT 撤）。
- [x] **F2（中）已修·时间戳覆盖**（2026-12-07 同裁决）：guard 侧首帧行与 RUNNING 放行帧行追加
  `（接收时间=<ISO>）`（原括号文案前缀不变，满足追加式义务）；新增未武装 tracker 链路的用例
  `test_guard_lines_stamp_the_first_frame_and_release`。说明：评审"v1.9 用例全走未武装链路"与代码
  不符——`test_queue_status_lines_carry_reception_timestamp` 与拒绝行用例均已用
  `tracker.observing(None)` 武装，tracker 三类行有断言；本次补的是 guard 自身行。
- **F3（低）已发生待知会**：`0861c2cb` 改了 model-queue-progress 批次登记的 marker 文本
  （`event_handlers.py:133`/`:2414` 追加括号说明）；`--strict` 已随本次整改复跑，归属批次知会另行确认。
- **F4（低）**：`verdict_for` 对"表内码 + 不一致数值码"取表内 `retryable` 的优先级无测试锁定。
