# 桌面端对接说明：LLM 网关统一状态码透传（桌面端零改动）

> 面向：agent_studio_new（桌面端）团队。日期：2026-11-30。
> 结论先行：**桌面端无需任何代码改动**。iCode（B端引擎）将在 `session/prompt` 失败响应的
> 错误 `data` 中填充桌面端 §3.0 wire contract 既有约定的三个字段；桌面现有读取与映射逻辑
> 即可接收。本文同时给出字段语义、零改动下的映射行为，以及可选的未来增强建议（不要求实施）。

## 1. 背景

C 端 LLM 代理网关已统一各遥测表的状态码（同一请求数值一致），并给出面向客户端的中文错误文案。
iCode 作为网关的客户端，本次改造后会把网关声明的**数值统一状态码、字符串 errCode、traceId**
结构化透传给桌面端。此前桌面只能从 message 文本 sniff（`Error code: 429` 正则）兜底。

## 2. 新增/填充的 wire 字段（`session/prompt` 失败响应 `error.data` 顶层）

| 字段 | 类型 | 约束 | 语义 | 桌面读取位置（现状） |
|---|---|---|---|---|
| `httpStatus` | int | 100–599 | 网关声明的**数值统一状态码**（见 §3 表） | `acpRequestErrorDetails` → `details.acpError.httpStatus` → `HTTP_STATUS_TO_FAILURE` |
| `providerCode` | string | `^[A-Za-z0-9._:-]{1,64}$`（桌面白名单已验证全通过） | 网关**字符串 errCode**（`QUEUE_FULL`/`STREAM_DATA_ERROR`/`MODEL_PERMISSION_DENIED`…） | `details.acpError.providerCode` |
| `requestId` | string | ≤128 | 网关 **traceId**（排队被拒帧携带；带内错误帧无则不发） | `details.acpError.requestId` |

- 既有字段**全部保持不变**：`code`（引擎词，如 `executor_error`）、`message`（含网关中文文案）、
  `kind`/`retryable`/`statusCode`/`hint`/`usage` 等原样。
- `engineMessage`（= `data.message`，redact ≤512）即网关面向客户端的**中文错误文案原文**。
- **三字段仅网关带内失败携带**（`stream_error` 帧 / 排队被拒帧，即经 iCode 网关识别翻译的失败）。
  非流式 JsonResult 网关错误本轮不携带（iCode 侧按"仅网关来源透出"收窄，避免把任意 provider 的
  HTTP 状态误标为网关统一码；桌面侧现状兜底不变）。
- 缺失即不发：`requestId` 无 traceId 时不出现；非网关链路错误三字段均不出现，行为同今天。
- 完整 wire 示例（三个场景 + 桌面读取）见 **§7**。

## 3. 数值统一状态码表（httpStatus 取值域）

| 统一码 | 归类 | 典型 errCode（providerCode） | 中文文案（engineMessage 样例） |
|---|---|---|---|
| 200 / 201 / 202 | 成功 | — | （非失败场景，不会出现在错误 data） |
| 400 | 失败 | `CONTEXT_TOO_LONG`（预留） | 请求超长 |
| 403 | 失败 | `MODEL_PERMISSION_DENIED` / `MODEL_TIME_WINDOW_VIOLATION` | 您没有该模型的访问权限 / 当前不在该模型的可用时段内 |
| 404 | 失败 | `INVALID_MODEL` | 模型未配置或不存在 |
| 408 | 失败 | `UPSTREAM_TIMEOUT` / `UPSTREAM_STREAM_TIMEOUT` / `STREAM_GATEWAY_TIMEOUT` / `EMITTER_TIMEOUT` / `QUEUE_TIMEOUT` 等 | 上游请求超时或失败 / 上游流式请求超时 / SSE 连接超时 / 排队等待超时 |
| 409 | 失败 | `QUEUE_DUPLICATE` / `QUEUE_CANCELLED` | 相同 request_id 的请求正在处理或排队中 / 请求排队已取消 |
| 418 | 失败 | `CLIENT_STOP` | 客户端主动停止 |
| 422 | 失败 | （参数校验） | model 不能为空 |
| 429 | 失败 | `QUEUE_FULL` / 限流 | 模型排队已满，请稍后重试 / QPS 请求过于频繁… |
| 499 | 失败 | `NETWORK_ERROR` | 客户端网络异常断开 |
| 502 | 失败 | `STREAM_DATA_ERROR` / `UPSTREAM_ERROR` / `UPSTREAM_STREAM_ERROR` 等 | 上游服务调用失败 / 上游流式请求失败 |

> 网关侧完整规范**已入库**：`aixcoding/docs/batches/llm-status-code-adaptation/reference/llm-telemetry-status.md`
>（2026-12-02 责任人追认）；客户端适配以 iCode 仓库
> `src/chrys/service/aixcoding/gateway_status/codes.py` 的映射表为入库事实源。

## 4. 桌面端零改动下的实际行为（现状逻辑推演，无新增分支）

按 `packages/adapters-node/src/agent-host/acp-agent-host/errors.ts` 现有逻辑：

| 统一码 | 现状落桶 | 用户可见 |
|---|---|---|
| 401 / 403 | `auth.required`（HTTP_STATUS_TO_FAILURE） | 认证/权限类文案 |
| 402 | `model.quota_exhausted` | 配额类文案 |
| 429 | `model.rate_limited` | 限流类文案 |
| 400 / 404 / 408 / 409 / 418 / 422 / 499 / 502 | `prompt.turn_failed` 桶（engineCode=turn_failed/provider_error/executor_error，registry 默认 retryable=true） | 轮次失败文案 + `details.acpError.{httpStatus,providerCode,engineMessage}` 可查 |

即：今天就能正确分桶 403/429/401/402；其余统一码落到轮次失败桶——**可用，无需改动**；
`providerCode` 与中文 `engineMessage` 始终保留在 `details.acpError` 中供诊断与展示。

## 5. 桌面端改造清单

### 5.1 必做改造：无

三字段是 iCode 按 §3.0 wire contract 填充的**既有读取字段**——桌面现有
`acpRequestErrorDetails` / `httpStatusFromDetails` / `isLegalEngineCode` 逻辑原样工作：

- iCode 新版本发送 → 桌面自动接收并参与分桶（403→`auth.required`、429→`model.rate_limited`…）
- iCode 旧版本不发送 → 字段缺失，桌面容错跳过（行为同今天）

### 5.2 可选增强（不要求、按需排期）

| # | 增强 | 做法 | 工作量 | 收益 |
|---|---|---|---|---|
| E1 | **errCode 精细分桶** | `PI_ENGINE_CODE_TO_FAILURE` 增加网关 errCode 行，如 `MODEL_PERMISSION_DENIED`/`MODEL_TIME_WINDOW_VIOLATION`→`auth.required`、`QUEUE_CANCELLED`/`QUEUE_DUPLICATE`/`CLIENT_STOP`/`NETWORK_ERROR`→不可重试桶、`INVALID_MODEL`→`prompt.turn_failed`（不可重试变体） | 每行一条映射，约 20 行 + 单测 | 408/409/418/499/502 不再笼统落 `prompt.turn_failed`，文案与重试按钮按语义区分 |
| E2 | **中文主文案直达** | 轮次失败桶的 UI 主文案优先取 `details.acpError.engineMessage`（= `data.message`，网关中文原文），registry 文案兜底 | 展示层一处取值优先级 | 用户直接看到"模型排队已满，请稍后重试"这类具体原因 |
| E3 | **traceId 展示/复制** | 错误详情面板展示 `details.acpError.requestId`（网关 traceId），供用户报障时贴给网关团队对账 | 一行 UI | 报障闭环：网关侧按 traceId 精确查日志 |

> 建议验收口径（如实施 E1/E2）：构造 errCode=QUEUE_FULL（429）的网关错误 → 桌面 UI 显示
> "模型排队已满，请稍后重试" + 限流桶文案 + 重试按钮；errCode=MODEL_PERMISSION_DENIED（403）
> → 权限文案 + 无重试按钮。

## 6. 兼容性声明

- 三字段均为**可选增量**：iCode 旧版本不发送，桌面现状已容错（`httpStatusFromDetails` 等均做
  类型与范围校验，缺失即忽略）。
- 字段名已按 iCode 侧 ADR `llm-status-code-adaptation--gateway-status-wire-contract` 冻结为
  本文 §2 表格；如后续需变更，iCode 团队将提前知会并出具新 ADR。
- 桌面端对未知 `providerCode` 无需白名单维护：其 `isLegalEngineCode` 校验不通过时字段自动丢弃，
  不影响既有展示。

## 7. 完整 wire 示例（`session/prompt` 失败响应）

### 7.1 场景一：流式网关错误（统一码 502，STREAM_DATA_ERROR）

用户对话中上游流式响应异常——`event:stream_error` 帧 → iCode 翻译 → ACP 失败响应：

```json
{
  "jsonrpc": "2.0",
  "id": "req-12",
  "error": {
    "code": -32000,
    "message": "上游流式响应异常",
    "data": {
      "code": "executor_error",
      "message": "上游流式响应异常",
      "kind": "server_error",
      "retryable": true,
      "statusCode": 502,
      "hint": "The model service failed while streaming; retrying may help.",
      "httpStatus": 502,
      "providerCode": "STREAM_DATA_ERROR",
      "requestId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
    }
  }
}
```

桌面读取路径（`errors.ts` 现状逻辑）：

```
cause.data ─ acpRequestErrorDetails ─→ details.acpError = {
    code: "executor_error",                    ← 引擎词（既有）
    httpStatus: 502,                           ← 新字段：100–599 整数校验通过
    providerCode: "STREAM_DATA_ERROR",         ← 新字段：白名单 ^[A-Za-z0-9._:-]{1,64}$ 通过
    requestId: "3f9c1a2b...",                  ← 新字段：≤128
    engineMessage: "上游流式响应异常"            ← = data.message（既有，redact ≤512）
}
httpStatusFromDetails(details) = 502 → HTTP_STATUS_TO_FAILURE 无 502 行
→ 引擎词 executor_error 落 registry 桶（轮次失败，retryable=true）
→ details.acpError.* 全程保留供展示/诊断
```

零改动下用户可见：轮次失败文案 + 重试按钮；E1/E2 实施后：server_error 语义文案 +
"上游流式响应异常"主文案。

### 7.2 场景二：排队满（统一码 429，QUEUE_FULL）

```json
{
  "jsonrpc": "2.0",
  "id": "req-13",
  "error": {
    "code": -32000,
    "message": "模型排队已满，请稍后重试",
    "data": {
      "code": "executor_error",
      "message": "模型排队已满，请稍后重试",
      "kind": "rate_limited",
      "retryable": true,
      "statusCode": 429,
      "httpStatus": 429,
      "providerCode": "QUEUE_FULL",
      "requestId": "trace-full-1"
    }
  }
}
```

桌面读取：`httpStatus=429` 命中 `HTTP_STATUS_TO_FAILURE[429] = 'model.rate_limited'` →
**零改动即正确分桶**为限流文案（现状行为，无需任何代码变更）。

### 7.3 场景三：权限拒绝（统一码 403，MODEL_PERMISSION_DENIED）

```json
{
  "jsonrpc": "2.0",
  "id": "req-14",
  "error": {
    "code": -32000,
    "message": "您没有该模型的访问权限",
    "data": {
      "code": "executor_error",
      "message": "您没有该模型的访问权限",
      "kind": "auth_failed",
      "retryable": false,
      "statusCode": 403,
      "httpStatus": 403,
      "providerCode": "MODEL_PERMISSION_DENIED"
    }
  }
}
```

桌面读取：`httpStatus=403` 命中 `HTTP_STATUS_TO_FAILURE[403] = 'auth.required'` →
权限文案桶。**注意归因（更正，2026-12-02 整改 S3）**：重试按钮的有无不读 `data.retryable`
——桌面端按落桶结果的 registry 默认 `retryable` 决定（`auth.required` 桶默认 false → 无重试按钮，
结果上与本例一致）；`data.retryable` 只是 iCode 给出的语义参考，桌面现版不消费。
`requestId` 缺失即不出现（该错误帧无 traceId）。

### 7.4 场景四：非网关错误（对照——三字段不出现）

普通 provider 的 HTTP 401（如 OpenAI key 无效）——iCode 不加网关标记，字段集同今天：

```json
{
  "jsonrpc": "2.0",
  "id": "req-15",
  "error": {
    "code": -32000,
    "message": "Error code: 401 - Incorrect API key provided",
    "data": {
      "code": "executor_error",
      "message": "Error code: 401 - Incorrect API key provided",
      "kind": "auth_failed",
      "retryable": false,
      "statusCode": 401,
      "hint": "Check the model credentials."
    }
  }
}
```

无 `httpStatus`/`providerCode`/`requestId`——桌面 `httpStatusFromDetails` 返回 undefined，
走引擎词/状态码既有路径（401 由 statusCode 分桶兜底）。

> 场景速查：**有 `providerCode` 字段 = 网关来源失败**（桌面侧区分网关/非网关的可靠判据，
> iCode 侧已保证只有网关翻译过的失败才携带三字段）。
