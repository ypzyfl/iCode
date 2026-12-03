# 实施说明：LLM 网关统一状态码适配（修改内容 / 数据格式 / 日志 / 查看方法）

> 面向：iCode 团队与运维。日期：2026-11-30。
> 对应提交：`2c407a1f`（主交付，19 files +1312/−22）、`45b9f6ba`（CI 对账修复）、`5f400078`（带外观察增补，11 files +464/−18）。
> 批次文档：本目录 `requirements.md` / `design.md`（含 R2 清单与签认）/ `test-plan.md` / `verification.md` / `self-review.md`；ADR：`standards/adr/llm-status-code-adaptation--gateway-status-wire-contract.md`。

## 1. 本次改造做了什么（一句话）

C 端网关（LLM 代理）已统一错误状态码（同一错误数值码全局一致 + 字符串 errCode + 中文文案）。
iCode（B 端）本次改造：**识别**网关错误（流式错误帧 / 排队拒绝 / 带外 HTTP 4xx/5xx）→
**翻译**为引擎既有分类语义（kind/retryable/中文文案）→ **透传**统一码给桌面端（ACP 契约字段，
桌面零改动）→ **留痕**结构化日志（detail 文件通道）。

## 2. 修改清单（文件 / 行数 / 性质）

### 2.1 定制包（新增，全部在 aixcoding 定制区，零上游）

| 文件 | 行数 | 职责 |
|---|---|---|
| `src/chrys/service/aixcoding/gateway_status/codes.py` | 100 | **errCode 词汇表**：20 个网关 errCode → 统一码 / ErrorKind / 是否可重试（见 §3.3 表） |
| `src/chrys/service/aixcoding/gateway_status/carrier.py` | 48 | **载体**：`GatewayFailure`（status/err_code/trace_id）附加到异常上，供 facts 层 duck-typed 读取 |
| `src/chrys/service/aixcoding/gateway_status/translate.py` | 99 | **识别与翻译**：裸 `openai.APIError` 的 body → 网关指纹判定 → 查表翻译为 `ProviderResponseError`（中文文案 + 载体）+ detail 日志 |
| `src/chrys/service/aixcoding/gateway_status/outband.py` | 124 | **带外观察**：HTTP policy 观察者，识别带外 4xx/5xx 的网关 JSON（契约 B/A）记 detail 日志，恒不改行为 |
| `src/chrys/service/aixcoding/gateway_status/__init__.py` | 47 | 包导出 + `install_outband_observer()` 安装函数 |

### 2.2 定制扩展（既有定制文件内追加）

| 文件 | 改动 | 内容 |
|---|---|---|
| `src/chrys/service/aixcoding/llm_queue/queue_frames.py` | +57/−7 | guard except 分支：网关错误**先问 translate**，命中翻译上抛（QUEUE_FULL 保持可重试、QUEUE_TIMEOUT/CANCELLED 保持终态 + 前端通知）；未命中保持既有逻辑 |
| `src/chrys/app/aixcoding/startup/tasks.py` | +11 | 启动任务 `_install_gateway_outband_observer`（注册观察者） |
| `src/chrys/app/aixcoding/startup/__init__.py` | +4/−2 | `_TASKS` 清单追加该任务（唯一调用方 `chrys.app.cli.app:main`，TUI/ACP 全覆盖） |
| `src/chrys/service/aixcoding/llm_call_interception/__init__.py` | +4/−2 | `get_http_policy` 配对导出 |

### 2.3 上游文件（三点，R2 已批 + R3 `AIxCoding gateway status` 标记，纯增量字段）

| 文件 | 改动 | 内容 |
|---|---|---|
| `src/chrys/foundation/models/failures.py` | +12/−1 | `FailureFacts` 新增 `err_code` / `trace_id` 两个可选字段 |
| `src/chrys/foundation/errors/facts.py` | +21/−1 | `failure_facts()` 从异常 duck-read 网关载体，填充新字段（数值状态覆盖为网关统一码） |
| `src/chrys/app/acp/errors.py` | +18 | `failure_fields()` 透出桌面契约字段 `httpStatus` / `providerCode` / `requestId`（**仅网关来源**：`err_code` 非空门控） |

### 2.4 测试与文档

| 文件 | 行数 | 内容 |
|---|---|---|
| `aixcoding/tests/llm/test_gateway_status.py` | 492 | 21 个行为锚定测试（真实 SDK SSE 解析 / facts / failure_fields / 观察者全链路） |
| `aixcoding/tests/llm/test_model_queue_frames.py` | 28 | 3 用例更新到新契约（QUEUE_FULL 翻译后仍可重试等） |
| `aixcoding/tests/llm_call_interception/test_installer.py`、`aixcoding/tests/diagnostics/test_entry_wiring.py` | 38 | 启动接线守卫按新契约反转更新 |
| `tests/architecture/trajectory_wait_manifest.json` | +1 | 生成物刷新（guard 新增 await 节点） |
| `aixcoding/docs/.../llm-status-code-adaptation/` | 六件套 + 本文档 + `desktop-integration.md` | 批次文档 |

## 3. 服务端返回的数据格式（iCode 消费的契约）

### 3.1 契约 A —— `error` 对象（流式 SSE 帧内 / 带外排队拒绝）

流内错误结束帧（`event:stream_error`，HTTP 200）与排队被拒帧（`event:queue_rejected`）：

```json
{
  "event": "stream_error",
  "data": {
    "id": "chatcmpl-1", "object": "chat.completion.chunk",
    "choices": [{ "index": 0, "delta": {}, "finish_reason": "stop" }],
    "error": {
      "code": 502,
      "err_code": "STREAM_DATA_ERROR",
      "message": "上游流式响应异常",
      "detail": "upstream boom",
      "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
    }
  }
}
```

- `code`：数值统一状态码（排队被拒帧此字段为字符串 errCode，如 `"QUEUE_FULL"`）
- `err_code`：字符串 errCode（错误分类词汇，见 §3.3）
- `message`：**面向客户端的中文文案**（直达 TUI 展示与桌面 engineMessage）
- `traceId`：链路追踪 ID（可拿去网关侧对账日志；排队被拒帧携带，流式帧可能无）
- `detail`：网关侧内部详情（iCode 仅记录日志，不上桌面）

OpenAI SDK 会把任意含 `error` 键的 SSE 帧抛成裸 `openai.APIError`（`body = data["error"]`）——
iCode 的识别入口就是挂在异常上的这个 body。

### 3.2 契约 B —— `JsonResult`（非流式 / 带外 HTTP 错误体）

网关直接以 HTTP 4xx/5xx 应答时（非流式请求、SSE 建立前失败）：

```json
{
  "success": false,
  "code": 422,
  "message": "model 不能为空",
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

- HTTP 状态码与 `code` 数值一致（网关规范 §4.1）
- **注意：契约 B 不含 `errCode` 与 `traceId`**（网关设计如此，仅服务端内部落库/审计）——
  iCode 对这类错误的日志 errCode/traceId 槽位记 `None`
- 网关排队链路的非流式被拒，现状为契约 A + HTTP 429/408/409（统一改造后切契约 B）

### 3.3 errCode 词汇表（`codes.py` 映射表，20 项 = 入库事实源）

| errCode | 统一码 | ErrorKind | 可重试 | 场景 |
|---|---|---|---|---|
| `QUEUE_FULL` | 429 | rate_limited | ✅ | 排队队列满 |
| `QUEUE_TIMEOUT` | 408 | request_rejected | ❌ | 排队等待超时 |
| `QUEUE_DUPLICATE` | 409 | request_rejected | ❌ | 相同 request_id 请求已在处理 |
| `QUEUE_CANCELLED` | 409 | request_rejected | ❌ | 排队被取消 |
| `INVALID_MODEL` | 404 | request_rejected | ❌ | 模型未配置或不存在 |
| `MODEL_PERMISSION_DENIED` | 403 | auth_failed | ❌ | 无该模型访问权限 |
| `MODEL_TIME_WINDOW_VIOLATION` | 403 | auth_failed | ❌ | 不在该模型可用时段 |
| `UPSTREAM_NON_2XX` | 502 | server_error | ✅ | 上游非 2xx |
| `UPSTREAM_GATEWAY_ERROR` | 502 | server_error | ✅ | 上游网关错误 |
| `UPSTREAM_GATEWAY_TIMEOUT` | 408 | request_rejected | ✅ | 上游网关超时 |
| `UPSTREAM_TIMEOUT` | 408 | request_rejected | ✅ | 上游请求超时 |
| `UPSTREAM_ERROR` | 502 | server_error | ✅ | 上游调用失败 |
| `STREAM_GATEWAY_TIMEOUT` | 408 | request_rejected | ✅ | SSE 连接超时 |
| `STREAM_DATA_ERROR` | 502 | server_error | ✅ | 流式响应数据异常 |
| `UPSTREAM_STREAM_TIMEOUT` | 408 | request_rejected | ✅ | 上游流式超时 |
| `UPSTREAM_STREAM_ERROR` | 502 | server_error | ✅ | 上游流式失败 |
| `EMITTER_TIMEOUT` | 408 | request_rejected | ✅ | SSE 发送超时 |
| `MODEL_TIME_OUT` | 408 | request_rejected | ✅ | 模型推理超时 |
| `CLIENT_STOP` | 418 | request_rejected | ❌ | 客户端主动停止 |
| `NETWORK_ERROR` | 499 | connection_lost | ❌ | 客户端网络异常断开 |

未知 errCode（规范后续新增）：降级为数值统一码的粗分类（`status_kind`），终态 kind 不可重试——
不会消失进 unknown。

## 4. iCode 侧处理链路

```
网关错误
  ├─ 流式带内（error 帧）── SDK 抛裸 APIError(body=error)
  │     → guard（llm_queue/queue_frames.py）先问 translate_gateway_failure
  │        → 命中：查 codes.py 表 → ProviderResponseError(kind/retryable/中文文案) + 载体
  │          → failure_facts 读载体 → FailureFacts{status_code=统一码, err_code, trace_id}
  │            → failure_fields → ACP turn_failed data（桌面契约三字段）
  │        → 未命中（非网关）：保持既有分类
  ├─ 排队帧（queue_status/queue_rejected）── guard 吸收/翻译 + 前端通知
  └─ 带外 HTTP 4xx/5xx（含非流式 JsonResult）
        → OutbandGatewayObserver（startup 安装）识别契约 B/A → 仅记日志（不改行为）
        → SDK 抛 APIStatusError → 既有分类 → Turn error 日志（兜底）
```

## 5. 日志记录位置（三层）

所有日志文件在**同一目录**：`<平台配置目录>\aixcoding-logs\`
（Windows 实测：`C:\Users\<用户>\AppData\Roaming\chrys\aixcoding-logs\`；均 1MB × 3 轮转）。

### 5.1 detail 文件通道（结构化，网关错误的主记录点）

文件：`aixcoding.detail.log`（文件专用通道，不进 F6 面板、不进主卷；ADR-0017）

| logger 名 | 级别 | 触发 | 记录内容 | 代码位置 |
|---|---|---|---|---|
| `aixcoding.detail.gateway_status` | WARNING | 带内网关错误识别成功 | `网关统一状态码失败：status=%s errCode=%s traceId=%s message=%s` | `gateway_status/translate.py` |
| `aixcoding.detail.gateway_status` | WARNING | 带外网关 JSON（契约 B/A） | `网关带外错误：status=%s errCode=%s traceId=%s message=%s provider=%s model=%s attempt=%s` | `gateway_status/outband.py` |
| `aixcoding.detail.gateway_status` | DEBUG | 识别自身异常 | `网关错误识别失败，保持既有分类路径`（降级可查） | `translate.py` / `outband.py` |
| `aixcoding.detail.llm_queue` | INFO/WARNING | 排队帧、拒绝、退避、放行 | position/耗时/拒绝码等 | `llm_queue/queue_frames.py` |

实际样例（格式）：

```
2026-11-30 19:30:12,345 WARNING aixcoding.detail.gateway_status: 网关统一状态码失败：status=502 errCode=STREAM_DATA_ERROR traceId=3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c message=上游流式响应异常
2026-11-30 19:31:40,001 WARNING aixcoding.detail.gateway_status: 网关带外错误：status=422 errCode=None traceId=None message=model 不能为空 provider=csas-gateway model=chat-x attempt=atm-9f2c
```

### 5.2 主卷（兜底，任何错误形态必有一条）

文件：`aixcoding.log`

| logger | 级别 | 触发 | 内容 | 代码位置 |
|---|---|---|---|---|
| `chrys.foundation.retry`（根转发） | WARNING | 每次重试中间失败 | `Retrying in %ds (attempt %d/%d): <错误消息>` | `foundation/retry.py:248` |
| 引擎 runner | ERROR | turn 最终失败 | `Turn error: <错误消息>` + DEBUG traceback | `orchestration/engine/run/bindings.py:688,706` |
| `aixcoding.llm_queue` | INFO | 排队/拒绝/放行 | 与 detail 双写 | `queue_frames.py` |

`<错误消息>` 为异常文本，含服务端 `message` 原文（中文文案）与 OpenAI 形态的 `Error code: NNN`。

### 5.3 raw HTTP 日志（opt-in 排查利器）

文件：会话目录下 `llm_raw_http.jsonl`。开关：设置项 `log.raw_http_capture`（或环境变量
`CHRYS_DEBUG_LLM_RAW_HTTP_LOG=1`）。开启后记录**全部** HTTP 请求/响应原始体（未脱敏，
含 API key 与完整错误 body）——只在排查网关联调问题时临时开启。

## 6. iCode 侧查看方法

1. **看网关错误的结构化留痕**（首选）：

   ```bash
   grep "aixcoding.detail.gateway_status" "%APPDATA%\chrys\aixcoding-logs\aixcoding.detail.log"
   # 或按 errCode / traceId 检索
   grep "STREAM_DATA_ERROR" "%APPDATA%\chrys\aixcoding-logs\aixcoding.detail.log"
   grep "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c" "%APPDATA%\chrys\aixcoding-logs\aixcoding.detail.log"
   ```

2. **看某次失败的完整上下文**（错误消息、重试轨迹）：
   主卷 `aixcoding.log` 搜 `Turn error` / `Retrying in`；轮转备份为 `.log.1` `.log.2`。

3. **TUI 内看**：F6 日志面板（logs 屏）有 `aixcoding` tab（主卷实时流）。detail 通道
   **不进面板**（文件专用），必须看文件。

4. **联调网关时看原始报文**：开启 `CHRYS_DEBUG_LLM_RAW_HTTP_LOG=1`（或设置
   `log.raw_http_capture=true`）重启，查会话目录 `llm_raw_http.jsonl`。

5. **桌面侧看什么**：桌面端无需查 iCode 日志——iCode 已把统一码/errCode/traceId/中文文案
   放进 ACP 错误 `data`（见 `desktop-integration.md`），桌面 `details.acpError` 直接可查。

## 7. v1.8 追加（2026-12-01）：RUNNING 放行帧适配 + 排队帧原样透传 + 重试展示取消

责任人裁决（开场评估方案 B）落地，三项：

### 7.1 `{"status":"RUNNING"}` 放行帧

- 网关新契约：正文 chunk 前先发 `event: queue-status` 的 `{"status":"QUEUED","position":N,"queueSize":M}`
  帧序列，放行前发一帧 `{"status":"RUNNING"}`（无 position/queueSize）。旧识别只认
  position/queueSize（`_QUEUE_STATUS_FIELDS`），RUNNING 帧落不进契约 → 被 `guard_queue_frames`
  当数据帧放行 → `StreamState.updates_for` 报 `choices is NoneType`（线上报错即此）。
- 修复：`queue_position()` 严格识别放行帧（choices=null、无 id/usage、extra 仅 `status=="RUNNING"`
  且无 queue 字段），作为放行信号吸收；`guard_queue_frames` 收到即发 `RELEASED_POSITION` 通知
  （方案 B：横幅在放行帧消失，早于首 token），`released` 标志保证首数据帧不再重复通知。
- 测试：`test_release_frame_does_not_break_the_stream`（端到端，即线上报错场景的回归锚）、
  `test_release_frame_announces_the_release_exactly_once`、`test_queue_frames_carry_the_gateway_body_verbatim`。

### 7.2 排队帧原样透传（去中文相位映射）

- `QueueStatus`/`GatewayQueueStatus` 增加 `raw`（网关帧体原样 dict）；`queue_notify.py` 的
  「排队中/放行/拒绝」映射废止，payload = `{sessionId, requestId} + raw 原样 spread`；
  拒绝时网关错误体原样透传，统一相位键 `status` 缺失时以 errCode 兜底；无 raw 的旧路径保留
  `QUEUED`/`RUNNING`/errCode 兜底形状。桌面契约说明见《模型排队桌面端透传说明.md》§3（v1.8）。
  《模型排队通知协议规范.md》（外发标准）仍是中文枚举口径，需责任人另行升版，本仓未动。

### 7.3 重试中排上队 → 取消重试展示、改显排队信息

- `QUEUE_TIMEOUT` 维持不可重试（一次改判已撤销，codes.py 恢复原状）；`QUEUE_FULL` 照旧可重试。
- TUI：重试请求排上队后（排队帧到达 `on_queue_status`），撤尾部 `RetryMessage` 卡片并清状态栏
  重试倒计时，改显排队横幅（`ChatPanel.drop_retry_note` → ports/presenter/view_adapter 链新增）。
- 桌面端：无需新增通知——透传的 `QUEUED`/`RUNNING` 帧即取消重试横幅的信号（§3.1 配套约定）。

## 8. v1.9 追加（2026-12-03，签认后实施）：排队帧接收/转发时间落盘 + QUEUE_FULL 收到即推

> 分支 `feat/queue_datelog_disk`；design「增补（v1.9）」节（含 R2 扩面 1 行 + ADR 不出裁决，已签认）。
> 动机：①排队显示慢/位置不对的定位需要对比「iCode 收到 → iCode 经 ACP 转发 → 桌面收到」三个时刻，
> 前两者此前没有显式落盘记录（时间只在 logging asctime 里，转发侧完全没有）；②QUEUE_FULL 可重试
> 退避窗口内桌面只收得到 `chrys/retry_attempt`（未渲染则像卡死），责任人裁决「收到即推」。

### 8.1 时间戳落盘（方案 A：复用 ADR-0017 detail 通道）

- 格式：`datetime.now().astimezone().isoformat(timespec="milliseconds")`，例
  `2026-12-03T15:04:05.123+08:00`（`queue_frames.queue_timestamp()`，本地墙钟，与 asctime 同源；
  网关帧本身不带时间字段，服务端时刻无从记录）。
- 接收侧（`llm_queue/`，既有行追加字段、零新增行）：
  - `queue_cancel.py` tracker 三类行：`网关拒绝排队请求：code=…（request_id=…，接收时间=…）`、
    `网关已放行排队请求（request_id=…，接收时间=…）`、`网关排队：position=… queueSize=…（request_id=…，接收时间=…）`；
  - `queue_frames.py` guard 心跳行（DEBUG）：`网关排队心跳：position=…（第 N 帧，接收时间=…）`。
- 转发侧（`app/aixcoding/acp/queue_notify.py`）：`confirm_queue_status` 在 `ext_notification` await
  成功后记一行 `queue_status 已转发：sessionId=… requestId=… status=… position=…（转发时间=…）`——
  同卷 `aixcoding.detail.log`，一个文件 grep 出完整「接收 → 转发」时间线；被去重抑制的帧不发也不记。
- 查看方法（同 §6）：`<config_dir>/aixcoding-logs/aixcoding.detail.log`
  `rg "接收时间=|转发时间="`；轮转 1MB×3。

### 8.2 QUEUE_FULL 收到即推（design A3，责任人裁决）

- `queue_frames.py` 翻译分支：`QUEUE_FULL` 在 raise 交给 wire 重试退避**之前**，先发
  `rejected` 事件（与 `QUEUE_TIMEOUT` 同构：网关体原样 + reject_message + traceId）→ 经既有
  bus/ACP 拒绝透传分支到桌面 `_queue_status`（`status: QUEUE_FULL`，不去重，每次尝试各一帧）。
  时序保证：bus `publish()` 内联 await，拒绝帧先于同次失败的 `chrys/retry_attempt`。
- `QUEUE_TIMEOUT` 既有推送不变；`QUEUE_CANCELLED` 维持不发（用户主动取消）。
- TUI 防闪烁（R2 扩面 1 行，`event_handlers.py::on_queue_status`）：可重试拒绝
  （`gateway_status.codes.verdict_for(event.rejected, None).retryable`）直接返回——重试请求没排上队，
  撤卡会与紧随 `on_retry` 的重挂相冲；终态拒绝维持既有撤卡行为。
- wire 交接文档同批升版：`desktop-wire-reference.md`（§0.4/§1④/§4/§5.2/§6/§7.6/§10）、
  《模型排队桌面端透传说明.md》v1.9 节（并解除 2026-11-25 的「重试耗尽才发」延期——原延期理由是
  挂点在 kernel 热点，现落定制 guard，不触上游）、《模型排队通知协议规范.md》§4.7。

### 8.3 测试（aixcoding/tests，9 例）

- 推送：`test_queue_full_translates_but_stays_retryable`（扩展：on_status 先收拒绝再 raise）、
  `test_queue_full_rejection_is_sent_undeduped`、TUI 两例（可重试拒绝不撤卡 / 终态维持）。
- 时间戳：`test_queue_status_lines_carry_reception_timestamp`（首帧/心跳/放行三类行）、
  `test_rejection_line_carries_reception_timestamp`、
  `test_forwarded_queue_status_logs_wire_time` / `test_rejection_forward_logs_wire_time` /
  `test_deduped_frame_never_gets_a_wire_time`（`tests/acp/` 新增 conftest 镜像 detail 夹具）。
- 生成物：`trajectory_wait_manifest.json` 刷新——重开 1 wait（QUEUE_FULL 的 `await _notify`），
  规则与既有 `_notify` 委托条目一致（fail-closed `unresolved`），已逐条复核。
