# 设计：流式看门狗默认超时 300 秒提升为 600 秒（stream-stall-timeout）

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-23
- 确认意见：无特殊意见，尽量少而集中的更改上游文件，尽量采用定制包和上游导入定制包的形式

## 方案概述

新增一个零依赖定制纯函数模块 `src/chrys/kernel/aixcoding/stream_stall.py`（R9：无依赖落 kernel 档，  
调用方在 service/orchestration 向下引用合法），规则：

- `value is None` → 原样返回 `None`（保持上游"未提供"语义）；
- 环境变量 `AIXCODING_STREAM_STALL_TIMEOUT` 为合法正有限数 → 返回该值（优先于 profile）；
- 环境变量已设置但值非法（非数字、≤0、NaN/Inf、空串/纯空白）→ 写 `aixcoding.detail.stream_stall`  
  级别 5 日志并忽略，按正常规则继续计算；未设置 → 静默；
- `value == 300.0`（旧默认）→ 返回 `600.0`；
- 其他值（如 120、900）原样返回。

在上游把 profile 超时映射到消费端的 4 个位置接线，每处约 11–12 行（行数以下方 R2 表实测为准；  
函数内 lazy import + 全吞错 + `AIxCoding` 标记）：

```
ModelProfile.http_read_timeout (默认 300.0)
   │
   ├─ service/llm/clients.py  ──► httpx.Timeout(read=effective(...))     ← 流式 HTTP socket 读超时
   │                                （write/pool/connect 仍用 profile 原值）
   ├─ engine/build/builder.py ──► TurnBindings(stream_attempt_timeout=effective(...))
   │                                ├─ 内层 WireRecipe.stall_timeout_seconds
   │                                └─ 外层 AttemptRunner.stream_timeout
   ├─ sub_agents/tools.py     ──► _make_tool(stream_attempt_timeout=effective(...))
   │                                ├─ KernelSubAgentPolicy（同上两层）
   │                                └─ 子代理 WireRecipe.stall_timeout_seconds
   └─ workflows/agent_node_build.py ──► 计算一次，WireRecipe.stall_timeout_seconds
                                       与 AttemptRunner.stream_timeout 共用
```

**为什么必须有第 4 处（`clients.py`）**：看门狗只覆盖"等待下一个流式 update"的软件计时；  
底层 httpx 对每次 socket 读还有独立的 read timeout，取的是同一个 `profile.http_read_timeout`  
（`clients.py:496`）。若只抬看门狗，300 秒时 httpx 先抛 `ReadTimeout`（被分类为可重试的 transient  
网络错误），错误形态变了、有效等待窗口仍是 300 秒，目标落空。因此把流式客户端的 `read` 超时  
按同一规则映射；`write`/`pool`/`connect` 不动。看门狗与 httpx 读超时同值（与现状 300/300 同构，  
看门狗略早计时通常先触发），不改变现有错误形态与重试路径。

`create_client` 是主 Agent / 子 Agent / 工作流节点共用的模型客户端入口，`clients.py` 改一处覆盖三者。

**已知波及面（2026-12-23 自审拍板接受）**：`httpx.Timeout` 是 client 级参数，`create_client` 同时被
非流式请求与 side call（compaction / last-words / side question / 审批 judge / 会话标题）使用；且
`one_shot.py::get_final_response` 在 `stream=False` 时直接返回而不使用 `timeout` 参数
（`one_shot.py:82-83`），其唯一超时兜底就是 client 的 `read` 超时。因此这些非流式请求的 `read`
超时随主路径一并 300→600；流式 side call 的每次等待仍由 `_await_with_timeout` 的 300 秒进展超时
先行封顶，行为不变。收窄到「仅流式请求」需按请求覆盖超时（改 wire 层），上游改动面显著变大，不采纳。

## 备选方案对比

| 方案                                | 优点                                         | 缺点                                                                                                                                            | 升级冲突面（文件数×行数×耦合度，R1）  | 结论 |
| --------------------------------- | ------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------- | --------------------- | -- |
| A 改 loader/schema 默认值为 600（原 C-1） | 1 行，全局生效                                   | 上游 `tests/service/profiles/models/test_loader.py:64` 断言默认 300 会红，需改上游测试；显式写 300 的用户不受益；side call 总超时也被抬高；目录同步 profile 经 loader 默认值一并变化，影响面不可控 | 2 文件 2 行 + 上游测试改动     | 否决 |
| B 只改 3 处看门狗映射（原 C-2 初版）           | 只动看门狗，语义集中                                 | httpx `read` 超时仍 300，300 秒先抛 `ReadTimeout`，有效等待窗口没变，目标达不到                                                                                     | 3 文件                  | 否决 |
| C 只在 `WireRetryPolicyAdapter` 改   | 1 处                                        | 只覆盖内层 kernel 看门狗，外层 `AttemptRunner.stream_timeout` 仍 300 且更早触发                                                                                | 1 文件                  | 否决 |
| D 4 处映射 + 定制纯函数（采纳）               | 有效窗口真正到 600；不改上游默认值与测试；显式值保留；env 可灰度回退（优先于所有非空 profile 值、仅对新建对象生效，需重建或重启） | 4 处接线（上游 profile→消费端的映射点本身分散）                                                                                                                 | 4 文件约 +45/−5 + 1 个新模块 | 采纳 |

## 上游改动清单（R2；无上游改动则删除本节）

| 文件                                                      | 改什么                                                                                                                             | 预估行数（实测）  | 标记注释位置                        |
| ------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- | ----- | ----------------------------- |
| `src/chrys/service/llm/clients.py`                      | `create_client` 构造 `httpx.Timeout` 时 `read` 用 `effective_stall_timeout(profile.http_read_timeout)`；`write`/`pool` 保持 profile 原值；`except Exception` 写 `aixcoding.detail.stream_stall`（级别 5，`exc_info=True`）后回退原值 | +11/−1 | `timeout = httpx.Timeout(` 之前 |
| `src/chrys/orchestration/engine/build/builder.py`       | `TurnBindings(...)` 之前算出 `stall_timeout`，传给 `stream_attempt_timeout`；异常回退同上 | +11/−1 | 计算块首行                         |
| `src/chrys/orchestration/sub_agents/tools.py`           | `_make_tool(...)` 之前算出 `stall_timeout`，传给 `stream_attempt_timeout`；异常回退同上 | +11/−1 | 计算块首行                         |
| `src/chrys/orchestration/workflows/agent_node_build.py` | 在 `if not service_storage:` 之前算出 `stall_timeout`，`WireRecipe.stall_timeout_seconds` 与 `AttemptRunner.stream_timeout` 共用；异常回退同上 | +12/−2 | 计算块首行                         |

接线块形态（三处看门狗点同构，`clients.py` 处同样）：

```python
# AIxCoding stream-stall-timeout: <锚文本> (src/chrys/kernel/aixcoding/stream_stall)
try:
    from chrys.kernel.aixcoding.stream_stall import effective_stall_timeout

    stall_timeout = effective_stall_timeout(active_profile.http_read_timeout)
except Exception:
    logging.getLogger("aixcoding.detail.stream_stall").log(
        5, "stream_stall wiring failed; falling back to profile.http_read_timeout", exc_info=True
    )
    stall_timeout = active_profile.http_read_timeout
```

R1 自查（必答）：业务逻辑（300→600 规则、环境变量解析与校验、detail 日志）全部在定制模块；  
上游只留 lazy import + 异常回退（写 detail 日志）+ 参数传递的接线。接线点 4 处而非 1 处，是因为上游把同一个 profile  
字段分散映射到 3 个看门狗构造点与 1 个 HTTP 客户端构造点，没有单一覆盖点：profile 加载点（loader）  
改动会波及默认值与 side call 并触碰上游测试（方案 A）；`WireRetryPolicyAdapter` 只覆盖内层（方案 C）。  
按 R1「上游扩展点本身分散时，跟随其结构分散接线优于强行集中」，采纳 4 处显式小接线。

逐行归属结论（R1 细则二）：4 处均为参数映射接线（无领域知识可再下沉到定制包），无法再挪入定制包。

## 对上游隐式行为的假设

1. `ModelProfile.http_read_timeout` 默认值仍为 300.0（`schema.py:47`、`loader.py:256`）→ 我方以  
   `== 300.0` 判定"旧默认" → 若上游改默认值，映射自动变成 no-op（不报错，env 覆盖仍生效），  
   升级时按登记 anchor 核对并重评是否需要调整判定。
2. 三个看门狗构造点都把该值同时传给内层 `WireRecipe.stall_timeout_seconds` 与外层  
   `AttemptRunner.stream_timeout`（builder→`TurnBindings._stream_attempt_timeout`；tools→  
   `_make_tool`→`KernelSubAgentPolicy` + 子代理 `WireRecipe`；node→两处直接用）→ 单点映射同时覆盖  
   两层 → 若上游拆成两个来源，需补接线。
3. `clients.py` 的 `httpx.Timeout(read=profile.http_read_timeout)` 作用于流式响应每次 socket 读  
   （httpx 语义）→ 若上游对 stream 请求单独设 timeout 或替换 transport，读超时映射失效 → 升级核对。
4. 看门狗计时起点略早于 httpx socket 读计时，同值时看门狗通常先触发（现状 300/300 即如此）→  
   保持同值即保持现有错误形态；若挂载顺序变化，最坏情况是 600 秒先抛 `ReadTimeout`（仍可重试）。
5. `create_client` 是主/子/工作流共用的客户端构建入口 → 改一处读超时覆盖三者。
6. `one_shot.py::get_final_response` 在 `stream=False` 时忽略 `timeout` 参数、直接依赖 client 的
   `read` 超时（`one_shot.py:82-83`）→ 非流式请求/非流式 side call 的超时随 `clients.py` 接线一并变化
   → 若上游为 `stream=False` 补上独立超时包裹，该路径恢复为 300s，需重评「已知波及面」说明。

## 定制点登记预告

| id                                          | 落点                                                    | marker 锚                                                       | 预期计数 | anchor                                                                                                 | risk | removal_condition                                                     |
| ------------------------------------------- | ----------------------------------------------------- | -------------------------------------------------------------- | ---- | ------------------------------------------------------------------------------------------------------ | ---- | --------------------------------------------------------------------- |
| stream-stall-timeout:http-read-timeout      | src/chrys/service/llm/clients.py                      | AIxCoding stream-stall-timeout: raise legacy 300s read timeout           |      | `create_client` 的 `httpx.Timeout` 构造、`ModelProfile.http_read_timeout`                                  | 中    | 〔上游等价〕上游默认 `http_read_timeout`/流式读超时调整为 ≥600s 时提请对比裁决；〔政策变更〕超时策略变更时提请 |
| stream-stall-timeout:builder-watchdog       | src/chrys/orchestration/engine/build/builder.py       | AIxCoding stream-stall-timeout: raise legacy 300s main-agent watchdog    |      | `TurnBindings(stream_attempt_timeout=...)`、`WireRecipe.stall_timeout_seconds`                          | 中    | 〔上游等价〕上游看门狗默认值调整为 ≥600s 时提请对比裁决；〔政策变更〕超时策略变更时提请                       |
| stream-stall-timeout:sub-agent-watchdog     | src/chrys/orchestration/sub_agents/tools.py           | AIxCoding stream-stall-timeout: raise legacy 300s sub-agent watchdog     |      | `_make_tool(stream_attempt_timeout=...)`、`KernelSubAgentPolicy`、子代理 `WireRecipe.stall_timeout_seconds` | 中    | 〔上游等价〕同上；〔政策变更〕超时策略变更时提请                                              |
| stream-stall-timeout:workflow-node-watchdog | src/chrys/orchestration/workflows/agent_node_build.py | AIxCoding stream-stall-timeout: raise legacy 300s workflow-node watchdog |      | 节点 `WireRecipe.stall_timeout_seconds` 与 `AttemptRunner(stream_timeout=...)`                            | 中    | 〔上游等价〕同上；〔政策变更〕超时策略变更时提请                                              |

## 风险与最坏情况

- 最坏情况：某个接线点在上游升级后失效（导入/调用抛异常）→ 被接线块 `except Exception` 捕获，该路径
  退回 300 秒并写 `aixcoding.detail.stream_stall`（级别 5，含堆栈）日志可查，其余路径不受影响。
  接线块存在性由 marker 登记 + `gen_customizations.py --strict` 对账保障；行为锚定测试锚定上游消费
  符号的参数传播语义，真实构建入口回归测试（2026-12-24 评审 B2 补测）验证生产入口的
  profile 选择→映射→传参链路，接线回退会令对应路径测试失败；升级时仍按 4 个 anchor 逐项核对。
- 环境变量误配：非法值被忽略并写 detail 日志，回退正常映射，不影响请求。
- 回滚：删除 4 处接线块（各 10–13 行）与 `src/chrys/kernel/aixcoding/stream_stall.py`，并把 4 行登记移入  
  退役记录；不需要改 profile 或上游默认值。也可先设置 `AIXCODING_STREAM_STALL_TIMEOUT=300` 灰度回退：  
  该覆盖优先于所有非空 profile 值（含显式配置的 120/900），把**新建对象**的等待窗口统一设为 300 秒  
  （等价于关闭映射）；已构建的 client 与绑定不受影响，需重新构建或重启进程后生效，再走代码回滚。

## ADR 判定

- ① 有被认真考虑但否决的备选方案（方案 A/B/C）→ 是；
- ② 撤销代价高（依赖方向/目录落点/数据格式/对外契约）→ 否（删接线即回滚，无数据格式变化）；
- ③ 约束未来工作模式、后来者会问"为什么"（为何 300 映射 600 而非改默认、为何 4 处接线、为何  
  HTTP 读超时也要动）→ 是；
- ④ 依赖上游非公开接口或行为（profile→看门狗/httpx 的内部映射点，已登记 anchor）→ 是。

任一"是" → 出全局 ADR：`standards/adr/stream-stall-timeout--legacy-300-to-600.md`。

## 修订记录

- 2026-12-24：按同行评审（Request Changes，快照 4d72d001）修订——S2 回滚口径限定适用范围（env 覆盖  
  优先于所有非空 profile 值、仅对新建对象生效，需重新构建或重启进程后生效）；第 18 行行数口径对齐  
  下方 R2 表实测（约 11–12 行）；方案概述补环境变量非法值规则（对应评审 B1）；风险节补真实构建入口  
  回归测试描述（对应评审 B2）；self-review.md 型号记录按 D1 核实订正（评审 AI Kimi-K3.2-Flash、  
  开发 AI DeepSeek-V4.1-Flash）。
