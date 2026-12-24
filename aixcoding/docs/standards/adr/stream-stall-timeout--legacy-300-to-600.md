# ADR-stream-stall-timeout--legacy-300-to-600：把旧默认 300 秒超时映射为 600 秒

- 责任人：李海潮
- 状态：被取代（被 ADR-stream-stall-timeout--schema-default-600 取代，2026-12-24）
- 确认日期：2026-12-23
- 确认意见：无特殊意见，尽量少而集中的更改上游文件，尽量采用定制包和上游导入定制包的形式。

> 本文为决策时点快照；现行规则以 `aixcoding/docs/standards/DEVELOPMENT.md` R1/R2/R9 与  
> `aixcoding/docs/standards/DIRECTORY.md` §3 为准。

## 背景

模型 profile 的 `http_read_timeout` 默认 300 秒，上游把它同时映射到流式看门狗（kernel 与  
AttemptRunner 两层）和流式 HTTP 客户端的 socket 读超时。服务端网关超时是 600 秒，客户端 300 秒  
先触发并关闭连接，服务端超时错误无法送达；即使只抬看门狗，300 秒时 httpx 也会先抛 `ReadTimeout`，  
有效等待窗口仍是 300 秒。

## 决策

1. 新增零依赖定制模块 `src/chrys/kernel/aixcoding/stream_stall.py`，提供  
   `effective_stall_timeout(value)`：`None` 原样返回；`AIXCODING_STREAM_STALL_TIMEOUT` 为合法正有限数  
   时优先返回该值；`value == 300.0` 返回 `600.0`；其他值原样返回。非法环境变量值忽略并写 detail 日志。
2. 上游在 4 处接线（各 6–8 行，函数内 lazy import + 全吞错 + `AIxCoding` 标记）：  
   `service/llm/clients.py`（`httpx.Timeout` 的 `read`）、`engine/build/builder.py`、  
   `sub_agents/tools.py`、`workflows/agent_node_build.py`。`write`/`pool`/`connect` 与 side call  
   总超时不变。
3. 不改上游默认值（`ModelProfile.http_read_timeout` 仍为 300.0），不改上游测试。

## 理由

- **改 loader/schema 默认值被否决**：上游测试断言默认 300 会红，需改上游测试；显式写 300 的用户  
  不受益；side call 总超时被一并抬高。
- **只改看门狗被否决**：httpx `read` 超时仍 300，300 秒先抛 `ReadTimeout`，目标落空。
- **只改 `WireRetryPolicyAdapter` 被否决**：只覆盖内层看门狗，外层 `AttemptRunner` 仍 300。
- **4 处分散接线被接受**：上游把同一个 profile 字段分散映射到多个消费点，没有单一覆盖点；  
  profile 加载点是"改变默认值"的方案（已否决），跟随上游结构分散接线优于强行集中。
- **模块放 kernel 档**：纯标准库零依赖，按 R9 落最低档 `kernel/aixcoding/`，调用方在  
  service/orchestration 向下引用合法。
- **环境变量覆盖**：便于现场灰度与回退。设 `AIXCODING_STREAM_STALL_TIMEOUT=300` 时，该覆盖优先于  
  所有非空 profile 值（含显式配置的 120/900），把新建对象的等待窗口统一设为 300 秒，等价于关闭映射；  
  已构建的 client 与绑定不受影响，需重新构建或重启进程后生效。无需改 profile 或发版。

## 后果

- 默认配置下客户端流式等待窗口由 300 秒变为 600 秒；与网关 600 秒同值时客户端看门狗通常先触发  
  （现状 300/300 的同构延续），服务端错误仍可能因竞态收不到，属已知边界。
- 已知波及面（2026-12-23 自审补注）：`httpx.Timeout.read` 是 client 级参数，且
  `get_final_response(stream=False)` 忽略 `timeout` 参数（`one_shot.py:82-83`），因此非流式请求
  （`stream=False` 的 side call、阻塞兜底等）的 HTTP `read` 超时随主路径一并 300→600；流式 side call
  的每次等待仍由 `_await_with_timeout` 的 300 秒进展超时先行封顶，行为不变。决策条 2 中「side call
  总超时不变」按此口径理解。
- 升级时需按 4 个定制点 anchor 核对：profile 默认值、三个看门狗构造点、`clients.py` 的  
  `httpx.Timeout` 构造。
- 回滚：删除 4 处接线块与定制模块、退役 4 行登记即可；无数据或协议变更。
