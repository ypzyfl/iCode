# 任务清单：排队进度提示（model-queue-progress）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**实现、自审与实现评审完成（2026-11-18）**，提交 `43b005a5`。R2 首版 16 文件约 126 行；
2026-11-20 按独立评审 C1/C7 回填为 **17 文件，实测约 +191/−7**（含 manifest）。
实现评审的 2 个 blocker（放行后文案不释放、ACP 去重跨会话串号）已修；
2026-11-20 补 5 条前端轮次边界锚定（CLI TurnStarted / ACP 跨会话去重 / TUI handler→presenter / presenter→view / view adapter→WaitingRow）。

**2026-11-24 归位改造（design v1.3，已签认后实施）**：事件类移出 types.py、construction 工厂化、ACP 判重入包（claim/confirm）、CLI 体入包；净表实测 **16 文件 +198/−9**（上游 src 14 文件 +162/−7），并修复 PR #151 评审缺陷 1（ACP TurnStarted 重置）。验证见 verification.md 同日节。

**2026-11-25 变更单 v1.4 已签认并实施完成**：ACP 载荷加 `requestId`（D1 带 / D2 加 / D3 补，签认日 2026-11-25）。
id 取 `QueueRequestTracker.request_id`（应答尝试的 `Chrys-Request-Attempt-Id`），tracker 转发时回填
`QueueStatus.request_id` → 事件 → ACP 挂点；去重键 (requestId, position)；`frontend-api.md` 补契约（登记行
`frontend-api-doc`）；新增《模型排队桌面端透传说明.md》。验证：定制 77 + wait 57 + 上游 ACP 683 passed、
ruff/ty 三平台/check_docs/gen_customizations --strict 全绿；实施中修复 confirm 漏传 request_id 的去重失效缺陷。
详见 verification.md 同日节。

**2026-11-25（二）v1.5 + v1.6 已签认并实施完成**：方法名 `queue_status`（线上一致 `_queue_status`）、
相位布尔对 `(released, rejected)` 每帧必填、第三帧拒绝（TIMEOUT 在 guard 转译点先通知后抛；
CANCELLED 不通知）。**QUEUE_FULL 耗尽挂点延期**（kernel/loop.py 重试机制深处，超 v1.6 规模，
按开放项预授权上报；规范已支持）。验证：定制 81 + wait 57 + 上游 ACP 683 passed、ruff/ty/check_docs/
gen_customizations 全绿；详见 verification.md 同日（二）节。

**2026-11-25（三）v1.7 已实施并提交（`9e5ebdf3`；2026-11-26 更正原"未提交"）**：相位布尔对合并为单字段 `status` 三态
**中文枚举**（排队中/放行/拒绝），协议规范升 v1.1。仅 `queue_notify.py` 载荷构造 + 测试断言 +
frontend-api.md 契约行；server.py 零改动。定制 81 passed、ruff/ty/check_docs/gen_customizations 全绿。

**2026-11-26 v1.8 已实施（责任人签认，签认时裁定：中断语义 + toast「用户已取消排队」）**：
重试后再排队可见性修复（`panel.py::_turn_waits` 带文案即等待 + `QueueNoteChanged` 消息补 sync 接线）
+ TUI 取消排队按钮（定制包 `app/aixcoding/tui/queue_cancel_button.py`，同行浮动；screen.py `@on` 处理器
→ toast + `action_interrupt`，出队走既有 client 批链路）。实施核正两处见 design 修订记录（处理器落点
event_handlers→screen.py；sync 缺口补 `QueueNoteChanged`）。测试为两个新文件
（`test_queue_note_row.py`、`test_queue_cancel_button.py`）。**本机无 uv 环境，仅 py_compile 语法级自检
与 marker 计数核对；全套门禁与测试待 CI 执行后回填 verification.md。已提交（`f166f019`，2026-11-26 更正）。**

**2026-11-26 v1.9 已实施（PR #154 独立评审修复批，责任人裁决"根据评审结果修复"）**：R2 顶层表回填
panel.py + 两个 v1.8 新测试文件、frontend-api.md QUEUE_FULL 口径更正、construction.py 恢复无关折叠、
`model_concurrency_queue/` 文档迁入本批目录（两件避撞名更名）、`pr/` 评审记录退未跟踪、本批活文档清扫
（requirements/test-plan/plan 旧口径、v1.7 补 ADR 判定节）。纯文档与移动；client 批 v1.6 同日处理代码面（M1）。

## 下一步（接续入口）

1. 真实网关 + 桌面端联调：桌面端**先双注册** `_queue_status` 与 `_chrys/queue_status`，再上含 v1.5 的
   iCode 构建（顺序不可倒）；按 `requestId` 消费、rejected 横幅；拒绝场景用网关小 `max_wait_time` 复现
2. QUEUE_FULL 耗尽通知（v1.6 延期项）：待责任人需要时另立挂点方案（wire 重试层，需新一轮 R2 报批）
3. 双 AI 自审（self-review 追加一轮）与 PR 组装（§7 交付报告；含 v1.4–v1.6 全部增量）

前置批次 `../model-queue-client/` 已完成并提交（design/ADR/self-review 均已签认），本批次依赖其 `src/chrys/service/aixcoding/llm_queue/queue_frames.py` 与 `chat_completions/client.py` 的接线；续接时先读该批次的 plan.md 与 verification.md。

## 待办

- [x] 数据通道调研（EventBus 不可达；两条既有上行通道）
- [x] 起草 requirements / design / test-plan / plan / ADR
- [x] 责任人签认 design.md 与 ADR（2026-11-19；2026-11-20 R2 回填后待重签）
- [x] 定制包 `src/chrys/kernel/aixcoding/queue_progress/`（文案分支）
- [x] 13 处上游接线 + `AIxCoding queue-progress:` 标记
- [x] 定制测试 `aixcoding/tests/llm/test_model_queue_progress.py`
- [x] verification.md + self-review.md
- [x] 本地提交（`43b005a5`）
- [x] 2026-11-20 补前端轮次边界锚定（C0）
- [x] 2026-11-20 回填 R2 实测行数 + manifest 行（C1/C7，待重签）
- [x] 2026-11-24 归位改造（design v1.3）：A 事件类出 types.py / B construction 工厂化 / C ACP 判重入包+TurnStarted 重置 / D CLI 体入包；`queue_notify.py`、`cli/queue_line.py` 落位；实测回填净表
- [x] 2026-11-25 v1.4（requestId 透传）：签认（D1带/D2加/D3补）→ 实施 → 验证（77+57+683 passed）→ 文档同步；待联调与双 AI 自审
- [x] 2026-11-26 v1.8（重试后再排队可见 + TUI 取消排队按钮）→ v1.9（PR #154 评审修复批）
- [x] 2026-11-26 v1.10（PR #154 CI 红修复）：Textual 无 `right`/`bottom` CSS → `pin_fixed_placement` 行内钉位；
      取消测试文件 ruff format；`_post_cancel` 等待清单行重生成；CI 复跑待推送后确认

## 挂起与备忘

### 2026-11-30 本地分支整合

- 目标：将 `origin/main_aixcoding_cli`（`a5eaba94`）整合至 `main_aixcoding_cli_0.38.0`
  （起点 `b2327b46`），完整保留默认分支定制功能与目标分支 0.37 底层机制；不提交、不推送。
- [x] 逐点整合 panel、construction、session_host、clients、prompt 测试替身与等待清单六处冲突。
- [x] 恢复候选会话排队回调回归：修复前普通会话通过、恢复会话错误绑定 current；改用 target.session_id。
- [x] 刷新等待清单，核对重新打开的规则（3154 waits，仅 2 条调用表达式变化；原规则均 unresolved）。
- [x] 排队/聊天/等待清单集中回归 323 passed、30 skipped；Ruff、format、ty 三平台、登记严格对账通过。
- [ ] 上游测试替身扩围：`tests/support/initialization_build.py::_client` 不接受 on_queue_status；
  design.md 末尾已呈报 +4/−1 行申请，待责任人重签后实施。
- [ ] Smart Test 整体结论与完整定制测试剩余失败处置；证据追加 verification.md。
- 本次仍基于 0.37.0，尚未合入上游 0.38 release tag。

- `queueSize` 不进 TUI/CLI 文案（2026-11-19 定案）；事件载荷与 ACP `queueSize` 字段仍保留。
- 若将来需要子代理级排队卡片，须另立事件（本事件刻意不带 origin，见 ADR 后果节）。
- 2026-11-20 独立评审：C2（tracker/guard 导入顺序）已在 client 批修复；C3（profile 固定 request_id 并发共享）已登记为使用约束。
