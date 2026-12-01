# 设计：LLM 网关统一状态码适配（B端 TUI + ACP 传递）

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-11-30
- 确认意见：无特殊意见（可选；审阅中形成的判断、附加条件或保留）

## 方案概述

三层结构：**定制层翻译**（零上游）+ **foundation/ACP 最小接线**（3 点，R2）+ **桌面端零改动**  
（字段名对齐其既有读取逻辑，交接文档另附 `desktop-integration.md`）。

```
C端网关错误
 ├─ 流式：event:stream_error 帧 → SDK 抛裸 APIError(body=error对象) ─┐
 ├─ 流式：event:queue_rejected 帧 → 裸 APIError（既有 guard 已识别）─┤
 │    → guard_queue_frames except 分支（定制内扩展，接线点已获批）
 │        → gateway_status.translate(exc)：读 body{code,err_code,message,traceId}
 │          → 查映射表(errCode→kind/retryable；未知按 status_kind(数值码))
 │          → ProviderResponseError(code=errCode, message=网关中文, kind=, retryable=)
 │            + 实例属性 aixcoding_gateway_failure（GatewayFailure 载体）
 │          → aixcoding.detail.gateway_status 日志（status/errCode/traceId/model）
 │    → 分类器既有路径：ProviderSignal(payload code/message) → Error 事件
 └─ 非流式：JsonResult 契约 B → APIStatusError(真实HTTP状态)（既有分类已覆盖，
      ProviderErrorPayload.read 顶层 code/message 已验证可达）

foundation 接线（R2 三点）：
  facts.py：failure_facts() 读异常的 aixcoding_gateway_failure 属性（duck-read 全吞错）
            → FailureFacts{status_code=统一码, err_code, trace_id}
  → bindings.py:703 既有调用点自动带上（零改动）
ACP 接线（R2 第三点）：
  acp/errors.py failure_fields()：透出 httpStatus/providerCode/requestId
            （字段名 = 桌面 §3.0 wire contract 既有字段；acpRequestErrorDetails 已读取）
  → server.py turn_failed 既有组装点自动带上（零改动）

桌面端：零改动。httpStatus 403→auth.required、429→model.rate_limited、401/402 现有映射；
  其余落 prompt.turn_failed 桶；providerCode/engineMessage 透传 details.acpError（白名单已验证）。
```

定制模块落位（R9，service 档——依赖 foundation.errors + openai 异常形状，零宿主向上挂接）：

```
src/chrys/service/aixcoding/gateway_status/
  __init__.py      # 导出 translate_gateway_failure / GatewayFailure
  codes.py         # errCode→(统一码, ErrorKind, retryable) 映射表 + 网关错误常量
  carrier.py       # GatewayFailure 数据类（status/err_code/trace_id）
  translate.py     # 识别网关错误体 → 翻译 ProviderResponseError + 挂载体属性 + detail 日志
```

`llm_queue/queue_frames.py`（model-queue-client 批次模块）的 except 分支扩展：先问  
`translate_gateway_failure(exc)`（识别网关错误帧——含统一 stream_error 帧与排队帧），  
命中即翻译上抛；未命中保持既有逻辑（QUEUE_FULL 透传重试、terminal 翻译、其余 re-raise）。  
模块 docstring 的职责说明同步放宽（"gateway queue frames" → "gateway queue frames and failures"）。

映射表（codes.py，依据网关团队统一状态码规范原文——线下提供，不入库；详见 requirements 输入节）：

| errCode                                                                                                                           | 统一码     | kind             | retryable                                    | 备注                        |
| --------------------------------------------------------------------------------------------------------------------------------- | ------- | ---------------- | -------------------------------------------- | ------------------------- |
| QUEUE_FULL                                                                                                                        | 429     | rate_limited     | True                                         | 保持既有重试通道                  |
| QUEUE_TIMEOUT                                                                                                                     | 408     | request_rejected | False                                        | 既有终态保持（kind 由 UNKNOWN 收敛） |
| QUEUE_DUPLICATE                                                                                                                   | 409     | request_rejected | False                                        | 新增适配                      |
| QUEUE_CANCELLED                                                                                                                   | 409/418 | request_rejected | False                                        | 既有终态保持                    |
| INVALID_MODEL                                                                                                                     | 404     | request_rejected | False                                        |                           |
| MODEL_PERMISSION_DENIED                                                                                                           | 403     | auth_failed      | False                                        |                           |
| MODEL_TIME_WINDOW_VIOLATION                                                                                                       | 403     | auth_failed      | False                                        |                           |
| UPSTREAM_TIMEOUT / UPSTREAM_STREAM_TIMEOUT / UPSTREAM_GATEWAY_TIMEOUT / STREAM_GATEWAY_TIMEOUT / EMITTER_TIMEOUT / MODEL_TIME_OUT | 408     | request_rejected | True                                         | 网关声明的超时，可重试               |
| UPSTREAM_ERROR / UPSTREAM_STREAM_ERROR / UPSTREAM_NON_2XX / UPSTREAM_GATEWAY_ERROR / STREAM_DATA_ERROR                            | 502     | server_error     | True                                         |                           |
| CLIENT_STOP                                                                                                                       | 418     | request_rejected | False                                        | 用户主动停止                    |
| NETWORK_ERROR                                                                                                                     | 499     | connection_lost  | False                                        | 客户端断开                     |
| 未知 errCode                                                                                                                        | 数值码     | status_kind(数值码) | 按 kind 是否终态（复用 in_band_failure_retryable 语义） | 向前兼容 §三 建议码               |

## 备选方案对比

| 方案                                                                | 优点                                                  | 缺点                                                                | 升级冲突面（文件数×行数×耦合度，R1）                  | 结论                                             |
| ----------------------------------------------------------------- | --------------------------------------------------- | ----------------------------------------------------------------- | ------------------------------------- | ---------------------------------------------- |
| A（推荐）：定制层翻译 + foundation/ACP 三点最小接线                               | 业务逻辑全外置；字段名对齐桌面既有读取，桌面零改动；数值码/errCode/traceId 结构化可达 | 上游 3 处小改需 R2 与升级跟随                                                | 3 文件 × 各约 6–10 行 × 低耦合（字段载体与透出，无逻辑改写） | 采纳                                             |
| B：全定制零上游（异常文本编码"【502】中文（ERR_CODE）"+ 桌面 sniff 正则）                  | 零上游改动                                               | 脆弱（依赖文本格式正则）、丢结构化、桌面已声明的契约字段闲置；"正确展示"靠格式约定                        | 0                                     | 否决：桌面 §3.0 契约存在而不用是倒退；sniff 正则不可承载 errCode 白名单 |
| C：上游分类器收编（errCode 进 `_IN_BAND_CODE_KINDS` + ProviderSignal 扩展数值码） | 分类语义上游一等公民                                          | 接触面大（provider.py/classify.py 逻辑改写，非接线）；数值码/traceId 仍需另找载体；每次升级高冲突 | ≥3 文件 × 数十行 × 高耦合（分类器核心路径）            | 否决：违反 R1"业务逻辑外置、上游只留接线"                        |
| D：wire 层 SSE 改写（llm_call_interception 策略把错误帧改写为其他形态）              | 完全不经过分类器                                            | 需字节层解析/改写 SSE；把"错误帧"改写成"另一形态"语义绕、易引入协议 bug；拦截策略当前无注册方             | 0 上游但复杂度最高                            | 否决：语义不清，风险大于收益                                 |

## 上游改动清单（R2）

| 文件                                        | 改什么                                                                                                                                                      | 预估行数 | 标记注释位置    |
| ----------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- | ---- | --------- |
| `src/chrys/foundation/models/failures.py` | `FailureFacts` 增加可选字段 `err_code: str \| None = None`、`trace_id: str \| None = None`；`status_code` docstring 语义扩展一句（含网关声明的统一状态码——带内场景）                    | +6   | 字段定义块 1 处 |
| `src/chrys/foundation/errors/facts.py`    | `failure_facts()` 构建前 duck-read 异常的 `aixcoding_gateway_failure` 属性（`getattr` + 形状校验 + 全吞错），命中则填 `status_code`（统一码）与两个新字段                                 | +8   | 读取块 1 处   |
| `src/chrys/app/acp/errors.py`             | `failure_fields()` 透出 `httpStatus`（数值统一码，取 `status_code`）、`providerCode`（`err_code`）、`requestId`（`trace_id`）；缺失字段不发（对齐桌面 `acpRequestErrorDetails` 的可选读取） | +10  | 字段组装处 1 处 |
| `tests/architecture/trajectory_wait_manifest.json` | 生成物刷新（2026-11-30 增补）：guard 网关分支新增 `await _notify` 使 wait 清单重开（3 条行号漂移 + 1 条新增），按 AGENTS.md"随变更刷新生成物"义务再生成；新增条目沿用既有 `_notify` 委托条目的 unresolved 规则，逐条复核后确认无既有规则需回填 | 再生成 | 无（生成物，无标记） |

**R1 自查（必答）**：业务逻辑（识别/映射/翻译/日志）已全部外置到定制模块 `gateway_status/` 与  
`llm_queue/` 扩展；上游三点均为"字段载体 + 透出"最小接线。三点无法再集中：`FailureFacts` 由  
`failure_facts()` 唯一构建（facts.py 是唯一可填充点，字段须在 failures.py 定义），ACP data 由  
`failure_fields()` 唯一组装（acp/errors.py 是唯一透出点）——跟随上游数据流结构分散接线，  
符合 R1 边界条款（上游扩展点本身分散时，跟随其结构分散优于强行集中）。

## 对上游隐式行为的假设

1. **OpenAI SDK 错误帧抛出形态**：`AsyncStream.__stream__` 对任何含 `error` 键的 SSE data 帧  
   抛裸 `APIError(message=error.message, body=data["error"])`（已读 `.venv` 内 openai `_streaming.py`  
   逐一验证）。→ 我方 guard 在 except 分支读 `exc.body` 识别网关错误。失效表现：帧被当普通 chunk  
   解析，guard 识别不到，流以"空响应/正常结束"假成功——行为锚定测试用真实 SDK 解析合成 SSE 流钉死，  
   不 mock `AsyncStream`。
2. **FailureFacts 单点构建 + 原样流转**：`failure_facts()` 是 FailureFacts 唯一构建者（docstring 明示）；  
   turn 级模型失败在 `bindings.py:703` 以 `facts=failure_facts(e)` 构建 Error 事件，facts 原样到达  
   `server.py → turn_failed → failure_fields`。失效表现：网关字段半路丢失，桌面 httpStatus 缺失——  
   以 facts/acp 两层的行为锚定测试钉死。
3. **桌面字段读取契约**：桌面 `acpRequestErrorDetails` 从 data 顶层读 `httpStatus`（int 100–599）、  
   `providerCode`（`^[A-Za-z0-9._:-]{1,64}$` 白名单）、`message`（redact ≤512）、`requestId`（≤128），  
   未知 engineCode/httpStatus 组合落 `prompt.rejected`/`prompt.turn_failed` 桶不报错（已读  
   `errors.ts` 验证；网关 errCode 全部通过白名单）。失效表现：桌面忽略新字段落默认桶——降级可接受，  
   不破坏桌面。
4. **非流式 JsonResult 顶层读取**：`ProviderErrorPayload.read` 对无 `error` 键的 Mapping 读顶层  
   `code`/`message`（已验证）。失效表现：非流式中文文案缺失——测试钉死。
5. **既有 QUEUE_FULL/terminal 行为**：guard 既有分支（QUEUE_FULL 透传给 wire 重试、terminal 翻译  
   retryable=False）保持语义不变，仅 kind 由 UNKNOWN 收敛为映射表值——既有定制测试回归钉死。

## 定制点登记预告

| id                                              | 落点                                      | marker 锚                                                        | 预期计数 | anchor         | risk | removal_condition                                                  |
| ----------------------------------------------- | --------------------------------------- | --------------------------------------------------------------- | ---- | -------------- | ---- | ------------------------------------------------------------------ |
| llm-status-code-adaptation:failure-facts-fields | src/chrys/foundation/models/failures.py | AIxCoding gateway status: unified-code fields on FailureFacts | 1    | FailureFacts   | 低    | 〔上游等价能力〕上游 FailureFacts 原生承载网关统一状态码/errCode/traceId 时              |
| llm-status-code-adaptation:facts-gateway-fields | src/chrys/foundation/errors/facts.py    | AIxCoding gateway status: read gateway carrier from exception | 1    | failure_facts  | 中    | 〔上游等价能力〕分类器原生从异常读取网关结构化失败信息时                                       |
| llm-status-code-adaptation:acp-failure-fields   | src/chrys/app/acp/errors.py             | AIxCoding gateway status: emit desktop contract fields        | 1    | failure_fields | 中    | 〔上游等价能力〕上游 failure_fields 原生透出 httpStatus/providerCode/requestId 时 |
| llm-status-code-adaptation:tui-drop-retry-note-handler   | src/chrys/app/tui/screens/main/event_handlers.py   | AIxCoding llm-status-code-adaptation: a queue frame ends the retry   | 1    | on_queue_status | 低   | 〔上游等价能力〕上游在排队状态到达时自行撤重试提示时 |
| llm-status-code-adaptation:tui-drop-retry-note-ports     | src/chrys/app/tui/screens/main/ports.py            | AIxCoding llm-status-code-adaptation: the retried attempt queued again | 1    | show_retry_attempt | 低   | 〔上游等价能力〕上游视图协议原生提供撤重试提示的方法时 |
| llm-status-code-adaptation:tui-drop-retry-note-presenter | src/chrys/app/tui/screens/main/main_screen_presenter.py | AIxCoding llm-status-code-adaptation: the retried attempt queued again | 1    | show_retry_attempt | 低   | 〔上游等价能力〕同上 |
| llm-status-code-adaptation:tui-drop-retry-note-view      | src/chrys/app/tui/screens/main/view_adapter.py     | AIxCoding llm-status-code-adaptation: the retried attempt queued again | 1    | show_queue_status | 低   | 〔上游等价能力〕同上 |
| llm-status-code-adaptation:tui-drop-retry-note-panel     | src/chrys/app/tui/widgets/chat/panel.py            | AIxCoding llm-status-code-adaptation: retry notice yields to the queue note | 1    | _remove_trailing_status | 低   | 〔上游等价能力〕上游 ChatPanel 原生提供撤重试卡片的方法时 |

**增补（2026-12-01，v1.8：RUNNING 放行帧 + 排队帧原样透传 + 重试排上队取消重试展示）**：  
上表后 5 行为 v1.8 新增——重试卡片让位给排队横幅需要 TUI 端到端链路（纯增量、随  
`drop_retry_note` 新方法成组出现、成组删除）。v1.8 首次触上游文件（即此 5 点）。  
`queue_frames.py` 的 RUNNING 帧识别与 `queue_notify.py` 的原样透传均为纯定制模块内扩展  
（无上游 marker，同上不落登记表）；`codes.py` 仅改既有行的注释与布尔值，无新锚。

**行为锚定测试**（§5 义务，禁止 mock 锚点本身）：

- 真实 openai `AsyncStream` 解析合成 SSE 字节流（含 `event:stream_error` 帧）→ 断言抛裸 APIError  
  且 `body` 形状可被 `translate_gateway_failure` 识别（钉假设 1）。
- 真实 `failure_facts()` 对挂载 `aixcoding_gateway_failure` 的 ProviderResponseError → 断言新字段  
  （钉假设 2 前半）。
- 真实 `failure_fields()` 对含网关字段的 FailureFacts → 断言 `httpStatus`/`providerCode`/`requestId`  
  透出、缺失字段不发（钉假设 2 后半 + 桌面契约）。
- 真实 `ProviderErrorPayload.read` 对 JsonResult 契约 B 体 → 断言顶层中文 message 可达（钉假设 4）。

## 风险与最坏情况

- **最坏情况**：上游升级改 `FailureFacts`/`failure_fields` 形态或 SDK 改错误帧抛出行为 →  
  定制测试红（行为锚定即为此设计），升级时按 UPGRADE-RUNBOOK 核对三个 anchor。数据风险为零  
  （只读错误路径增强，不触主流程成功路径；R9 降级原则：translate 全吞错，识别失败保持既有行为）。
- **对外契约风险**：`httpStatus`/`providerCode`/`requestId` 一经桌面团队对接即冻结——已按 ADR  
  `llm-status-code-adaptation--gateway-status-wire-contract` 立档，变更须新 ADR + 桌面团队确认。
- **回滚**：revert 本分支提交即可——定制模块整体删除 + 上游三点还原（三点均为纯增量字段，  
  还原无残留）；无数据迁移、无配置变更。

## ADR 判定

- ① 有被认真考虑但否决的备选方案：是（B/C/D 对比表）。
- ② 撤销代价高：是——ACP wire 新字段是对外契约（桌面团队按此对接）。
- ③ 约束未来工作模式，后来者会问"为什么这么做"：是——为何统一码复用 `FailureFacts.status_code`  
  而非新增字段、为何字段名用桌面词汇表。
- ④ 依赖上游非公开接口或行为：是——FailureFacts 单点构建约定、Error.facts 流转路径（均已在  
  "对上游隐式行为的假设"钉死并登记 anchor）。

→ 出 1 个 ADR：`standards/adr/llm-status-code-adaptation--gateway-status-wire-contract.md`  
（随本 design 一并呈签）。

## 增补（2026-11-30，签认后口头批准）：带外 HTTP 错误观察

**背景**：PR #157 CI 修复后，责任人复核时确认：流式路径的解析/透传/日志全部就位，但带外
HTTP 错误（网关直接 4xx/5xx 应答，含非流式 JsonResult 契约 B）没有网关专属日志——只有既有
失败主卷记录。责任人口头批准方案 A（原话："就按 A 来，先补带外 HTTP 错误日志，错误日志也
要记录到文件"）：纯定制、零上游、不改任何行为。

**设计**：`gateway_status/outband.py` 的 `OutbandGatewayObserver`——注册为
`llm_call_interception` 的 HTTP policy（进程单槽，今日之前无任何使用者）：

- `before_response_body`：仅对 ≥400 的响应解析 body；识别契约 B（`success` 严格为 False +
  数值 code 在 HTTP 区间）或契约 A（`error.code` ∈ 已知 errCode 家族）→ 记
  `aixcoding.detail.gateway_status` warning（status/errCode/traceId/message/provider/model/
  attempt，message ≤500 对齐流式）。契约 B 无 errCode/traceId（服务端不透传，规范 §4.0），
  相应槽位如实记 None。
- `before_sse_event`：显式空实现——带内流式错误已由 guard 翻译器记录，且缺失该阶段会让框架
  对每条 SSE 流记 handler-mismatch passthrough 噪音。
- `before_request`/`before_response`：显式空实现——`HttpPolicy` Protocol 类型层要求全阶段
  （ty 门禁），空 no-op 也明确表达"观察到、不动手"。
- 所有回调恒返回 None、自身异常吞进 detail debug（R9 降级可查）：观察绝不改变模型调用。
- 压缩响应框架跳过 body 观察，其 passthrough 记录（`unsupported_content_encoding`）即留痕。

**接线**：`app/aixcoding/startup/tasks.py` 新任务 `_install_gateway_outband_observer`
（幂等；`_TASKS` 追加，唯一调用方 `chrys.app.cli.app:main` 覆盖 TUI 与 ACP 全部表面；
任务失败由启动容器逐任务兜住）。`llm_call_interception/__init__.py` 补 `get_http_policy`
配对导出（定制文件，非上游）。

**范围不变式**：结构化透传维持本设计已追认的收缩（仅流式网关失败带
httpStatus/providerCode/requestId）；观察者只补日志留痕，不透传、不翻译、不拦截。
**R2**：零上游文件改动，无增补。**定制点登记**：无新上游 marker；
`gen_customizations.py --strict` 复核 0 warning。
