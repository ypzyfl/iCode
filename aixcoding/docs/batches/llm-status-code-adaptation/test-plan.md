# 测试计划：LLM 网关统一状态码适配

> 活文档：随时更新、不签认（git 留痕）。实现前定稿覆盖矩阵；验证证据落 `verification.md`。

## 测试策略

- **行为锚定优先**（DEVELOPMENT.md §5）：真实 openai `AsyncStream` 经 `httpx.MockTransport`
  解析合成 SSE（禁 mock SDK 分帧）；真实 `failure_facts` / `failure_fields`（禁 mock 上游符号）；
  mock 只允许用于锚点之外的协作对象（如 httpx 传输层）。
- 落点：`aixcoding/tests/llm/test_gateway_status.py`（新）+ `aixcoding/tests/llm/test_model_queue_frames.py`
  （既有回归按新契约更新，逐条在 §3 说明）。
- 日志断言复用 `aixcoding/tests/llm/conftest.py::detail_records`（捕获 `aixcoding.detail` 子树，
  `aixcoding.detail.gateway_status` 在其内）。

## 覆盖矩阵（验收标准 × 用例）

| 验收标准（requirements） | 用例 |
|---|---|
| 流内错误帧显式 kind+retryable 终止、TUI 中文文案 | `test_stream_error_frame_translates_to_explicit_kind`（真实 SDK SSE：`event:stream_error` 502/STREAM_DATA_ERROR → ProviderResponseError，kind=server_error、retryable=True、provider_message=网关中文） |
| 403 分类 auth_failed、不可重试 | `test_permission_denied_maps_to_auth_failed`（MODEL_PERMISSION_DENIED → kind=auth_failed、retryable=False） |
| QUEUE_FULL 仍可重试 | `test_queue_full_translates_but_stays_retryable`（更新既有：ProviderResponseError、retryable=True、kind=rate_limited、carrier status=429） |
| QUEUE_TIMEOUT/CANCELLED 终态保持 | `test_terminal_queue_codes_are_not_retryable`（既有保留：retryable=False + is_retryable=False） |
| 未知 errCode 按 status_kind 归类（§三 409/404） | `test_unknown_err_code_falls_back_to_status_kind`（err_code=`FUTURE_CODE`+code=409 → request_rejected；code=404 → request_rejected） |
| ACP data 含 httpStatus/providerCode/requestId，既有字段不变 | `test_failure_fields_emit_desktop_contract`（真实 `failure_fields`：三字段透出、缺 traceId 不发 requestId、既有 kind/retryable/statusCode/hint 不变） |
| 非流式 JsonResult 顶层读取 | `test_jsonresult_payload_reads_top_level_message`（真实 `ProviderErrorPayload.read`：success=false+code+message） |
| detail 日志 | `test_gateway_failure_is_logged_with_status_and_trace`（aixcoding.detail.gateway_status：status/err_code/trace_id） |
| carrier → facts 填充（假设 2） | `test_failure_facts_carry_gateway_fields`（真实 `failure_facts`：status_code=统一码、err_code、trace_id） |
| 非网关错误不受影响 | `test_non_queue_error_passes_through_the_guard_unchanged`（更新既有：非网关码原样穿透，分类不变） |
| 降级：定制缺失不拖垮主流程 | `test_unavailable_customization_falls_back_to_the_plain_stream`（定制包导入失败 → 退回普通流）；`test_failure_facts_survive_a_malformed_carrier`（坏载体 → facts 三字段 None）；`test_non_gateway_numeric_body_is_not_translated`（非网关 body → translate 返回 None） |
| 上游隐式假设 1（SDK 抛帧形态） | 上述真实 SSE 用例本身即锚（APIError.body 形状被 translate 识别） |

## 覆盖矩阵（v1.8 + 2026-12-02 评审整改）

落点：既有用例在 `aixcoding/tests/llm/test_model_queue_frames.py` 与 `aixcoding/tests/acp/test_queue_notify.py`；
新增用例放 `aixcoding/tests/`（TUI 用例沿 `aixcoding/tests/tui/` 的自建夹具，不依赖上游 `tests/support/`）。

| 验收标准（requirements v1.8 / 整改裁决） | 用例 |
|---|---|
| 放行帧 `{"status":"RUNNING"}` 被识别并吸收、不破坏流 | `test_release_frame_does_not_break_the_stream`（真实 SDK SSE） |
| 放行通知只发一次 | `test_release_frame_announces_the_release_exactly_once` |
| 排队帧体原样透传 | `test_queue_frames_carry_the_gateway_body_verbatim`；`test_queue_notify.py` 的载荷用例 |
| 同键以网关为准（责任人裁决不变） | 新增：网关帧体自带 `sessionId` / `requestId` 时载荷取网关值（`test_queue_notify.py`） |
| 未知 errCode 遇 408 保守不重试 | 新增 `test_unknown_err_code_at_408_is_not_retryable`（真实 `translate_gateway_failure` → `classify_error`） |
| 排队帧撤尾部重试卡片、不动其他状态卡 | 新增（`ChatPanel` 级，调用真实 `ChatPanel.drop_retry_note`）：尾部是 `RetryMessage` → 撤除并返回 True；尾部是 `ErrorMessage` / `InterruptedMessage` → 不动并返回 False；无尾部状态卡 → False |
| 先撤卡再显示排队；放行帧同样撤 | 新增（handler 级，真实 `BackendEventHandler.on_queue_status`，替身只记录调用） |
| 重试卡换成排队横幅且状态栏清空（登记表 4 个 anchor） | 新增（全链路，真实 `ChrysApp` + `MainScreen`：presenter / view adapter / panel 均为真实对象） **范围调整（2026-12-03，责任人指令"尽快出测试包"）**：全链路层本轮收缩；`aixcoding/tests/tui/test_queue_status_retry_card_chain.py` 落 ChatPanel 级 + handler 级两层（先撤卡再显示、放行同样撤），全链路层挂 plan.md 后补 |

## 异常与降级路径

- body 非 dict / err_code 非字符串 / 数值码越界（<100 或 >599）→ 不识别（返回 None），保持既有穿透。
- `aixcoding_gateway_failure` 属性缺失或形状坏 → facts.py 全吞错，FailureFacts 三字段为 None（行为同今天）。
- openai SDK 版本变更导致错误帧抛出形态变化 → 真实 SSE 用例红（行为锚定报警），按 UPGRADE-RUNBOOK 处理。

## 既有测试更新说明（model-queue-client 批次测试，行为按新契约收敛）

| 既有用例 | 变更 | 理由 |
|---|---|---|
| `test_queue_full_stays_retryable` | 断言从"原样穿透（`is error`）"改为"翻译后 retryable=True + kind=rate_limited + carrier status=429" | 签认设计：QUEUE_FULL 翻译以携带统一码（桌面 429→model.rate_limited），重试行为不回归 |
| `test_queue_full_is_reported_in_the_detail_channel` | 断言 detail 记录含 QUEUE_FULL（不变）+ 期望异常类型 APIError→ProviderResponseError | 翻译后异常类型变化 |
| `test_non_queue_error_passes_through_the_guard_unchanged` | 样例从 `UPSTREAM_TIMEOUT`（现属网关映射表）换成真非网关错误（如普通 httpx.ReadTimeout） | 该码现被翻译（retryable=True、kind 收敛），穿透语义改由非网关错误承载 |
| `test_terminal_rejection_is_logged` / `test_rejection_body_is_logged` | 断言保留（guard 网关分支的日志从"网关拒绝排队请求：code=%s retryable=False"改为中性的"网关统一状态码失败：code=%s retryable=%s"，既有断言的子串 `code=QUEUE_TIMEOUT retryable=False` 仍匹配） | 日志覆盖 queue 与统一帧两类来源，措辞中性化 |

## 覆盖矩阵（v1.9，已签认实施）

落点：`aixcoding/tests/llm/test_model_queue_frames.py`（接收侧，真实 SSE 跑 guard + tracker）、
`aixcoding/tests/acp/test_queue_notify.py`（转发侧）。日志断言复用
`aixcoding/tests/llm/conftest.py::detail_records`（捕获 `aixcoding.detail` 子树）。

| 验收标准（requirements v1.9） | 用例 |
|---|---|
| 首帧/放行/拒绝三类行含显式接收时间 | `test_queue_status_lines_carry_reception_timestamp`（真实 SSE；三类行的 detail 记录各含 `接收时间=`，值经 `datetime.fromisoformat` 解析成功且 `utcoffset() is not None`） |
| 心跳行含显式接收时间 | 同用例多帧参数化：第 2 个及以后的位置帧记录含 `接收时间=`（guard 心跳行，无 requestId 属现状） |
| 转发成功落转发时间 | `test_forwarded_queue_status_logs_wire_time`（真实 `queue_status_payload` → `confirm_queue_status`；detail 记录含 `转发时间=` 与 sessionId/requestId/status/position 字段） |
| 去重抑制的帧不记转发 | `test_deduped_heartbeat_logs_no_wire_time`（同 `(requestId, position)` 二次到达 → payload None → 无 `转发时间=` 记录） |
| QUEUE_FULL 收到即推（2026-12-03 裁决） | 扩展 `test_queue_full_translates_but_stays_retryable`：on_status 先收到 `rejected=QUEUE_FULL` 事件（raw body / message / traceId 齐）再 raise |
| QUEUE_TIMEOUT 收到即推保持 | 既有推送用例原样跑绿即锁定（`test_model_queue_frames.py` 既有 QUEUE_TIMEOUT 通知断言） |
| ACP 拒绝透传（QUEUE_FULL 载荷） | `test_queue_notify.py` 新增：rejected=QUEUE_FULL → payload 含 `status=QUEUE_FULL` + raw spread + sessionId/requestId，不去重（每次尝试各推） |
| TUI 可重试拒绝不撤卡（v1.9 原始口径） | handler 级真实 `on_queue_status` + 替身 UI：rejected=QUEUE_FULL → 不撤重试卡；v1.10 起同时要求清横幅（见下节） |
| 收到即推的时序 | 同一失败内 `GatewayQueueStatus`（rejected）先于 `InvocationRetryAttempt`（真实 guard，wire 策略桩记录次序） |
| 既有行文案不回归 | 既有用例原样跑绿（时间字段为追加式，子串断言不破——§既有测试更新说明 同口径） |
| 追加（2026-12-07，PR #162 F2）：未武装 tracker 链路下 guard 自身首帧/放行行也带时间 | `test_guard_lines_stamp_the_first_frame_and_release`（无 `on_status` 直喂 guard，两行 `接收时间=` 可解析且带时区） |
| 追加（2026-12-07，PR #162 F1）：未知拒绝码不保留卡片/横幅 | `test_unknown_refusal_retires_the_card_instead_of_keeping_it`；`QUEUE_FULL` / `QUEUE_TIMEOUT` 两例锁定既有分支不变 |

## 覆盖矩阵（v1.10，2026-12-10 责任人已签认）

| 验收标准 | 用例 |
|---|---|
| `S00QQ001 / QUEUE_FULL` 拒绝后保留重试卡、清除排队状态 | handler 级真实 `on_queue_status`：断言不调用 `drop_retry_note`，调用 `show_queue_status(-1, 0)` |
| `S00QQ002 / QUEUE_TIMEOUT` 拒绝后保留重试卡、清除排队状态 | 同上，参数化统一码与 legacy 拒绝码 |
| 清空排队文案时隐藏“取消排队”按钮 | 真实 `WaitingRow.set_queue_note("")`：`queue_note == ""` 且取消按钮 `display` 为 False |
| 后续真实排队帧恢复互斥展示 | 既有 handler 链路：先 `drop_retry_note()`，再以新 position 调用 `show_queue_status` |
| 终态拒绝与未知码既有行为不回归 | 既有 `test_unknown_refusal_retires_the_card_instead_of_keeping_it` 等用例保持通过 |
