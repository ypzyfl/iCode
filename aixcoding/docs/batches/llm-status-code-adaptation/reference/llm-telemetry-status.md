# LLM 请求链路状态码说明（统一状态码）

本文档基于 `com.bocsoft.csas.extension.llm.config.LlmTelemetryConstants` 中定义的状态码常量，
说明 LLM 请求链路中各阶段产生的**统一状态码**与**面向客户端的错误文案**。

以下字段在落库时**必须使用同一套状态码**，同一请求场景在各表中数值完全一致，
可直接通过 `status` 一列查询：

| 字段 | 表 |
| --- | --- |
| `status` | `api_usage_extras` |
| `llm_status` | `telemetry_event_logs` |
| `response_status` | `llm_proxy_raw_call_logs` |
| `status` | `api_usages` |

> 文案约定：表格中「现有文案」一律为**当前代码中的原文**（字符串常量或代码模板）；
> 动态拼接的文案标注「动态：…」并给出模板；代码中无文案的场景标注「—（无文案）」，
> 并在「建议文案」列给出建议（带 `【建议】` 前缀，非现状）。

## 统一状态码一览（现有常量）

| 状态码 | 常量 | 归类 | 含义 |
| --- | --- | --- | --- |
| 200 | `STATUS_NORMAL` | 成功 | 正常 |
| 201 | `STATUS_SHOWN` | 成功（预留） | 已展示（预留，暂未启用） |
| 202 | `STATUS_ACCEPTED` | 成功 | 代码补全空输出，视作采纳 |
| 400 | `STATUS_TOO_LONG` | 失败（预留） | 请求超长（预留，暂未启用） |
| 403 | `STATUS_FORBIDDEN` | 失败 | 权限/时段拒绝；亦为黑名单拒绝的 HTTP 码 |
| 408 | `STATUS_TIMEOUT` | 失败 | 请求超时 |
| 418 | `CLIENT_STOP` | 失败 | 用户主动停止 |
| 422 | `STATUS_VALIDATION_ERROR` | 失败 | 参数校验失败 |
| 429 | `STATUS_RATE_LIMITED` | 失败 | 限流拒绝 |
| 499 | `NETWORK_ERROR` | 失败 | 客户端网络异常断开 |
| 502 | `STATUS_UPSTREAM_ERROR` | 失败 | 上游错误 |

状态判断辅助方法：`isSuccessStatus(int)`（`>=200 && <300`）、`isErrorStatus(int)`（`>=400`）。

---

# 一、SSE 建立前（含非流式请求）的错误

指请求进入后、SSE emitter / 上游流建立之前就失败的场景，含入口校验、排队、前置校验、非流式上游调用。

## 1.1 入口参数校验（Controller）

| 场景 | 状态码 | errCode（现有） | 现有文案（代码原文） | 建议文案 / 备注 |
| --- | --- | --- | --- | --- |
| model 为空（v1/v2/v3 入口拦截） | 422 | `INVALID_REQUEST` | `model 不能为空` |  |

## 1.2 排队被拒（LlmQueueService / QueuedLlmInvoker）

| 场景 | 状态码 | errCode（现有） | 现有文案（代码原文） | 建议文案 / 备注 |
| --- | --- | --- | --- | --- |
| 队列已满 | 429（HTTP） | `QUEUE_FULL` | `模型排队已满，请稍后重试` |  |
| 排队等待超时 | 408（HTTP） | `QUEUE_TIMEOUT` | `排队等待超时` |  |
| 相同 request_id 重复 | 409（HTTP） | `QUEUE_DUPLICATE` | `相同 request_id 的请求正在处理或排队中` |  |
| 排队被取消 | 409（HTTP） | `QUEUE_CANCELLED` | `请求排队已取消` |  |
| model 未配置（队列侧） | 400（HTTP） | `INVALID_MODEL` | `模型未配置或不存在` |  |
| 排队后续作失败（流式） | —（未归码） | `QUEUE_CONTINUATION_ERROR` | `排队后调用大模型失败` |  |
| 取消排队接口（`/cancel`，非模型调用链路） | 400 / 409 / 404 / 500 | `INVALID_REQUEST` / `REQUEST_ALREADY_RUNNING` / `REQUEST_NOT_FOUND` / `CANCEL_FAILED` | `model 和 request_id 不能为空` / `请求已开始执行，无法取消` / `未找到可取消的排队请求` / `取消排队失败` |  |

## 1.3 前置校验

| 场景 | 状态码 | errCode（现有） | 现有文案（代码原文） | 建议文案 / 备注 |
| --- | --- | --- | --- | --- |
| 无模型访问权限 | 403 | `MODEL_PERMISSION_DENIED` | `您没有该模型的访问权限` |  |
| 不在该模型的可用时段内 | 403 | `MODEL_TIME_WINDOW_VIOLATION` | `当前不在该模型的可用时段内` |  |
| 黑名单命中（限流模块） | 403 | `BLACKLIST_REJECT`（type=`blacklist_rejected`） | `请求地址已被列入黑名单` |  |
| model 为空（prepareExecution 防御） | 422（流式落库；**非流式不落库**） | —（code=null） | `model 不能为空` |  |
| 未找到生效模型配置 | 422（流式落库；**非流式不落库**） | —（code=null） | 动态：`未找到生效模型配置: <modelKey>` |  |
| 存在重复生效的模型配置 | 422（流式落库；**非流式不落库**） | —（code=null） | 动态：`存在重复生效的模型配置: <modelKey>` |  |

## 1.4 非流式上游调用失败

| 场景 | 状态码 | errCode（现有） | 现有文案（代码原文） | 建议文案 / 备注 |
| --- | --- | --- | --- | --- |
| 上游 2xx（成功） | 200 | — | —（无文案） |  |
| 上游非 2xx、无 HTML 错误页 | 502 | `UPSTREAM_NON_2XX` | `上游返回非成功状态` |  |
| 上游网关错误 HTML（非超时） | 502 | `UPSTREAM_GATEWAY_ERROR` | 动态模板：`上游网关错误(HTTP <code> <reason>)`（reason 为空则无尾部空格） |  |
| 上游网关超时 HTML | 408 | `UPSTREAM_GATEWAY_TIMEOUT` | 动态模板：`上游网关超时(HTTP <code> <reason>)` |  |
| 调用异常（超时） | 408 | `UPSTREAM_TIMEOUT` | 返回客户端：`上游请求超时或失败`；落库 `error_message` 为异常链原文（动态） |  |
| 调用异常（非超时） | 502 | `UPSTREAM_ERROR` | 返回客户端：`上游服务调用失败`；落库 `error_message` 为异常链原文（动态），如 `上游响应为空` |  |
| 异常被 rethrow 后的全局兜底 | 不落库 | — | HTTP 400 `业务异常:<msg>`（BusinessException）；HTTP 408 `系统异常: 上游模型服务响应超时，请稍后重试`（TimeoutException） |  |

---

# 二、SSE 流式过程中的错误

指 SSE 已建立、上游流开始后产生的错误（流内错误 / 上游流异常 / SSE 超时 / 客户端断连），以及流式成功与采纳。

## 2.1 流内错误

| 场景 | 状态码 | errCode（现有） | 现有文案（代码原文） | 建议文案 / 备注 |
| --- | --- | --- | --- | --- |
| 流内通用错误 `{"error":{...,"message":...}}`（含网关超时标记） | 408 / 502 | `STREAM_GATEWAY_TIMEOUT` / `STREAM_DATA_ERROR` | 动态：上游 `error.message` 原文；**message 缺失时为 null（无文案）** |  |
| TMTP 流内错误（msg / errMsg 格式） | 502（内嵌通道不存在→code 400） | `STREAM_DATA_ERROR`（落库） | 动态：TMTP 返回的 `msg`（缺省回退 `errMsg`）原文；默认 `未知 TMTP 错误` |  |
| `error_code` / `error_msg` 格式 | 502 | `STREAM_DATA_ERROR`（落库） | 动态：上游 `error_msg` 原文；**缺失时为 null（无文案）** |  |
| 非 JSON 文本（含 nginx HTML 错误页） | 408 / 502 | `STREAM_GATEWAY_TIMEOUT` / `STREAM_DATA_ERROR` | 动态：HTML 解析文案（`上游网关超时/错误(HTTP <code> <reason>)`）；非 HTML 原文截断 200 字符预览 |  |

## 2.2 上游流异常 / 空闲超时

| 场景 | 状态码 | errCode（现有） | 现有文案（代码原文） | 建议文案 / 备注 |
| --- | --- | --- | --- | --- |
| 上游流式请求超时 | 408 | `UPSTREAM_STREAM_TIMEOUT` | `上游流式请求超时` | 保留 |
| 上游流式请求失败 | 502 | `UPSTREAM_STREAM_ERROR` | `上游流式请求失败` | 保留 |

## 2.3 SSE 连接超时

| 场景 | 状态码 | errCode（现有） | 现有文案（代码原文） | 建议文案 / 备注 |
| --- | --- | --- | --- | --- |
| SseEmitter 空闲超时（常量当前为 0=永不超时，兜底场景） | 408 | `EMITTER_TIMEOUT` | 返回客户端错误帧：`SSE 连接超时`；**落库 `error_message` 为 `SseEmitter timeout`（英文原文，两处不一致）** | `【建议】统一为`SSE 连接超时`` |

## 2.4 客户端断连

| 场景 | 状态码 | errCode（现有） | 现有文案（代码原文） | 建议文案 / 备注 |
| --- | --- | --- | --- | --- |
| 用户主动停止（Broken pipe） | 418 | `CLIENT_STOP` | `客户端主动停止` |  |
| 客户端网络异常断开（reset / forcibly closed / unreachable / no route to host） | 499 | `NETWORK_ERROR` | `客户端网络异常断开` |  |
| 断连判定为超时（timed out / timeout） | 408 | `MODEL_TIME_OUT` | `模型返回超时` |  |
| 无法识别的断连（兜底） | 499 | `NETWORK_ERROR` | `客户端网络异常断开` |  |

断连判定优先级（异常链消息，小写匹配）：

| 异常特征 | 统一状态 |
| --- | --- |
| broken pipe | 418 用户主动停止 |
| reset / forcibly closed / unreachable / no route to host | 499 网络异常 |
| timed out / timeout | 408 超时 |
| 其他无法识别的断连 | 499 网络异常（兜底） |

## 2.5 流式成功与采纳（onComplete / 异步遥测）

| 场景 | 状态码 | errCode（现有） | 现有文案（代码原文） | 建议文案 / 备注 |
| --- | --- | --- | --- | --- |
| 流式 2xx 正常完成 | 200 | — | —（无文案） | 成功场景，无需文案 |
| 代码补全（chatType=3）200 空输出，视作采纳 | 202 | — | —（无文案） | `【建议】如需向客户端提示，可推「响应已采纳」等埋点文案（异步计算，不影响主链路）` |

---

# 三、建议新增 / 调整的状态码（建议，非现状）

| 建议码 | 建议常量 | 归类 | 覆盖场景 | 理由 | 落地建议 |
| --- | --- | --- | --- | --- | --- |
| 409 | `STATUS_DUPLICATE`（新增） | 失败 | 排队链路重复 request_id（现 `QUEUE_DUPLICATE`） | 标准 HTTP 语义，区分「重复请求」 | 被拒分支调 `publishRejectedUsageLog(409, "QUEUE_DUPLICATE", ...)` |
| 409 | `STATUS_QUEUED_CANCELLED`（新增，或并入 409） | 失败 | 排队被取消（现 `QUEUE_CANCELLED`） | 与 418（运行中停止）语义区分 | 落 409 + errCode=`QUEUE_CANCELLED` |
| 404 | `STATUS_MODEL_NOT_FOUND`（新增） | 失败 | model 配置不存在 / 未生效（现 INVALID_MODEL / prepareExecution 异常） | 模型不存在属资源类错误，区别于参数校验 422 | `prepareExecution` 与队列侧统一落 404 |
| 429 | 复用 `STATUS_RATE_LIMITED` | 失败 | 排队队列满（现 `QUEUE_FULL`） | 与 QPS/RPM 同为容量拒绝 | 落 429 + errCode=`QUEUE_FULL` |
| 408 | 复用 `STATUS_TIMEOUT` | 失败 | 排队超时（现 `QUEUE_TIMEOUT`） | 与既有超时语义一致 | 落 408 + errCode=`QUEUE_TIMEOUT` |
| 422 | 复用 `STATUS_VALIDATION_ERROR` | 失败 | 非流式 prepareExecution 参数异常 | 与流式行为对齐 | `proxy()` 非 403 `BusinessException` 也先落 422 再抛出 |
| 400 | 调整 `STATUS_TOO_LONG` 使用范围 | 失败 | 上下文/请求体超限（现仅预留） | 若接入超限校验可启用 | 产生时落 400 + errCode（如 `CONTEXT_TOO_LONG`） |

**建议优先级**：① 排队被拒四态 + `INVALID_MODEL` 接入统一落库（缺口最大）；② 新增 409 / 404 常量；
③ 非流式校验异常对齐 422 落库；④ 429 依需并入统一链路。

# 四、错误响应体示例（依据代码实际结构）

> 本章示例严格对照代码实际返回结构（非建议稿）。示例中 `3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c`、`1735300000` 等为示例值，
> 实际运行时分别为动态生成的 traceId（UUID 去横线）与时间戳；`<modelKey>` 为模型 key 占位。
>
> 全链路存在**两种响应体契约**，按返回方区分：
>
> - **契约 A（error 结构）**：字段为 `error.code`（字符串 errCode）/ `error.message` / `error.traceId`，**仅用于流式 SSE 帧内部**（排队被拒、流式错误结束帧等，见 4.2 节）。
> - **契约 B（JsonResult 结构）**：字段为 `success=false` / `code`（数值）/ `message` / `timestamp` / `result` / `e`，**非流式统一采用（目标契约，见 4.1 节）**；全局异常兜底（`BaseExceptionAdvice`）与限流/黑名单（`RlLimitRejectResponseWriter`）现状即为此结构。

## 4.1 非流式错误响应体示例（JsonResult 契约 B）

> **目标契约声明**：本节为「非流式统一使用 JsonResult 契约 B」后的**目标响应体**，约定：
>
> 1. `code` 取本文档「统一状态码一览」中的数值（即各表内 `status` 列），HTTP 状态与 `code` 一致（与限流 Filter 现状 `429→429`、`403→403` 对齐）。
> 2. `message` 保留各表「现有文案（代码原文）」列中的面向客户端文案。
> 3. `errCode`（`QUEUE_FULL` / `UPSTREAM_TIMEOUT` 等字符串）不在 JsonResult 内体现，继续由服务端内部落库 / 审计（`publishRejectedUsageLog` / `raw_call_logs`）；如需透传可另行约定（如放入 `e` 字段或 `message` 前缀）。
> 4. 当前代码多数非流式场景仍返回契约 A（error 结构），本章示例为统一改造后的目标形态，各小节「出处」注明现状差异。

### 4.1.1 入口参数校验（Controller，统一状态 422）

```json
HTTP/1.1 422 Unprocessable Entity
Content-Type: application/json

{
  "success": false,
  "message": "model 不能为空",
  "code": 422,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

> 出处：`LlmProxyController#handleCompletionRequest` / `LlmProxyLegacyController#handleCompletionRequest`（现状为 error 契约 + HTTP 400、无 traceId；改造后统一 JsonResult，code=422 与落库一致）。

### 4.1.2 排队被拒（LlmQueueService）

> **现状与目标对照**：排队链路的非流式被拒目前返回**契约 A（error 结构）**（HTTP 状态随场景为 429/408/409，
> 错误体含 `error.code` / `error.message` / `error.traceId`）；统一改造后切换为**契约 B（JsonResult 结构）**
> （HTTP 状态与 `code` 一致，`errCode` 仍由服务端内部落库 / 审计）。下方分别给出「现在（现状）」与
> 「修改后（目标）」两组示例。

**现在（现状）：契约 A（error 结构）**

```json
HTTP/1.1 429 Too Many Requests
Content-Type: application/json

{
  "error": {
    "code": "QUEUE_FULL",
    "message": "模型排队已满，请稍后重试",
    "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
  }
}
```

```json
HTTP/1.1 408 Request Timeout
Content-Type: application/json

{
  "error": {
    "code": "QUEUE_TIMEOUT",
    "message": "排队等待超时",
    "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
  }
}
```

```json
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "error": {
    "code": "QUEUE_DUPLICATE",
    "message": "相同 request_id 的请求正在处理或排队中",
    "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
  }
}
```

```json
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "error": {
    "code": "QUEUE_CANCELLED",
    "message": "请求排队已取消",
    "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
  }
}
```

排队侧 model 未配置（HTTP 400）：

```json
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": {
    "code": "INVALID_MODEL",
    "message": "模型未配置或不存在",
    "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
  }
}
```

**修改后（目标）：契约 B（JsonResult 结构）**

```json
HTTP/1.1 429 Too Many Requests
Content-Type: application/json

{
  "success": false,
  "message": "模型排队已满，请稍后重试",
  "code": 429,
  "timestamp": 1735300000000,
  "result": null,
  "e": null,
  "error": {
      "code": "QUEUE_FULL",
      "message": "模型排队已满，请稍后重试",
      "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
  	}
}
```

```json
HTTP/1.1 408 Request Timeout
Content-Type: application/json

{
  "success": false,
  "message": "排队等待超时",
  "code": 408,
  "timestamp": 1735300000000,
  "result": null,
  "e": null,
  "error": {
      "code": "QUEUE_TIMEOUT",
      "message": "排队等待超时",
      "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
    }
}
```

```json
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "success": false,
  "message": "相同 request_id 的请求正在处理或排队中",
  "code": 409,
  "timestamp": 1735300000000,
  "result": null,
  "e": null,
  "error": {
      "code": "QUEUE_DUPLICATE",
      "message": "相同 request_id 的请求正在处理或排队中",
      "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
  	}
}
```

```json
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "success": false,
  "message": "请求排队已取消",
  "code": 409,
  "timestamp": 1735300000000,
  "result": null,
  "e": null,
  "error": {
      "code": "QUEUE_CANCELLED",
      "message": "请求排队已取消",
      "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
  	}
}
```

排队侧 model 未配置（HTTP 400）：

```json
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "success": false,
  "message": "模型未配置或不存在",
  "code": 400,
  "timestamp": 1735300000000,
  "result": null,
  "e": null,
  "error": {
      "code": "INVALID_MODEL",
      "message": "模型未配置或不存在",
      "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
  	}
}
```

> 出处：`LlmQueueService#nonStreamReject`（现状为契约 A）；排队侧 `INVALID_MODEL` 分支见
> `LlmQueueService#proxyQueued`（HTTP 400，现状同为契约 A）；统一改造后均走契约 B（目标契约，见 4.1 节开头「目标契约声明」）。

### 4.1.3 前置校验 403（统一状态 403）

```json
HTTP/1.1 403 Forbidden
Content-Type: application/json

{
  "success": false,
  "message": "您没有该模型的访问权限",
  "code": 403,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

```json
HTTP/1.1 403 Forbidden
Content-Type: application/json

{
  "success": false,
  "message": "当前不在该模型的可用时段内",
  "code": 403,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

> 出处：`LlmProxyService#proxy` / `#proxyStream` 中 `e.getRetcode() == 403` 分支（现状为 error 契约，HTTP 403，含 traceId）；黑名单 403 见 4.1.6（JsonResult 契约，独立链路）。

### 4.1.4 上游非 2xx（HTTP 状态随统一状态码归一）

```json
HTTP/1.1 502 Bad Gateway
Content-Type: application/json

{
  "success": false,
  "message": "上游返回非成功状态",
  "code": 502,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

```json
HTTP/1.1 502 Bad Gateway
Content-Type: application/json

{
  "success": false,
  "message": "上游网关错误(HTTP 502 Bad Gateway)",
  "code": 502,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

```json
HTTP/1.1 408 Request Timeout
Content-Type: application/json

{
  "success": false,
  "message": "上游网关超时(HTTP 504 Gateway Time-out)",
  "code": 408,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

> 出处：`LlmProxyService#proxy` 非 2xx 分支（现状为 error 契约，HTTP 沿用上游原始状态码 502/504；改造后 HTTP 与 code 按统一状态码归一为 502/408，`UPSTREAM_GATEWAY_TIMEOUT` 以 408 表达）。

### 4.1.5 上游调用异常（超时 408 / 非超时 502）

```json
HTTP/1.1 408 Request Timeout
Content-Type: application/json

{
  "success": false,
  "message": "上游请求超时或失败",
  "code": 408,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

```json
HTTP/1.1 502 Bad Gateway
Content-Type: application/json

{
  "success": false,
  "message": "上游服务调用失败",
  "code": 502,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

> 出处：`LlmProxyService#proxy` 外层 catch（现状为 error 契约：超时 → HTTP 504 + `UPSTREAM_TIMEOUT`、非超时 → HTTP 502 + `UPSTREAM_ERROR`；改造后 HTTP 与 code 按统一状态码归一为 408/502）。

### 4.1.6 全局兜底与限流（JsonResult 契约 B）

BusinessException 被 rethrow 后由 `BaseExceptionAdvice` 兜底（HTTP 400，`code` 取 `BusinessException#retcode`，默认 500；`message` 前缀 `业务异常:`；不落库）：

```json
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "success": false,
  "message": "业务异常:未找到生效模型配置: <modelKey>",
  "code": 500,
  "timestamp": 1735300000000,
  "result": null,
  "e": {
    "e": "BusinessException",
    "msg": "未找到生效模型配置: <modelKey>",
    "stackTrace": "com.bocsoft.csas.extension.llm.service.LlmProxyService.prepareExecution(LlmProxyService.java:xxx)"
  }
}
```

TimeoutException 全局兜底（HTTP 408）：

```json
HTTP/1.1 408 Request Timeout
Content-Type: application/json

{
  "success": false,
  "message": "系统异常: 上游模型服务响应超时，请稍后重试",
  "code": 408,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

限流 429（QPS / RPM）与黑名单 403（`RlLimitRejectResponseWriter#buildBody`，无 `e` 字段）：

```json
HTTP/1.1 429 Too Many Requests
Content-Type: application/json

{
  "success": false,
  "message": "QPS 请求过于频繁，请稍后再试",
  "code": 429,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

```json
HTTP/1.1 429 Too Many Requests
Content-Type: application/json

{
  "success": false,
  "message": "请求量超过每分钟限制，请稍后再试",
  "code": 429,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

```json
HTTP/1.1 403 Forbidden
Content-Type: application/json

{
  "success": false,
  "message": "请求地址已被列入黑名单",
  "code": 403,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

> 出处：`BaseExceptionAdvice#handleException`（BusinessException）/ `#handleTimeout`（TimeoutException）/ `RlLimitRejectResponseWriter#buildBody`；
> `e` 字段非 null 时含 `e` / `msg` / `cause`（有 cause 时）/ `stackTrace`（有堆栈时）。

### 4.1.7 取消排队接口 `/cancel`（code 取 HTTP 语义数值）

```json
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "success": false,
  "message": "model 和 request_id 不能为空",
  "code": 400,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

```json
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "success": false,
  "message": "请求已开始执行，无法取消",
  "code": 409,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

```json
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "success": false,
  "message": "未找到可取消的排队请求",
  "code": 404,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

```json
HTTP/1.1 500 Internal Server Error
Content-Type: application/json

{
  "success": false,
  "message": "取消排队失败",
  "code": 500,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

> 出处：`LlmProxyController#cancelQueue`（现状为 error 契约内联 JSON、无 traceId；该接口非 LLM 主链路，无统一状态码定义，code 取 HTTP 语义数值）；取消成功返回 HTTP 204 无响应体。

## 4.2 流式错误响应体示例（SSE）

> SSE 帧说明：代码中 `emitter.send(SseEmitter.event().data(" ..."))` 在内容前显式拼接了一个空格，
> wire 上表现为 `data:  {...}`（冒号后首个空格为协议分隔符，其后的空格属于 data 内容）；下方示例按此还原。

### 4.2.1 排队被拒（HTTP 恒为 200，具名事件 `queue_rejected` + `[DONE]`）

```text
HTTP/1.1 200 OK
Content-Type: text/event-stream

event:queue_rejected
data:{
  "error": {
    "code": "QUEUE_FULL",
    "message": "模型排队已满，请稍后重试",
    "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
  }
}

data:  [DONE]
```

> 出处：`LlmQueueService#pushStreamReject`；`QUEUE_TIMEOUT`（408）/ `QUEUE_DUPLICATE`（409）/ `QUEUE_CANCELLED`（409）仅替换
> `code` / `message`，结构同上（文案见 1.2 表）。

### 4.2.2 排队侧 model 未配置（无名 data 帧后结束）

```text
data:{
	"error":{
		"code":"INVALID_MODEL",
		"message":"模型未配置或不存在",
		"traceId":"3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
		}
	}
```

> 出处：`LlmQueueService#proxyStreamQueued` → `streamErrorEmitter`。

### 4.2.3 排队后续作失败（无名 data 帧后 complete）

```text
data:{
	"error":{
		"code":"QUEUE_CONTINUATION_ERROR",
		"message":"排队后调用大模型失败",
		"traceId":"3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
	}
}
```

> 出处：`LlmQueueService#proxyStreamQueued` 的 catch 分支（未归入统一状态码，见 1.2 表）。

### 4.2.4 统一流式错误结束帧（`event:stream_error` + `chat.completion.chunk` + `[DONE]`）

流内错误、上游流异常/超时、SSE 超时、403 前置校验、入口 catch 均走同一帧结构（`sendStreamErrorAndComplete`），
与排队被拒帧一致使用**具名事件** `event:stream_error`（区别于排队场景的 `event:queue_rejected`）。
帧体为标准 OpenAI `chat.completion.chunk`（`choices[0].finish_reason=stop`），错误信息统一放 `error` 对象，字段设计为：

- `code`：**数字**统一状态码（408 / 502 / 403，与「统一状态码一览」及落库 `status` 一致），最利于通用客户端按数值分支判断；
- `err_code`：字符串 errCode（`STREAM_DATA_ERROR` 等，与落库 errorCode / 审计对齐），供排障透传；
- `message`：面向客户端的中文错误信息（取本文档各表「现有文案」列）；
- `detail`：具体错误信息（上游原始报文 / 异常原文，动态，缺失为 `null`）。

> 现状差异：当前代码 `buildStreamErrorChunk` 仅输出 `error.code`（字符串 errCode 或数字字符串）与 `error.message`
> 两个字段；上表为**目标形态**，落地需同步调整 `buildStreamErrorChunk` 及 `sendStreamErrorAndComplete` 调用点。

```text
event:stream_error
data:  {
  "id": "chatcmpl-3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c",
  "object": "chat.completion.chunk",
  "created": 1735300000,
  "model": "<modelKey>",
  "choices": [
    {
      "index": 0,
      "delta": {},
      "finish_reason": "stop"
    }
  ],
  "error": {
    "code": 502,
    "err_code": "STREAM_DATA_ERROR",
    "message": "上游流式响应异常",
    "detail": "<上游 error.message 原文>"
  }
}

data:  [DONE]
```

各场景 `error` 对象取值（对照本文档第一、二章梳理，全部来自 `LlmProxyService`）：

| 触发场景 | `error.code`（数字） | `error.err_code` | `error.message`（中文） | `error.detail`（具体，动态） |
| --- | --- | --- | --- | --- |
| 流内通用错误（`error.message`） | 502 | `STREAM_DATA_ERROR` | `上游流式响应异常` | 上游 `error.message` 原文 |
| 流内网关超时（nginx 504 HTML） | 408 | `STREAM_GATEWAY_TIMEOUT` | `上游网关超时` | `上游网关超时(HTTP 504 Gateway Time-out)` |
| 上游流式请求失败（onError） | 502 | `UPSTREAM_STREAM_ERROR` | `上游流式请求失败` | 异常链原文（动态） |
| 上游流式请求超时（onError） | 408 | `UPSTREAM_STREAM_TIMEOUT` | `上游流式请求超时` | 异常链原文（动态） |
| SSE 连接超时（onTimeout） | 408 | `EMITTER_TIMEOUT` | `SSE 连接超时` | `SseEmitter timeout`（英文原文） |
| 403 前置校验（无模型权限） | 403 | `MODEL_PERMISSION_DENIED` | `您没有该模型的访问权限` | `您没有该模型的访问权限` |
| 403 前置校验（时段外） | 403 | `MODEL_TIME_WINDOW_VIOLATION` | `当前不在该模型的可用时段内` | `当前不在该模型的可用时段内` |
| 流式入口 catch（超时） | 408 | `UPSTREAM_TIMEOUT` | `上游请求超时或失败` | 异常链原文（动态） |
| 流式入口 catch（非超时） | 502 | `UPSTREAM_ERROR` | `上游服务调用失败` | 异常链原文（动态） |

> 说明：
>
> 1. `id` 为 `chatcmpl-<traceId>`；`created` 为秒级时间戳（动态）；`model` 为路由后的模型 key（403 场景为 `unknown`）。
> 2. `choices[0].delta` 为空对象、`finish_reason=stop`，随后必推 `[DONE]`；OpenAI 兼容字段（`id` / `object` / `created` / `model` / `choices`）齐全，客户端可完全按正常流结束解析（见 `buildStreamErrorChunk` 注释）。
> 3. 403 前置校验场景 `execution` 为 null，`id` 另生成随机 UUID，`model` 为 `unknown`。
> 4. 与排队被拒帧（`event:queue_rejected`）类似，统一流式错误结束帧也使用**具名事件** `event:stream_error`，
>    客户端可按 `event:` 分支统一识别错误结束；`[DONE]` 为普通 data 帧（不带事件名，与排队被拒帧一致）。
> 5. `error.code` 为数字统一状态码（与「统一状态码一览」及落库 `status` 一致）；`error.err_code` 为字符串 errCode；
>    `error.message` 为面向客户端的中文错误信息；`error.detail` 为具体错误信息（上游原文 / 异常细节，缺失为 `null`）。

### 4.2.5 排队位置帧（辅助参考，非错误场景）

```text
event:queue_status
data:{"position":2,"queueSize":5}
```

> 出处：`LlmQueueService#pushQueueStatus`；排队期间随位置变化重复推送，与错误帧（`queue_rejected`）事件名区分。
