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
| 非网关错误不受影响 | `test_non_gateway_error_passes_through_the_guard_unchanged`（更新既有：非网关码原样穿透，分类不变） |
| 降级：定制缺失不拖垮主流程 | `test_translate_failure_contained`（坏载体/坏 body → translate 返回 None，既有行为） |
| 上游隐式假设 1（SDK 抛帧形态） | 上述真实 SSE 用例本身即锚（APIError.body 形状被 translate 识别） |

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
