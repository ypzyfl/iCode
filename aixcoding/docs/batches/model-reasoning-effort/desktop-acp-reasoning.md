# 桌面端对接说明：按模型的思考模式与强度（ACP 扩展）

> 批次：`model-reasoning-effort`。适用版本：`ACP_EXTENSION_API_VERSION = 2`（新增能力，不递增版本号）。
> 名称（`session/set_model_reasoning`、`_meta.chrys.reasoning`）为暂定契约，与桌面端商定后定稿；改名只影响字符串常量与本文件。

## 1. 能力通告

`initialize` 的 `agentCapabilities._meta.chrys.methods` 新增 `"session/set_model_reasoning"`。
客户端应先检查该方法名是否存在，再展示思考设置入口；旧版引擎不声明该方法，也不返回模型行 `_meta`。

## 2. 模型列表：`_meta.chrys.reasoning`

`session/new` 与 `session/load` 返回的 `models.availableModels[i]` 中，服务端声明的思考模型携带：

```json
{
  "modelId": "deepseek-v4",
  "name": "DeepSeek V4",
  "description": "openai · deepseek-v4",
  "_meta": {
    "chrys": {
      "reasoning": {
        "efforts": ["low", "medium", "high"],
        "defaultEffort": "medium",
        "think": true,
        "reasoningEffort": "high",
        "state": "high"
      }
    }
  }
}
```

| 字段 | 类型 | 含义 |
|---|---|---|
| `efforts` | `string[]` | 该模型声明的思考档位（去重保序）；为空数组表示模型支持思考但不分级，客户端只展示“关闭 / 开启”。 |
| `defaultEffort` | `string?` | 服务端声明的默认档位；未声明时该键不出现。 |
| `think` | `boolean` | 当前思考开关；`false` 表示用户选择了“关闭”。 |
| `reasoningEffort` | `string \| null` | 开启时实际生效的档位（用户选择的档位，或未选档位时的默认档）；关闭或无可用档位时为 `null`。 |
| `state` | `string` | 用户的选择：`off`（关闭）、`default`（默认）或某个已声明的档位；用户尚未选择时同为 `default`。`default` 且服务端声明了默认档时，`reasoningEffort` 等于默认档，与“显式选择该默认档”只能靠本字段区分。 |

非思考模型（`completionOptions.reasoning` 缺失、非布尔值、字面 `false`，以及用户自建模型）不携带 `_meta`（或至少不携带 `chrys.reasoning`）。
客户端不得对未携带该键的模型展示思考设置入口。

## 3. 扩展方法：`session/set_model_reasoning`

请求参数：

| 参数 | 类型 | 说明 |
|---|---|---|
| `sessionId` | `string` | 目标会话（必填）。 |
| `modelId` | `string?` | 要设置的模型 profile id；缺省为该会话当前模型。 |
| `think` | `boolean` | 思考开关：`true` 开启，`false` 关闭。缺省按 `true` 处理。 |
| `reasoningEffort` | `string \| null?` | 开启时的档位，必须在该模型的 `efforts` 内；省略或 `null` 表示使用默认档。`think=false` 时不得给出非空档位。 |

线上方法名带下划线前缀：ACP SDK 只把 `_` 开头的请求转给扩展分派，所以请求里要写 `_session/set_model_reasoning`（`initialize` 通告的名称不带前缀）。扩展通知同理，线上为 `_chrys/runtime_update`。不带前缀调用会得到 `-32601 Method not found`。

请求示例（把当前会话的模型设为开启并选 `high` 档）：

```json
{"jsonrpc": "2.0", "id": 1, "method": "_session/set_model_reasoning",
 "params": {"sessionId": "s-1", "think": true, "reasoningEffort": "high"}}
```

成功响应（`reasoning` 与模型行 `_meta.chrys.reasoning` 同形）：

```json
{"jsonrpc": "2.0", "id": 1, "result": {
  "sessionId": "s-1",
  "modelId": "deepseek-v4",
  "reasoning": {
    "efforts": ["low", "medium", "high"],
    "defaultEffort": "medium",
    "think": true,
    "reasoningEffort": "high",
    "state": "high"
  }
}}
```

行为与生效时机：

- 选择写入该模型 profile 文件的 `reasoning_state`，并同步重写 `chat_options`；与 TUI 的 `/think` 共用同一份状态，重启后保留。
- 当 `modelId` 是该会话当前模型时，服务端会重建该会话（重扫模型配置并软重启引擎）后再返回；重建完成后推送 `chrys/runtime_update`，下一回合的请求携带新的 `think` / `reasoning_effort`。
- 当 `modelId` 不是当前模型时，只写文件并返回，不重建会话（其它会话在下一次重建时生效），同样推送 `chrys/runtime_update`。
- `modelId` 须与 `models.availableModels` 通告的值逐字符一致（服务端下发的模型 id 均为小写）。传入仅大小写不同的值时，在大小写不敏感的文件系统（如 Windows）上模型文件会被改写，但发起调用的会话不会重建。
- 目标模型是该会话当前模型、且该会话的回合正在运行时，调用会等到回合结束后再重建；这段等待没有时间上限（回合跑多久就等多久）。重建回执另有 60 秒超时。超时或重建失败按 `invalid_params` 返回错误，但文件中的选择已保存（下一次重建生效）。
- 参数与会话校验错误为 `invalid_params`（JSON-RPC `-32602`），`data.details` 说明原因：档位不在 `efforts` 内、`think=false` 同时给了档位、非思考模型或模型不存在、`think` 非布尔、会话不存在等。模型文件写入失败或重载过程的未预期异常返回 `internal_error`（`-32603`）；写入失败时模型文件未被改动。其中提示「模型目录暂不可写，请稍后重试」表示另一个进程正在同步或删除模型，属瞬时状态：稍后重发同一请求即可。

错误示例：

```json
{"jsonrpc": "2.0", "id": 2, "error": {"code": -32602, "message": "Invalid params",
  "data": {"details": "reasoningEffort 'turbo' is not supported by model 'deepseek-v4'."}}}
```

## 4. 客户端渲染建议

- 开关：`think` 为当前值；关闭时发送 `think=false`，档位控件禁用。
- 档位：`efforts.length >= 2` 时展示“默认 + 各档位”（默认档可标注 `defaultEffort`）；`efforts.length <= 1` 时只展示开关，不展示档位。
- 当前值：开关读 `think`；“默认”与各档位哪一项为当前值读 `state`（`state === "default"` 时标记“默认”，等于某个档位时标记该档位），不要用 `reasoningEffort` 判断，因为它在“默认”与“显式选择默认档”两种情况下取值相同。
- 保存后以响应里的 `reasoning` 更新本地模型行状态（等价于重新读取 `_meta.chrys.reasoning`）。
- 多个会话共享同一份模型文件：一个会话改了某模型的思考状态，其它正在运行该模型的会话在下一次重建（如切换模型、`settings/reload`）后生效。
- 引擎进程之外的 iCode 进程（例如同时在运行的 TUI）同理但不会自动重载：要等那个进程自己重载（`/reload`）或下一次目录同步之后，它发出的请求才用新状态；在那之前它的状态栏标签可能已经显示新状态（标签直接读模型文件）。
- 服务端下发的档位名若与客户端保留字相同（`off`、`default`、`on`），客户端不会记录该档位（记 detail 日志），`efforts` 里不会出现它们。
