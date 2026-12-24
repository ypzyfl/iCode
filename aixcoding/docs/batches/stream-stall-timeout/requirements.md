# 需求：流式看门狗默认超时 300 秒提升为 600 秒（stream-stall-timeout）

> 活文档：随时更新、不签认（git 留痕）；意图确认由 design 签认承载。

## 背景与问题

模型 profile 的 `http_read_timeout` 默认 300 秒，上游把它同时映射到：

1. 流式看门狗（kernel `_watchdog_await` 与 `AttemptRunner` 的 per-chunk watchdog），静默 300 秒报
   `Streaming response produced no progress for 300s`；
2. 流式 HTTP 客户端的 socket 读超时（`httpx.Timeout(read=profile.http_read_timeout)`）。

服务端（网关）超时是 600 秒。两边同为 300 时客户端先触发并取消连接，服务端超时错误送不回来；
即使把客户端看门狗抬到 600，若 HTTP 读超时仍是 300，300 秒时 httpx 会先抛 `ReadTimeout`，
有效等待窗口仍然只有 300 秒。需求是把默认配置下的客户端等待窗口真正提升到 600 秒，
同时保留用户显式配置的非默认值，并留一个环境变量开关便于灰度。

## 目标与非目标

- 目标：profile 未显式配置（`http_read_timeout == 300.0`）时，主 Agent、子 Agent、工作流节点的
  流式看门狗与流式 HTTP 读超时统一按 600 秒生效；显式配置的其他值保持原值；支持
  `AIXCODING_STREAM_STALL_TIMEOUT` 环境变量覆盖。
- 非目标：
  - 不改服务端/网关超时，不改重试次数、退避表与错误分类；
  - 不改上游默认值（`ModelProfile.http_read_timeout` 默认仍是 300.0），不改 `tests/`；
  - 不改 profile YAML 语义、TUI 展示与目录同步行为；
  - 不调整流式 side call（compaction / last-words / side question / 审批 judge / 会话标题）在流式模式下
    每次等待的 300 秒进展超时（`service/llm/one_shot.py::_await_with_timeout`）；
  - 接受一处已知波及面（2026-12-23 自审拍板，见 design「为什么必须有第 4 处」）：`httpx.Timeout.read`
    是 client 级共享参数，且 `get_final_response(stream=False)` 忽略其 `timeout` 参数
    （`one_shot.py:82-83`），因此非流式请求（`profile.stream=False` 的 side call、阻塞兜底等）的
    HTTP `read` 超时随主路径一并 300→600；
  - 不处理 300→600 之外的超时策略（如按模型分档）。

## 用户场景

1. 默认模型配置下，模型长时间思考/上游长时间无字节输出：客户端等到 600 秒才判定卡死，
   期间服务端若先返回 600 秒超时错误，客户端能正常收到并按 `errorCode` 处理。
2. 用户把某个模型的 `http_read_timeout` 显式设为 120：该模型仍按 120 秒超时，不被抬高。
3. 现场灰度：不改配置，设置 `AIXCODING_STREAM_STALL_TIMEOUT=900` 后，新建对象（流式客户端与
   看门狗绑定）的等待窗口统一为 900 秒，该覆盖优先于所有非空 profile 值（含显式配置的 120/900）；
   去掉环境变量后，新建对象恢复默认映射；已构建的 client 与绑定不受影响，需重新构建或重启进程后生效。

## 验收标准

- [ ] 默认 profile（`http_read_timeout` 未配置，值 300.0）下，主 Agent、子 Agent、工作流节点的
      流式看门狗超时与流式 HTTP 客户端 `read` 超时都按 600 秒生效。
- [ ] 显式配置非 300 的值（如 120、900）时，上述路径保持该值不变。
- [ ] 设置合法正数 `AIXCODING_STREAM_STALL_TIMEOUT` 时，看门狗与流式 HTTP `read` 超时同时取该值，
      优先于 profile 值。
- [ ] 非法环境变量值（非数字、≤0、NaN/Inf、空串）被忽略并回退正常映射，且记录到 detail 日志
      （不写主日志卷）。
- [ ] 定制模块导入失败时，各接线点降级为原 profile 值，不中断请求构建。
- [ ] 上游默认值不变：`ModelProfile.http_read_timeout` 默认仍为 300.0，既有上游测试无需修改。
- [ ] `connect`/`write`/`pool` 超时保持 profile 原值；流式 side call 每次等待的 300 秒进展超时不受影响。
- [ ] 非流式 `get_final_response` 忽略 `timeout`、唯一超时兜底为 client `read` 超时（默认 300→600）
      这一事实被测试锁定。

## 开放问题

- 客户端与网关同为 600 秒时存在竞态（客户端看门狗略早计时，通常先触发），这是现状 300/300 的
  同构延续，不在本批次改变；若后续要求"服务端错误必达"，需另立批次把客户端值调大于服务端值。
- 环境变量覆盖是全局开关（不分模型）；如需按模型覆盖，直接用 profile 配置即可。
- 非流式请求（含 `stream=False` 的 side call）的 HTTP `read` 超时随 `create_client` 一并 300→600：
  这是 client 级共享超时的必然波及面，方向上与「延长等待模型静默的窗口」一致、无数据风险，
  2026-12-23 自审拍板接受（收窄实现需按请求区分超时，上游改动面显著变大，不采纳）。
