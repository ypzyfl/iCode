# 设计：LLM 网关统一状态码适配（B端 TUI + ACP 传递）

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-02
- 确认意见：追认 v1.8（RUNNING 放行帧、排队帧原样透传、重试卡片让位）及登记表后 5 个 TUI 上游点；裁决见文末 B 节（未知 408 保守不重试、terminal_queue_rejection 保留、reference 追认入库、同键以网关为准不变）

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

映射表（codes.py，依据网关团队统一状态码规范原文——线下提供；2026-12-02 责任人追认入库，见 `reference/llm-telemetry-status.md`；详见 requirements 输入节）：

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
| 未知 errCode                                                                                                                        | 数值码     | status_kind(数值码) | 按 kind 是否终态（复用 in_band_failure_retryable 语义）；**未知 408 落 request_rejected，保守不重试**（2026-12-02 裁决，见文末 B） | 向前兼容 §三 建议码               |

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
方案要素（备选对比 / 对上游隐式行为的假设 / ADR 判定）、责任人裁决与 2026-12-02 评审整改见文末「增补（v1.8 + 评审整改）」节。  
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

## 增补（v1.8 + 评审整改；2026-12-01 实施，2026-12-02 补全方案要素与裁决记录）

> 本节连同「定制点登记预告」表后 5 行（v1.8 新增的 5 个 TUI 上游点，属 R2 清单扩面）一并呈签。
> v1.8 的三项裁决原记录在 `../model-queue-progress/模型排队桌面端透传说明.md`（"v1.8（2026-12-01，责任人裁决）"）；
> 本节把它们补全为方案要素（备选对比 / 对上游隐式行为的假设 / ADR 判定），并记录 2026-12-02 独立评审后的责任人裁决。
> 实施提交：`f8ac5cf8`（实现）、`fdbbc824`（登记表补 5 锚点、等待清单刷新），经 `164a6c76` 并入当前分支。

### A. v1.8 方案

**背景**：线上出现 `'choices' is NoneType` 流失败。网关在数据帧之前先发一个显式放行帧
（`event:queue_status`，`data:{"status":"RUNNING"}`：`choices` 为 null，无 `id` / `usage`，无位置字段）。
此前的 guard 只认带位置字段的帧，放行帧被当成数据块下传，流以 invalid response 失败。

**A1 放行帧识别与放行通知时机**

| 方案 | 优点 | 缺点 | 结论 |
|---|---|---|---|
| A：只吸收放行帧、不发通知，放行信号仍是首个数据帧（v1.7 语义） | 通知时机不变 | 横幅要等到首个 token 才消失 | 否决 |
| B：放行帧到达即发 `RELEASED_POSITION` 通知 | 横幅在放行帧消失，早于首 token；与桌面端 v1.8 口径一致 | 通知先于数据到达；无放行帧的网关退回"首个数据帧到达时发" | 采纳（责任人裁决） |

实现（纯定制，`llm_queue/queue_frames.py`）：`queue_position` 严格识别该帧形状；形状变了不会被静默吞掉——
不被识别的帧按数据块处理，流以 invalid response 显式失败。`guard_queue_frames` 吸收后立即通知，`released`
标志保证只通知一次。

**A2 排队帧原样透传**（`app/aixcoding/acp/queue_notify.py`，纯定制）

| 方案 | 优点 | 缺点 | 结论 |
|---|---|---|---|
| 维持 v1.7：`status` 为 iCode 归一后的中文三态（排队中 / 放行 / 拒绝），拒绝帧改写为 iCode 造的字段 | 与当时的外发规范一致 | 桌面拿不到网关原词（`QUEUED` / `RUNNING`）和拒绝帧的原始字段（`code` / `message` / `traceId`）；iCode 成为排队文案的唯一口径，网关加字段就得跟着改 | 否决 |
| 网关帧体原样 spread | 桌面按服务端原词自行渲染；网关加字段 iCode 不用改；拒绝帧错误体完整到达 | 推翻 v1.7 中文枚举契约，外发《模型排队通知协议规范》需另行升版 | 采纳（责任人裁决） |

载荷 = iCode 路由键（`sessionId` 恒有；`requestId` 仅在 tracker 武装时有）+ 网关帧体。
**同键以网关为准**：网关字段在后 spread，路由键只在网关没有发送时补位。这是 v1.8 的既定标准
（透传说明 §3.0），责任人 2026-12-02 重申不变。无帧体的事件（tracker 造的放行、旧生产方）保留
`QUEUED` / `RUNNING` / errCode 兜底形状；拒绝帧保证统一相位键 `status` 存在（网关体自带时以网关为准，
缺失时以 errCode 兜底）。

**A3 重试排上队后撤尾部重试卡片**（5 个 TUI 上游点，登记表后 5 行）

| 方案 | 优点 | 缺点 | 结论 |
|---|---|---|---|
| 不处理：重试卡片与排队横幅并存 | 零上游 | 状态栏显示重试倒计时，而请求其实已排上队；卡片与横幅表达两个互相矛盾的事实 | 否决 |
| 排队帧到达时撤尾部 `RetryMessage`，改显排队横幅 | 界面只表达"在排队"一个事实；与桌面端约定一致（透传说明 §3.1） | 新增 TUI 接线 5 点，成组出现、成组删除 | 采纳 |

R1 自查：判定与移除逻辑只在 `ChatPanel.drop_retry_note`（只撤尾部 `RetryMessage`，不动其他状态卡）；
其余 4 点是协议声明与逐层转发，不改上游既有逻辑流。显式小 diff 优于静默 patch（R1），所以这 5 点落上游
文件，不从定制包给上游类打补丁。

**对上游隐式行为的假设（v1.8）**

1. 尾部的定义由 `_find_trailing_status()` 给出（越过上下文提示与中途重试卡）。撤卡与"尾部是谁"共用这一个
   函数；上游改定义时本链路跟着变，由行为锚定测试覆盖。
2. `RetryMessage` 是本链路唯一撤的卡。`ErrorMessage` / `InterruptedMessage` 归 `_remove_trailing_status` 管，
   并带 `continue_stopped_turn` 副作用；两类卡互斥，本链路不触发它。
3. 时序：kernel 先挂重试卡再等退避，然后才发下一次请求（`on_retry` 先于 `sleep(delay)`）；卡片倒计时结束后
   留在 transcript。所以排队帧到达时重试卡还在尾部。
4. 放行帧在回合已结束后仍会被应用，所以撤卡对放行帧也执行（handler 注释 "(or was released)"）。
5. `RetryMessage` 的定时器在 `on_unmount` 清理，撤卡不泄漏定时器。

### B. 责任人裁决记录（2026-12-02，针对独立评审）

| 项 | 裁决 | 落点 |
|---|---|---|
| F1 未知 errCode 的兜底 | 维持 `status_kind(数值码)` + `_FINAL_KINDS`。**未知 errCode 遇 408 保守不重试**：408 既可能是网关侧超时（已知 6 个超时码可重试），也可能是排队超时这类终态（`QUEUE_TIMEOUT` 不可重试），未知码无法区分，取不自动重试、交用户判断 | 映射表末行；测试锁定 |
| S1 `terminal_queue_rejection` | 保留为防御性回退，不删（与 self-review 结论一致）。对 SDK 抛出的异常 translate 先命中，该分支只在异常带终态 `code` 而无 dict body 时可达 | 本节；self-review.md |
| S2 `reference/` 入库 | 追认入库：`reference/llm-telemetry-status.md`（749 行）已随 `f8ac5cf8` 入库，敏感扫描（IP / 域名 / 密钥）未命中，仓库公开 | 本文件、requirements、plan、desktop-integration 中"不入库"的表述同步更正 |
| F2 网关帧体同键覆盖路由键 | **不改**。同键以网关为准是 v1.8 既定标准（见 A2），评审建议的"路由键恒胜出"否决。现行规范 §4.2.5 的帧只含 `position` / `queueSize`，路由键不会被覆盖 | 本节；self-review.md |
| P2 独立评审 | v1.8 增量由另一独立 AI 评审，记录追加 self-review.md | self-review.md |

### C. 评审整改清单（2026-12-02；均在 `aixcoding/` 内，无新增上游文件）

| 项 | 改动 | 落点 |
|---|---|---|
| F5 `drop_retry_note` 零行为测试 | 补三层测试：`ChatPanel` 级（只撤尾部 `RetryMessage`，其他状态卡不动）、handler 级（先撤卡再显示排队，放行帧同样撤）、全链路（真实 `ChrysApp` + `MainScreen`，重试卡换成排队横幅且状态栏清空） | `aixcoding/tests/`（新文件） |
| F2 | 不改代码。补一条契约锁定测试：网关帧体自带 `sessionId` / `requestId` 时以网关为准 | `aixcoding/tests/acp/test_queue_notify.py` |
| F1 | 未知 errCode + 408 的锁定测试 | `aixcoding/tests/llm/test_gateway_status.py` |
| S2 | 更正"不入库 / 未随本仓库分发"的表述 | `gateway_status/codes.py` 模块 docstring 一句；`desktop-integration.md` §3 注 |
| S3 | 明示桌面端不读 `data.retryable`，可重试性由落桶的 registry 默认值决定；更正 §7.3 的归因 | `desktop-integration.md` |
| P3 | 补 v1.8 与本次整改的验证证据、覆盖矩阵，更正两个测试名 | `verification.md`、`test-plan.md` |
| — | 实施说明补一节 | `implementation-notes.md` |

**行为锚定测试（v1.8 与整改）**

- 放行帧、帧体原样透传：`test_model_queue_frames.py` 与 `test_queue_notify.py` 既有用例（真实 SDK 解析 SSE）。
- 未知 408：真实 `translate_gateway_failure` → `classify_error`，断言 kind 为 `request_rejected` 且不可重试。
- `drop_retry_note`：`ChatPanel` 级与全链路测试都调用真实的 `ChatPanel.drop_retry_note`、
  `MainScreenViewAdapter.drop_retry_note` 与 `MainScreenPresenter.drop_retry_note`，不 mock 锚点本身。

### D. 风险与回滚

- 同键以网关为准：若网关日后在帧体里发 `sessionId` / `requestId`，到达桌面的就是网关的值。这是既定标准，
  不是遗漏；规范变更时按 ADR 流程重估。
- 未知 408 不重试：网关未来新增的 408 超时类 errCode 在映射表补行之前不会被自动重试。补救是在 `codes.py`
  加一行（纯定制）。
- 回滚：revert 对应提交即可，无数据迁移、无配置变更。

### E. ADR 判定（v1.8 增量）

- ① 有被否决的备选：是（A1 的 A / B；A2 的中文三态；A3 的不处理）。
- ② 撤销代价高：A2 是——`_queue_status` 载荷词汇是对桌面端的契约，回退需两端同步。A1 / A3 否。
- ③ 约束未来工作模式：A2 是——后来者会问为什么 v1.7 刚定的中文三态六天后废止。
- ④ 依赖上游非公开行为：是，已在上文假设节逐条列出，锚点见登记表。

→ A2 按判定应出 ADR。**责任人裁决不出**（2026-12-02）：v1.8 的决策、"同键以网关为准"及其否决备选
已由本节 A、B 两节与《模型排队桌面端透传说明.md》承载，不另立决策记录。
