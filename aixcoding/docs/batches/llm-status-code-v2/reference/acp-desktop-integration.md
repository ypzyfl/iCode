# ACP 桌面端对接说明：8 位网关状态码与失败文案（v2）

> 对比基线：v2 提交前的 ACP 行为（v1）。
> 适用范围：`feat/llm-status-code-v2`。
> 结论：**纯增量、向后兼容**。ACP 方法名、顶层字段、既有字段语义不变；唯一新增字段是 `errorCode`。

## 1. 一句话摘要

| 项目 | v2 前后 | 桌面端影响 |
|---|---|---|
| ACP 方法 / 通知名 | 不变 | 无需改路由 |
| `code` / `message` / `recoverable` | 不变 | 继续按原方式展示 |
| `kind` / `retryable` / `statusCode` | 不变 | 继续作为分类与重试依据 |
| `hint` | **值不变**，仍是英文分类模板 | 不要改解析；它不是上游文案的翻译 |
| `httpStatus` / `providerCode` / `requestId` | 字段已存在，v2 扩大了覆盖场景 | 旧字段继续可用 |
| `errorCode` | **新增**，8 位网关业务码 | 新客户端优先读取；旧客户端可忽略 |

v2 同时做了两件事：

1. **识别更多的网关失败来源**：流内新字段 `error_code`（`llm_code` 按责任人裁决视为笔误，不兼容），以及非流式响应头 `x-csas-status-code`（兼容拼写 `x-csas-staus-code`）。
2. **把 8 位码送到 ACP**：在既有网关字段旁新增 `errorCode`。

## 2. 受影响的 ACP 入口

以下入口都复用同一个 `failure_fields(...)`，因此字段变化一致：

| 入口 | 方向 | 说明 | `retryable` |
|---|---|---|---|
| `_chrys/error` | 通知 | 主会话失败 | 有 |
| `_chrys/retry_attempt` | 通知 | 主会话重试提示 | **无**（正在重试） |
| `_chrys/sub_agent_retry_attempt` | 通知 | 子 Agent 重试提示 | **无** |
| `_chrys/sub_agent_paused` | 通知 | 子 Agent 暂停，字段在 `lastError*` 旁 | 有 |
| `_chrys/sub_agent_aborted` | 通知 | 子 Agent 终止，字段在 `lastError*` 旁 | 有 |
| `session/prompt` 失败响应 | 请求错误 | JSON-RPC `error.data` | 有 |
| `session/retry` 失败响应 | 请求错误 | 与 prompt 共用失败响应构造 | 有 |

没有新增 ACP 方法，也没有修改通知名。

## 3. 字段级差异

### 3.1 新增字段

| 字段 | 类型 | 含义 | 出现条件 |
|---|---|---|---|
| `errorCode` | `string` | 网关 8 位业务码，如 `S00QQ001`、`S00QB012`、`S00UM1001` | 网关 carrier 中有 `unified_code`，非空且长度 ≤ 16 |

注意：

- 常见枚举码为 8 位；`S00UM…` / `S00UN…` 是透明码，尾部可变，桌面端应按字符串处理。
- 超过 16 字符时**省略该字段**，不会截断成一个假码。
- `errorCode` 不是顶层 `code`（如 `executor_error`），也不是 `statusCode` / `httpStatus`。

### 3.2 覆盖场景扩大的既有字段

| 字段 | v2 前 | v2 后 | 变更类型 |
|---|---|---|---|
| `httpStatus` | 已在旧式流内网关失败中出现 | 非流式网关失败、流内新 `error_code` 失败也会出现 | 覆盖扩大 |
| `providerCode` | 已在旧式流内网关失败中出现 | 非流式网关失败、流内新 `error_code` 失败也会出现；部分场景取值变化，见 3.3 | 覆盖扩大 + 局部取值变化 |
| `requestId` | 已在旧式流内网关失败中出现 | 非流式网关失败、流内新 `error_code` 失败也会出现 | 覆盖扩大 |

### 3.3 `providerCode` 的局部取值变化

`providerCode` 继续承载**旧式 errCode**，但 v2 开始正确区分“旧码”和“8 位码”：

| 场景 | v2 前 `providerCode` | v2 后 `providerCode` | v2 后 `errorCode` |
|---|---|---|---|
| 同时有旧码与 8 位码（`QUEUE_FULL` + `S00QQ001`） | `QUEUE_FULL` | `QUEUE_FULL` | `S00QQ001` |
| 流内仅有旧码（`QUEUE_FULL`） | `QUEUE_FULL` | `QUEUE_FULL` | 无 |
| 带外仅有旧码（`QUEUE_FULL`，无响应头 8 位码） | `QUEUE_FULL` | `QUEUE_FULL` | `S00QQ001`（按既有映射补出） |
| 已知 8 位码、无对应旧码（`S00QB012`） | 若经旧 `err_code` 入口进入，可能是 `S00QB012` | **省略** | `S00QB012` |
| 透明码（`S00UM1001`） | 若经旧 `err_code` 入口进入，可能是 `S00UM1001` | `STREAM_DATA_ERROR` | `S00UM1001` |
| 未知 8 位码（如 `S00ZZ999`） | `S00ZZ999` | `S00ZZ999` | **无**（当前按未知码降级） |

**桌面端必须优先读 `errorCode`，再回退到 `providerCode`。** 不要假设 `providerCode` 一定是旧式命名。

### 3.4 值保持不变的字段

| 字段 | v2 后语义 |
|---|---|
| `kind` | 分类结果，如 `rate_limited` / `auth_failed` / `server_error` |
| `retryable` | 是否值得稍后重试；重试通知中仍省略 |
| `statusCode` | 分类器使用的数值状态 |
| `hint` | 英文分类模板，说明“这意味着什么、该怎么办” |
| `code` | 业务错误码，如 `executor_error` |
| `message` | 原始错误文案，逐字透传，可能包含上游中文或供应商措辞 |
| `recoverable` | 沿用原值 |
| `sessionId` / `turnId` / `turnNumber` / `usage` / `sessionUsage` | 均不变 |

## 4. 场景对比：修改前 vs 修改后

以下 JSON 均为 `_chrys/error` 通知的 `params`。`message` 使用 `<原始错误文案>` 占位；实际内容逐字透传，v2 不修改，桌面端不要解析它来取状态码。

### 4.1 旧码与 8 位码同时存在（推荐网关保持的双码形态）

输入错误帧：

```json
{
  "error_code": "S00QQ001",
  "err_code": "QUEUE_FULL",
  "code": 429,
  "message": "模型排队已满，请稍后重试",
  "traceId": "t-1"
}
```

**修改前：**

```json
{
  "sessionId": "s1",
  "code": "executor_error",
  "message": "<原始错误文案>",
  "recoverable": true,
  "kind": "rate_limited",
  "retryable": true,
  "statusCode": 429,
  "hint": "The model service is rate limiting requests.",
  "httpStatus": 429,
  "providerCode": "QUEUE_FULL",
  "requestId": "t-1"
}
```

**修改后：**

```json
{
  "sessionId": "s1",
  "code": "executor_error",
  "message": "<原始错误文案>",
  "recoverable": true,
  "kind": "rate_limited",
  "retryable": true,
  "statusCode": 429,
  "hint": "The model service is rate limiting requests.",
  "httpStatus": 429,
  "providerCode": "QUEUE_FULL",
  "errorCode": "S00QQ001",
  "requestId": "t-1"
}
```

差异：仅新增 `errorCode`。

### 4.2 已知 8 位码、无旧码（QPS / RPM 限流）

输入错误帧：

```json
{
  "error_code": "S00QB012",
  "code": 429,
  "message": "QPS 超限"
}
```

**修改前：** v1 不识别 `error_code` 字段，按普通模型服务失败处理：

```json
{
  "sessionId": "s1",
  "code": "executor_error",
  "message": "<原始错误文案>",
  "recoverable": true,
  "kind": "rate_limited",
  "retryable": true,
  "statusCode": 429,
  "hint": "The model service is rate limiting requests."
}
```

**修改后：**

```json
{
  "sessionId": "s1",
  "code": "executor_error",
  "message": "<原始错误文案>",
  "recoverable": true,
  "kind": "rate_limited",
  "retryable": true,
  "statusCode": 429,
  "hint": "The model service is rate limiting requests.",
  "httpStatus": 429,
  "errorCode": "S00QB012"
}
```

差异：新增 `httpStatus` 与 `errorCode`；**没有 `providerCode`**，因为该场景没有旧式 errCode。

### 4.3 流内仅有旧码（完全兼容）

输入错误帧：

```json
{
  "err_code": "QUEUE_FULL",
  "code": 429,
  "message": "模型排队已满，请稍后重试",
  "traceId": "t-1"
}
```

修改前后完全一致：

```json
{
  "sessionId": "s1",
  "code": "executor_error",
  "message": "<原始错误文案>",
  "recoverable": true,
  "kind": "rate_limited",
  "retryable": true,
  "statusCode": 429,
  "hint": "The model service is rate limiting requests.",
  "httpStatus": 429,
  "providerCode": "QUEUE_FULL",
  "requestId": "t-1"
}
```

### 4.4 非流式网关失败（v2 新覆盖）

HTTP 响应示例：

```http
HTTP/1.1 429 Too Many Requests
x-csas-status-code: S00QQ001
Content-Type: application/json

{
  "success": false,
  "code": 429,
  "error": {
    "code": "QUEUE_FULL",
    "message": "模型排队已满，请稍后重试",
    "traceId": "t-1"
  }
}
```

**修改前：** 非流式网关失败只观察日志，不向 ACP 挂载 carrier：

```json
{
  "sessionId": "s1",
  "code": "executor_error",
  "message": "<原始错误文案>",
  "recoverable": true,
  "kind": "rate_limited",
  "retryable": true,
  "statusCode": 429,
  "hint": "The model service is rate limiting requests."
}
```

**修改后：**

```json
{
  "sessionId": "s1",
  "code": "executor_error",
  "message": "<原始错误文案>",
  "recoverable": true,
  "kind": "rate_limited",
  "retryable": true,
  "statusCode": 429,
  "hint": "The model service is rate limiting requests.",
  "httpStatus": 429,
  "providerCode": "QUEUE_FULL",
  "errorCode": "S00QQ001",
  "requestId": "t-1"
}
```

若响应是 contract B（`{"success":false,"code":429,"message":"QPS 超限"}`）且响应头为 `x-csas-status-code: S00QB012`，则修改后只有 `httpStatus` 与 `errorCode`，没有 `providerCode` / `requestId`。

若 contract A 的 `error.code` 只有旧码 `QUEUE_FULL`、响应头没有 8 位码，v2 会按既有映射补出 `errorCode=S00QQ001`，`providerCode` 仍为 `QUEUE_FULL`：

```json
{
  "kind": "rate_limited",
  "retryable": true,
  "statusCode": 429,
  "hint": "The model service is rate limiting requests.",
  "httpStatus": 429,
  "providerCode": "QUEUE_FULL",
  "errorCode": "S00QQ001",
  "requestId": "t-1"
}
```

### 4.5 非网关供应商失败（完全不变）

例如普通 OpenAI 兼容服务返回 429：

```json
{
  "sessionId": "s1",
  "code": "executor_error",
  "message": "Error code: 429 - Rate limit reached",
  "recoverable": true,
  "kind": "rate_limited",
  "retryable": true,
  "statusCode": 429,
  "hint": "The model service is rate limiting requests."
}
```

修改前后一致：**不会**出现 `httpStatus`、`providerCode`、`requestId`、`errorCode`。

### 4.6 未知 8 位码（前向兼容注意事项）

输入错误帧：

```json
{
  "err_code": "S00ZZ999",
  "code": 502,
  "message": "新场景"
}
```

修改前后都按数值状态降级，ACP 中：

```json
{
  "kind": "server_error",
  "retryable": true,
  "statusCode": 502,
  "hint": "The model service returned an internal error.",
  "httpStatus": 502,
  "providerCode": "S00ZZ999"
}
```

当前未知码**不会**进入 `errorCode`，而是保留在 `providerCode`。桌面端应同时检查两个字段。

### 4.7 透明码（`S00UM…` / `S00UN…`）

输入错误帧：

```json
{
  "err_code": "S00UM1001",
  "code": 502,
  "message": "上游流式错误"
}
```

**修改前：**

```json
{
  "kind": "server_error",
  "retryable": true,
  "statusCode": 502,
  "hint": "The model service returned an internal error.",
  "httpStatus": 502,
  "providerCode": "S00UM1001"
}
```

**修改后：**

```json
{
  "kind": "server_error",
  "retryable": true,
  "statusCode": 502,
  "hint": "The model service returned an internal error.",
  "httpStatus": 502,
  "providerCode": "STREAM_DATA_ERROR",
  "errorCode": "S00UM1001"
}
```

差异：`providerCode` 从原始 8 位码变为旧式 errCode，原始码进入新增的 `errorCode`。

## 5. 重试通知与失败响应

### 5.1 `_chrys/retry_attempt`

修改前：

```json
{
  "sessionId": "s1",
  "turnId": "turn-1",
  "attempt": 1,
  "maxAttempts": 3,
  "delaySeconds": 3,
  "scope": "run",
  "message": "Rate limited; retrying",
  "kind": "rate_limited",
  "statusCode": 429,
  "hint": "The model service is rate limiting requests.",
  "httpStatus": 429,
  "providerCode": "QUEUE_FULL",
  "requestId": "t-1"
}
```

修改后：仅新增 `"errorCode": "S00QQ001"`。`retryable` 在修改前后都**不出现**，因为通知的含义是“正在重试”。

`_chrys/sub_agent_retry_attempt` 的字段差异相同，只是外层多了 `agentName` / `invocationId`。

### 5.2 `session/prompt` / `session/retry` 失败响应

JSON-RPC 顶层不变：

```json
{
  "jsonrpc": "2.0",
  "id": "req-1",
  "error": {
    "code": -32603,
    "message": "<原始错误文案>",
    "data": {
      "code": "executor_error",
      "message": "<原始错误文案>",
      "kind": "rate_limited",
      "retryable": true,
      "statusCode": 429,
      "hint": "The model service is rate limiting requests.",
      "httpStatus": 429,
      "providerCode": "QUEUE_FULL",
      "errorCode": "S00QQ001",
      "requestId": "t-1",
      "turnId": "turn-1",
      "turnNumber": 1,
      "usage": {},
      "sessionUsage": {}
    }
  }
}
```

修改前只是 `data` 中没有 `errorCode`；顶层 `code` / `message` 以及其余 `data` 字段不变。

### 5.3 子 Agent 暂停 / 终止

`_chrys/sub_agent_paused` 与 `_chrys/sub_agent_aborted` 在原有 `lastError` 旁携带同一组失败字段。v2 的唯一下沉字段同样是 `errorCode`；`lastError` 内容不变。

## 6. 字段出现规则

| 字段 | 是否总在 | 省略条件 |
|---|---|---|
| `kind` | 是（未分类时为 `null`） | 无 |
| `retryable` | 是（未分类时为 `null`） | 重试通知中省略 |
| `statusCode` | 是（未知时为 `null`） | 无 |
| `hint` | 是（无展示信息时为 `null`） | 无 |
| `httpStatus` | 否 | 非网关失败；或状态不是 100–599 的整数 |
| `providerCode` | 否 | 无旧码；或旧码为空；或长度 > 64 |
| `requestId` | 否 | 无 traceId；或不是非空字符串；或长度 > 128 |
| `errorCode` | 否 | 无 8 位码；或为空；或长度 > 16 |

`statusCode` 与 `httpStatus` 在当前实现中来自同一个数值状态；`httpStatus` 只额外表达“这是网关失败”。

## 7. `message` 与 `hint` 的分工（桌面端必读）

v2 调整了 TUI / CLI 的**展示消息**：模型服务给了错误文案时，优先展示上游文案。但 ACP 的两个字段分工没有变：

| 字段 | 内容 | 桌面端用法 |
|---|---|---|
| `message` | 原始错误文案，可能是中文或供应商措辞 | 作为主要原因展示；不要解析取码 |
| `hint` | 英文分类模板，说明含义与对策 | 作为辅助建议展示；不要当作 `message` 的翻译 |

例如上游返回“Rate limit reached”：

- `message`：`Error code: 429 - Rate limit reached`
- `hint`：`The model service is rate limiting requests.`

即使 TUI 已经显示上游原文，ACP `hint` 仍保持模板，避免桌面端出现两段相同文案，也避免把上游措辞（可能包含掩码后的密钥片段）继续外发。

以下三类即使在 TUI / CLI 也保留模板，因为模板包含上游文案给不出的信息：`context_overflow`、`content_filtered`、`stream_truncated`。

## 8. 桌面端接入建议

1. **优先读取 `errorCode`**，回退顺序建议为：`errorCode` → `providerCode` → `statusCode` / `kind`。
2. 所有网关字段都按**可选字段**处理；旧版 iCode 不会发送 `errorCode`。
3. 已知 8 位码场景可能没有 `providerCode`，不要把它当作必有字段。
4. 未知 8 位码当前可能仍出现在 `providerCode`；新客户端应同时兼容。
5. 带外旧码场景可能由 iCode 映射出 `errorCode`；流内旧码帧不会补，因此 `errorCode` 仍必须按可选字段处理。
6. 用 `kind` / `retryable` 决定交互与重试，不要用 `errorCode` 字符串自行推断重试策略。
7. `message` 与 `hint` 分开展示：前者是事实，后者是建议。
8. 不要把 `errorCode` 与 JSON-RPC 顶层 `error.code`、业务 `code` 或数值状态混用。
9. 若桌面端需要展示更细的原因，可建立 `errorCode` → 本地文案的映射；未收录的码回退到 `hint`。

## 9. 兼容性检查清单

- [ ] 旧客户端忽略未知 `errorCode` 后，原有功能不受影响。
- [ ] 新客户端在 `errorCode` 缺失时能回退到 `providerCode` / `statusCode`。
- [ ] `S00QB012` / `S00QB013` 等无旧码场景不会因缺少 `providerCode` 而丢失错误码。
- [ ] `S00UM…` / `S00UN…` 按字符串处理，不假定固定长度。
- [ ] 未知 `S00…` 码能从 `providerCode` 兜底读取。
- [ ] 重试通知不依赖 `retryable` 字段。
- [ ] `session/prompt` 与 `session/retry` 的 JSON-RPC 顶层错误处理保持兼容。
- [ ] 子 Agent 的 paused / aborted 通知使用同一套字段读取逻辑。

## 10. 实现与测试锚点

- ACP 字段装配：`src/chrys/app/acp/errors.py::failure_fields`
- ACP 通知出口：`src/chrys/app/acp/server.py`
- 8 位码与旧码映射：`src/chrys/service/aixcoding/gateway_status/codes.py`
- 流内翻译：`src/chrys/service/aixcoding/gateway_status/translate.py`
- 非流式 carrier 挂载：`src/chrys/service/aixcoding/gateway_status/attach.py`
- 字段行为测试：`aixcoding/tests/llm/test_gateway_status_v2.py`
- ACP 契约测试：`tests/app/acp/test_server_failures.py`、`tests/app/acp/test_server_extensions.py`
