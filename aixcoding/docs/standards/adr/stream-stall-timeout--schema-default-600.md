# ADR-stream-stall-timeout--schema-default-600：默认读超时 600 秒由 schema 单一来源承载

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-24
- 确认意见：无特殊意见

> 本文为决策时点快照；现行规则以 `aixcoding/docs/standards/DEVELOPMENT.md` R1/R2/R10 与  
> `aixcoding/docs/standards/DIRECTORY.md` §3 为准。
>
> 本文取代 `ADR-stream-stall-timeout--legacy-300-to-600`（2026-12-23 签认，消费端 4 处映射 +  
> 定制模块 `stream_stall.py` + 环境变量开关）。**变更点**：该方案在 2026-12-24 被责任人拍板撤回，  
> 改为「修改 `schema.py` 默认值并让 loader / TUI 表单引用它」的单一来源方案；不再有消费端接线、  
> 定制模块、环境变量覆盖与 detail 日志降级机制。

## 背景

模型 profile 的 `http_read_timeout` 默认 300 秒，上游把它同时映射到流式看门狗（kernel 与  
AttemptRunner 两层）和流式 HTTP 客户端的 socket 读超时。服务端网关超时是 600 秒，客户端 300 秒  
先触发并关闭连接，服务端超时错误无法送达；即使只抬看门狗，300 秒时 httpx 也会先抛 `ReadTimeout`，  
有效等待窗口仍是 300 秒。需求是把默认配置下的等待窗口提升到 600 秒，同时保留显式配置。

默认值此前实际分散在三处：`schema.py` 的 dataclass 默认值、`loader.py` 的 `_coerce_float(..., 300.0, ...)`、  
TUI 表单 `screen.py` 的 `or "300.0"` 兜底。只改一处无法让所有默认路径都变成 600。

原方案（ADR-stream-stall-timeout--legacy-300-to-600）选择"不改上游默认值，在 4 个消费端接线把  
`300.0` 映射为 `600.0`"；该方案在实现、自审与同行评审后被认为复杂度过高：4 处上游接线 + 1 个  
新定制模块 + 环境变量开关 + 全吞错降级 + detail 日志 + 一整套定制测试，而需求本质只是一条默认值。  
2026-12-24 责任人决定撤回该方案，改为直接修正默认值源头。

## 决策

1. 默认值唯一来源：`src/chrys/service/profiles/models/schema.py` 的  
   `ModelProfile.http_read_timeout` 改为 `600.0`。
2. 其余默认入口引用它，不再写字面量：
   - `loader.py::_parse_profile`：`_coerce_float(data, "http_read_timeout", ModelProfile.http_read_timeout, path)`；
   - `screen.py::_build_profile_from_form`：留空兜底 `or str(ModelProfile.http_read_timeout)`。
3. 上游既有测试断言同步：`tests/service/profiles/models/test_loader.py::test_load_minimal_profile`  
   断言 `600.0`。
4. 消费端零改动：看门狗（`TurnBindings`/`KernelSubAgentPolicy`/`WireRecipe`）与  
   `clients.py::create_client` 的 `httpx.Timeout(read=profile.http_read_timeout)` 等直接读取该字段，  
   默认值变化自动生效。
5. 不引入环境变量覆盖、中间映射函数、定制模块或降级日志；后续调整默认值只改 `schema.py` 一处。

## 理由

- **单一来源**：默认值只应存在一处；loader 与 TUI 引用 schema 字段后，改动默认值不再需要  
  同步 3 个文件、也不会出现 YAML 缺省 300 / TUI 保存 300 的分歧。
- **改动面最小**：4 个文件 `+9/−4`，无新模块、无新依赖、无行为分支，相对旧方案（4 文件  
  `+45/−5` + 新模块 + 定制测试目录）显著降低升级冲突面（R1）。
- **语义直接**：用户诉求就是"默认等 600 秒"，改默认值是最直接的表达；显式 120/900 原样保留。
- **可回滚**：改回 300 或逐 profile 显式写 300 即可，无数据/协议变更。
- **已知波及面**：`httpx.Timeout` 的 `write`/`pool` 也取 `http_read_timeout`，默认 profile 下  
  读超时同步变 600；`get_final_response(stream=False)` 忽略 `timeout` 参数（`one_shot.py:82-83`），  
  非流式 side call 的唯一超时兜底也随 client `read` 超时一并 300→600。该波及面与旧方案相同，  
  已写入 requirements/design 并接受。

## 后果

- 默认配置下客户端流式等待窗口由 300 秒变 600 秒；与网关 600 秒同值时客户端看门狗通常先触发  
  （现状 300/300 同构延续），服务端错误仍可能因竞态收不到，属已知边界。
- 未显式配置 `http_read_timeout` 的既有 profile 全部变为 600 秒，包括 `write`/`pool` 读超时与  
  非流式 side call 的 client 读超时；恢复 300 可在 profile 显式配置。
- 升级时按 4 个定制点 anchor 核对：`schema.py` 默认值、`loader.py` 默认参数、`screen.py` 留空兜底、  
  `test_loader.py` 默认断言。marker 登记 + `gen_customizations.py --strict` 对账，行为锚定测试  
  见 `aixcoding/tests/stream_stall/test_default_timeout.py`。
- 回滚：还原 4 个文件的对应行（或回退本批次 PR），无需数据迁移。
