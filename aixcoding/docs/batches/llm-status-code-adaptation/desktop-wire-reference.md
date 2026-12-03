# iCode 经 ACP 透传给桌面端的网关错误码说明（格式 / 字段 / wire 示例）

> 面向：桌面端（agent_studio_new）开发与联调。日期：2026-12-03。
> 代码基线：iCode 分支 `main_aixcoding_cli_0.38.0_zb_1_lhc_errorCode`（HEAD `61718871`）；
> **v1.9 增补（2026-12-03 签认，分支 `feat/queue_datelog_disk`）**：排队满 `QUEUE_FULL` 的拒绝
> 也走 ④ `_queue_status` 推送（此前只发 ③），见 §1 通道④、§5.2、§7.6 与 §10 对应行的修订。
> 对照文档：网关团队《LLM 请求链路状态码说明（统一状态码）》（下称"后端文档"，章节号沿用其编号；入库副本 `reference/llm-telemetry-status.md`）。
> 取证方式：本文的 wire 示例与取值表均由真实 iCode 代码实跑得到——真实 ACP server、session manager、engine 与 OpenAI SDK，仅把网络层换成按后端文档帧形态编排的 mock 应答，共 39 个场景；§10 的"iCode 收到格式"另按 18 种帧形态抓取了 SDK 抛给 iCode 的异常。`sessionId`、`turnId`、`usage`、请求 `id` 为占位值。标注"代码走读"的结论未实跑。
> 与 `desktop-integration.md` 的关系：该文是 2026-11-30 的对接说明（零改动结论与桌面读取路径）；本文按后端文档的章节组织，给出完整通道、字段与帧示例，并更正了该文的几处示例（见 §8.5）。

## 0. 结论速览

1. **不是所有服务端错误码都会带着统一码、errCode、traceId 到桌面。** 这三个字段只在**带内**场景出现：网关已回 HTTP 200 并建立 SSE，错误以流内帧下发（`event:stream_error`、`event:queue_rejected`、无事件名的 `data:` 错误帧）。**带外**场景（SSE 建立前网关直接回 HTTP 4xx/5xx：非流式请求、限流 Filter、黑名单、全局兜底等）桌面只能拿到 HTTP 状态码（`statusCode`）和文案（`message`）。
2. 带内帧也不是全部识别。errCode 必须在 iCode 的映射表内（20 个，见 §3.1），或者帧里带 `err_code` 字段。`QUEUE_CONTINUATION_ERROR`、数字字符串 `code` 等形态识别不到，落 `kind: unknown`（见 §8）。
3. 桌面判据：**失败载荷里出现 `providerCode`，就是网关来源且已被 iCode 识别的失败**，此时 `httpStatus`（统一码）与 `message`（网关中文原文）可信。没有 `providerCode` 时按既有逻辑用 `statusCode` 加 `message` 兜底。
4. 可重试的网关失败（排队满、502、多数 408）iCode 会先自动重试（默认最多 10 次，退避递增）。每次重试前发一条 `_chrys/retry_attempt`，全部失败后才发 `_chrys/error` 和 `session/prompt` 的错误响应。**v1.9**：排队满的每一次拒绝还先发一条 ④ `_queue_status` 拒绝帧（`status: QUEUE_FULL`），早于同次失败的 `_chrys/retry_attempt`——桌面在退避窗口内始终有状态可显，不会误判卡死。

## 1. 承载通道：桌面端在哪里收到

ACP 走 stdio，换行分隔的 JSON-RPC 2.0（一条消息一行，无 `Content-Length` 头）。通知没有 `id`；方法名带 `_` 前缀，由 SDK 对扩展通知自动追加。

| # | 通道 | 线上方法名 | 何时到达 | 失败相关字段 |
|---|---|---|---|---|
| ① | 提示失败的响应 | `session/prompt`、`session/retry` 的 JSON-RPC `error`（`code` 恒为 `-32603`） | 轮次最终失败 | `data` 内：`code`、`message`、`kind`、`retryable`、`statusCode`、`hint`、可选三字段（§2.2），另加 `usage`、`sessionUsage`、`turnId`、`turnNumber` |
| ② | 轮次失败通知 | `_chrys/error` | 轮次失败时立即发出，早于 ① | `sessionId`、`code`、`message`、`recoverable`，加 `kind`、`retryable`、`statusCode`、`hint`，加可选三字段 |
| ③ | 重试通知 | `_chrys/retry_attempt` | 每次自动重试之前 | `sessionId`、`turnId`、`attempt`、`maxAttempts`、`delaySeconds`、`scope`、`message`，加 `kind`、`statusCode`、`hint`，加可选三字段（**没有 `retryable`**） |
| ④ | 排队通知的拒绝帧 | `_queue_status` | `QUEUE_TIMEOUT` 拒绝时发一次（终结即发）；**v1.9**：`QUEUE_FULL` 每次尝试的拒绝即发，不去重，早于同次失败的 `_chrys/retry_attempt` | `sessionId`、`requestId`，加网关拒绝体原样：`code`、`message`、`traceId`，加 `status` |
| ⑤ | 子智能体失败（代码走读） | `_chrys/sub_agent_retry_attempt`、`_chrys/sub_agent_paused`、`_chrys/sub_agent_aborted` | 子智能体的模型调用失败时 | 各自既有字段，加与 ③ 或 ② 相同的失败字段组 |

- ②③⑤ 的失败字段由同一段代码组装，所以三字段的出现条件与取值在 ①②③⑤ 中完全一致。
- `_chrys/sub_agent_paused`、`_chrys/sub_agent_aborted` 只发给在 `initialize` 里声明了 `clientCapabilities._meta.chrys.subAgentPause: true` 的客户端。未声明时，失败的子智能体直接把错误文本交回主模型，不单独通知。
- 排队位置帧与放行帧也走 `_queue_status`，不是失败，见 §5.5。

## 2. 字段说明

### 2.1 既有字段（所有失败都有）

| 字段 | 类型 | 语义 |
|---|---|---|
| `code` | string | iCode 的失败码。模型调用失败时恒为 `executor_error` |
| `message` | string | 失败原文。网关带内失败：网关 `message` 原文（中文）。带外 HTTP 失败：`Error code: <HTTP 状态> - <网关 message>`。① 的外层 `error.message` 与 `data.message` 相同，只是取首个非空行并截断到 500 字符 |
| `recoverable` | bool | 仅 ② 有。模型调用失败时恒为 `true` |
| `kind` | string 或 `null` | iCode 对失败的分类，取值见 §3。桌面不认识的值按 `unknown` 处理 |
| `retryable` | bool 或 `null` | `false`：不改请求或配置，再试也会失败（403、409、418、499、`QUEUE_TIMEOUT`）。`true`：以后再试可能成功，**包括 iCode 自己已经重试耗尽的情况**（排队满、502、多数 408）。③ 不带此字段 |
| `statusCode` | int 或 `null` | 模型服务应答的 HTTP 状态。带内网关失败没有 HTTP 状态，这里放的是网关统一状态码，此时与 `httpStatus` 同值 |
| `hint` | string 或 `null` | iCode 自己的英文说明，按 `kind` 固定取值，ACP 下恒为英文。`request_rejected`、`unknown` 恒为 `null` |

### 2.2 网关契约字段（新增，可选，缺失即不发）

| 字段 | 类型与约束 | 语义 |
|---|---|---|
| `httpStatus` | int，100–599 | 网关的数值统一状态码 |
| `providerCode` | string，不超过 64 字符 | 网关的字符串 errCode 原文 |
| `requestId` | string，1–128 字符 | 网关的 `traceId`；帧里没有就不发 |

- 三字段**只在网关带内失败上出现**。其他模型服务商的失败、带外 HTTP 失败、iCode 自身的检查失败都不带，行为与旧版一致。
- 三个字段各自独立判定。越界或超长的值整个字段丢弃，不截断。
- iCode 只限制 `providerCode` 的长度，不校验字符集。桌面端的白名单不通过时按自己的规则丢弃即可，不影响其余字段。
- 网关帧里的 `detail`（上游原始报文）不透传。

### 2.3 同名不同义：两个 `requestId`

| 位置 | 含义 |
|---|---|
| ①②③⑤ 的 `requestId` | 网关的 `traceId`，拿去网关侧查日志 |
| ④ `_queue_status` 的 `requestId` | iCode 这一次 HTTP 尝试的 id（请求头 `Chrys-Request-Attempt-Id`），即网关的队列元素键、iCode 调网关取消接口时的 `request_id`。每次 HTTP 尝试一个新值 |
| ④ 拒绝帧的 `traceId` | 网关的 `traceId`，与紧随其后 ② 里的 `requestId` 同值 |

桌面不要把 `_queue_status.requestId` 当成网关 traceId 展示或上报。

## 3. 取值总表

### 3.1 带内可识别的 errCode（20 个）

`kind`、`retryable`、`httpStatus` 来自 iCode 的映射表 `codes.py`，是该表的入库事实源。`hint` 由 `kind` 决定：`rate_limited`、`server_error`、`auth_failed` 有固定英文，`request_rejected` 为 `null`。带 ★ 的行经实跑抓帧验证，其余行由同一映射表和同一 `kind` 到 `hint` 的规则推出。

| errCode（`providerCode`） | `httpStatus` | `kind` | iCode 自动重试 | `hint` | `requestId` |
|---|---|---|---|---|---|
| `QUEUE_FULL` ★ | 429 | `rate_limited` | 是 | The model service is rate limiting requests. | 有 |
| `QUEUE_TIMEOUT` ★ | 408 | `request_rejected` | 否 | `null` | 有 |
| `QUEUE_DUPLICATE` ★ | 409 | `request_rejected` | 否 | `null` | 有 |
| `QUEUE_CANCELLED` ★ | 409 | `request_rejected` | 否 | `null` | 有 |
| `INVALID_MODEL` ★ | 404 | `request_rejected` | 否 | `null` | 有 |
| `MODEL_PERMISSION_DENIED` ★ | 403 | `auth_failed` | 否 | The API key is invalid or lacks access. Check the API key in the model profile. | 无 |
| `MODEL_TIME_WINDOW_VIOLATION` ★ | 403 | `auth_failed` | 否 | 同上 | 无 |
| `UPSTREAM_NON_2XX` | 502 | `server_error` | 是 | The model service returned an internal error. | 无 |
| `UPSTREAM_GATEWAY_ERROR` | 502 | `server_error` | 是 | 同上 | 无 |
| `UPSTREAM_GATEWAY_TIMEOUT` | 408 | `request_rejected` | 是 | `null` | 无 |
| `UPSTREAM_TIMEOUT` | 408 | `request_rejected` | 是 | `null` | 无 |
| `UPSTREAM_ERROR` | 502 | `server_error` | 是 | The model service returned an internal error. | 无 |
| `STREAM_GATEWAY_TIMEOUT` | 408 | `request_rejected` | 是 | `null` | 无 |
| `STREAM_DATA_ERROR` ★ | 502 | `server_error` | 是 | The model service returned an internal error. | 无 |
| `UPSTREAM_STREAM_TIMEOUT` | 408 | `request_rejected` | 是 | `null` | 无 |
| `UPSTREAM_STREAM_ERROR` | 502 | `server_error` | 是 | The model service returned an internal error. | 无 |
| `EMITTER_TIMEOUT` ★ | 408 | `request_rejected` | 是 | `null` | 无 |
| `MODEL_TIME_OUT` | 408 | `request_rejected` | 是 | `null` | 无 |
| `CLIENT_STOP` ★ | 418 | `request_rejected` | 否 | `null` | 无 |
| `NETWORK_ERROR` ★ | 499 | `connection_lost` | 否 | The connection to `<网关主机>` was interrupted. | 无 |

说明：

- `requestId` 是否出现取决于帧里有没有 `traceId`：排队被拒帧带，`stream_error` 帧目前不带（后端文档 §4.2.4 的 `error` 对象没有 `traceId`）。
- `CLIENT_STOP`、`NETWORK_ERROR`、`MODEL_TIME_OUT` 是网关对"客户端断开"的服务端归类。iCode 作为断开的一方通常收不到对应帧；网关若以 `stream_error` 帧下发，按上表透传。
- `auth_failed` 与 `connection_lost` 的 `hint` 是 iCode 按 `kind` 给的通用英文，对"不在可用时段""客户端网络断开"并不贴切。桌面主文案请用 `message`。
- **映射表之外的 errCode**：帧带 `err_code` 字段时，`providerCode` 原样透传，`httpStatus` 取帧内数值 `code`，`kind` 按该数值的 HTTP 语义降级。数值 408 降级为 `request_rejected`，不自动重试（负责人裁决：未知 408 保守不重试）；其余按 `kind` 是否终态决定。帧不带 `err_code` 时识别不到，见 §8。

### 3.2 带外 HTTP 失败（无三字段）

各行为实跑结果。`message` 一律形如 `Error code: <HTTP 状态> - <网关 message>`。

| HTTP 状态 | `kind` | `retryable` | `hint` |
|---|---|---|---|
| 400 | `request_rejected` | `false` | `null` |
| 403 | `auth_failed` | `false` | The API key is invalid or lacks access. Check the API key in the model profile. |
| 408 | `request_rejected` | `false` | `null` |
| 422 | `request_rejected` | `false` | `null` |
| 429 | `rate_limited` | `true` | The model service is rate limiting requests. |
| 502 | `server_error` | `true` | The model service returned an internal error. |

`statusCode` 等于 HTTP 状态。全局兜底 `BusinessException`（HTTP 400、body 里 `code` 为 500）桌面拿到的是 `statusCode: 400`。契约 A 响应体里的 `error.code`、`traceId` 不会到达桌面。

## 4. 覆盖对照（按后端文档章节）

"三字段"指 `httpStatus`、`providerCode`、`requestId`。

| 后端文档场景 | 到达 iCode 的形态 | 三字段 | 桌面收到的要点 |
|---|---|---|---|
| §1.1 `model` 为空 | 带外 HTTP（现状 400，目标 422） | 无 | `statusCode` 为 HTTP 状态，`kind: request_rejected` |
| §1.2 队列已满 `QUEUE_FULL` | 流式 `event:queue_rejected` | 有 | **v1.9**：每次失败即发 `_queue_status` 拒绝帧（`status: QUEUE_FULL`），再发 `_chrys/retry_attempt`；全部失败才发 `_chrys/error` |
| 同上，非流式 | 带外 HTTP 429，契约 A | 无 | `statusCode: 429`，`kind: rate_limited`，`retryable: true` |
| §1.2 排队等待超时 `QUEUE_TIMEOUT` | 流式 `event:queue_rejected` | 有 | 先发 `_queue_status` 拒绝帧，再发 `_chrys/error`；不重试 |
| §1.2 重复 `request_id` `QUEUE_DUPLICATE` | 流式 | 有 | `httpStatus: 409`，不重试；不发 `_queue_status` |
| §1.2 排队被取消 `QUEUE_CANCELLED` | 流式 | 有 | `httpStatus: 409`，不重试；不发 `_queue_status` |
| §1.2 模型未配置 `INVALID_MODEL`（队列侧） | 流式无名 `data:` 帧 | 有 | `httpStatus: 404`（iCode 映射表的值，与后端文档该行的 400 不一致，见 §8.3） |
| 同上，非流式 | 带外 HTTP 400 | 无 | `statusCode: 400`，`kind: request_rejected` |
| §1.2 排队后续作失败 `QUEUE_CONTINUATION_ERROR` | 流式无名 `data:` 帧 | 无（不在映射表） | `kind: unknown`，`statusCode: null`，`retryable: true`，`message` 为网关原文 |
| §1.2 取消排队接口 `/cancel` | iCode 内部调用，失败只写日志 | 不涉及 | 不产生桌面可见的错误 |
| §1.3 无模型访问权限 `MODEL_PERMISSION_DENIED` | 流式 `event:stream_error`；若网关在 SSE 建立前以 HTTP 403 应答则成带外 | 有 / 无 | 带内见 §5.4，带外见 §3.2 的 403 行 |
| §1.3 不在可用时段 `MODEL_TIME_WINDOW_VIOLATION` | 同上 | 有 / 无 | `httpStatus: 403`，`kind: auth_failed`，不重试 |
| §1.3 黑名单 `BLACKLIST_REJECT` | 带外 HTTP 403，JsonResult | 无 | `statusCode: 403`，`kind: auth_failed` |
| §1.3 未找到或重复的生效模型配置（无 errCode） | 流式或带外 | 无 | 流式：`kind: unknown`；带外：`statusCode: 422` |
| §1.4 非流式上游调用失败 | 带外 HTTP 502 / 408 | 无 | 见 §3.2 |
| §2.1 流内错误 `STREAM_DATA_ERROR`、`STREAM_GATEWAY_TIMEOUT` | `event:stream_error` | 有 | `httpStatus` 502 / 408，自动重试 |
| §2.2 上游流异常 `UPSTREAM_STREAM_ERROR`、`UPSTREAM_STREAM_TIMEOUT` | `event:stream_error` | 有 | `httpStatus` 502 / 408，自动重试 |
| §2.3 SSE 连接超时 `EMITTER_TIMEOUT` | `event:stream_error` | 有 | `httpStatus: 408`，自动重试 |
| §2.4 客户端断连（`CLIENT_STOP`、`NETWORK_ERROR`、`MODEL_TIME_OUT`） | iCode 通常收不到帧 | 有（若下发） | 见 §3.1 |
| §4.1.6 全局兜底、限流 429、黑名单 403 | 带外 HTTP | 无 | 见 §3.2 |

## 5. wire 示例

线上每条消息是一行；下面为便于阅读做了折行。示例里的重试次数取 2（默认是 10）。

### 5.1 带内 `stream_error`：502 `STREAM_DATA_ERROR`，自动重试耗尽

网关帧：`event:stream_error`，`error` 对象为 `{"code":502,"err_code":"STREAM_DATA_ERROR","message":"上游流式响应异常","detail":"upstream boom"}`。

```json
{"jsonrpc":"2.0","method":"_chrys/retry_attempt","params":{"sessionId":"<sessionId>","turnId":"<turnId>","attempt":1,"maxAttempts":2,"delaySeconds":3,"scope":"wire","message":"上游流式响应异常","kind":"server_error","statusCode":502,"hint":"The model service returned an internal error.","httpStatus":502,"providerCode":"STREAM_DATA_ERROR"}}
{"jsonrpc":"2.0","method":"_chrys/retry_attempt","params":{"sessionId":"<sessionId>","turnId":"<turnId>","attempt":2,"maxAttempts":2,"delaySeconds":7,"scope":"wire","message":"上游流式响应异常","kind":"server_error","statusCode":502,"hint":"The model service returned an internal error.","httpStatus":502,"providerCode":"STREAM_DATA_ERROR"}}
{"jsonrpc":"2.0","method":"_chrys/error","params":{"sessionId":"<sessionId>","code":"executor_error","message":"上游流式响应异常","recoverable":true,"kind":"server_error","retryable":true,"statusCode":502,"hint":"The model service returned an internal error.","httpStatus":502,"providerCode":"STREAM_DATA_ERROR"}}
{"jsonrpc":"2.0","id":"req-12","error":{"code":-32603,"message":"上游流式响应异常","data":{"code":"executor_error","message":"上游流式响应异常","kind":"server_error","retryable":true,"statusCode":502,"hint":"The model service returned an internal error.","httpStatus":502,"providerCode":"STREAM_DATA_ERROR","usage":{"inputTokens":0,"outputTokens":0,"totalTokens":0},"sessionUsage":{"inputTokens":0,"outputTokens":0,"totalTokens":0},"turnId":"<turnId>","turnNumber":1}}}
```

`detail` 没有透传；帧里没有 `traceId`，所以没有 `requestId`。

### 5.2 排队满 `QUEUE_FULL`：拒绝帧 + 自动重试后排上队并成功

```json
{"jsonrpc":"2.0","method":"_queue_status","params":{"sessionId":"<sessionId>","requestId":"<HTTP 尝试 id>","code":"QUEUE_FULL","message":"模型排队已满，请稍后重试","traceId":"<网关 traceId>","status":"QUEUE_FULL"}}
{"jsonrpc":"2.0","method":"_chrys/retry_attempt","params":{"sessionId":"<sessionId>","turnId":"<turnId>","attempt":1,"maxAttempts":2,"delaySeconds":3,"scope":"wire","message":"模型排队已满，请稍后重试","kind":"rate_limited","statusCode":429,"hint":"The model service is rate limiting requests.","httpStatus":429,"providerCode":"QUEUE_FULL","requestId":"<网关 traceId>"}}
{"jsonrpc":"2.0","method":"_queue_status","params":{"sessionId":"<sessionId>","requestId":"<重试的 HTTP 尝试 id>","status":"QUEUED","position":2,"queueSize":5}}
{"jsonrpc":"2.0","method":"_queue_status","params":{"sessionId":"<sessionId>","requestId":"<重试的 HTTP 尝试 id>","status":"QUEUED","position":1,"queueSize":4}}
{"jsonrpc":"2.0","method":"_queue_status","params":{"sessionId":"<sessionId>","requestId":"<重试的 HTTP 尝试 id>","status":"RUNNING"}}
```

拒绝帧（v1.9）在**每次**尝试失败时都发，早于同次失败的 `_chrys/retry_attempt`；其 `requestId` 是本次失败尝试的 id，随后 `QUEUED`/`RUNNING` 帧的 `requestId` 换成重试尝试的新 id。之后是正常的 `agent_message_chunk`，`session/prompt` 正常返回。如果重试后仍被拒，则每个尝试各发一对「拒绝帧 + `_chrys/retry_attempt`」，全部耗尽后改发 `_chrys/error` 和 `session/prompt` 错误响应，字段与 §5.1 的后两条相同，取值为 `kind: rate_limited`、`retryable: true`、`httpStatus: 429`、`providerCode: QUEUE_FULL`、带 `requestId`。

### 5.3 排队超时 `QUEUE_TIMEOUT`：拒绝帧加失败

```json
{"jsonrpc":"2.0","method":"_queue_status","params":{"sessionId":"<sessionId>","requestId":"<HTTP 尝试 id>","code":"QUEUE_TIMEOUT","message":"排队等待超时","traceId":"3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c","status":"QUEUE_TIMEOUT"}}
{"jsonrpc":"2.0","method":"_chrys/error","params":{"sessionId":"<sessionId>","code":"executor_error","message":"排队等待超时","recoverable":true,"kind":"request_rejected","retryable":false,"statusCode":408,"hint":null,"httpStatus":408,"providerCode":"QUEUE_TIMEOUT","requestId":"3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"}}
{"jsonrpc":"2.0","id":"req-13","error":{"code":-32603,"message":"排队等待超时","data":{"code":"executor_error","message":"排队等待超时","kind":"request_rejected","retryable":false,"statusCode":408,"hint":null,"httpStatus":408,"providerCode":"QUEUE_TIMEOUT","requestId":"3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c","usage":{"inputTokens":0,"outputTokens":0,"totalTokens":0},"sessionUsage":{"inputTokens":0,"outputTokens":0,"totalTokens":0},"turnId":"<turnId>","turnNumber":1}}}
```

### 5.4 带内 403 `MODEL_PERMISSION_DENIED`：不重试

```json
{"jsonrpc":"2.0","method":"_chrys/error","params":{"sessionId":"<sessionId>","code":"executor_error","message":"您没有该模型的访问权限","recoverable":true,"kind":"auth_failed","retryable":false,"statusCode":403,"hint":"The API key is invalid or lacks access. Check the API key in the model profile.","httpStatus":403,"providerCode":"MODEL_PERMISSION_DENIED"}}
```

`session/prompt` 错误响应的 `data` 与之相同，另加 `usage`、`sessionUsage`、`turnId`、`turnNumber`。

### 5.5 排队位置帧与放行帧（非失败）

```json
{"jsonrpc":"2.0","method":"_queue_status","params":{"sessionId":"<sessionId>","requestId":"<HTTP 尝试 id>","status":"QUEUED","position":2,"queueSize":5}}
{"jsonrpc":"2.0","method":"_queue_status","params":{"sessionId":"<sessionId>","requestId":"<HTTP 尝试 id>","status":"RUNNING"}}
```

载荷是网关帧体原样加上路由键 `sessionId`、`requestId`，网关日后加字段 iCode 不用改。同一组 `requestId` 与 `position` 只发一次。详见《模型排队桌面端透传说明》。

### 5.6 带外 HTTP 429（对照：没有三字段）

网关应答 HTTP 429，JsonResult：`{"success":false,"code":429,"message":"QPS 请求过于频繁，请稍后再试"}`。

```json
{"jsonrpc":"2.0","method":"_chrys/retry_attempt","params":{"sessionId":"<sessionId>","turnId":"<turnId>","attempt":1,"maxAttempts":2,"delaySeconds":3,"scope":"wire","message":"Error code: 429 - QPS 请求过于频繁，请稍后再试","kind":"rate_limited","statusCode":429,"hint":"The model service is rate limiting requests."}}
{"jsonrpc":"2.0","method":"_chrys/error","params":{"sessionId":"<sessionId>","code":"executor_error","message":"Error code: 429 - QPS 请求过于频繁，请稍后再试","recoverable":true,"kind":"rate_limited","retryable":true,"statusCode":429,"hint":"The model service is rate limiting requests."}}
{"jsonrpc":"2.0","id":"req-14","error":{"code":-32603,"message":"Error code: 429 - QPS 请求过于频繁，请稍后再试","data":{"code":"executor_error","message":"Error code: 429 - QPS 请求过于频繁，请稍后再试","kind":"rate_limited","retryable":true,"statusCode":429,"hint":"The model service is rate limiting requests.","usage":{"inputTokens":0,"outputTokens":0,"totalTokens":0},"sessionUsage":{"inputTokens":0,"outputTokens":0,"totalTokens":0},"turnId":"<turnId>","turnNumber":1}}}
```

契约 A 形态（`{"error":{"code":"QUEUE_FULL","message":"…","traceId":"…"}}`）结果相同，`message` 为 `Error code: 429 - 模型排队已满，请稍后重试`，`error.code` 与 `traceId` 不到桌面。

### 5.7 识别不到的带内帧（对照）

`QUEUE_CONTINUATION_ERROR`、数字字符串 `code`（如 `"502"`）、只有数值 `code` 或只有 `message` 的帧：

```json
{"jsonrpc":"2.0","method":"_chrys/error","params":{"sessionId":"<sessionId>","code":"executor_error","message":"排队后调用大模型失败","recoverable":true,"kind":"unknown","retryable":true,"statusCode":null,"hint":null}}
```

`message` 是网关原文，但没有 `kind` 可用的分类，也没有三字段。

## 6. 自动重试与时序

- **重试预算 N**：交互式默认 10，可由环境变量 `CHRYS_MAX_TRANSIENT_RETRIES` 或设置项 `llm.retry.max_transient` 覆盖，上限 50。通知里的 `maxAttempts` 就是 N，`attempt` 是即将进行的这一次重试的序号，从 1 起。
- **退避**：`delaySeconds` 依次为 3、7、15、30、60、120、240、600 秒，之后每次 600 秒。按默认 N，网关持续失败时累计等待会超过半小时，期间桌面会持续收到 `_chrys/retry_attempt`。
- **哪些会重试**：`QUEUE_FULL`、所有 502、除 `QUEUE_TIMEOUT` 外的 408。不重试的失败不发重试通知，直接发 `_chrys/error`。
- **每次重试是一次新的 HTTP 尝试**，带新的 `Chrys-Request-Attempt-Id`，所以重试后的排队帧里 `requestId` 会变。
- **顺序**：可重试失败为 `_chrys/retry_attempt`（k 次，k 不超过 N）→ `_chrys/error` → `session/prompt` 错误响应。排队满（**v1.9**）为 `_queue_status` 拒绝帧 + `_chrys/retry_attempt` 交替各 k 次 → 全部耗尽后 `_chrys/error` + `session/prompt` 错误响应；重试请求排上队时为 `_queue_status`（`QUEUED` 若干、`RUNNING`）→ 正常完成，此时桌面应取消重试横幅、改显排队信息。`QUEUE_TIMEOUT` 先发 `_queue_status` 拒绝帧（不重试），再发 `_chrys/error`。
- `_chrys/error` 到达时 `session/prompt` 还没有应答，但轮次已经失败，桌面可以立即展示。

## 7. 桌面端处理建议

1. 主文案取 `message`。带内失败它就是网关的中文原文；带外失败去掉前缀 `Error code: <HTTP 状态> - ` 即得网关原文。`hint` 只作英文兜底。
2. 用 `providerCode` 是否存在区分网关来源。存在时按 `httpStatus` 与 `providerCode` 分桶，两者都比 `message` 稳定。
3. 不认识的 `providerCode` 按 `httpStatus` 兜底，不要丢弃整条失败：iCode 对映射表外的 errCode 也会原样透传。
4. 没有 `providerCode` 时沿用 `statusCode` 加 `message` 的既有路径。此时 `statusCode` 是真实 HTTP 状态。
5. `retryable: false` 的失败不要给重试按钮。`retryable: true` 不代表立刻重试会成功，iCode 可能已经重试了很久。
6. `_queue_status` 拒绝帧的后续按 `status` 区分（**v1.9 修订**）：`QUEUE_TIMEOUT`（终态）后必然紧跟 `_chrys/error`，两者是同一次失败，不要重复展示；`QUEUE_FULL`（可重试）后紧跟同一次失败的 `_chrys/retry_attempt`，之后要么出现新一轮 `QUEUED`/`RUNNING`（排上队，横幅应让位给排队信息），要么在下一次失败时再来一对「拒绝帧 + 重试通知」——`QUEUE_FULL` 拒绝帧不是终态，不要按失败收尾展示。
7. 不要依赖键序。可选字段缺失时整个键不存在，不是 `null`；`kind`、`statusCode`、`hint` 才会出现 `null`。

## 8. 已知差异与待对齐项

以下为核对代码与后端文档时发现的差异，供责任人、网关团队与桌面端对齐，本文不擅自修改。

### 8.1 带外失败不带三字段

这是设计内的收缩（design.md 增补节已追认）：只有流式网关失败透出三字段。带外的统一码、errCode、traceId 只写进 iCode 的 detail 日志，不上桌面。桌面对带外失败只有 `statusCode`。

### 8.2 四类带内帧识别不到

| 帧形态 | 来源 | 桌面看到 |
|---|---|---|
| `code` 为 `QUEUE_CONTINUATION_ERROR` | 后端文档 §1.2、§4.2.3 | `kind: unknown`，无三字段 |
| `code` 为数字字符串（如 `"502"`），无 `err_code` | 后端文档 §4.2.4 注明现状 `buildStreamErrorChunk` 可能输出 | `kind: unknown`，无三字段 |
| 只有数值 `code`，无 `err_code` | 后端文档 §1.3 的三个 422 场景 | `kind: unknown`，无三字段 |
| 只有 `message` | 同上 | `kind: unknown`，无三字段 |

第一类在 iCode 映射表补一行即可（纯定制，无上游改动）。后三类需要网关在帧里带上 `err_code`，或由责任人决定是否放宽 iCode 的识别条件。

### 8.3 同一场景两端取值不一致

| 场景 | 后端文档 | 桌面实际看到 |
|---|---|---|
| 带内 `INVALID_MODEL` | §1.2 队列侧为 400；§三建议新增 404 | `httpStatus: 404`（取自 iCode 映射表） |
| 带外 `INVALID_MODEL` | 400 | `statusCode: 400` |
| 408 | 统一码 408 | 带内 408 多数 `retryable: true` 并自动重试；带外 HTTP 408 `retryable: false` 不重试 |

### 8.4 `requestId` 同名不同义

见 §2.3。这是既有两个契约（错误通道沿用桌面既有字段名，排队通道另有 `requestId`）叠加的结果，变更需要两端同步。

### 8.5 `desktop-integration.md` 与代码不符之处

| 位置 | 该文写法 | 代码实际 |
|---|---|---|
| §7 各示例 | JSON-RPC `error.code` 为 `-32000` | `-32603` |
| §7.1 | `stream_error` 场景带 `requestId` | 帧无 `traceId` 时没有 `requestId` |
| §7.2、§7.3 | 示例无 `hint` 键 | `hint` 键恒存在，无说明时为 `null` |
| §3 | 429 行含"限流" | QPS 限流是带外失败，不带三字段 |
| §2、§7 | 只描述 `session/prompt` 失败响应 | 三字段同样出现在 `_chrys/error`、`_chrys/retry_attempt` 和子智能体通知上 |

## 9. iCode 侧实现索引

| 位置 | 职责 |
|---|---|
| `src/chrys/service/aixcoding/gateway_status/codes.py` | errCode 到统一码、`kind`、是否可重试的映射表（事实源） |
| `src/chrys/service/aixcoding/gateway_status/translate.py` | 识别带内网关错误帧，翻译为引擎失败并挂载网关信息 |
| `src/chrys/service/aixcoding/gateway_status/outband.py` | 带外 HTTP 失败只写 detail 日志，不改行为 |
| `src/chrys/service/aixcoding/llm_queue/queue_frames.py` | 吸收排队帧、放行帧；错误帧先交给上面的翻译器 |
| `src/chrys/app/aixcoding/acp/queue_notify.py` | `_queue_status` 载荷：网关帧体原样加路由键，按 `requestId` 与 `position` 去重 |
| `src/chrys/app/acp/errors.py` | `failure_fields`：组装 `kind`、`retryable`、`statusCode`、`hint` 与三字段；`turn_failed`：① 的错误响应 |
| `src/chrys/app/acp/server.py` | ②③④⑤ 各通知的发送点 |
| `src/chrys/foundation/errors/facts.py`、`src/chrys/foundation/models/failures.py` | 失败事实的字段载体（上游文件，三点接线） |

## 10. 三段对照：服务端发送格式、iCode 收到格式、iCode 转发格式

按状态码逐行列出同一次失败在三个环节的格式。三列均为实跑结果：服务端发送格式取自后端文档的帧形态并原样喂给 mock，iCode 收到格式是 SDK 抛给 iCode 的异常，iCode 转发格式是桌面收到的失败字段。

服务端的五种线型，表内用代号引用，`{…}` 处放各行的 `error` 对象或响应体：

| 代号 | 线型 | 后端文档出处 |
|---|---|---|
| S1 | 流式排队被拒帧。`HTTP 200`，`event:queue_rejected`，`data: {"error": {…}}`，随后 `data: [DONE]` | §4.2.1 |
| S2 | 流式无名错误帧。`HTTP 200`，只有 `data: {"error": {…}}` | §4.2.2、§4.2.3 |
| S3 | 流式统一错误结束帧。`HTTP 200`，`event:stream_error`，`data:` 为 OpenAI 兼容外壳（`id`、`object`、`created`、`model`、`choices`）加 `"error": {…}`，随后 `data: [DONE]` | §4.2.4 |
| H-A | 带外 HTTP 应答，契约 A。`HTTP <状态>`，响应体 `{"error": {"code": "<errCode>", "message": "…", "traceId": "<traceId>"}}` | §4.1.2 现状 |
| H-B | 带外 HTTP 应答，契约 B（JsonResult）。`HTTP <状态>`，响应体 `{"success": false, "message": "…", "code": <状态>, "timestamp": …, "result": null, "e": null}` | §4.1 |

| 状态码 | 服务端发送格式 | iCode 收到格式 | iCode 转发格式 |
|---|---|---|---|
| 200、201、202<br>（成功） | 正常 chunk 流：`data: {"id": …, "choices": [{"index": 0, "delta": {…}}]}`，最后 `data: [DONE]`。202 是代码补全空输出，只在服务端落库 | 正常的 `ChatCompletionChunk`，没有异常 | 正常的 `session/update`（回答片段），`session/prompt` 返回 `stopReason: "end_turn"`。没有错误帧，也没有三字段 |
| 400 · HTTP，契约 A<br>（队列侧 `INVALID_MODEL` 的非流式请求；`model` 为空的现状） | H-A：`{"error": {"code": "INVALID_MODEL", "message": "模型未配置或不存在", "traceId": "<traceId>"}}` | SDK 抛 `BadRequestError(status_code=400, body={"code": "INVALID_MODEL", "message": "…", "traceId": "…"})`。iCode 包成 `ChatClientException("Chat Completions request failed: Error code: 400 - …")`，不翻译 | ②①：`{"code": "executor_error", "message": "Error code: 400 - 模型未配置或不存在", "kind": "request_rejected", "retryable": false, "statusCode": 400, "hint": null}` |
| 400 · HTTP，契约 B<br>（全局兜底 `BusinessException`，响应体的 `code` 是 500） | H-B，`code` 为 500：`{"success": false, "message": "业务异常: <msg>", "code": 500, "timestamp": …, "result": null, "e": {…}}` | `BadRequestError(status_code=400, code=500, body=整个响应体)`。包成 `ChatClientException("Chat Completions request failed: Error code: 400 - …")` | ②①：`{"code": "executor_error", "message": "Error code: 400 - 业务异常: <msg>", "kind": "request_rejected", "retryable": false, "statusCode": 400, "hint": null}` |
| 403 · 流式<br>（`MODEL_PERMISSION_DENIED`、`MODEL_TIME_WINDOW_VIOLATION`） | S3：`"error": {"code": 403, "err_code": "MODEL_PERMISSION_DENIED", "message": "您没有该模型的访问权限", "detail": "您没有该模型的访问权限"}`。现状只带字符串 `code` 和 `message` 时结果相同 | SDK 抛 `APIError(message="您没有该模型的访问权限", body=<error 对象>)`。iCode 翻译为 `ProviderResponseError(code="MODEL_PERMISSION_DENIED", kind=auth_failed, retryable=false)` | ②①：`{"code": "executor_error", "message": "您没有该模型的访问权限", "kind": "auth_failed", "retryable": false, "statusCode": 403, "hint": "The API key is invalid or lacks access. Check the API key in the model profile.", "httpStatus": 403, "providerCode": "MODEL_PERMISSION_DENIED"}` |
| 403 · HTTP<br>（前置校验在 SSE 建立前拒绝，契约 A；黑名单，契约 B） | H-A：`{"error": {"code": "MODEL_PERMISSION_DENIED", "message": "您没有该模型的访问权限", "traceId": "<traceId>"}}`<br>或 H-B：`{"success": false, "message": "请求地址已被列入黑名单", "code": 403, …}` | `PermissionDeniedError(status_code=403, body=响应体)`。包成 `ChatClientException("Chat Completions request failed: Error code: 403 - …")` | ②①：`{"code": "executor_error", "message": "Error code: 403 - 您没有该模型的访问权限", "kind": "auth_failed", "retryable": false, "statusCode": 403, "hint": "The API key is invalid or lacks access. Check the API key in the model profile."}` |
| 404 · 流式无名帧<br>（队列侧 `INVALID_MODEL`；404 是 iCode 映射表的值） | S2：`{"error": {"code": "INVALID_MODEL", "message": "模型未配置或不存在", "traceId": "<traceId>"}}` | `APIError(body=<error 对象>)`。翻译为 `ProviderResponseError(code="INVALID_MODEL", kind=request_rejected, retryable=false)` | ②①：`{"code": "executor_error", "message": "模型未配置或不存在", "kind": "request_rejected", "retryable": false, "statusCode": 404, "hint": null, "httpStatus": 404, "providerCode": "INVALID_MODEL", "requestId": "<traceId>"}` |
| 408 · 流式排队超时<br>（`QUEUE_TIMEOUT`） | S1：`"error": {"code": "QUEUE_TIMEOUT", "message": "排队等待超时", "traceId": "<traceId>"}` | `APIError(body=<error 对象>)`。翻译为 `ProviderResponseError(code="QUEUE_TIMEOUT", kind=request_rejected, retryable=false)` | 先发 ④ `_queue_status`：`{"sessionId": "<sessionId>", "requestId": "<HTTP 尝试 id>", "code": "QUEUE_TIMEOUT", "message": "排队等待超时", "traceId": "<traceId>", "status": "QUEUE_TIMEOUT"}`<br>再发 ②①：`{"code": "executor_error", "message": "排队等待超时", "kind": "request_rejected", "retryable": false, "statusCode": 408, "hint": null, "httpStatus": 408, "providerCode": "QUEUE_TIMEOUT", "requestId": "<traceId>"}` |
| 408 · 流式超时类<br>（`UPSTREAM_TIMEOUT`、`UPSTREAM_GATEWAY_TIMEOUT`、`UPSTREAM_STREAM_TIMEOUT`、`STREAM_GATEWAY_TIMEOUT`、`EMITTER_TIMEOUT`、`MODEL_TIME_OUT`） | S3：`"error": {"code": 408, "err_code": "EMITTER_TIMEOUT", "message": "SSE 连接超时", "detail": "SseEmitter timeout"}` | `APIError(body=<error 对象>)`。翻译为 `ProviderResponseError(code="EMITTER_TIMEOUT", kind=request_rejected, retryable=true)` | 可重试：每次重试前发 ③，共 k 次；最后发 ②①：`{"code": "executor_error", "message": "SSE 连接超时", "kind": "request_rejected", "retryable": true, "statusCode": 408, "hint": null, "httpStatus": 408, "providerCode": "EMITTER_TIMEOUT"}` |
| 408 · HTTP<br>（`TimeoutException` 全局兜底；非流式上游超时改造后也归一到 408，现状是 HTTP 504，见 504 行） | H-B：`{"success": false, "message": "系统异常: 上游模型服务响应超时，请稍后重试", "code": 408, "timestamp": …, "result": null, "e": null}` | `APIStatusError(status_code=408, body=整个响应体)`。包成 `ChatClientException("Chat Completions request failed: Error code: 408 - …")` | ②①：`{"code": "executor_error", "message": "Error code: 408 - 系统异常: 上游模型服务响应超时，请稍后重试", "kind": "request_rejected", "retryable": false, "statusCode": 408, "hint": null}` |
| 409 · 流式排队被拒<br>（`QUEUE_DUPLICATE`、`QUEUE_CANCELLED`） | S1：`"error": {"code": "QUEUE_DUPLICATE", "message": "相同 request_id 的请求正在处理或排队中", "traceId": "<traceId>"}` | `APIError(body=<error 对象>)`。翻译为 `ProviderResponseError(code="QUEUE_DUPLICATE", kind=request_rejected, retryable=false)` | ②①：`{"code": "executor_error", "message": "相同 request_id 的请求正在处理或排队中", "kind": "request_rejected", "retryable": false, "statusCode": 409, "hint": null, "httpStatus": 409, "providerCode": "QUEUE_DUPLICATE", "requestId": "<traceId>"}` |
| 409 · HTTP<br>（非流式排队被拒，契约 A） | H-A：`{"error": {"code": "QUEUE_DUPLICATE", "message": "相同 request_id 的请求正在处理或排队中", "traceId": "<traceId>"}}` | `ConflictError(status_code=409, body=响应体)`。包成 `ChatClientException("Chat Completions request failed: Error code: 409 - …")` | ②①：`{"code": "executor_error", "message": "Error code: 409 - 相同 request_id 的请求正在处理或排队中", "kind": "request_rejected", "retryable": false, "statusCode": 409, "hint": null}` |
| 418 · 流式<br>（`CLIENT_STOP`） | S3：`"error": {"code": 418, "err_code": "CLIENT_STOP", "message": "客户端主动停止"}` | `APIError(body=<error 对象>)`。翻译为 `ProviderResponseError(code="CLIENT_STOP", kind=request_rejected, retryable=false)` | ②①：`{"code": "executor_error", "message": "客户端主动停止", "kind": "request_rejected", "retryable": false, "statusCode": 418, "hint": null, "httpStatus": 418, "providerCode": "CLIENT_STOP"}` |
| 422 · HTTP<br>（契约 B 的目标：`model` 为空、前置校验失败；`model` 为空的现状是 HTTP 400） | H-B：`{"success": false, "message": "model 不能为空", "code": 422, "timestamp": …, "result": null, "e": null}` | `UnprocessableEntityError(status_code=422, body=整个响应体)`。包成 `ChatClientException("Chat Completions request failed: Error code: 422 - …")` | ②①：`{"code": "executor_error", "message": "Error code: 422 - model 不能为空", "kind": "request_rejected", "retryable": false, "statusCode": 422, "hint": null}` |
| 422 · 流式，帧只带数值 `code`<br>（后端文档 §1.3 三个没有 errCode 的场景，如果以帧下发） | S3：`"error": {"code": 422, "message": "未找到生效模型配置: <modelKey>"}`，没有 `err_code` | `APIError(body=<error 对象>)`。不翻译，包成 `ChatClientException("Chat Completions request failed: 未找到生效模型配置: <modelKey>")` | ②①：`{"code": "executor_error", "message": "未找到生效模型配置: <modelKey>", "kind": "unknown", "retryable": true, "statusCode": null, "hint": null}` |
| 429 · 流式排队满<br>（`QUEUE_FULL`） | S1：`"error": {"code": "QUEUE_FULL", "message": "模型排队已满，请稍后重试", "traceId": "<traceId>"}` | `APIError(body=<error 对象>)`。翻译为 `ProviderResponseError(code="QUEUE_FULL", kind=rate_limited, retryable=true)` | **v1.9**：每次失败先发 ④ `_queue_status` 拒绝帧（`{"sessionId", "requestId", "code": "QUEUE_FULL", "message", "traceId", "status": "QUEUE_FULL"}`，不去重），再发 ③；共 k 对；最后发 ②①：`{"code": "executor_error", "message": "模型排队已满，请稍后重试", "kind": "rate_limited", "retryable": true, "statusCode": 429, "hint": "The model service is rate limiting requests.", "httpStatus": 429, "providerCode": "QUEUE_FULL", "requestId": "<traceId>"}` |
| 429 · HTTP<br>（非流式排队被拒，契约 A；QPS、RPM 限流，契约 B） | H-A：`{"error": {"code": "QUEUE_FULL", "message": "模型排队已满，请稍后重试", "traceId": "<traceId>"}}`<br>H-B：`{"success": false, "message": "QPS 请求过于频繁，请稍后再试", "code": 429, …}` | `RateLimitError(status_code=429, body=响应体)`。包成 `ChatClientException("Chat Completions request failed: Error code: 429 - …")` | 可重试：每次重试前发 ③，共 k 次；最后发 ②①：`{"code": "executor_error", "message": "Error code: 429 - QPS 请求过于频繁，请稍后再试", "kind": "rate_limited", "retryable": true, "statusCode": 429, "hint": "The model service is rate limiting requests."}` |
| 499 · 流式<br>（`NETWORK_ERROR`） | S3：`"error": {"code": 499, "err_code": "NETWORK_ERROR", "message": "客户端网络异常断开"}` | `APIError(body=<error 对象>)`。翻译为 `ProviderResponseError(code="NETWORK_ERROR", kind=connection_lost, retryable=false)` | ②①：`{"code": "executor_error", "message": "客户端网络异常断开", "kind": "connection_lost", "retryable": false, "statusCode": 499, "hint": "The connection to <网关主机> was interrupted.", "httpStatus": 499, "providerCode": "NETWORK_ERROR"}` |
| 502 · 流式<br>（`STREAM_DATA_ERROR`、`UPSTREAM_STREAM_ERROR`、`UPSTREAM_ERROR`、`UPSTREAM_NON_2XX`、`UPSTREAM_GATEWAY_ERROR`） | S3：`"error": {"code": 502, "err_code": "STREAM_DATA_ERROR", "message": "上游流式响应异常", "detail": "<上游原文>"}` | `APIError(body=<error 对象>)`。翻译为 `ProviderResponseError(code="STREAM_DATA_ERROR", kind=server_error, retryable=true)` | 可重试：每次重试前发 ③，共 k 次；最后发 ②①：`{"code": "executor_error", "message": "上游流式响应异常", "kind": "server_error", "retryable": true, "statusCode": 502, "hint": "The model service returned an internal error.", "httpStatus": 502, "providerCode": "STREAM_DATA_ERROR"}` |
| 502 · 流式现状形态，`code` 是数字字符串<br>（后端文档 §4.2.4 注明现状可能如此） | S3：`"error": {"code": "502", "message": "上游流式响应异常"}` | `APIError(body=<error 对象>)`。不翻译，包成 `ChatClientException("Chat Completions request failed: 上游流式响应异常")` | ②①：`{"code": "executor_error", "message": "上游流式响应异常", "kind": "unknown", "retryable": true, "statusCode": null, "hint": null}` |
| 502 · HTTP<br>（非流式上游失败，契约 A 或 B） | H-B：`{"success": false, "message": "上游返回非成功状态", "code": 502, …}`<br>或 H-A：`{"error": {"code": "UPSTREAM_ERROR", "message": "上游服务调用失败", "traceId": "<traceId>"}}` | `InternalServerError(status_code=502, body=响应体)`。包成 `ChatClientException("Chat Completions request failed: Error code: 502 - …")` | 可重试：每次重试前发 ③，共 k 次；最后发 ②①：`{"code": "executor_error", "message": "Error code: 502 - 上游返回非成功状态", "kind": "server_error", "retryable": true, "statusCode": 502, "hint": "The model service returned an internal error."}` |
| 504 · HTTP<br>（非流式上游超时的现状：`UPSTREAM_TIMEOUT`、`UPSTREAM_GATEWAY_TIMEOUT` 沿用上游的 HTTP 504；目标归一到 408） | H-A：`{"error": {"code": "UPSTREAM_TIMEOUT", "message": "上游请求超时或失败", "traceId": "<traceId>"}}` | `InternalServerError(status_code=504, code="UPSTREAM_TIMEOUT", body=响应体)`。包成 `ChatClientException("Chat Completions request failed: Error code: 504 - …")` | 可重试：每次重试前发 ③，共 k 次；最后发 ②①：`{"code": "executor_error", "message": "Error code: 504 - 上游请求超时或失败", "kind": "server_error", "retryable": true, "statusCode": 504, "hint": "The model service returned an internal error."}` |
| 未归码 · 流式无名帧<br>（`QUEUE_CONTINUATION_ERROR`） | S2：`{"error": {"code": "QUEUE_CONTINUATION_ERROR", "message": "排队后调用大模型失败", "traceId": "<traceId>"}}` | `APIError(body=<error 对象>)`。不在映射表，不翻译，包成 `ChatClientException("Chat Completions request failed: 排队后调用大模型失败")` | ②①：`{"code": "executor_error", "message": "排队后调用大模型失败", "kind": "unknown", "retryable": true, "statusCode": null, "hint": null}` |

读表说明：

- ①②③④ 是 §1 的通道编号。"②①"表示先发 `_chrys/error`，随后 `session/prompt` 用同样的失败字段应答；① 另带 `usage`、`sessionUsage`、`turnId`、`turnNumber`。
- ③ `_chrys/retry_attempt` 的载荷是 ② 的失败字段去掉 `retryable`，加上 `turnId`、`attempt`、`maxAttempts`、`delaySeconds`、`scope`。重试次数 k 不超过 N（默认 10）；不重试的失败没有 ③。
- 转发列只列失败字段。完整的单行帧见 §5。
- 带内帧到达 iCode 时，SDK 已经把外层的 `error` 对象取出来作为 `APIError.body`，所以 iCode 看不到 S3 的 OpenAI 兼容外壳。
- 带外契约 A 的响应体到达 iCode 时已被 SDK 展平成 `{"code", "message", "traceId"}`，与带内形状相同；但带外路径不经过翻译器，三字段仍然不出（见 §8.1）。
