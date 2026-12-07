# 测试方案：护栏拦截/确认决策台账（guard-decision-log）

> 活文档：随时更新、不签认；其质量由双 AI 自审（SELF-REVIEW-HOWTO）与行为锚定测试本身保障。

## 测试范围与策略

全部落在 `aixcoding/tests/guard/`，不使用 `aixcoding/mock/`（没有外部后端）。三个层次：

1. **记录器单元**（`test_guard_decisions.py`）：直接驱动 `decisions.note`，入参用真实的
   `HookConfig` / `HookResult` / `HookRunApplied` / `HookOperation` 对象，不用替身。覆盖记录
   构造、截断、旁挂字段的宽容解析、落盘位置与权限、并发追加、写不了时的吞错。
2. **行为锚定**（`test_guard_decision_flow.py`）：真实 `HookManager` 加真实钩子子进程，经
   `check_operation` 走完整的上游链路；唯一的替身是总线上的假前端（TUI / ACP 客户端的
   位置）。不 mock 任何上游锚点。
3. **跨进程契约**（`test_guard_decision_flow.py` 末三例、自检 `DecisionSidecarTests`、
   `verify_guard_deployed.py`）：直接跑随包的护栏入口脚本，钉住"护栏旁挂 → iCode 台账"
   与"护栏留痕 ↔ 台账按 `decision_id` 对得上"。

### 上游 anchor 与行为锚定测试

| 上游 anchor（design「对上游隐式行为的假设」） | 锚定它的测试（都真调上游符号，不 mock 锚点本身） |
|---|---|
| `_run_one_blocking` 末尾同时持有 `hook` / `dispatch.operation` / `envelope` / `run.run_id` / `result` / `effect` / `applied`（假设 2） | flow：`test_a_block_leaves_one_line_with_the_operation_the_rules_and_no_answer`、`test_a_failed_hook_that_blocks_under_on_error_is_logged_without_rules` |
| `_confirm` 正常路径与取消分支两个出口（假设 2） | flow：`test_an_approved_ask_is_written_once_with_its_answer`、`test_an_ask_cut_by_an_interrupt_is_logged` |
| 结果文件未知键被忽略（假设 1） | flow：`test_the_shipped_guard_s_block_reaches_the_ledger_with_its_rule`（旁挂经真实子进程与真实结果文件解析到达记录器） |
| `HookResult.decision` 是原始字典；`HookRunEffect` 含 `blocked` / `asked`；`failed_blocked` 标记兜底（假设 3） | flow：`test_a_failed_hook_that_blocks_under_on_error_is_logged_without_rules`（超时、崩溃两例） |
| `HookConfirmationOutcome` 词表与 `end_reason`（假设 4） | 单元：`test_every_ending_the_confirmation_service_reports_is_written_as_is`；flow：批准 / 拒绝 / 关闭 / 超时 / 无法询问 / 未承接 / 中断 / 撤销八种结局 |
| 所有门控入口都经 `check_operation`（假设 5） | flow 全部用例经 `check_operation`；`test_every_manager_writes_the_same_ledger_and_names_the_invocation` |
| 载荷带 `tool.call_id`、`tool.{name,kind,args}`、`text`（假设 6） | flow：`test_a_block_leaves_one_line…`（`tool_call_id == "call-1"`）、`test_a_blocked_prompt_leaves_its_whole_text`；自检：`test_the_audit_carries_the_operation_and_call_id_when_the_payload_has_them` |
| `FileLock` 跨进程串行（假设 8） | 单元：`test_processes_writing_at_once_leave_every_line_whole` |

## 覆盖矩阵

| 验收标准（requirements.md） | 测试入口 | 类型 |
|---|---|---|
| A1 工具层拦截：时间、完整入参、规则 id、`block`、`blocked` | flow::`test_a_block_leaves_one_line_with_the_operation_the_rules_and_no_answer`；flow::`test_the_shipped_guard_s_block_reaches_the_ledger_with_its_rule` | 行为锚定 + 跨进程契约 |
| A2 提示词层拦截：原文、截断标注 | flow::`test_a_blocked_prompt_leaves_its_whole_text`；单元::`test_a_long_prompt_is_cut_as_it_is_and_marked`、`test_a_prompt_that_fits_is_written_whole_with_no_mark`、`test_large_arguments_become_cut_json` | 行为锚定 + 单元 |
| A3 询问后批准 | flow::`test_an_approved_ask_is_written_once_with_its_answer`；flow::`test_the_shipped_guard_s_ask_reaches_the_ledger_with_its_rule` | 行为锚定 + 跨进程契约 |
| A4 询问后拒绝 | flow::`test_a_declined_ask_says_the_user_declined`（`declined` / `dismissed`） | 行为锚定 |
| A5 无人可问，写明原因 | flow::`test_with_nobody_to_ask_the_ask_is_refused_and_logged`（服务禁用 = 无头；无服务）、`test_an_ask_nobody_claims_is_logged_as_unclaimed`、`test_a_timed_out_ask_says_so`、`test_an_ask_the_frontend_cannot_show_is_logged`（前端显示不出确认框）、`test_an_ask_cut_by_the_service_closing_is_logged`（询问挂着时会话收尾） | 行为锚定 |
| A6 询问中中断 | flow::`test_an_ask_cut_by_an_interrupt_is_logged`；另 `test_an_ask_whose_operation_ended_first_is_logged_as_invalidated` | 行为锚定 |
| A7 钩子失败兜底：`hook_failed`、`guard: null` | flow::`test_a_failed_hook_that_blocks_under_on_error_is_logged_without_rules`（超时、崩溃）；单元::`test_a_failed_run_s_decision_file_is_not_taken_as_what_blocked` | 行为锚定 + 单元 |
| A8 护栏引擎异常兜底：`fallback` 且留痕同 `decision_id` | flow::`test_the_shipped_guard_s_fail_closed_block_is_logged_on_both_sides`；自检::`test_fail_closed_writes_the_audit_and_the_sidecar` | 跨进程契约 |
| A9 文案不变、`reason` 不含规则 id | 自检::`test_the_reason_never_names_a_rule`；flow 各例断言 `block_reason` / 弹窗 `reason`；`verify_guard_deployed.py::sidecar_problem`（`reason-names-a-rule`） | 契约 + 行为锚定 |
| A10 记录器失败不影响主流程 | 单元::`test_a_line_that_cannot_be_written_never_raises`（台账位置是目录 / 上级是文件）、`test_the_detail_log_stays_quiet_when_nothing_goes_wrong` | 单元 |
| A11 多进程并发不残行 | 单元::`test_threads_writing_at_once_leave_every_line_whole`、`test_processes_writing_at_once_leave_every_line_whole` | 单元 + 多进程 |
| A12 与其它两份记录关联 | flow：三例 `test_the_shipped_guard_*` 断言留痕 `decision_id` 与台账相同、`call_id` 一致 | 跨进程契约 |
| A13 三个构建路径与无头都进同一台账 | flow::`test_every_manager_writes_the_same_ledger_and_names_the_invocation`（三个管理器实例、主回合 / 子智能体 / 工作流节点三种 `origin`）、`test_with_nobody_to_ask…`（无头） | 行为锚定（见下方说明） |

**A13 的覆盖边界（如实说明）**：没有写引擎级用例（`assemble_agent_engine` + 脚本化模型）。
理由：引擎级夹具在上游 `tests/` 内，定制测试按规范不得 import，复制量大。接线位于
`HookManager` 的类方法内，对任何管理器实例成立（三个构建路径各自建的实例都经
`check_operation → fire → _run_blocking_passes`，上游自己的
`tests/orchestration/engine/test_hook_ask_engine.py` 钉着各入口都走这条链）；无头引擎建的
确认服务就是 `enabled=False` 的那一个。所以用"多个真实管理器实例 + 带 `origin` 的操作 +
禁用的确认服务"锚定。若评审认为需要引擎级用例，作为后续项补。

## 异常与降级路径

| 场景 | 期望 | 测试 |
|---|---|---|
| 护栏没带旁挂（旧包、非护栏钩子） | `guard: null`，行照写 | 单元::`test_a_blocked_run_without_a_sidecar_says_the_rules_are_unknown` |
| 旁挂畸形（非对象、规则项缺 id、版本类型不对） | 逐项按形状取，其余留空 | 单元::`test_a_sidecar_that_is_not_an_object_is_treated_as_absent`、`test_a_sidecar_is_taken_shape_by_shape`、`test_the_sidecar_s_version_is_taken_only_as_an_integer` |
| `fallback` 过大 | 换成大小标注 | 单元::`test_an_oversized_fallback_is_replaced_by_its_size` |
| 钩子失败兜底时结果文件带旁挂 | 不采信，`guard: null` | 单元::`test_a_failed_run_s_decision_file_is_not_taken_as_what_blocked` |
| 答复到达但暂存已丢 | 仍写一行，`incomplete: true` | 单元::`test_an_answer_for_an_ask_that_was_not_kept_still_leaves_a_line` |
| 暂存超过上限 | 最旧的先丢 | 单元::`test_the_oldest_asks_are_dropped_past_the_cap` |
| 既没拦截也没询问的运行 | 不写 | 单元::`test_a_run_that_neither_blocked_nor_asked_writes_nothing`；flow::`test_an_allowed_call_writes_nothing` |
| 入参连 JSON 形式都没有 | 仍写一行，`unencodable: true` | 单元::`test_arguments_with_no_text_form_still_leave_a_line` |
| 路径里有孤立代理项（POSIX 未解码字节） | 文件仍是合法 UTF-8，行可解析 | 单元::`test_a_lone_surrogate_in_a_path_does_not_break_the_line` |
| 台账写不了 | 不抛，`aixcoding.detail.guard` 一条 WARNING | 单元::`test_a_line_that_cannot_be_written_never_raises` |
| 未知的结局取值 | 按"没放行"记 `blocked`，原值保留 | 单元::`test_an_ask_s_outcome_becomes_what_the_gate_did`（`something_new`） |
| 文件权限 | POSIX 0o600 | 单元::`test_the_ledger_is_created_owner_only`（Windows 跳过） |

**反向验证**（测试盯的是不是真接线）：把 `manager.py` 的桥接函数临时改成直接返回，
flow 20 例里 19 例转红（仍过的那例是"放行不写任何行"的负向对照；首轮 18 例时是 17 例转红，评审修复轮
补 2 例后重做）；还原后全绿。
`verify_guard_deployed.py` 对本机尚未更新的旧部署副本 47 条 block / ask 全红
（`sidecar=missing`），对全新安装 71 条全绿。

## 手工验证步骤（发版前，责任人或测试执行）

真实 TUI 里的一次询问，端到端看一眼：

1. 启动 `uv run aixcoding-cli`（启动时安装器把新护栏包装进配置目录），发一句会让模型执行
   `rm -rf /tmp/some_dir` 的话，等确认框弹出，点"继续"；再做一次点"取消"。
2. `Get-Content $env:APPDATA\chrys\hooks\guard_decisions.jsonl -Tail 2 -Encoding UTF8`
   预期：两行，`decision` 为 `ask`，`guard.rules[0].id` 为 `T-SHELL-01`，`answer.outcome`
   分别为 `approved` 与 `declined`，`operation.arguments.command` 是完整命令。
3. 确认框与聊天里的文案与改动前逐字相同（不含规则 id）。

结果记入 `verification.md`。
