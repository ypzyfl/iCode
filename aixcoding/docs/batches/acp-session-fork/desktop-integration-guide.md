# 桌面端 ACP 对接说明：会话复制（Fork）与会话回退（Rollback）

> 适用版本：`aixcoding-cli`（基于 `main_aixcoding_cli` / 上游 0.41.0 + `acp-session-fork` 特性）
> 面向读者：桌面端研发（通过 ACP JSON-RPC stdio 协议调用 `aixcoding-cli acp`）

---

## 1. 能力总览与握手探测

在启动 `aixcoding-cli acp` 并完成 `initialize` 握手后，桌面端应通过握手响应按能力开关分支，不要硬编码版本号：

| 能力 | JSON-RPC 方法名 | 通道类型 | `initialize` 探测路径 |
|---|---|---|---|
| **会话复制（Fork）** | `session/fork` | **标准 ACP 方法**（无下划线前缀） | `result.agentCapabilities.sessionCapabilities.fork` 非空（`{}`） |
| **会话回退（Rollback）** | `_session/rollback` | **Chrys 扩展方法**（`ext_method("session/rollback", ...)`） | `result.agentCapabilities._meta.chrys.methods` 包含 `"session/rollback"` |
| 回退结果推送 | `_chrys/rollback_result` | Chrys 扩展通知（`ext_notification`） | `result.agentCapabilities._meta.chrys.notifications` 包含 `"chrys/rollback_result"` |

> 注意：ACP SDK 规定**标准方法**不带前缀（如 `session/fork`、`session/load`、`session/prompt`），**Chrys 扩展方法/通知**在 JSON-RPC 线上自动带单下划线前缀（例如客户端 SDK 调 `ext_method("session/rollback", params)`，线上 `method` 为 `"_session/rollback"`）。

---

## 2. 会话复制（Session Fork）

### 2.1 接口定义

- **Method**：`session/fork`（标准 ACP 请求，无下划线前缀）
- **支持对象**：
  - 当前已加载的**活跃 Chat 会话**（服务端自动落盘当前状态后再复制，原会话保持活跃不受影响）
  - 磁盘上已保存的**非活跃 Chat 会话**（可直接从历史列表右键复制，无需先 `session/load`）
- **自动激活**：复制成功后，服务端会**自动激活新会话**（相当于新会话已处于 `active` 状态，可直接发 `session/prompt`、`session/history`、`session/load` 或 `session/close`）。

### 2.2 请求参数（`ForkSessionRequest`）

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "session/fork",
  "params": {
    "sessionId": "33333333-3333-3333-3333-333333333333",
    "cwd": "/abs/path/to/workspace",
    "additionalDirectories": ["/abs/path/to/extra-dir"],
    "mcpServers": []
  }
}
```

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `sessionId` | `string` | 是 | 待复制的源会话 ID（支持完整 UUID 或唯一短前缀） |
| `cwd` | `string` | 是 | 工作区主目录，必须为**绝对路径**且与源会话所属工作区一致 |
| `additionalDirectories` | `string[] \| null` | 否 | 额外工作区目录列表（每项须为绝对路径）；省略/`null` 继承源会话配置，`[]` 清空额外目录 |
| `mcpServers` | `HttpMcpServer[] \| null` | 否 | 附加到新会话的 HTTP MCP Server 配置（仅支持 HTTP，不支持 stdio/SSE，与 `session/load` 一致） |

### 2.3 响应格式（`ForkSessionResponse`）

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "sessionId": "f8a2c1d0-...",
    "modes": {
      "currentModeId": "manual",
      "availableModes": [
        {"id": "manual", "name": "Manual", "description": "..."},
        {"id": "auto", "name": "Auto", "description": "..."},
        {"id": "bypass", "name": "Bypass", "description": "..."}
      ]
    },
    "models": {
      "currentModelId": "deepseek-v4",
      "availableModels": [...]
    },
    "_meta": {
      "chrys": {
        "parentSessionId": "33333333-3333-3333-3333-333333333333"
      }
    }
  }
}
```

| 字段 | 说明 |
|---|---|
| `sessionId` | 新创建的副本会话规范 UUID |
| `modes` / `models` | 新会话当前的审批模式与模型列表状态（与 `session/new`、`session/load` 同形） |
| `_meta.chrys.parentSessionId` | 源会话规范 UUID（即使请求传的是短 ID，此处也返回完整规范 ID） |

### 2.4 通知与历史加载约定

- **激活通知**：在返回 `ForkSessionResponse` 前，服务端会为新会话推送与 `session/new` 一致的初始状态通知：`chrys/runtime_update`、`session/update(plan)`、`session/update(available_commands_update)` 以及配置警告（如有）。
- **不提前重放历史**：`session/fork` **不会**在返回 `ForkSessionResponse` 前推送 `user_message_chunk` / `agent_message_chunk` 历史重放块（避免客户端在收到新 `sessionId` 前丢失通知）。
- **桌面端拿到 `newSessionId` 后的推荐做法**（三选一）：
  1. **标准 ACP 重放（推荐）**：调用 `session/load({ sessionId: newSessionId, cwd })` —— 服务端检测到该会话已激活，**不会重启引擎**，直接复用现有会话并完整重放历史消息、工具卡片与 `turnId`/`turnNumber`。
     - **复用限制（重要）**：复用已激活会话时**必须省略 `mcpServers` 与 `additionalDirectories`**（上游 `_reuse_active_session` 在收到非空 `mcpServers` 或与当前会话不匹配的 `additionalDirectories` 时会直接返回 `-32602` 拒绝，要求先 `session/close`）。若 `session/fork` 时携带了自定义 `mcpServers` 或 `additionalDirectories` 且不需要关闭重建，调用 `session/load` 时请仅传 `{ sessionId: newSessionId, cwd }`，或改用做法 2 / 做法 3。
  2. **结构化拉取**：调用扩展方法 `ext_method("session/history", { sessionId: newSessionId, cwd })`（线上 method 为 `"_session/history"`）获取完整 `turns[]` 与 `messages[]`（继承自父会话的 turn 会带 `inheritedFrom` 字段）。
  3. **UI 直接克隆**：若桌面端刚从当前打开的父会话触发复制，可直接克隆父会话消息列表展示并直接对 `newSessionId` 发送 `session/prompt`。

### 2.5 错误与边界情况（JSON-RPC `-32602`）

| 场景 | 错误码 | 典型 `message` | 桌面端建议处理 |
|---|---|---|---|
| 源会话正在运行回合 | `-32602` | `Cannot fork while a turn is running.` | 提示用户先停止/取消当前生成，或禁用运行中的"复制"按钮 |
| 源会话正在关闭或删除 | `-32602` | `ACP session is closing: ...` | 刷新会话列表，避免对关闭中会话操作 |
| 空会话（尚无真实消息） | `-32602` | `Cannot fork an empty session.` | 禁用空会话的"复制"按钮或 toast 提示 |
| Workflow 会话 | `-32602` | `Only Chat sessions can be forked...` | 仅对 Chat 会话展示"复制"入口 |
| 会话不存在 / 跨 `cwd` / 相对路径 `cwd` 或 `additionalDirectories` / 非 HTTP `mcpServers` | `-32602` | `Session not found...` / `belongs to a different working directory.` / `must be an absolute path` / `Only HTTP MCP servers are supported...` | 刷新会话列表或校验参数 |

> 说明：所有上述参数与状态校验均在落盘之前完成，**不会产生孤立副本文件**；若 `load_session` 激活阶段失败，服务端会自动删除磁盘副本；若激活后通知推送阶段失败，服务端会自动关闭新激活的会话避免内存泄漏。

---

## 3. 会话回退（Session Rollback）

> 会话回退已在 `aixcoding-cli` 上游原生通过 ACP 扩展方法暴露，桌面端可直接按以下契约对接。

### 3.1 回退前查询（构建回退弹窗）

在展示回退选择界面（选择回退到哪一轮、是否同时回滚文件改动）前，调用以下只读扩展方法：

1. **查询可回退轮次与每轮文件变更**：`ext_method("session/mutations", { "sessionId": "<id>" })`（线上 method 为 `"_session/mutations"`）
   - 响应包含：
     - `currentTurn: number`：当前轮次号
     - `availableRollbackTurns: number[]`：当前会话可回退的目标轮次列表（`0` 表示回到初始欢迎态，清空所有对话；`N >= 1` 表示保留第 `1..N` 轮，丢弃第 `N+1` 轮及之后）
     - `turns[]`：按轮次汇总的文件变更（每项含 `turnNumber`、`turnId`、`mutationCount`、`mutations`）
     - `files[]`：净变更文件列表（含 `contested` / `inferred` 标记，可用于让用户勾选 `selectedPaths`）
2. **查询文件 Diff 预览（可选）**：`ext_method("session/diff", { "sessionId": "<id>", "path": "...", "turn": 2 })`（线上 method 为 `"_session/diff"`）
   - 返回变更条目的 `path`、`operation`、`beforeHash`、`afterHash`、`beforeText`、`afterText`、`isBinary`、`bytesChanged`、`contested`、`inferred`（以及缺失快照时的 `contentUnavailable`）。

### 3.2 执行回退请求

- **Method**：`ext_method("session/rollback", params)`（JSON-RPC 线上 method 为 `"_session/rollback"`）

```json
{
  "jsonrpc": "2.0",
  "id": 20,
  "method": "_session/rollback",
  "params": {
    "sessionId": "33333333-3333-3333-3333-333333333333",
    "targetTurn": 2,
    "revertChanges": true,
    "selectedPaths": ["src/app.ts", "README.md"]
  }
}
```

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|---|---|---|---|---|
| `sessionId` | `string` | 是 | — | 必须是当前**已激活**的会话 ID（若未激活请先 `session/load`） |
| `targetTurn` | `integer` | 是 | — | 目标保留轮次：`0` 回到初始空态；`>= 1` 保留到第 `targetTurn` 轮 |
| `revertChanges` | `boolean` | 否 | `false` | 是否同时回滚该轮之后产生的工作区文件修改 |
| `selectedPaths` | `string[] \| null` | 否 | `null` | 仅在 `revertChanges: true` 时生效：省略/`null` 回滚全部可回滚文件；`[]` 不回滚任何文件；非空数组仅回滚指定路径 |

### 3.3 响应与服务端推送流

回退执行成功后，服务端会按顺序执行以下动作：

1. **推送 `_chrys/rollback_result` 扩展通知**（字段与 RPC 响应完全一致）。
2. **重放保留的历史消息**（仅当 `targetTurn >= 1` 时推送标准 `session/update`：`user_message_chunk`、`agent_message_chunk`、`agent_thought_chunk`、`tool_call` / `tool_call_update`，带 `_meta.chrys.{turnId, turnNumber}`；`targetTurn == 0` 时不重放历史）。
3. **推送最新状态**：`targetTurn >= 1` 时推送 `_chrys/runtime_update`，并且无论 `targetTurn` 为 `0` 还是 `>= 1` 均无条件推送 `session/update(plan)`（同步 todo 列表，若清空则推空列表）。
4. **返回 `_session/rollback` RPC 响应**：

```json
{
  "sessionId": "33333333-3333-3333-3333-333333333333",
  "targetTurn": 2,
  "rolledBackUserText": "帮我把刚才的接口改成流式返回",
  "filesReverted": 1,
  "supersededTurnIds": ["turn-uuid-3", "turn-uuid-4"],
  "restoreResults": [
    {
      "path": "src/app.ts",
      "outcome": "applied",
      "reason": "",
      "changed": true,
      "ok": true
    }
  ],
  "exclusions": [
    {"path": "dist/bundle.js", "reason": "unrestorable"}
  ],
  "warnings": [
    "Recovery copies saved to /path/to/recovery/..."
  ]
}
```

### 3.4 关键响应字段与桌面端处理建议

| 字段 | 类型 | 说明与桌面端建议动作 |
|---|---|---|
| `supersededTurnIds` | `string[]` | 本次回退丢弃的轮次 `turnId` 列表（按执行顺序）。前端如按 `turnId` 维护消息气泡，应直接清理这些 `turnId` 对应的内容（注意：回退后 `turnNumber` 可能被新回合复用，务必以 `turnId` 为主键） |
| `rolledBackUserText` | `string` | 被丢弃的第一条用户提问文本。桌面端可将其**回填到输入框**，方便用户修改后重新发送 |
| `filesReverted` | `integer` | 成功回滚的文件数量 |
| `restoreResults` | `object[]` | 逐文件回滚明细：`{ path, outcome, reason, changed, ok }`，其中 `outcome` 取值为 `"applied"` / `"noop"` / `"failed"`，桌面端可据此展示每个文件的成功/无变化/失败状态 |
| `exclusions` | `object[]` | 未能纳入文件回滚计划的文件及原因（`{ path, reason }`，`reason` 如 `unrestorable`、`move_poisoned`、`unverified_content` 等），建议向用户展示提示 |
| `warnings` | `string[]` | 建议向用户展示的告警字符串列表（例如恢复副本导出目录路径） |

### 3.5 回退边界与错误码

- **运行中拒绝（`-32602`）**：当前会话有活跃回合时返回 `Rollback is not available while a turn is active.`，需先 `session/cancel`。
- **备份缺失拒绝（`-32602`）**：若请求 `revertChanges: true` 但回退窗口内存在 `backup_removed`，服务端会在修改文件或会话状态前直接拒绝。
- **同步失败（`-32603`）**：若后端已完成回退但历史重放/通知推送失败，返回 `-32603`，`data.details` 会包含目标轮次与文件回滚详情，桌面端此时应提示并重新 `session/load` 同步界面状态。

---

## 4. 桌面端典型调用时序

### 4.1 复制会话并切换到副本

```text
Desktop                                     aixcoding-cli acp
  │                                                │
  │─── session/fork {sessionId, cwd} ─────────────▶│  (活跃: 落盘+复制; 非活跃: 磁盘复制+prelude)
  │◀── _chrys/runtime_update (newSessionId) ───────│  (自动激活新会话)
  │◀── session/update (plan / commands) ───────────│
  │◀── ForkSessionResponse {sessionId: newId} ─────│
  │                                                │
  │─── session/load {sessionId: newId, cwd} ──────▶│  (可选：复用已激活会话，零重启)
  │◀── session/update (历史消息与工具卡片重放) ───────│
  │◀── LoadSessionResponse ────────────────────────│
  │                                                │
  │─── session/prompt {sessionId: newId, ...} ────▶│  (在副本会话中独立继续对话)
```

### 4.2 回退会话并恢复输入框

```text
Desktop                                     aixcoding-cli acp
  │                                                │
  │─── _session/mutations {sessionId} ────────────▶│  获取 availableRollbackTurns 与各轮文件变更列表
  │─── _session/diff {sessionId, path, turn} ─────▶│  (可选) 预览文件 Diff
  │                                                │
  │─── _session/rollback {sessionId, targetTurn,   │
  │       revertChanges, selectedPaths} ──────────▶│
  │◀── _chrys/rollback_result ─────────────────────│  清空旧消息区 / 标记 supersededTurnIds
  │◀── session/update (targetTurn>=1 时重放历史) ───│  重建历史消息视图
  │◀── _chrys/runtime_update (targetTurn>=1) + plan│
  │◀── RollbackResponse {rolledBackUserText, ...} ─│  将 rolledBackUserText 回填输入框，展示 restoreResults/warnings/exclusions
```
