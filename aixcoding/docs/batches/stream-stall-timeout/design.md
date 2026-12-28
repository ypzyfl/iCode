# 设计：流式看门狗默认超时 300 秒提升为 630 秒（stream-stall-timeout）

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-25
- 确认意见：无特殊意见

> 2026-12-24 方案简化：原「消费端 4 处映射 + 定制模块」方案（design 修订记录 2026-12-23/24）已按责任人  
> 拍板撤回，改为本版「源默认值单一来源」方案。被取代的决策记录见  
> `standards/adr/stream-stall-timeout--legacy-300-to-600.md`。
>
> 2026-12-25 数值调整：按责任人指示默认值由 600 秒调为 630 秒（略高于服务端 600 秒，使服务端超时
> 错误先送达）。R2 文件清单不变，但默认值这一批准对象发生变化，故 `design.md` 与新 ADR
> `standards/adr/stream-stall-timeout--schema-default-630.md` 重新签认后方可提交。

## 方案概述

把默认值收敛到 `src/chrys/service/profiles/models/schema.py` 一个来源，其余默认值入口引用它：

```
ModelProfile.http_read_timeout = 630.0          ← 唯一默认值（schema.py）
   ├─ loader.py  _coerce_float(..., ModelProfile.http_read_timeout, ...)   ← YAML 缺省值
   ├─ screen.py  表单留空兜底 str(ModelProfile.http_read_timeout)          ← TUI 保存
   └─ 既有消费端：Transports/看门狗/httpx.Timeout 全部取 profile.http_read_timeout（不需改动）
```

- `schema.py`：`http_read_timeout: float = 630.0`。
- `loader.py`：默认值参数由字面量 `300.0` 改为 `ModelProfile.http_read_timeout`（不再有第二份默认值）。
- `screen.py`：TUI 模型配置表单「HTTP 读取超时（秒）」留空时的兜底由字面量 `"300.0"` 改为  
  `str(ModelProfile.http_read_timeout)`，避免在界面保存时写回旧默认值。
- `tests/service/profiles/models/test_loader.py`：上游既有默认值断言同步为 `630.0`。

所有既有消费端（kernel `_watchdog_await` / `AttemptRunner.stream_timeout` /  
`WireRetryPolicy.stall_timeout_seconds`、`clients.py` 的 `httpx.Timeout(read=...)`、side call 的  
`timeout` 参数、`features/buddy`、`session_title`）都直接读 `profile.http_read_timeout`，默认值变化  
自动生效，无需任何消费端接线（这是与已撤回方案的核心区别）。

默认值的波及面**大于**已撤回的旧方案（旧方案只在 4 处接线：`clients.py` 的 `httpx.Timeout.read`
300→600 + 3 个看门狗构造点 `builder.py`/`tools.py`/`agent_node_build.py` 映射，`write`/`pool` 与
直接读取 profile 字段的流式辅助等待保持原值 300；本版从默认值源头改动，所有读取
`profile.http_read_timeout` 的消费端都随之 300→630）：

- HTTP 客户端（`clients.py`）：`httpx.Timeout` 的 `read`/`write`/`pool` 都取 `http_read_timeout`，
  三者一并 300→630；`connect` 取 `http_connect_timeout`（10 秒），不变。
- 流式看门狗（主 Agent、子 Agent、工作流节点）：300→630。
- 直接使用 `profile.http_read_timeout` 的辅助等待同样 300→630：审批 judge（`approval/judge.py`）、
  会话标题生成（`session_title/updater.py`）、上下文压缩 `last_words` 与 `context_management`、
  `side_question`、`features/buddy` 回复。其中 `get_final_response(stream=False)` 忽略 `timeout` 参数
  （`one_shot.py:82-83`），非流式 side call 的唯一超时兜底是 client 的 `read` 超时，随主路径一并
  300→630。
- 显式配置了 `http_read_timeout` 的 profile 按配置值生效，不受默认值变化影响。

## 备选方案对比

| 方案                                                            | 优点                                                          | 缺点                                                                                    | 升级冲突面（文件数×行数×耦合度，R1）           | 结论                |
| ------------------------------------------------------------- | ----------------------------------------------------------- | ------------------------------------------------------------------------------------- | ------------------------------ | ----------------- |
| A 消费端 4 处映射 + 定制模块（原方案，已撤回）                                   | 不改上游默认值与上游测试；显式 300 保留；env 可灰度回退                            | 4 处上游接线 + 1 个新定制模块 + 定制测试 + env/detail 日志/吞错机制；同一字段在 5 个位置有语义分支；显式 300 的用户也要被悄悄抬到 600 | 4 文件 `+45/−5` + 1 新模块 + 1 测试目录 | 否决（2026-12-24 撤回） |
| B 只改 `schema.py` 默认值为 630                                     | 1 行                                                         | `loader.py` 还有字面量 `300.0`，YAML 缺省加载仍是 300，默认值不生效；TUI 留空保存仍写 300                       | 1 文件 1 行                       | 否决                |
| C 只改 `schema.py` + `loader.py`                                | 2 文件、默认链路生效                                                 | TUI 模型配置表单留空保存会写入字面量 300，界面路径绕过默认值                                                    | 2 文件                           | 否决                |
| D 改 `schema.py` 默认值 + `loader.py`/`screen.py` 引用 + 上游测试断言（采纳） | 默认值单一来源，后续只改 `schema.py` 一处；代码量与改动脉络最小；显式值原样保留；既有消费端零改动自动生效；630 略高于服务端 600 使服务端错误先送达 | 改上游默认值，需同步 1 条上游测试断言；默认 profile 的 `write`/`pool` 读超时也一并变 630                          | 4 文件 `+9/−4`                   | 采纳                |

## 上游改动清单（R2；无上游改动则删除本节）

| 文件                                             | 改什么                                                                                                     | 估计行数（实测） | 标记注释位置 |
| ---------------------------------------------- | ------------------------------------------------------------------------------------------------------- | -------- | ------ |
| `src/chrys/service/profiles/models/schema.py`  | `ModelProfile.http_read_timeout` 默认值 `300.0` → `630.0`                                                  | +2/−1    | 字段上一行  |
| `src/chrys/service/profiles/models/loader.py`  | `_parse_profile` 中 `http_read_timeout` 的 `_coerce_float` 默认值 `300.0` → `ModelProfile.http_read_timeout` | +2/−1    | 该行上一行  |
| `src/chrys/app/tui/screens/models/screen.py`   | `_build_profile_from_form` 中 `or "300.0"` → `or str(ModelProfile.http_read_timeout)`（多行折行）              | +4/−1    | 字段上一行  |
| `tests/service/profiles/models/test_loader.py` | `test_load_minimal_profile` 断言 `http_read_timeout == 300.0` → `630.0`                                   | +1/−1    | 行内注释   |

R1 自查（必答）：业务语义只有"默认值 630"一条，无法外置到定制模块（默认值必须是 schema 字段  
本身默认值，loader/TUI 只能引用它）。上游接触面已压到极小：4 个文件共 9 行新增，无新模块、无  
新依赖、无行为分支；消费端零改动。选择"修改上游默认值"而非旧方案的"消费端映射"，因为旧方案  
为规避改默认值引入了 4 处接线 + 定制模块 + 环境变量开关 + 降级吞错，而收益（保留显式 300 用户  
的 300、可灰度）不足以抵偿复杂度；且默认值语义上就是 630（略大于服务端 600 秒）。逐行归属结论  
（R1 细则二）：4 处均为"默认值/断言"本身，均无领域逻辑可挪入定制包。

## 对上游隐式行为的假设

1. `ModelProfile.http_read_timeout` 是纯 dataclass 字段默认值，无其他校验/归一化覆盖该默认值  
   （`schema.py`、`serializer.py`）→ 若上游引入校验或按 provider 的默认值，需重评。
2. `loader.py::_parse_profile` 用第三个参数作为"缺省值" → 改为 `ModelProfile.http_read_timeout` 后  
   YAML 缺省与 dataclass 默认同源；若上游改为按字段名查表，该接线失效需重评。
3. `serializer.profile_to_dict` 省略等于默认值的字段 → 默认改为 630 后，省略语义随之变：默认  
   profile 不写出 `http_read_timeout`，显式 300 会写出 300。若上游改为总是写出该字段，行为兼容。
4. `screen.py::_build_profile_from_form` 在留空时用 `or "300.0"` 兜底 → 改为 schema 默认值后，  
   TUI 保存与 YAML 加载一致；若上游表单改为校验必填或移除该字段，接线失效需重评。
5. 所有消费端（`clients.py` 的 `httpx.Timeout`、`builder.py`/`tools.py`/`agent_node_build.py` 的  
   看门狗、`one_shot.py` 的 side call、`features/buddy`、`session_title`）都直接读取  
   `profile.http_read_timeout`，不做独立默认值 → 若上游在消费端另设默认值，映射失效需重评。

## 定制点登记预告

| id                                                   | 落点                                           | marker 锚                                                                     | 预期计数 | anchor                                         | risk | removal_condition                                                  |
| ---------------------------------------------------- | -------------------------------------------- | ---------------------------------------------------------------------------- | ---- | ---------------------------------------------- | ---- | ------------------------------------------------------------------ |
| stream-stall-timeout:schema-default-read-timeout     | src/chrys/service/profiles/models/schema.py  | AIxCoding stream-stall-timeout: legacy 300s default raised to 630s           | 1    | `ModelProfile.http_read_timeout` 字段默认值         | 中    | 〔上游等价〕上游默认 `http_read_timeout` 调整为 ≥630s 时提请对比裁决；〔政策变更〕超时默认策略变更时提请 |
| stream-stall-timeout:loader-schema-default           | src/chrys/service/profiles/models/loader.py  | AIxCoding stream-stall-timeout: follow the dataclass default                 | 1    | `loader._parse_profile` 的 `_coerce_float` 默认参数 | 中    | 〔上游等价〕上游 loader 改为引用 schema 默认值时提请退役；〔政策变更〕默认值策略变更时提请              |
| stream-stall-timeout:tui-schema-default-fallback     | src/chrys/app/tui/screens/models/screen.py   | AIxCoding stream-stall-timeout: blank field falls back to the schema default | 1    | `_build_profile_from_form` 的留空兜底               | 中    | 〔上游等价〕上游 TUI 改为引用 schema 默认值时提请退役；〔政策变更〕默认值策略变更时提请                 |
| stream-stall-timeout:upstream-test-default-assertion | tests/service/profiles/models/test_loader.py | AIxCoding stream-stall-timeout: schema default                               | 1    | `test_load_minimal_profile` 的默认值断言             | 低    | 〔上游等价〕上游测试默认断言调整为 630 时提请退役；〔政策变更〕默认值策略变更时提请                       |

### 退役记录

| id                                          | 原落点                                                   | 退役日期               | 依据                                                                |
| ------------------------------------------- | ----------------------------------------------------- | ------------------ | ----------------------------------------------------------------- |
| stream-stall-timeout:http-read-timeout      | src/chrys/service/llm/clients.py                      | 2026-12-24（方案简化撤回） | 旧方案「消费端映射」被本版「源默认值单一来源」取代；接线块连同 marker 一并还原，id 永不复用。见本文件修订记录与 ADR |
| stream-stall-timeout:builder-watchdog       | src/chrys/orchestration/engine/build/builder.py       | 2026-12-24（方案简化撤回） | 同上，接线块连同 marker 已还原；id 永不复用                                       |
| stream-stall-timeout:sub-agent-watchdog     | src/chrys/orchestration/sub_agents/tools.py           | 2026-12-24（方案简化撤回） | 同上，接线块连同 marker 已还原；id 永不复用                                       |
| stream-stall-timeout:workflow-node-watchdog | src/chrys/orchestration/workflows/agent_node_build.py | 2026-12-24（方案简化撤回） | 同上，接线块连同 marker 已还原；id 永不复用                                       |

## 风险与最坏情况

- 最坏情况：上游升级后 `loader.py` 或 `screen.py` 的引用被上游改回字面量，默认值出现分歧  
  （schema 630 vs loader 300）。由 marker 登记 + `gen_customizations.py --strict` 对账及本项目  
  行为锚定测试（`aixcoding/tests/stream_stall/test_default_timeout.py`，直接断言 loader 缺省加载  
  = 630、消费端 = 630）发现；升级时按 4 个 anchor 逐项核对。
- 默认值变为 630 后，未显式配置 `http_read_timeout` 的既有 profile 等待窗口由 300 秒变 630 秒  
  （含 `write`/`pool` 读超时与 side call 的 client 读超时）；更长的失败等待，但错误分类与重试  
  逻辑不变。若需恢复 300（或 600），在对应 profile 显式写 `http_read_timeout: 300`（或 `600`）即可
  （无需代码回滚）。
- 回滚：把 4 个文件的对应行还原（schema 默认值回 300、loader 回字面量 300、screen 回 `"300.0"`、  
  上游测试断言回 300），或发布前一并回退本批次 PR；无需数据迁移。

## ADR 判定

- ① 有被认真考虑但否决的备选方案（A/B/C）→ 是；
- ② 撤销代价高（依赖方向/目录落点/数据格式/对外契约）→ 否（改默认值，回滚为改回数值）；
- ③ 约束未来工作模式、后来者会问"为什么改上游默认值而非消费端映射"→ 是；
- ④ 依赖上游非公开接口或行为（loader/TUI 的默认入口、消费端读取同一 profile 字段）→ 是。

任一"是" → 出全局 ADR：`standards/adr/stream-stall-timeout--schema-default-630.md`（取代  
`standards/adr/stream-stall-timeout--legacy-300-to-600.md`）。

## 修订记录

- 2026-12-24：按同行评审（Request Changes，快照 4d72d001）修订——S2 回滚口径、行数口径、B1 环境  
  变量规则、B2 真实构建入口回归测试、D1 型号订正（旧方案，已撤回）。
- 2026-12-24：方案简化为「源默认值单一来源」——撤回消费端 4 处映射与定制模块 `stream_stall.py`；  
  R2 清单改为 schema/loader/screen/test_loader 4 文件（`+9/−4`）；新增 loader/TUI 引用 schema  
  默认值、上游断言同步 600；环境变量开关、detail 日志与降级机制随方案撤回；登记表改为 4 新点 +  
  4 条退役记录。R2 清单变更，待责任人重新签认。
- 2026-12-25：按责任人指示默认值 600 → 630（略高于服务端网关 600 秒，使服务端超时错误先送达，  
  客户端看门狗为 30 秒后的外层兜底）；R2 文件清单与行数不变，仅默认值/断言数值与文档说明随之更新，  
  ADR 改名 `stream-stall-timeout--schema-default-630.md` 并重新签认；`requirements`、`test-plan`、
  测试断言（含用例名）同步 630。
- 2026-12-25：按第三轮同行评审（Request Changes，快照 41bcb1c0）修正波及面对比（S2）：原写"波及面
  与旧方案相同"不准确，改为逐项列出 `read`/`write`/`pool`、看门狗与直接读取 profile 字段的辅助等待
  （审批、标题、上下文、`side_question`、`buddy`）一并 300→630；R2 清单未变，设计正文更正按 R10
  不触发重签。S1（TUI 清空后占位显示 300）责任人 2026-12-25 明确不修。
- 2026-12-25：复核措辞订正——旧方案接线数为 4 处接线（`clients.py` 的 `read` 映射 + 3 个看门狗构造点
  `builder.py`/`tools.py`/`agent_node_build.py`），此前误写为「4 处看门狗」；R2 清单未变，不触发重签。
