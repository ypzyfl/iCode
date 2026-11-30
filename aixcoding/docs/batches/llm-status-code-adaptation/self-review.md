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
