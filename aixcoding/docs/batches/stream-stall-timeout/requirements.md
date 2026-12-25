# 需求：流式看门狗默认超时 300 秒提升为 630 秒（stream-stall-timeout）

> 活文档：随时更新、不签认（git 留痕）；意图确认由 design 签认承载。

## 背景与问题

模型 profile 的 `http_read_timeout` 默认 300 秒，上游把它同时映射到：

1. 流式看门狗（kernel `_watchdog_await` 与 `AttemptRunner` 的 per-chunk watchdog），静默 300 秒报
   `Streaming response produced no progress for 300s`；
2. 流式 HTTP 客户端的 socket 读超时（`httpx.Timeout(read=profile.http_read_timeout)`）。

服务端（网关）超时是 600 秒。客户端默认 300 秒时先触发并取消连接，服务端超时错误送不回来；
若客户端也设为 600 秒则与服务端同值竞速（客户端看门狗略早计时，通常仍先触发）。需求是把
默认配置下的客户端等待窗口提升到 630 秒（略高于服务端 600 秒），让服务端的 600 秒超时错误先
送达，客户端看门狗成为外层兜底；同时保留用户显式配置的非默认值。

默认值此前在两处各存一份：`schema.py` 的 dataclass 字段默认值与 `loader.py` 手写字面量
`300.0`，此外 TUI 模型配置表单在输入框留空时还有一份 `"300.0"` 兜底。要改默认值须三处一致，
否则 YAML 缺省加载或 TUI 保存会悄悄改回 300。本批次同时把默认值收敛为 `schema.py` 单点，
loader 与 TUI 表单直接引用它，后续调整只改 schema 一处。

## 目标与非目标

- 目标：profile 未显式配置 `http_read_timeout` 时，`ModelProfile.http_read_timeout` 为 630.0；
  经 loader 缺省加载、经 TUI 表单留空保存得到的 profile 同样为 630.0；主 Agent、子 Agent、
  工作流节点的流式看门狗与流式 HTTP 读超时随之按 630 秒生效；显式配置的其他值（如 120、900）
  保持原值。
- 目标：默认值只有 `schema.py` 一个来源——`loader.py` 与 `screen.py` 引用
  `ModelProfile.http_read_timeout`，不再出现字面量 300。
- 非目标：
  - 不改服务端/网关超时，不改重试次数、退避表与错误分类；
  - 不引入环境变量覆盖、中间映射函数或新定制模块（原「消费端映射」方案已撤回，见 design 备选表）；
  - 不改其他超时默认值（`http_connect_timeout` 10 秒、`http_max_retries` 2 次）；
  - 不改 `write`/`pool`/`connect` 与 profile 值的既有关系（它们继续取 profile 值，值随默认值变化）；
  - 不处理 300→630 之外的超时策略（如按模型分档）。

## 用户场景

1. 默认模型配置下（YAML 未写 `http_read_timeout`），模型长时间思考/上游长时间无字节输出：
   服务端 600 秒超时错误先返回，客户端在 630 秒窗口内能正常收到并按 `errorCode` 处理；仅在
   服务端 630 秒内完全无响应时，客户端看门狗才判定卡死。
2. 用户把某个模型的 `http_read_timeout` 显式设为 120：该模型仍按 120 秒超时，不被抬高；TUI
   里该值原样回显、原样保存。
3. 用户在 TUI 模型配置里清空「HTTP 读取超时（秒）」输入框后保存：得到 schema 默认值 630，
   不再写回 300。
4. 需要更快/更慢超时的用户直接在 profile 配置（或 TUI）里写目标值，不需要环境变量。

## 验收标准

- [ ] `ModelProfile.http_read_timeout` 默认值为 630.0；`ModelProfile(id=..., name=...)` 不传该字段时为 630.0。
- [ ] YAML 未配置 `http_read_timeout` 时，`load_profile_from_yaml` 得到的值为 630.0，且 follow
      `ModelProfile.http_read_timeout`（loader 不再硬编码字面量）。
- [ ] YAML 显式配置 `http_read_timeout: 120.0` 时加载值仍为 120.0。
- [ ] TUI 模型配置表单中「HTTP 读取超时（秒）」留空保存时，构造出的 profile 为 630.0（引用
      `ModelProfile.http_read_timeout`，不再写死 300）。
- [ ] 默认 profile 下 `create_client` 产出的 HTTP 客户端 `timeout.read`/`write`/`pool` 为 630.0，
      `connect` 仍为 `http_connect_timeout`；显式 120 时三者保持 120.0。
- [ ] 默认 profile 的超时传到主 Agent 绑定（`TurnBindings` 的 `_stream_attempt_timeout`、
      `AttemptRunner` 的 `stream_timeout` 与 `WireRetryPolicy` 的 `stall_timeout_seconds`）均为 630.0。
- [ ] `profile_to_dict` 对默认 profile 省略 `http_read_timeout`，对显式 300.0 写出 300.0。
- [ ] 上游测试 `tests/service/profiles/models/test_loader.py::test_load_minimal_profile` 的默认值
      断言同步为 630.0。

## 开放问题

- 客户端 630 秒 > 服务端 600 秒：服务端超时错误正常情况下先送达，客户端看门狗作为 30 秒后的
  外层兜底；若服务端在 600 秒后仍不返回任何字节（连接未断、无错误帧），客户端将在 630 秒时
  自行判定卡死并进入重试/错误链路。
- 默认值改为 630 后，旧 profile 分三种情况：
  1) 字段未落盘的（旧默认下省略保存，含旧版本 TUI 里填过 300 的——当时 300 等于旧默认，`serializer`
     会省略不写盘）全部变为 630，与「从未配置」无法区分，用户意图不可辨别；
  2) 磁盘上写有 300 的（如手工编辑过 YAML）保持 300，且升级后因 300 ≠ 新默认 630，`serializer`
     会把它写盘保留；
  3) 需要恢复 300，升级后在对应 profile 显式写 `http_read_timeout: 300` 即可；需要全局更短超时只能
     逐 profile 配置或另行加开关。
- 非流式请求（含 `stream=False` 的 side call）的 HTTP `read` 超时随 client 超时一并 300→630：
  这是默认值共享的必然波及面，方向上与「延长等待模型静默的窗口」一致、无数据风险，接受。
- 默认值变更同样波及 `httpx.Timeout` 的 `write`/`pool`，以及直接读取 `profile.http_read_timeout`
  的辅助等待（审批 judge、会话标题、上下文压缩/管理、`side_question`、`features/buddy` 回复）：
  一并 300→630，`connect` 不变；属同一共享默认值的波及面，接受。
