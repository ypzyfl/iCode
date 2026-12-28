# 自评审记录：流式看门狗默认超时 300 秒提升为 600 秒（stream-stall-timeout）

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-23
- 确认意见：无特殊意见
- 评审 AI：Kimi-K3.2-Flash
- 开发 AI：DeepSeek-V4.1-Flash

> 记录档：签认一次，后续追加评审记录不触发重签。
>
> 留痕：2026-12-24 同行评审（D1）核实，本文件头部「评审 AI / 开发 AI」两行原始记录有误——原记评审 AI Step-5（WorkBuddy 独立评审会话）、开发 AI WorkBuddy（DeepSeek-Pro）——实际为评审 AI Kimi-K3.2-Flash、开发 AI DeepSeek-V4.1-Flash（与 plan.md、PR 描述一致），已经责任人李海潮确认订正。

## 2026-12-23 评审结论：通过

- 轮次：2 轮（每轮 = 评审 + 修复 + 复审）
- 方案与实现评估（技术评审摘要）：
  - 大方向表态：方向对——上游把同一个 `http_read_timeout` 分散映射到 4 个消费构造点，  
    在消费端映射点接纯函数，是不改上游默认值（会连带影响 loader 默认值与既有上游断言）前提下侵入最小的路径。
  - 关键决策逐条意见（4 条）：
    1. 消费端映射（方案 D）而非改 loader/schema 默认值（方案 A）｜同意否决 A：loader 默认值同时喂 side call  
       且上游测试断言 300.0，改默认值波及面更大。
    2. 必须连带改 `clients.py` 的 `read`（否决只改 3 处看门狗）｜同意：`httpx.Timeout.read` 也是 300s，  
       只抬看门狗会在 300s 先抛 `ReadTimeout`，有效窗口不变；代价（client 级共享）已在 B1 处置中显式承认为已知波及面。
    3. 判定规则 `value == 300.0 → 600.0`（非 `max(value, 600)`）｜同意：300 与旧默认不可区分，一并抬升；  
       显式 120/900 保留；600 对齐服务端 600s 超时窗口，有业务依据（design 定案）。
    4. 环境变量全局覆盖 + `None` 透传｜同意：提供免改 profile 的灰度与即时回滚（`env=300` 恢复旧行为）。
  - T1-T4 要点：需求边界清楚（不改服务端/重试/默认值）；4 处接线与上游符号传播语义一致；  
    映射只在 client/agent 构建时执行，非热路径；最大演进脆弱点是上游重构令接线静默回退，已以 detail 日志补齐可查性。
  - 临时项与例外：非临时 hack；回滚路径为删 4 处接线块或 `AIXCODING_STREAM_STALL_TIMEOUT=300`，  
    副作用（非流式请求 `read` 一并 300→600）已写入 requirements 非目标 / design / ADR 并接受。
- blocker 处置（3 条，责任人拍板「按推荐来」）：
  - **B1**（`clients.py` 的 `read` 为 client 级共享，`get_final_response(stream=False)` 忽略 `timeout`，  
    非流式 side call 的 300s 实际变 600s，与 requirements 冲突）→ 拍板选①：requirements 非目标与验收第 7 条  
    精确改写为「`connect`/`write`/`pool` 与流式 side call 进展超时不变；非流式 `read` 随主路径一并 300→600」，  
    design/ADR 同步；新增 `test_upstream_anchors.py::test_non_streaming_side_call_ignores_timeout_and_relies_on_client_read` 锁定该事实。  
    验证：`uv run pytest aixcoding/tests/stream_stall -q` → 27 passed。
  - **B2**（4 处接线 `except Exception` 零痕迹吞错，违反 §9 降级可查，且看门狗测试测不到接线回退）→  
    4 处 `except` 块各补一条 `aixcoding.detail.stream_stall` 级别 5、`exc_info=True` 的 detail 日志  
    （不依赖被 import 的定制模块），design 风险节与 test-plan 表述同步修正为「接线存在性由 marker 对账保障、  
    运行时回退写 detail 日志可查」；`test_wiring_fallback.py` 增加日志断言（级别 5、含堆栈、主日志卷无输出）。  
    验证：同上一命令 27 passed；ruff/format/ty 三平台通过。
  - **B3**（test-plan 引用不存在的用例名、env 覆盖「两处同时生效」与验收第 7 条缺行为测试）→  
    覆盖矩阵改引真实用例名；新增 `test_env_override_reaches_client_read_timeout`（经 `create_client` 断言  
    `timeout.read == 777.0`）；`connect`/`write`/`pool` 断言归位到 `test_client_read_timeout_is_600_for_default_profile`；  
    验收第 7 条随 B1 拍板同步。验证：用例名逐一核对存在、矩阵与测试一一对应。
  - 第 2 轮增量复审：B1/B2/B3 修复全部到位、无新语义矛盾；另发现 1 条 nit——`test_only_read_timeout_is_remapped`  
    与 `test_client_read_timeout_is_600_for_default_profile` 完全重复，已删除重复用例并更新矩阵（27 passed）。
  - 修复验证：`uv run python aixcoding/tools/verify.py --smart --paths ...` → upstream 8163 passed，  
    唯一失败 `test_package_trust` 字节码缓存用例在干净 HEAD 副本上同样复现（环境既有问题）；  
    custom 49 条为既有环境失败（macOS 打包/内网安装脚本/原生二进制产物）；  
    `test_layering.py` 223 passed；`check_docs.py` OK；`gen_customizations.py --strict` 本批 4 marker/4 登记一致。
- 未修项（次要问题，责任人拍板不修）：
  - S1｜`stream_stall.py` 非法环境变量只写级别 5 detail 日志、用户不易察觉未生效｜不修理由：验收第 4 条已明确  
    「不写主日志卷」，detail 日志已满足 §9 可追溯；若改为 WARNING 需同步改验收标准，收益不抵成本。
  - S2（措辞：side call 的 300s 非「总超时」而是每次等待的进展超时）｜已随 B1 修文档时一并修正，不留存。

## 2026-12-24 方案简化记录（非评审结论）

责任人拍板撤回原「消费端 4 处映射 + 定制模块 `stream_stall.py`」方案，改为「schema 默认值单一来源」
方案（见 design.md 修订记录与 ADR-stream-stall-timeout--schema-default-630）。本节以上全部评审结论、
blocker 处置与未修项仅对旧方案生效，随旧实现一并撤回，不再适用于当前代码。

- 新方案实现：`schema.py` 默认 600 + `loader.py`/`screen.py` 引用 `ModelProfile.http_read_timeout` +
  上游 `test_loader.py` 断言同步 600.0；旧 4 处接线、定制模块、旧定制测试目录已删除；新定制测试
  `aixcoding/tests/stream_stall/test_default_timeout.py`（8 条行为锚定）。
- 验证：见 verification.md「2026-12-24 方案简化（默认值单一来源）」节。
- 新方案的双 AI 自审：待责任人安排（评审 AI 须与开发 AI 不同）；评审结论将在本节之后追加。

## 2026-12-25 默认值数值调整（非新评审结论）

按责任人指示，默认读超时由 600 秒调为 630 秒（略高于服务端网关 600 秒，使服务端超时错误先送达，
客户端看门狗为 30 秒后的外层兜底）。改动仅为数值与说明同步，方案结构、4 个上游改动文件与定制点
集合均不变：

- `schema.py` 默认 `630.0`；`loader.py`/`screen.py` 仍引用 `ModelProfile.http_read_timeout`（无需改动）；
- 上游 `test_loader.py` 断言 `630.0`；`test_default_timeout.py` 断言 `630.0`（默认值用例改名
  `test_model_profile_default_read_timeout_is_630`）；
- ADR 改名 `stream-stall-timeout--schema-default-630.md`，`design.md` 与新 ADR 待责任人重新签认。

本节以上评审结论（含旧方案的 blocker 处置）仍仅对当时方案/实现生效，不构成本次数值调整的评审。

## 2026-12-25 第三轮同行评审处置记录（非双 AI 自审结论）

同行评审（Request Changes，快照 41bcb1c0）指出三项，处置如下：

- S1｜`screen.py:1001-1002` 控件初值与占位仍为字面量 `"300.0"`，用户清空字段后占位提示 300 而保存
  回退 schema 默认值 630｜责任人 2026-12-25 明确不修；保存逻辑 `_build_profile_from_form` 已引用
  `ModelProfile.http_read_timeout`，实际保存值正确，仅占位提示文字不一致，不改上游文件。
- S2｜`design.md` 与 ADR 中"波及面与旧方案相同"不准确；`plan.md` 与 ADR 的"待重签"字样过期｜已修正为
  逐项对比（`read`/`write`/`pool`、看门狗与直接读取 profile 的辅助等待一并 300→630；旧方案仅改
  `read` 与看门狗）；R2 清单未变，不触发重签。
- B1｜现方案缺少适用的双 AI 自审｜待独立 AI（非开发 AI DeepSeek-V4.1-Flash）评审后，于本文件追加
  评审人、轮次、技术评估、问题处置与复验结果（见下一节）。

## 2026-12-25 评审结论：通过（现方案双 AI 自审，第 1 轮）

- 评审 AI：MiniMax-M4（独立于开发 AI）；开发 AI：DeepSeek-V4.1-Flash
- 评审对象：`schema.py` 默认值单一来源方案（提交 41bcb1c0）+ 本轮 S2 文档更正；覆盖 schema、YAML loader、
  TUI 保存与共享超时影响
- 轮次：1 轮（评审 → 无 blocker 修复；建议项按责任人裁决不修，未产生修复增量，故无复审轮）
- 方案与实现评估（技术评审摘要）：
  - 大方向表态：方向对——默认值只应有一处，改源头比旧方案「4 处消费端映射 + 定制模块 + env 开关 +
    全吞错降级」耦合更低；代价是波及面更广（所有读 `profile.http_read_timeout` 的消费端一并 300→630），
    必须靠文档如实列明，本轮 S2 已补齐。
  - 关键决策逐条意见（4 条）：
    1. 改 schema 默认值而非消费端映射｜同意；权衡反转条件是「需要按 profile 灰度或保留显式 300 语义」，
       当前需求已接受无灰度。
    2. 630 而非 600｜同意，有业务依据（网关 600 + 30 余量）；成立前提是客户端计时起点不晚于网关，
       网关排队场景仍可能客户端先触发，属已记录残余风险。
    3. loader / TUI 以类属性 `ModelProfile.http_read_timeout` 引用｜同意；证据 `schema.py:27` 为普通
       `@dataclass`（非 slots、非 default_factory）；若上游改 slots，类属性访问会拿到 member descriptor，
       须改为公共常量（design 假设 1 未点明，建议后续补一句）。
    4. 不提供 env 覆盖与消费端回退｜同意；回滚 = 改回数值或逐 profile 显式配置。
    - 独立复评被否决备选 B（只改 schema）：同意否决——`loader.py:256` 的字面量会让 YAML 缺省仍回 300，必须同改。
  - T1-T4 要点：需求边界清楚（不改服务端/重试/错误分类）；实现保真——`loader.py:257` 经 `_coerce_float`
    （`loader.py:56-69`）显式值优先、非法值仍抛 `ModelProfileLoadError`；`screen.py:2431-2434` 留空回退，
    新建流程 `screen.py:1950` + `1440` 写入真实值；`serializer.py:24-36` 默认省略、显式值写出；三条生产
    看门狗路径均传 profile 值（`builder.py:1084`、`tools.py:1033→2060`、`agent_node_build.py:524/577`），
    `bindings.py:169` / `kernel_policy.py:105` 的 300.0 仅为未传参兜底；`clients.py:494-498` 的
    read/write/pool 同源、connect 独立；辅助等待（`judge.py:460` 绝对审查期限、`judge.py:511`、
    `review_types.py:116-123`、`session_title/updater.py:567`、`last_words.py:1941`、
    `context_management.py:477`、`side_question.py:187`、`buddy/replies.py:149`、`screen.py:1830`）
    一并 300→630；`model_list.py:62,304,584` 用自有超时不受影响；无热路径开销；升级冲突面 4 文件 9 行。
  - 临时项与例外：无临时/降级改动、无异常吞噬；R2 4 文件逐项一致、R3 标记齐全；无第三方依赖变化；
    `docs/en` / `docs/zh-Hans` 未记载该字段，无需同步用户手册。
- blocker 处置：无 blocker。
- 未修项（次要问题，责任人拍板不修）：
  - F1｜`screen.py:1830` TUI 连接测试同样取 `profile.http_read_timeout`（300→630），design / ADR /
    requirements 波及面清单未列｜不修理由：责任人 2026-12-25 裁决不修；属同一共享默认值的必然波及面，
    不影响正确性。
  - F2｜`test_default_timeout.py:123-136` 手动构造 `TurnBindings` 并显式传值，三条生产接线若被上游重构
    丢弃会回落类级 300.0 而测试仍绿，且这三条路径的 marker 已随旧方案退役、`gen_customizations` 不再
    对账｜不修理由：责任人裁决不修，登记为已知盲区——接线回退只能靠上游自身测试与升级时人工核对发现。
  - F4（S1）｜`screen.py:1001-1002` 控件初值/占位仍为 `"300.0"`，清空后提示 300 而保存回退 630｜
    不修理由：保存值正确，仅占位提示文字不一致；不改上游文件，R2 保持不变。
  - F5｜本地 `git diff 94acea8b..HEAD` 会多出 2 个与本 PR 无关的文件（`app/aixcoding/update/dialog.py`、
    `aixcoding/tests/auto_update/test_dialog.py`）：base `94acea8b`（#196 merge）不是 HEAD 的祖先，分支
    基于 `bc8748e0`（#195）｜不修理由：属核对口径问题，PR 文件清单以 GitHub diff / merge-base 为准；
    合并前需确认是否合入 main 最新。
  - F3｜`requirements.md:70-71`「显式写了 300 的 profile 保持 300」只在字段仍落盘时成立（旧版本显式 300
    等于旧默认，会被 `serializer` 省略写盘，升级后与「从未配置」无法区分、变 630）｜已修复：按责任人
    2026-12-25 确认的替换文本改为三种情况（未落盘→630；磁盘 300 保持并写盘；恢复 300 需显式配置）。
    增量复审：措辞与 `serializer.py:24-36`（等于默认省略）、`loader.py:56-69`（显式值优先）逐句一致；
    复跑 `check_docs.py --closure` OK、`gen_customizations.py --strict` OK（168 登记 / 255 marker）。
- 复验（评审侧独立运行）：
  - `uv run --no-sync python -m pytest aixcoding/tests/stream_stall tests/service/profiles/models/test_loader.py tests/service/profiles/models/test_serializer.py -n0 -q --tb=short`
    → 99 passed（含本批 8 条定制用例）。
  - `uv run --no-sync python aixcoding/tools/check_docs.py --closure` → `check_docs: OK`
    （42 ADR / 66 design / 65 self-review）。
  - `uv run --no-sync python aixcoding/tools/gen_customizations.py --strict` →
    `check OK — 168 registration row(s) / 255 marker(s) across 30 design(s), 31 retired id(s), 0 warning(s)`。
- 评审 AI 声明：本评审为独立第二 AI 评审（MiniMax-M4），与开发 AI（DeepSeek-V4.1-Flash）不同源；
