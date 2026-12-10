# 自评审记录：LLM 网关统一状态码适配

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-11-30
- 确认意见：（可选）
- 评审 AI：WorkBuddy general-purpose 子代理（独立会话；第 1 轮 agent-eaff8997 / 第 2 轮 agent-a9447cdd）
- 开发 AI：WorkBuddy 主会话（GLM）

> 记录档：签认一次，后续追加评审记录不触发重签。

## 2026-11-30 评审结论：通过（附 2 项待责任人批准的门槛，非技术未修项）

- 轮次：2 轮（第 1 轮全量评审 → 修复 → 第 2 轮增量复审通过）
- 方案与实现评估（技术评审摘要）：
  - 大方向表态：**方向正确**——评审 AI 独立表态"定制层翻译 + foundation/ACP 最小接线"是合理路径，
    T2 #1 判定备选 D（wire 层改写）的否决论证充分。
  - 关键决策逐条意见：①定层翻译（同意）；②字段闸门 facts.err_code（同意，修复后闭环成立）；
    ③同 request 重发语义（同意，映射表自带明确）；④manifest 刷新属生成物义务，待 R2 增补批准。
  - T1 要点：问题重述与边界一致；验收标准无漏做（非流式 httpStatus 一项按 F1 处置范围收缩，待追认）。
  - T3 要点：传播路径逐层核对成立（SDK 错误帧→guard→client.py 原样重抛→failure_facts→turn_failed）；
    实现-方案双向保真；legacy `terminal_queue_rejection` 保留为 fallback 属正确防御而非死代码。
  - T4 要点：detail 通道单次 WARNING/失败，量可控；升级脆弱点（manifest 行号、_FINAL_KINDS 镜像、
    SDK 抛帧形态）均有登记或锚定测试。
  - 临时项与例外：非流式 httpStatus 范围收缩与 manifest R2 增补均在 plan.md 挂起与备忘留档。
- blocker 处置：
  - F1（httpStatus 泄漏非网关失败）→ 已修复，验证：228 passed（含上轮红的 4 个上游测试
    tests/app/acp/test_server_failures.py / test_server_extensions.py）+ 新增抑制锚定测试。
  - F2（trajectory_wait_manifest.json 漂移，`test_wait_manifest_matches_source` 红）→
    **待 R2 增补批准**：属"上游文件改动须批准"的生成物刷新，非技术不修项；生成物未写，
    plan.md 已留批准后命令（`uv run python -m tests.support.trajectory_wait_inventory`）与逐条
    复核要求。
- 未修项（次要问题，责任人拍板不修）：
  - N2 | queue_frames.py 网关分支 QUEUE_TIMEOUT 同时触发前端通知与通用日志 | 确认为有意设计：
    非 QUEUE_FULL 的网关失败一律在 detail 留档（评审 AI 亦判定"疑似有意，确认即可"）。
- N1（requestId 截断）已在第 2 轮后追加修复（超 128 整体不发），81 passed 复验。

## 2026-12-03 追加评审：v1.9（9dbc47e0）+ v1.8 整改增量（快速评审）

- 评审 AI：GLM-5.3-Flash（ZCode，责任人 2026-12-03 切换模型后担任独立评审）
- 范围：v1.9 提交 `9dbc47e0` 全量 diff（queue_frames / queue_cancel / queue_notify / event_handlers / 测试 3 文件 / 清单生成物 / 文档）+ 本次整改增量（F1/F2/S2/S3/F5 两层测试）
- 方式：快速评审（技术评审 T1-T4 走查 + 缺陷模式扫描）——**范围注记**：责任人指令"日志无需完整测试、尽快出测试包"，本轮为加速评审，未走完整的评审→修复→复审循环；完整复审待测试包联调后按需补
- 结论：**通过（无 blocker）**。逐项走查：
  - QUEUE_FULL 收到即推：与 QUEUE_TIMEOUT 同构，raise 前经 bus 内联 await 保证时序先于 retry_attempt；raw=None 时 ACP 兜底分支可达；TUI 防闪烁守卫对未知拒绝码经 verdict_for 降级为 retryable=True（保守保留重试卡，方向正确）
  - 时间戳：本地墙钟 ISO-8601，与 asctime 同源；转发锚点 confirm 在 send 成功后（上游次序，测试锁定）；去重帧不发不记（与责任人"有就记没有就不记"口径一致）
  - 生成物：清单重开 1 wait，规则与既有 _notify 条目一致，逐条复核
  - 整改增量：F1 经真实 classify_error 双锁；F2 锁同键以网关为准（v1.8 裁决）；S2/S3 表述与代码一致
- 未修项（次要，不阻塞测试包）：
  - M1 | F5 全链路层（真实 ChrysApp+MainScreen）按指令收缩未落 | 挂 plan.md 后补；两层已锚定核心行为
  - M2 | 转发行 status 取自事件字段而非实际 payload——若上游 server.py 不再调用 confirm 则无时间戳 | 设计即"有就记"，与责任人口径一致，不修

## 2026-12-10 追加评审：v1.10 排队拒绝与排队横幅互斥

- 评审 AI：CodeBuddy `verifier` 独立子代理（只读）；开发：CodeBuddy 主会话协调 `worker-module` / `worker-test`。
- 范围：`event_handlers.py`、两份定制回归测试、v1.10 设计/需求/测试计划/验证记录。
- 轮次：2 轮（首轮发现 marker 登记 blocker → 恢复原登记 marker → 复审通过）。
- blocker 处置：首轮 `gen_customizations.py --strict` 因新 marker 未登记失败；恢复原 marker 首行，
  仅调整后续注释后 strict 通过（215 行登记 / 295 marker / 0 warning），无需扩大签认范围。
- 复审结论：**通过，无 blocker**。可重试拒绝只清排队状态、保留重试卡；终态与未知 R 码行为不变；
  后续真实排队帧仍先撤卡再展示；取消按钮随空 note 隐藏；未改重试策略、ACP、CLI 或非排队错误分支。
- 验证：定向 46 passed；ruff / format / strict / check_docs / diff-check 通过。默认 Smart Test
  上游相关 2877 passed；完整定制套件 53 failed / 1693 passed，失败清单不含排队测试，详见 verification.md §13。
- 未验证项：未做交互式 TUI 冒烟；完整门禁受既有环境/存量失败影响未全绿。
