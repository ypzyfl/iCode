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

> 网关侧完整规范由网关团队线下提供（未随本仓库分发）；客户端适配以 iCode 仓库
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

## 5. 可选增强建议（不要求、不在本次范围）

1. **errCode 精细分桶**：将网关 errCode 家族加入 `PI_ENGINE_CODE_TO_FAILURE`（iCode 引擎分表），
   例如 `MODEL_PERMISSION_DENIED`→`auth.required`、`QUEUE_DUPLICATE`→`prompt.turn_failed`、
   `CLIENT_STOP`/`NETWORK_ERROR`→不可重试桶——仅需加映射行，引擎词汇按 ADR 0040 留在 agent-host。
2. **UI 主文案**：轮次失败桶的展示文案可优先采用 `details.acpError.engineMessage`（网关中文原文），
   registry 文案作兜底——让用户直接看到"模型排队已满，请稍后重试"这类具体原因。

## 6. 兼容性声明

- 三字段均为**可选增量**：iCode 旧版本不发送，桌面现状已容错（`httpStatusFromDetails` 等均做
  类型与范围校验，缺失即忽略）。
- 字段名已按 iCode 侧 ADR `llm-status-code-adaptation--gateway-status-wire-contract` 冻结为
  本文 §2 表格；如后续需变更，iCode 团队将提前知会并出具新 ADR。
- 桌面端对未知 `providerCode` 无需白名单维护：其 `isLegalEngineCode` 校验不通过时字段自动丢弃，
  不影响既有展示。
