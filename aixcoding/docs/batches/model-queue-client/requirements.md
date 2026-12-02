# 需求：客户端对接模型并发排队（model-queue-client）

> 活文档：随时更新、不签认（git 留痕）；意图确认由 design 签认承载。

## 背景与问题

内网 LLM 网关（Java 服务，`/api/v3/chat/completions` 等）上线「按模型全局并发上限 + FIFO 排队」（服务端能力 `model-concurrency-queue`）。对接文档见会话附带的 `ModelQueueFrontend.md` / `LlmRequestFlow.md`。

iCode 作为客户端，现状与网关契约冲突两处（均已实测确认）：

1. **排队期间整个流式请求失败**。网关在排队时下发 SSE 具名事件 `event:queue_status`，`openai==2.54.0` 把未知具名事件按普通 `data:` 解析成 chunk（`choices=None`，`position/queueSize` 落入 `model_extra`），而 `chat_completions/stream.py` 的 `raise_invalid_stream_event` 判 `choices` 非数组即失败 → 用户看到 invalid response，而不是"在排队"。
2. **排队超时被当成可重试错误**。`event:queue_rejected` 在 SDK 层表现为裸 `openai.APIError`（`status_code=None`，`body={'code','message','traceId'}`），`foundation/errors/_legacy.py` 把裸 `APIError` 列入 `RETRYABLE_TYPE_NAMES` → `QUEUE_TIMEOUT` 会被 wire 层自动重试 10~18 次，每次重新排队，正是网关文档警告的雪崩放大。

## 目标与非目标

- 目标 1：网关下发 `queue_status` 时，流式请求**不失败**，正常等待放行后继续收流。
- 目标 2：`queue_rejected` 按 `error.code` 分流——`QUEUE_FULL` 保持现有可退避重试语义；`QUEUE_TIMEOUT` / `QUEUE_CANCELLED` 为终态，不做自动重试。
- 目标 3（第二批，本设计不含实现）：排队期间在 TUI/CLI 上给出"排队中，前方 N 个请求"的可见提示。

- 非目标：不实现服务端排队逻辑（网关职责）；不对接 `POST /api/v3/chat/completions/cancel`（客户端中断即断连、断连即出队，见网关文档 FAQ Q3）；不新增 `maxConcurrency/maxQueueSize/maxWaitTime` 等客户端配置字段（均为服务端配置）；不改 `QUEUE_FULL` 的重试阶梯（现有 3/7/15…更保守，文档建议值非硬要求）。

## 用户场景

1. 模型并发已满：用户发起提问，请求进入网关队列；iCode 保持连接、不报错、不重排队，放行后正常输出。
2. 排队超时：网关下发 `QUEUE_TIMEOUT`；iCode 立即结束该次请求并给出一句可读失败原因，不再自动重试。
3. 队列已满：网关下发 `QUEUE_FULL`；iCode 沿用现有 transient 重试阶梯退避后重试。

## 验收标准

- [ ] 含 `event:queue_status` 帧的 SSE 流，客户端仍产出完整回复，不抛 invalid response。
- [ ] `queue_status` 帧不产生任何 `ChatResponseUpdate`，不污染回复内容与 usage。
- [ ] guard 捕获 `openai.APIError(body={'code':'QUEUE_TIMEOUT'})` 后转译出的 `ProviderResponseError(retryable=False)`（根因 `APIError` 在 `__cause__` 上），经生产入口 `chrys.foundation.errors.is_retryable`（classify 版）判定为 `False`。
- [ ] `QUEUE_CANCELLED` 同上，转译后判定为 `False`。
- [ ] `openai.APIError(body={'code':'QUEUE_FULL'})` **不经转译**、原样上抛，经同一入口保持 `True`。
- [ ] 排队期间持续收到 `queue_status` 心跳（间隔小于 stall 超时、总时长大于超时）时，不触发 `StreamStall`。
- [ ] 非 QUEUE 错误（`UPSTREAM_TIMEOUT`、普通 429、连接错误）分类与重试行为不变。
- [ ] 定制模块导入失败时，上游流式行为回退到改造前（不因定制缺失而阻断）。

## 开放问题

- 第二批 UI 的呈现形态（转写区一行状态 vs 状态栏）与事件载体，待第二批设计确定。

---

## 追加：排队中主动取消（2026-11-19，责任人裁决）

> 原「非目标」（第 20 行）中"不对接 `POST /api/v3/chat/completions/cancel`"一条**撤销**。
> 责任人澄清"断连即出队"的真实语义：客户端断连后**主动发取消排队通知**（仅当仍在排队中；已放行则无需通知），
> 不是服务端从断连自动感知。契约见 `ModelQueueFrontend.md` §3.6 与 `LlmRequestFlow.md` §5。

### 目标

- 目标 4：请求携带**队列元素 ID**——用上游每个 HTTP 尝试都发的 `Chrys-Request-Attempt-Id` 请求头（v1.3 起不再写请求体），使服务端可用它定位排队中的请求。
- 目标 5：用户中断（TUI Interrupt / ACP `session/cancel` / CLI Ctrl+C / 任何导致流关闭的路径）时，
  若该请求**仍在排队**，客户端调用 `POST /api/v3/chat/completions/cancel`（body `{model, request_id}`，
  `token` 头）通知服务端出队，释放并发槽位给队尾。
- 目标 6：**不在排队中则不通知**——已放行（收到首个数据帧）或从未排队（直通）时中断，不发 cancel。

### 非目标

- 非流式请求（网关侧非流式不推排队进度、也无法在客户端侧判定排队态）不武装取消；请求头由上游无条件携带，网关可按头关联。
- 子代理与 workflow 节点（不注入排队回调，与 v1.0 范围边界一致）不接。
- 取消后的 UI 提示：用户已主动中断，本地按"已中断"收尾，不渲染 `QUEUE_CANCELLED`。
- 不做"取消失败自动重试"：`409/404` 属正常结果，`5xx`/超时只记日志。

### 验收标准

- [ ] 请求头 `Chrys-Request-Attempt-Id` 为 32 位小写 hex；每个 HTTP 尝试一个新值（SDK 重试/重定向各算一次）；
      请求体不带 `request_id`。
- [ ] 排队中中断 → 发出 cancel 请求，`model` 与主请求一致、`request_id` 等于该次尝试的头值，
      `token` 头与主请求同源：原请求 `token` 头优先，回退 profile `api_key`（v1.5）；cancel 的 TLS 校验与代理旁路继承
      profile 的 `verify_ssl` / `bypass_proxy`（v1.6）。
- [ ] 已收到首个数据帧后中断 → **不**发 cancel。
- [ ] 未排队（直通、从未收到 `queue_status`）时中断 → **不**发 cancel。
- [ ] cancel 返回 `204` / `409` / `404` 时静默通过；`500` / 网络错误 / 超时（2s）只记 warning，
      **不**阻塞、不改变中断行为、不影响后续请求。
- [ ] 定制包导入失败时回退 v1.0 行为（无 `request_id`、无 cancel），流式照常。
- [ ] 非流式路径行为完全不变。

### 已知限制（2026-11-24 v1.3 更新）

- 队列元素 ID 依赖网关读取 `Chrys-Request-Attempt-Id` 请求头：网关未升级/未透传时，cancel 恒 404
  （客户端按契约内正常结果记日志）。上线顺序必须**网关先、客户端后**。
- profile 固定 `request_id` 的能力取消（`chrys-` 是保留前缀，配置无法覆盖）；v1.1/v1.2 的
  "同一 profile 并发共享 id"（C3）随之消失。
- 非流式只带请求头、不武装取消；`QUEUE_TIMEOUT` 仍是终态，不自动重试。

---

## 追加：排队帧按内容识别，排队状态进日志（2026-12-02，责任人裁决）

> 背景：网关为兼容不含本批 guard 的旧版客户端（≤ v0.35.2），把 `queue_status` 位置帧的 `choices` 由 null 改为
> 空数组（旧版上游解码器对 `choices` 非数组的帧直接判 invalid response，对空数组静默放行；实测 v0.31.0 / v0.35.2）。
> v1.0 的识别判据以 `choices is None` 为第一道门，新形状的帧不被识别：流不失败，但排队位置不显示，每个心跳一条
> 「无法识别的网关排队帧」告警。责任人裁决：识别改为按帧内容判定；排队状态要能在日志中看到并落盘；
> 每个排队状态都要能经 ACP 透传到桌面端。

### 目标

- 目标 7：位置帧按「帧内没有模型输出」识别——`choices` 为 null、空数组、或每个 choice 的 delta 为空
  （可只有 role、空串、provider 的空扩展字段）三种形状同样对待；`id` / `usage` / 排队字段
  （`position`、`queueSize` 均为 int）判据不变。
- 目标 8：带输出（文本、推理、工具调用、拒绝、`finish_reason`）的帧，即使带排队字段、即使没有 `id`，也绝不被当成排队帧吞掉。
- 目标 9：每个被吸收的排队帧都以 INFO 写入 `aixcoding.detail.log`（重复心跳也算）；位置变化、放行、拒绝另在
  模块 logger 与主卷 `aixcoding.log` 各写一条（主卷为人话表述）。
- 目标 10：识别出的每个排队状态（每个新位置、放行、拒绝）都经 ACP `queue_status` 通知到达桌面端；
  同一请求同一位置的重复心跳沿用 progress 批 v1.4 D2 的去重，不重复通知。

### 非目标

- 不识别网关的显式放行帧 `{"status":"RUNNING"}`：该识别在 `llm-status-code-adaptation` 批次（v1.8），本分支不含；
  放行仍以首个数据帧为准。带 `choices: []` 的放行帧被上游静默吸收，不影响流；**不带 `choices` 的放行帧在本分支
  仍会以 `'choices' is NoneType` 失败**。
- 不改旧版客户端：旧版不报错依赖网关下发带 `choices` 数组的帧，客户端无法为已发布的旧版兜底。
- ACP 载荷词汇不变（排队中 / 放行 / 拒绝），不做帧体原样透传（在 `llm-status-code-adaptation` 批次）。
- 不取消 ACP 对重复心跳的去重。

### 验收标准

- [ ] `choices` 为 null / `[]` / `[{"index":0,"delta":{},"finish_reason":null}]` 的位置帧均被识别并吸收，回复与 usage 完整。
- [ ] delta 只有 role 或空串（含 provider 的空 `reasoning_content` 扩展字段）时仍识别为排队帧。
- [ ] 带文本 / 工具调用 / `finish_reason` / `usage` / `id` 的帧即使带 `position`、`queueSize`、没有 `id`，也原样下传，
      不产出排队状态；带排队字段而不符合契约的帧有「无法识别的网关排队帧」告警。
- [ ] 每个排队帧在 `aixcoding.detail` 通道留下一条 INFO 记录；位置变化在模块 logger 为 INFO，同位置重复心跳为 DEBUG。
- [ ] 主卷 `aixcoding.llm_queue`：排队与每次位置变化各一条、放行一条（带等待秒数）、拒绝一条（带网关原文），
      用户取消一条「模型排队已取消」。
- [ ] 三种帧形状下，guard 报告的每个状态按序到达 ACP 客户端（每个新位置一条「排队中」、放行一条「放行」）。
- [ ] 不改任何上游文件；`gen_customizations --strict` 0 warning；等待清单无需刷新。

---

## 追加：ACP 队列通知原样透传（2026-12-02，责任人裁决）

- 目标 11：ACP `queue_status` 载荷原样携带网关帧体——`type`、`status`（`QUEUED` / `RUNNING` / 拒绝体原词）、
  `position`、`queueSize`、`traceId` 等网关自有字段不翻译、不改名；iCode 只补路由键 `sessionId`（恒有）与
  `requestId`（tracker 武装时），同键以网关为准。
- 目标 12：网关的显式放行帧（`status: "RUNNING"`）到达即放行，早于首个数据帧；放行通知同样携带网关帧体，
  且只通知一次。
- 非目标：连 `choices` 一起透传——它是 SDK 声明字段，只能在 SSE 字节层取得，v1.0 已否决该方案（过度设计）；
  桌面端渲染不依赖它。
- 验收：真实帧 `{"type":"queue_status","status":"QUEUED","position":2,"queueSize":5,"choices":[]}`
  的 ACP 载荷为 `{"sessionId":…, "requestId":…, "type":"queue_status", "status":"QUEUED", "position":2, "queueSize":5}`；
  `{"type":"queue_status","status":"RUNNING","choices":[]}` 的载荷为 `{"sessionId":…, "type":"queue_status", "status":"RUNNING"}`
  且只发一次；拒绝帧透传网关错误体并补 `status` 兜底；同一请求同一位置的心跳仍去重。
