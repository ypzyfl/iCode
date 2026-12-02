# 任务清单：客户端对接模型并发排队（model-queue-client）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**已签认并实施至 v1.6；v1.7 已实施、未提交**（2026-12-02）：v1.7（排队帧按内容识别，排队状态进日志）按责任人指示
走微改动路径，代码与测试在分支 `main_aixcoding_cli_0.35.4_lhc` 的工作区，验证与待办见文末「变更单 v1.7」节。
此前（2026-11-26 更正，原行停留在首稿口径）：design 与 ADR 签认于 2026-11-18，v1.1 主动取消（11-19 重签）、
v1.2 请求体 request_id、v1.3 改用 `Chrys-Request-Attempt-Id` 请求头（回退 v1.2 上游测试改动）、v1.4 接线归位、v1.5 cancel 凭据同源、
v1.6 cancel 传输同源（verify/代理旁路，PR #154 评审 M1）。逐单验证见 verification.md 与 design 各变更单；2026-11-26 起 PR #154
独立评审 + 推送后 AI 复评作为本批第二评审来源。

## 待办

- [x] 需求与方案比选（N1 选定，UI 拆第二批）
- [x] 起草 requirements.md / design.md / test-plan.md / plan.md
- [x] 起草 ADR（`model-queue-client--queue-frame-interception`）
- [x] 按独立评审修订：改 E' 方案（撤销 `_legacy.py` 改动）、补 stall 看门狗续活、补 kernel 档死路论证、测试改走生产入口
- [x] 责任人签认 design.md 与 ADR（2026-11-18）
- [x] 实现定制包 `src/chrys/service/aixcoding/llm_queue/`（v1.0 起，至 v1.6）
- [x] 一处上游接线（`chat_completions/client.py`）+ AIxCoding 标记（E' 已撤销 `_legacy.py`）
- [x] 定制测试 `aixcoding/tests/llm/`（8 条，含心跳与回退锚定）
- [x] verification.md 记录命令与输出
- [x] self-review.md（独立子代理评审：2 blocker 已修，复审通过）
- [x] 本地提交（7a33a816）+ 自审修复提交
- [x] 责任人重签 design.md（R2 增列 manifest、行数改 +10/−0；后续 v1.1–v1.6 逐单重签）
- [x] 责任人签认 self-review.md（2026-11-18 首轮；v1.2–v1.6 补轮见 self-review 2026-11-26 节）
- [x] 第二批 UI 批次（`model-queue-progress`，已独立成批）

## 挂起与备忘

- 第二批 UI（排队进度提示）方案未定：新增事件类型需再动 3 个上游文件，须单独立批次设计。
- `QUEUE_FULL` 重试阶梯保持现状（3/7/15…），与网关文档建议的 2/5/10×3 不同，已记录为非目标。

## 变更单 v1.1：排队中主动取消（2026-11-19）

> 契约：`ModelQueueFrontend.md` §3.6、`LlmRequestFlow.md` §5。原非目标撤销，需求与设计见
> requirements.md / design.md 的「2026-11-19」章节。

- [x] requirements 追加（目标 4/5/6、非目标、7 条验收）
- [x] design 追加变更单（方案、假设 6 条、定制点 `queue-cancel`、风险；R2 实际 +28/−9、manifest +14/−1 已回填）
- [x] test-plan 追加覆盖矩阵（10 条 + 降级路径）
- [x] **责任人重签 design.md**（2026-11-19）
- [x] 实现 `src/chrys/service/aixcoding/llm_queue/queue_cancel.py`
- [x] `client.py` 接线（tracker 构造 / `on_status` 包装 / `finally` 取消）
- [x] 定制测试 `aixcoding/tests/llm/test_model_queue_cancel.py`（29 条，`aixcoding/tests/llm` 49 passed）
- [x] mock 网关补 cancel 接口（`mock_server/model_concurrency_verify/mock_gateway.py`，仅本地验证资产）
- [x] verification.md 追加验证节（含 ACP 真实中断实测 + Smart Test 环境性失败的诚实记录）
- [x] self-review 追加一轮（2 轮独立子代理评审 + 3 项破坏实验）

## 变更单 v1.4：上游接线归位压缩（2026-11-24）

> design v1.4 已签认后实施；网关无法感知客户端断连（2026-11-24 责任人裁决），取消链路永久保留。

- [x] client.py 四处接线压缩（导入注释收敛 / tracker 收 sdk / `wire_queue_callback` / `close_stream_and_cancel` 撤销 finally 嵌套改写，保留降级关流分支）
- [x] `queue_cancel.py`：sdk 参数、两个新 helper；`__init__.py` 导出
- [x] `test_model_queue_cancel.py` 改用 sdk 替身；wait 清单刷新（6 条重开均为默认 `unresolved`）
- [x] 实测回填：client.py 相对 base **+30/−1**（v1.4 表）；gen_customizations --strict / ruff / ty 三平台全绿
- [ ] 责任人确认 v1.4 实施回填（净行数高于预估的降级分支说明）

### 阻塞与待确认

- design 重签完成前不进入实现（R10）。
- 联调前需用真实 profile 核对 `base_url` 形态能否推导出 cancel 地址（design 假设 3，最大外部依赖）。
- 2026-11-25：progress 批 v1.4 复用本批 `QueueRequestTracker.request_id` 透传 ACP `requestId`（tracker 转发时回填 `QueueStatus.request_id`），本批代码无改动；见 `../model-queue-progress/design.md` 变更单 v1.4。

## 变更单 v1.7：排队帧按内容识别，排队状态进日志（2026-12-02）

> 责任人指示直接实施（微改动路径：无上游文件改动，不新建批次目录）。背景与方案见 design.md 文末变更单 v1.7，
> 需求见 requirements.md 的 2026-12-02 追加节。落在分支 `main_aixcoding_cli_0.35.4_lhc`。

- [x] `queue_frames.py::queue_position`：第一道门由「`choices` 非 null 即数据帧」换成「`choices` 带模型输出即数据帧」
- [x] `guard_queue_frames`：每个排队帧 detail INFO；位置变化模块 logger INFO + 主卷一条；放行 / 拒绝主卷各一条
- [x] 定制测试：`test_model_queue_frames.py` 由 15 个测试函数（16 例）增至 27 个（36 例）；原「`choices=[]` 即不识别」参数撤销
- [x] 反向验证：改前实现下 11 failed / 25 passed
- [x] ruff check / format、ty 三平台、gen_customizations --strict、check_docs、--closure、check_import_boundaries、等待清单守护
- [ ] `verify.py --smart --paths`（结果回填 verification.md）
- [ ] 责任人裁决：主卷 `aixcoding.llm_queue` 记录的归类（用户功能事件）是否成立；design.md 是否按其头部说明重签
- [ ] 提交（git 写操作逐条授权）→ 双 AI 精简评审 → PR
- [ ] 与网关确认：放行帧是否也带 `choices` 数组（不带则本分支仍以 `'choices' is NoneType` 失败，见 design v1.7 已知限制）

## 变更单 v1.8：ACP 队列通知原样透传（2026-12-02）

> 责任人指示"本版本也要原样透传"。设计与边界见 design.md 变更单 v1.8。

- [x] `QueueStatus.raw` 与 `queue_position` 填充（位置 / 放行 / 拒绝帧体）
- [x] 放行帧识别与"只通知一次"；首个数据帧不再重复通知
- [x] `GatewayQueueStatus.raw` 与发布器；ACP 载荷 spread（同键以网关为准）
- [x] 测试：两个队列文件 66 passed；ACP 五处期望改为网关原词，新增逐字透传 / 放行帧三例
- [ ] 门禁复跑（ruff / ty×3 / 定制套件 / 登记对账 / 等待清单）与提交推送
- [ ] 与桌面端确认按网关原词渲染（`QUEUED` / `RUNNING` / 拒绝体字段）；不兼容时 revert 本单
