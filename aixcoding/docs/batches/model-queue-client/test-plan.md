# 测试计划：客户端对接模型并发排队（model-queue-client）

> 活文档（AI 维护，不签认）。实现前起草，实现中按需增补。

## 测试策略

- 定制测试落 `aixcoding/tests/llm/`，独立收集（`aixcoding/tests` 不在上游默认收集范围）。
- 帧过滤与续活：用本地假 SSE 服务（stdlib `http.server` + 线程，可按帧间 sleep）驱动真实 `ChatCompletionsClient`，不 mock SDK 解析层——mock 会掩盖 SDK 语义变化，而本定制的风险主要在 SDK 语义上。
- 重试判定：一律走**生产入口** `chrys.foundation.errors.is_retryable`（classify 版，`attempts.py:20` 同源），不走 `_legacy.is_retryable`，否则将来被 verdict / FINAL-veto 分支短路时测试不会红。
- 转译路径用真实 `openai.APIError` 构造（`message` 位置参数 + `body` 关键字，`code` 由 body 派生），保证与 SDK 实抛形态一致；不手写仿造异常类。
- 回归护栏：非排队异常必须保持原分类，防止判据过宽。

## 覆盖矩阵

| 验收标准 | 测试用例 | 层次 |
|---|---|---|
| 含 `queue_status` 的流不失败 | 假 SSE：`queue_status` → 正常 chunk → `[DONE]`；断言收到完整回复且无异常 | 端到端（真 SDK + 假服务） |
| `queue_status` 不产出 update | 同上，断言 update 只含正文，usage 正常上报 | 端到端 |
| 判据不过宽 | `choices=None` 且无 `position/queueSize` 的帧 → 仍抛 `ChatClientInvalidResponseException` | 端到端 |
| `QUEUE_TIMEOUT` 非重试 | guard 转译后 `is_retryable(translated) is False`；同时断言根因 `APIError` 在 `__cause__` 上 | 单元 |
| `QUEUE_CANCELLED` 非重试 | 同上 `QUEUE_CANCELLED` | 单元 |
| `QUEUE_FULL` 仍可重试 | 原样上抛裸 `APIError` → `is_retryable(...) is True` | 单元 |
| 心跳续活 stall 看门狗 | 在 `wire_progress_scope` 内消费两帧 `queue_status`，断言上报 2 次 | 单元（调用点锚定）；**局限**：scope 传播由上游 `_watchdog_await` 保证，定制测试不覆盖"生产 watchdog 确实包裹 chunk 拉取" |
| 非 QUEUE 错误不变 | `UPSTREAM_TIMEOUT` code、`APIStatusError(429)`、连接错误各自保持原判定；其中裸 `APIError(code='UPSTREAM_TIMEOUT')` 另跑**经 guard 包装迭代器**的变体，断言原样上抛且分类不变（触达 guard 的 except 放行分支） | 单元 + guard 层 |
| 定制缺失回退 | monkeypatch 定制 import 抛出 → 流式照旧；**必须断言内层异常是 `ChatClientInvalidResponseException`**（回退走了原 invalid-event 路径），而不是只断言 `ChatClientException`——否则删掉 try/except 也绿（自审 F2 破坏实验已证） | 单元 |

## 异常与降级路径

- 定制包导入失败：上游 try/except 全吞错，回退原迭代器；日志 debug 级，不打断请求。
- `queue_status` 形状漂移：不识别 → 走原 `raise_invalid_stream_event`（fail-loud），用例锚定该退化行为。
- 转译不命中（`body`/`code` 形态变化）：退回可重试，用例锚定"裸 APIError 仍可重试"，避免静默变成不可用。
- `exc.code` 取值安全：定制包内对 code 做 `str` 类型判定，`body` 为 `str`/`None`/嵌套 dict 时不崩且不改判（负例覆盖）。

## 上游接触面回归

- 队列事件不得影响 `_read_after_ending` 的 usage 收集：用例中 `[DONE]` 前带 usage chunk，断言 usage 正常上报。
- 帧过滤与转译两条判定链回归：`is_retryable` 对普通 429 / 500 / 连接错误的结果与改造前一致（用同一批输入对比 `_legacy.is_transient` 结论）。

## 变更单 v1.1 追加覆盖：排队中主动取消（2026-11-19）

| 验收标准 | 测试用例 | 层次 |
|---|---|---|
| 流式请求带尝试头 | 假 SSE 服务记录首帧前的请求，断言 `Chrys-Request-Attempt-Id` 头存在、长度固定、两次请求不同，请求体**不带** `request_id`（v1.3 口径） | 端到端（真 SDK + 假服务） |
| 排队中中断发 cancel | 假服务持续推 `queue_status`；消费 2 帧后 `aclose()` 流 → 断言收到 cancel，`model`/`request_id`（取尝试头值）/`token` 与主请求一致，cancel 客户端构造继承 verify/代理旁路（v1.6） | 端到端 |
| 已放行后中断不发 cancel | 假服务推 `queue_status` → 数据帧；收到首帧后再 `aclose()` → 断言 cancel 计数为 0 | 端到端 |
| 未排队中断不发 cancel | 假服务直接数据帧；`aclose()` → cancel 计数为 0 | 端到端 |
| cancel 失败不阻断 | 假服务对 cancel 返 500 / 连接重置 / 挂起超过 2s → 流关闭与异常语义不变，仅日志 | 端到端 + 单元 |
| `409`/`404` 静默 | 假服务返 `409 REQUEST_ALREADY_RUNNING`、`404 REQUEST_NOT_FOUND` → 不上抛、不重试 | 单元 + 端到端 |
| URL 推导 | 单测覆盖 `http://h:1/v1/`、`http://h:1/v1`、`http://h:1`、`http://h/aicoding/v1`、含路径 `http://h/aicoding/v1/` 五种形态 → 均为 `<root>/api/v3/chat/completions/cancel` | 单元 |
| ~~profile 已带 `request_id`~~ | v1.3 已撤销请求体 `request_id`：队列键改为逐尝试请求头，本行口径作废留档 | — |
| 定制缺失回退 | monkeypatch import 失败 → 请求体无 `request_id`、不发 cancel、流式照常 | 单元 |
| 非流式无影响 | 非流式请求 → 无排队帧、无 cancel、行为与 v1.0 一致（v1.2 曾给非流式 attach 请求体 id，v1.3 随口径撤销） | 端到端 |

### 异常与降级路径（增量）

- cancel 网络错误/超时：`logger.warning`，不改变流关闭结果，不阻塞后续请求。
- 取消态（`CancelledError`）下 `finally`：跳过 await 直接返回，避免拖慢中断；用例用 `task.cancel()` 驱动。
- `base_url` 无法推导（非 http(s)）：tracker 降级为"不追踪"，不发 cancel。
- `api_key` 为空：不发 cancel（服务端必然 401/403），只记日志。

## 变更单 v1.7 追加覆盖：排队帧按内容识别，排队状态进日志（2026-12-02）

落点：`aixcoding/tests/llm/test_model_queue_frames.py`。流式用例经 `httpx.MockTransport` 驱动生产
`ChatCompletionsClient`，SDK 的 SSE 分帧真实运行；排队状态经生产观察者回调（`WireCallObserver.on_queue_status`）采集。

| 验收标准 | 测试用例 | 层次 |
|---|---|---|
| 三种帧形状均被吸收 | `test_queue_frame_shapes_do_not_break_the_stream`（null / `[]` / 空 delta 三参数；回复与 usage 完整） | 端到端（真 SDK） |
| 按内容而非 `choices` 形状识别 | `test_queue_frame_is_recognised_by_what_it_carries`（null / 空数组 / 无 delta / 只有 role / 字段全空） | 单元 |
| 空的扩展字段不算内容 | `test_empty_extra_field_on_the_delta_does_not_hide_a_queue_frame`（真实 SDK 构造的 delta，`reasoning_content: ""`） | 端到端 |
| 推理内容算输出 | `test_reasoning_on_the_delta_keeps_the_frame_a_data_chunk` | 端到端 |
| 带输出的帧不吞 | `test_queue_fields_on_a_frame_with_output_do_not_make_it_a_queue_frame`（文本 + 工具调用 + `finish_reason`，均无 `id`） | 端到端 |
| `usage` / `id` 仍是排除项 | `test_usage_chunk_carrying_queue_fields_stays_a_usage_chunk`、`test_frame_carrying_an_id_is_not_a_queue_frame` | 端到端 |
| 不符合契约的帧有告警 | `test_unrecognised_queue_shape_is_reported`（带 `id` / 带文本两参数；原「`choices=[]` 即不识别」参数随判据撤销） | 单元 |
| 每帧落盘 | `test_every_queue_frame_is_kept_in_the_detail_file_at_info`（`aixcoding.detail` 通道 INFO 计数：首帧、两次心跳、放行） | 单元 |
| 位置变化才上模块 logger | `test_a_new_position_is_logged_and_a_repeated_one_stays_quiet`（INFO ×2，重复心跳 DEBUG ×1） | 单元 |
| 主卷可读 | `test_queue_transitions_reach_the_user_log`、`test_queue_refusal_reaches_the_user_log`（直接挂 handler 捕获 `aixcoding.llm_queue`，不依赖传播） | 单元 |
| 每个状态到 ACP | `test_every_reported_status_reaches_the_acp_client`（三参数：真实流 → 观察者回调 → `ChrysAcpServer._handle_turn_event` → `ext_notification` 载荷逐项断言） | 端到端（ACP 钩子；总线一跳由 `test_model_queue_progress.py` 既有用例覆盖） |

### 反向验证（2026-12-02）

把 `queue_position` 换回改前实现跑本文件：11 failed / 25 passed，红的恰是识别、日志与 ACP 三类新增用例。
帧形状两参数端到端用例（`[]` / 空 delta）在旧判据下仍绿——旧判据把这些帧当数据帧下传，上游解码器对空 `choices`
帧不产出 update，流本就不失败；它们守的是"不破坏流"，识别与否由其余用例守。

### 局限

- 旧版兼容（≤ v0.35.2 对带 `choices` 数组的帧不报错）是旧版代码的性质，本仓库无法对旧版跑自动化；
  结论来自 2026-12-02 在仓库外用 `git archive` 取出的 v0.31.0 / v0.35.2 源码实测（记录在 verification.md 该节）。
- ACP 用例止于服务端钩子发出的 `ext_notification` 调用；桌面端对载荷的处理是独立仓库，不在射程内。

## 变更单 v1.8 追加覆盖：ACP 原样透传（2026-12-02）

| 验收标准 | 测试用例 | 层次 |
|---|---|---|
| 真实帧原样到达桌面端 | `test_gateway_frame_body_reaches_the_desktop_verbatim`（真实 SDK 解析 `type/status/position/queueSize/choices:[]`，断言 ACP 载荷逐字段） | 端到端（真 SDK + ACP 钩子） |
| 放行帧识别且只通知一次 | `test_release_frame_does_not_break_the_stream_and_announces_once`、`test_release_frame_carries_the_gateway_body_to_the_desktop` | 端到端 |
| 拒绝帧体原样透传 | `test_rejection_body_reaches_the_desktop_verbatim` | 单元（载荷构造） |
| 三种位置帧形状的载荷 | `test_every_reported_status_reaches_the_acp_client`（三参数） | 端到端 |
| ACP 去重 / requestId / 新一轮重置 | `test_acp_*`（既有五例，期望改为网关原词） | 端到端（ACP 钩子） |

局限：`choices` 不在透传集合内（SDK 声明字段）；桌面端对未知键的容忍未验证（独立仓库）。
