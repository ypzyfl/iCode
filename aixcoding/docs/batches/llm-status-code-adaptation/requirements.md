# 需求：LLM 网关统一状态码适配（B端 TUI + ACP 传递）

> 活文档：随时更新、不签认（git 留痕）；意图确认由 design 签认承载。
> 需求输入：C 端网关团队的统一状态码规范文档（线下提供；**已入库**——批次目录
> `reference/llm-telemetry-status.md`，2026-12-02 责任人追认；库内以 design 映射表与
> `desktop-integration.md` 为准）。

## 背景与问题

C 端（bocsoft CSAS LLM 代理网关）已定义统一状态码规范：同一请求在各遥测表中 `status` 一列数值完全一致，
并给出面向客户端的中文错误文案（规范原文见 `reference/llm-telemetry-status.md`）。本端（B端 TUI，AIxCoding/iCode）
作为网关的 OpenAI 兼容客户端，当前对该规范的适配存在缺口：

1. **流内错误帧未识别**：网关统一流式错误结束帧（`event:stream_error`，§4.2.4）以含 `error` 对象的 SSE 帧
   到达，OpenAI SDK 抛成裸 `APIError`（body=error 对象）。其数值统一码（408/502/403/418/499…）与
   字符串 errCode（`STREAM_DATA_ERROR`/`UPSTREAM_STREAM_TIMEOUT`/`EMITTER_TIMEOUT`…）无任何映射，
   分类落为 UNKNOWN：重试语义可能错误、展示无统一状态码。
2. **数值统一码到不了桌面端**：经 ACP 的失败响应 `data` 中，带内流式错误的 `statusCode` 恒为 null；
   且 iCode 未发送桌面端 §3.0 wire contract 约定的 `httpStatus`/`providerCode`/`requestId` 字段，
   桌面只能从 message 文本 sniff（`Error code: 429` 正则）兜底。
3. **日志缺失**：统一状态码（status + errCode + traceId）的失败记录无专门落点。

**约束（责任人裁决，2026-11-30）**：桌面端（agent_studio_new）代码**完全不改**；若需桌面团队配合，
以说明文档交接（见 `desktop-integration.md`）。

## 目标与非目标

- 目标：
  - TUI 正确识别网关统一状态码与 errCode，给出正确分类（kind/retryable）与展示（网关中文文案）。
  - ACP `session/prompt` 失败响应 `data` 携带：数值统一状态码 + errCode + traceId（有则传），
    字段名对齐桌面端既有读取逻辑（`httpStatus`/`providerCode`/`requestId`），桌面端零改动可达。
  - 失败链路记录日志（detail 技术通道：status / errCode / traceId / model）。
  - 既有行为不回归：QUEUE_FULL 可重试、QUEUE_TIMEOUT/QUEUE_CANCELLED 终态不可重试、
    非网关错误（直连 OpenAI/Anthropic 等）分类与展示不受影响。
  - 向前兼容网关后续新增码（文档 §三 建议码 409/404 等）：未知 errCode 按数值码归类。
- 非目标：
  - 不改桌面端任何代码（含映射表与 UI）；桌面端增强仅以建议形式写入交接文档。
  - 不落库遥测表（那是 C 端职责）；B端仅客户端侧识别/展示/日志。
  - 不透出上游原始 detail（`error.detail`/异常链原文）到 ACP wire——仅进 detail 日志，
    保持对外契约最小（engineMessage 已承载网关中文文案）。
  - 不处理网关建议码的 C 端落地（§三 是 C 端侧改动建议）。

## 用户场景

1. **流式 502**：用户发起对话，上游流内返回 `event:stream_error`（502/`STREAM_DATA_ERROR`/中文文案）。
   现状：流以 UNKNOWN 失败、重试语义靠兜底、桌面只见笼统"执行失败"。
   期望：TUI 展示网关中文文案；重试按 SERVER_ERROR（可重试）；桌面收到 `httpStatus=502` +
   `providerCode=STREAM_DATA_ERROR` + 中文 engineMessage，落 `prompt.turn_failed` 桶。
2. **排队 403**：无模型权限（`MODEL_PERMISSION_DENIED`）。期望：TUI 展示"您没有该模型的访问权限"，
   不可重试；桌面收到 `httpStatus=403` → 现有映射落 `auth.required`（零改动即达）。
3. **排队 429**：队列满（`QUEUE_FULL`）。期望：保持既有 wire 重试退避；桌面收到 `httpStatus=429` →
   现有映射落 `model.rate_limited`。
4. **审计**：开发人员从 `aixcoding.detail.gateway_status` 日志按 traceId/errCode 检索一次失败的全貌。
5. **排队时延排查**（v1.9 草案，2026-12-03 新需求"排队信息日志记录时间并落盘"）：用户反馈
   "排队横幅出得慢 / 排队位置不对"。定位需要对比三个时刻：iCode 收到网关排队帧、iCode 经 ACP
   实际转发、桌面端收到。期望：前两者显式落盘且同卷可 join（含 requestId/status/position 字段），
   后者由桌面端日志给出。

## 验收标准

- [ ] 流内错误帧（502/`STREAM_DATA_ERROR`、408/`UPSTREAM_STREAM_TIMEOUT` 等代表样本）使流以
      显式 kind + retryable 的错误终止；TUI 展示网关中文 message。
- [ ] 403 errCode（`MODEL_PERMISSION_DENIED`/`MODEL_TIME_WINDOW_VIOLATION`）分类 kind=auth_failed、
      retryable=false。
- [ ] `QUEUE_FULL` 仍可重试（既有 wire 退避行为不回归）；`QUEUE_TIMEOUT`/`QUEUE_CANCELLED` 仍终态不可重试。
- [ ] 未知 errCode 按数值统一码经 `status_kind` 归类（文档 §三 新码 409/404 样本验证）。
      未知 errCode 遇 408 保守不重试（2026-12-02 责任人裁决，见 design.md 文末 B 节）。
- [ ] ACP `session/prompt` 失败响应 `data` 含 `httpStatus`（100–599 整数，数值统一码）、
      `providerCode`（errCode，桌面白名单 `^[A-Za-z0-9._:-]{1,64}$` 可通过）、`requestId`（traceId，有则传）；
      既有字段（`code`/`message`/`kind`/`retryable`/`statusCode`/`hint`）不变。
- [ ] 非流式 JsonResult 契约 B 错误：中文 message 可达展示（`ProviderErrorPayload.read` 顶层读取，已验证）。
      **范围调整（2026-11-30 评审 F1 处置；责任人已追认）**：结构化 `httpStatus` 的非流式透传**本轮不做**
      ——facts 层无法区分网关非流式与任意 provider 的 HTTP 4xx/5xx，强行透出会把三字段泄漏到非网关失败
      并打红上游精确字段集测试；区分需新增非流式路径接线点（R2 扩面），收益低（TUI 主链路为流式，
      非流式桌面侧仍走既有 message sniff 兜底）。
- [ ] 失败链路写入 `aixcoding.detail.gateway_status`（status/errCode/traceId/model），主卷无技术事件。
- [ ] 非网关错误路径回归：既有定制测试 + 上游相关测试全绿。
- [ ] 桌面端零改动：`desktop-integration.md` 交付并经责任人确认。
- [ ] **v1.8**（2026-12-01 实施，2026-12-02 追认）：网关放行帧 `{"status":"RUNNING"}` 被识别并吸收，放行
      通知在该帧到达时发出（早于首个数据帧）且只发一次。
- [ ] **v1.8**：排队通知载荷为网关帧体原样透传（`status` 为 `QUEUED` / `RUNNING`，拒绝帧为网关错误体），
      同键以网关为准。
- [ ] **v1.8**：重试请求排上队后，TUI 撤掉尾部重试卡片、清掉状态栏的重试倒计时，改显排队横幅；其他状态卡不受影响。
- [ ] **v1.9**（2026-12-03 新需求，责任人已签认）：每个接收的网关排队帧——首个位置帧、每个心跳、放行帧、
      拒绝帧——在 detail 通道落一行显式本地时间（ISO-8601 带时区）；首帧/放行/拒绝行含 `requestId`。
- [ ] **v1.9**：ACP 实际转发 `_queue_status` 成功后，detail 通道落一行显式转发本地时间，
      含 sessionId/requestId（有则传）/status/position，与接收行同卷可 join；去重抑制的帧不记。
- [ ] **v1.9**：时间戳为追加式——既有日志行文案与既有测试断言不受影响，主卷与 UI 零变化。
- [ ] **v1.9**（2026-12-03 责任人裁决"收到即推"）：`QUEUE_FULL` 在 guard 收到网关拒绝帧时即经
      `_queue_status` 推送桌面（`status=QUEUE_FULL` + 网关帧体原样），时序早于同次失败的
      `_chrys/retry_attempt`；每次尝试的拒绝都推送（不去重）。`QUEUE_TIMEOUT` 既有"收到即推"
      保持并有测试锁定（v1.6 已实现，本轮只补锁定）。
- [ ] **v1.9**：TUI 对可重试拒绝（QUEUE_FULL）不撤重试卡（可重试性以 `gateway_status`
      映射表为事实源）；终态拒绝维持既有行为。`QUEUE_CANCELLED` 维持不推（用户主动取消，
      v1.6 口径不变）。v1.9 原始“不清排队横幅”口径已由 v1.10 修正。
- [x] **v1.10**（2026-12-10 责任人已签认）：`S00QQ001 / QUEUE_FULL` 与
      `S00QQ002 / QUEUE_TIMEOUT` 被拒绝后，TUI 清除排队横幅与“取消排队”按钮，只保留重试卡；
      下次真实排队帧到达时撤下重试卡并恢复排队信息。

## 开放问题

- （已答，留档）桌面端是否需配合？——责任人裁决：完全不需要；出说明文档交接。
- `Error.code`（引擎词，如 `executor_error`）与网关 errCode 的关系：前者是 iCode 事件词汇、后者走
  `providerCode` 通道，二者并存不冲突（桌面分表读取）。
