# 需求：护栏拦截/确认决策台账（guard-decision-log）

> 活文档：随时更新、不签认（git 留痕）；意图确认由 design 签认承载。

## 背景与问题

责任人 2026-12-03 明确的期望：**护栏拦截或弹出批准框时，落盘日志要能查出"什么时间、做了什么操作、
触发了哪条规则、是否被用户批准"。** 同日实测（0.38.0 分支，真实钩子子进程 + 模拟前端，6 例引擎级探针
+ 6 例护栏探针）现状不满足：

| 要查的 | 现在在哪 | 满足度 |
|---|---|---|
| 什么时间 | 护栏留痕 `guard_audit.jsonl`（UTC 秒级）；会话轨迹 `events.jsonl`（UTC 微秒级） | 满足 |
| 触发了哪条规则 | 只有 `guard_audit.jsonl` | 满足，但护栏引擎异常的兜底拦截不写留痕 |
| 做了什么操作 | 只有 `guard_audit.jsonl`：工具名 + 命中处前后约 20 字（最多 80 字）的片段 | 不满足——没有完整命令或提示词 |
| 是否被用户批准 | 只有会话轨迹 `wait.finished`（`result: approved|declined`） | 部分——留痕里永远是 `ask`，要跨两个文件按会话 id 和时间对 |

具体缺口：① 规则与批复分在两个文件，没有任何一条记录四项齐全；② 被拒的提示词原文不在任何落盘文件里
（本轮没开始，不进对话记录）；③ 无头运行无人可问时没有"被拒"标记，只能靠"缺一条答复记录"反推；
④ 护栏引擎异常/超时的兜底拦截不写留痕，查不到原因。

责任人裁决（2026-12-03）：

- 走推荐路线——由 iCode 在拦截时和询问有答复时各写一条完整记录；
- 规则 id **只进日志**，不出现在弹窗或界面文案里；若与现有界面展示逻辑冲突，**以现有展示逻辑为准，
  前端不做任何更改**。

## 目标与非目标

- 目标：
  - 一份 fork 自有的落盘台账，每次拦截或询问对应**一行终态记录**，同时带齐四项：时间（UTC 微秒）、
    完整操作（工具入参或提示词原文）、命中的规则 id、用户批复及结果；
  - 覆盖全部入口与全部前端形态：TUI、ACP、无头 `run` / `workflow run`，主回合、子智能体、工作流节点、侧问；
  - 无人可问、超时、中断、钩子失败兜底、护栏引擎异常兜底都写成**显式状态**，不靠缺记录反推；
  - 弹窗与聊天里的提示文案、前端展示逻辑一律不变。
- 非目标：
  - 不改任何前端（TUI/ACP/CLI）代码，不改确认框、拦截提示、F6 钩子面板的展示；
  - 不改上游轨迹格式（`hook.operation.*` / `wait.*`）与 `guard_audit.jsonl` 的既有字段语义；
  - 不记录放行（`allow`）与仅提示（`confirm_disposition: notify`）的调用——那两种没有拦截也没有弹框；
  - 不处理非护栏来源的拦截（上游"参数无 JSON 形态""确认后参数反复变化"两类安全拒绝）；
  - 不提供查询界面或命令（台账是逐行 JSON，`grep`/脚本即可读）。

## 用户场景

1. **排障"为什么被拦"**：用户说某条命令没执行。在 `guard_decisions.jsonl` 里按时间找到那一行，看到完整
   命令、命中的规则 id、`decision: block`；要证据片段再用同一 `decision_id` 去 `guard_audit.jsonl` 查。
2. **追溯"当时谁批的"**：审计问某次高危操作是不是用户本人同意的。找到对应行，`answer.outcome` 为
   `approved`（`end_reason: user`）即用户在确认框点了继续；`declined`/`timed_out`/`unavailable` 都是没放行。
3. **解释无头运行被拦**：批处理里一条工作流节点被拦，没有弹框。台账行写明 `answer.outcome: unavailable`、
   `end_reason: cannot_ask`——该会话不允许询问，按 fail-closed 拦下，不是"记录丢了"。

## 验收标准

- [ ] A1 工具层规则拦截：台账一行，含 UTC 微秒时间、完整工具入参、规则 id 列表、`decision: block`、
      `hook_result: blocked`。
- [ ] A2 提示词层规则拦截：台账一行，含被拒提示词**原文**（超长按上限截断并显式标注 `truncated` 与原字节数）、
      规则 id 列表。
- [ ] A3 询问后批准：`answer.outcome: approved`、`hook_result: passed`。
- [ ] A4 询问后拒绝：`answer.outcome: declined`、`hook_result: blocked`。
- [ ] A5 无人可问（无头运行）：`answer.outcome: unavailable`、`end_reason` 写明原因（`cannot_ask` /
      `unclaimed` / `frontend_unavailable`），不依赖"缺一条答复记录"反推。
- [ ] A6 询问中用户中断：`answer.outcome: interrupted`。
- [ ] A7 钩子超时/崩溃由 `on_error: block` 兜底拦截：`hook_failed: true`、`guard: null`（规则未知显式写出，
      不臆断）。
- [ ] A8 护栏引擎异常 fail-closed 拦截：`guard.fallback` 非空，且 `guard_audit.jsonl` 有一行同 `decision_id`
      的留痕。
- [ ] A9 弹窗、聊天、ACP、CLI 输出里的提示文案与现状逐字一致：护栏写入决策文件的 `reason` 不含规则 id
      （自检断言钉住）；前端代码零改动。
- [ ] A10 记录器自身任何失败（路径不可写、锁超时、磁盘满、旁挂字段畸形）不影响拦截/询问主流程，
      失败写入 `aixcoding.detail.log`。
- [ ] A11 多进程并发追加（多个 iCode 同时写）不产生残行；读取方对畸形行容错。
- [ ] A12 同一行可关联到其它两份记录：`run_id` = 轨迹 `hook.operation.*` 的 operation_id 与
      `wait.finished` 的 `target_operation_id`；`guard.decision_id` = `guard_audit.jsonl` 的 `decision_id`。
- [ ] A13 三个构建路径（主回合、子智能体、工作流节点）与无头运行的拦截/询问都进同一台账。

## 开放问题

- R2：上游 `service/hooks/manager.py` 的单文件接线须随 design 签认获批（见 `design.md` 上游改动清单）。
  这是与 12-03 开工评估"不碰上游文件"结论的差异，原因与备选见 design 备选对比表。
