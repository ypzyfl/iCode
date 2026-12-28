# ADR-stream-stall-timeout--schema-default-630：默认读超时 630 秒由 schema 单一来源承载

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-25
- 确认意见：无特殊意见

> 本文为决策时点快照；现行规则以 `aixcoding/docs/standards/DEVELOPMENT.md` R1/R2/R10 与  
> `aixcoding/docs/standards/DIRECTORY.md` §3 为准。
>
> 本文取代 `ADR-stream-stall-timeout--legacy-300-to-600`（2026-12-23 签认，消费端 4 处映射 +  
> 定制模块 `stream_stall.py` + 环境变量开关）。**变更点**：该方案在 2026-12-24 被责任人拍板撤回，  
> 改为「修改 `schema.py` 默认值并让 loader / TUI 表单引用它」的单一来源方案；不再有消费端接线、  
> 定制模块、环境变量覆盖与 detail 日志降级机制。
>
> **2026-12-25 数值调整**：按责任人指示，默认值由 600 秒调为 630 秒（见理由节「与服务端 600 秒错开」）。  
> 本文件由 `stream-stall-timeout--schema-default-600.md` 改名而来，并于 2026-12-25 由责任人
> 重新签认（见页首确认字段）。

## 背景

模型 profile 的 `http_read_timeout` 默认 300 秒，上游把它同时映射到流式看门狗（kernel 与  
AttemptRunner 两层）和流式 HTTP 客户端的 socket 读超时。服务端网关超时是 600 秒，客户端 300 秒  
先触发并关闭连接，服务端超时错误无法送达；即使只抬看门狗，300 秒时 httpx 也会先抛 `ReadTimeout`，  
有效等待窗口仍是 300 秒。需求是把默认配置下的等待窗口提升到 630 秒（略高于服务端 600 秒），  
使服务端的 600 秒超时错误能先送达，同时保留显式配置。

默认值此前实际分散在三处：`schema.py` 的 dataclass 默认值、`loader.py` 的 `_coerce_float(..., 300.0, ...)`、  
TUI 表单 `screen.py` 的 `or "300.0"` 兜底。只改一处无法让所有默认路径都变成 630。

原方案（ADR-stream-stall-timeout--legacy-300-to-600）选择"不改上游默认值，在 4 个消费端接线把  
`300.0` 映射为 `600.0`"；该方案在实现、自审与同行评审后被认为复杂度过高：4 处上游接线 + 1 个  
新定制模块 + 环境变量开关 + 全吞错降级 + detail 日志 + 一整套定制测试，而需求本质只是一条默认值。  
2026-12-24 责任人决定撤回该方案，改为直接修正默认值源头；2026-12-25 把该默认值定为 630 秒。

## 决策

1. 默认值唯一来源：`src/chrys/service/profiles/models/schema.py` 的  
   `ModelProfile.http_read_timeout` 改为 `630.0`。
2. 其余默认入口引用它，不再写字面量：
   - `loader.py::_parse_profile`：`_coerce_float(data, "http_read_timeout", ModelProfile.http_read_timeout, path)`；
   - `screen.py::_build_profile_from_form`：留空兜底 `or str(ModelProfile.http_read_timeout)`。
3. 上游既有测试断言同步：`tests/service/profiles/models/test_loader.py::test_load_minimal_profile`  
   断言 `630.0`。
4. 消费端零改动：看门狗（`TurnBindings`/`KernelSubAgentPolicy`/`WireRecipe`）与  
   `clients.py::create_client` 的 `httpx.Timeout(read=profile.http_read_timeout)` 等直接读取该字段，  
   默认值变化自动生效。
5. 不引入环境变量覆盖、中间映射函数、定制模块或降级日志；后续调整默认值只改 `schema.py` 一处。

## 理由

- **单一来源**：默认值只应存在一处；loader 与 TUI 引用 schema 字段后，改动默认值不再需要  
  同步 3 个文件、也不会出现 YAML 缺省 300 / TUI 保存 300 的分歧。
- **与服务端 600 秒错开**：客户端 630 秒略大于服务端网关 600 秒超时，正常情况下服务端超时错误先  
  返回并被客户端正常接收（按 `errorCode` 处理），客户端看门狗成为 30 秒后的外层兜底，不再与  
  服务端同值竞速。客户端等待窗口相对 600 秒多出的 30 秒即为这层余量。
- **改动面最小**：4 个文件 `+9/−4`，无新模块、无新依赖、无行为分支，相对旧方案（4 文件  
  `+45/−5` + 新模块 + 定制测试目录）显著降低升级冲突面（R1）。
- **语义直接**：用户诉求就是"默认等待窗口略大于服务端超时"，改默认值是最直接的表达；显式 120/900 原样保留。
- **可回滚**：改回 300（或 600）或逐 profile 显式写目标值即可，无数据/协议变更。
- **已知波及面**：`httpx.Timeout` 的 `read`/`write`/`pool` 都取 `http_read_timeout`，默认 profile 下  
  三者一并 300→630（`connect` 取 `http_connect_timeout`，不变）；`get_final_response(stream=False)`
  忽略 `timeout` 参数（`one_shot.py:82-83`），非流式 side call 的唯一超时兜底也随 client `read` 超时
  一并 300→630；直接使用 `profile.http_read_timeout` 的辅助等待（审批 judge、会话标题、上下文压缩/
  管理、`side_question`、`features/buddy` 回复）同样 300→630。  
  **与已撤回旧方案的差异**：旧方案只在 4 处接线（`clients.py` 的 `read` 映射为 600 + 3 个看门狗
  构造点 `builder.py`/`tools.py`/`agent_node_build.py`），`write`/`pool` 与流式辅助等待保持
  profile 原值 300；本版从默认值源头改动，上述所有消费端一并 300→630，
  波及面大于旧方案。该波及面已写入 requirements/design 并接受。

## 后果

- 默认配置下客户端流式等待窗口由 300 秒变 630 秒；服务端 600 秒超时错误先于客户端看门狗返回，  
  客户端能收到服务端错误并按 `errorCode` 处理；仅当服务端在 630 秒内完全无响应时客户端看门狗才触发。
- 未显式配置 `http_read_timeout` 的既有 profile 全部变为 630 秒，包括 `write`/`pool` 读超时、
  直接读取该字段的辅助等待（审批、会话标题、上下文压缩/管理、`side_question`、`buddy` 回复）与
  非流式 side call 的 client 读超时；恢复更短值可在 profile 显式配置。
- 升级时按 4 个定制点 anchor 核对：`schema.py` 默认值、`loader.py` 默认参数、`screen.py` 留空兜底、  
  `test_loader.py` 默认断言。marker 登记 + `gen_customizations.py --strict` 对账，行为锚定测试  
  见 `aixcoding/tests/stream_stall/test_default_timeout.py`。
- 回滚：还原 4 个文件的对应行（或回退本批次 PR），无需数据迁移。
