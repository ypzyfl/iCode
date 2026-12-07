# 设计：护栏拦截/确认决策台账（guard-decision-log）

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认。校验：uv run python aixcoding/tools/check_docs.py
-->

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-07
- 确认意见：无特殊意见

## 方案概述

**一句话**：护栏把命中的规则明细写进决策文件的旁挂字段（不进 `reason`），iCode 在"拦截时"和"询问有
答复时"两个时刻经一个上游接线点把完整事实交给 fork 自有的记录器，由记录器写出**一行四项齐全的终态
记录**到 `<config_dir>/hooks/guard_decisions.jsonl`。前端代码零改动。

**与 12-03 开工评估的差异（须责任人知悉）**：开工评估称"现状涉及的都是 fork 自有代码，不碰上游文件"。
逐项核对上游公开扩展面后，该结论**不成立**——"iCode 在两个时刻写记录"在 TUI/ACP/无头三种形态下都没有
现成的观察点（见备选方案对比 B/C/D/E）。本方案因此含 **1 个上游文件、纯新增约 15 行**的接线点，属 R2
报批项。另，原评估设想"护栏把规则 id 写进交给 iCode 的原因文本"，与责任人"规则 id 不进弹窗/界面"的
裁决冲突，已改为旁挂字段。

**2026-12-03 实施期补充（R2 清单变更；责任人已于同日 11:13 本人重签）**：实施并跑上游 `tests/architecture` 后发现
1246 过 1 败——上游守护 `test_wait_manifest_matches_source` 钉着"源码里每个等待点（`await`）都须登记在
`tests/architecture/trajectory_wait_manifest.json`"。本批次的接线在 `manager.py` 两个函数里各加了 `await`，
记录器与桥接函数又各有一个 `await`，清单必须随之重新生成。该文件是上游测试目录下的生成物，不在原 R2
表内，按"扩范围须停下重新申请"补为下表第 2 行并停下报告。在仓库外副本上的预演：**+11/−3**，新增 5 个
等待点行（规则均为默认 `unresolved`），同函数内 9 个既有等待点被工具重开（原规则即 `unresolved`，无需重挂）。
重签后在仓库内实际刷新：`git diff` 口径 **+13/−2**（与预演是同一内容，行数差在两处尾逗号的对齐方式），
工具报 `14 reopened`，逐条核对规则均为默认 `unresolved`（证据见 `verification.md`）。
先例：model-queue-progress、llm-call-interception、model-queue-client 三个批次都把这份清单登记为 R2 行。
有一个不碰清单的替代写法（对比表 I：接线处不 `await`，把写入直接甩给线程池；清单扫描器只把被 `await`
的调用计为等待点），但那样台账行不再保证在门控继续之前落盘，进程被杀时可能丢行，测试也要靠等写入
完成才能断言。为了保住"拦截/询问当场落盘"这条保证，仍选 A；责任人可改判。

责任人 2026-12-03 的三项裁决（本设计的硬约束）：

1. 走推荐路线：iCode 侧写完整记录；
2. 规则 id 可以进日志，**不出现在弹窗或界面文案**；
3. 若与现有界面展示逻辑冲突，**以现有展示逻辑为准，前端不做更改**。

```
护栏子进程（fork 自有 pack）                          iCode 进程
────────────────────────────────                     ─────────────────────────────────────────────────
读 payload（含 operation.id、text 或 tool.args）
规则求值 → hits
guard_audit.jsonl  ← 追加留痕（新增 decision_id / operation / call_id；
                      fail-closed 兜底也写，此前不写）
$CHRYS_HOOK_RESULT ← { action,                      HookManager._run_one_blocking
                       reason,   ← 现有文案，不含规则 id    └ 读结果 → effect = blocked | asked
                       _aixcoding_guard:                 └ 【接线点 1】note("run_ended", …)
                         { decision_id,                      ├ blocked → 立即落盘一行（终态）
                           rules[{id, disposition}],         └ asked   → 按 run_id 内存暂存
                           fallback }                   _confirm → 等用户答复（HookConfirmationService）
      │ 进程退出                                      └ 【接线点 2 / 3】note("answered", run_id,
      ▼                                                                     outcome, end_reason)
                                                       └ 取出暂存 → 落盘一行（终态，四项齐全）
                                                             ▼
                                       <config_dir>/hooks/guard_decisions.jsonl
                                       （FileLock 跨进程串行；单字段 256 KiB 截断；失败吞错）
```

**各情形在台账里的样子**（"是否被用户批准"＝`answer.outcome`）：

| 情形 | decision | answer.outcome | end_reason | hook_result | guard |
|---|---|---|---|---|---|
| 命中 block 规则 | block | —（未询问） | — | blocked | rules 有值 |
| 命中 ask 规则，用户点继续 | ask | approved | user | passed | rules 有值 |
| 命中 ask 规则，用户点取消 | ask | declined | user / dismissed | blocked | rules 有值 |
| 确认框超时 | ask | timed_out | timeout | blocked | rules 有值 |
| 无头运行，会话不允许询问 | ask | unavailable | cannot_ask | blocked | rules 有值 |
| ACP 客户端不承接确认框 | ask | unavailable | unclaimed / frontend_unavailable | blocked | rules 有值 |
| 询问期间操作被撤销（中断等） | ask | invalidated / interrupted | 操作结束原因 / cancelled | dropped | rules 有值 |
| 钩子超时/崩溃，`on_error: block` 兜底 | block | — | — | blocked | **null**，`hook_failed: true` |
| 护栏引擎异常，fail-closed 兜底 | block | — | — | blocked | `fallback` 有值，`rules: []` |

**记录结构**（一行一个 JSON 对象，键为英文）：

| 字段 | 内容 |
|---|---|
| `v` / `ts` | 记录格式版本 / 落盘时间（UTC，微秒） |
| `decided_at` / `answered_at` | 钩子给出结论的时间 / 用户答复落地的时间（UTC，微秒） |
| `run_id` | iCode 的钩子运行 id＝轨迹 `hook.operation.*` 的 operation_id＝`wait.finished` 的 target |
| `session_id` / `profile` / `origin` | 哪个会话、哪个智能体档位、主回合还是子智能体/工作流节点 |
| `hook_id` / `hook_event` | 哪条钩子、哪个事件（`security-prompt-guard` / `security-tool-guard`） |
| `subject` / `operation_id` / `revision` / `tool_call_id` | 门控对象的身份（`tool` 或 `input`） |
| `operation` | **完整操作**：工具入参 `arguments` 或提示词原文 `text`，附 `truncated` 与原字节数。入参是这条钩子**实际检查的那一版**（前序钩子改写过时为改写后的版本，见下「2026-12-07 评审修复」） |
| `decision` | `block` 或 `ask` |
| `hook_failed` / `block_reason` | 是否钩子失败兜底 / iCode 实际使用的拦截原因全文 |
| `guard` | 旁挂字段原文：`decision_id`（＝`guard_audit.jsonl` 同名键）、`rules`、`fallback`；无旁挂为 `null` |
| `answer` | `null`（未询问）或 `{outcome, end_reason, answered_at}` |
| `hook_result` | 钩子门控的最终效果：`blocked` / `passed` / `dropped` |

四项的落点：时间＝`decided_at`+`answered_at`+`ts`；操作＝`operation`；规则＝`guard.rules`；批复＝`answer.outcome`
（+`hook_result`）。

## 备选方案对比

| 方案 | 优点 | 缺点 | 升级冲突面（文件数×行数×耦合度，R1） | 结论 |
|---|---|---|---|---|
| **A 本设计：护栏旁挂 + iCode 侧单写台账 + manager 单文件接线** | 一行四项齐全；覆盖三种前端与四个入口；无人可问/兜底显式；`reason` 与前端零改动 | 需要 1 个上游接线点（R2） | 1 文件 +约 15 行，纯新增、零逻辑，耦合＝两个私有方法内的局部量 | **选 A** |
| B 只订阅总线事件（零上游） | 零上游接触 | 总线上**没有拦截事件**；无头运行 `available()` 为假时连 `HookConfirmationRequest` 都不发布；无人承接的询问不发 `Withdrawn`——拦截、无头、未承接三类全部漏记 | 0（但目标落空） | 否 |
| C 借 `HookRunLog`（上游本就经 `record_runs` 观察每次运行） | 无需新观察点，`finish()`/`confirm()` 恰是两个时刻 | 运行日志只在 TUI 建（`record_hook_runs=True` 仅 `app/tui/app.py`），无头/ACP 为 `None`；要全覆盖须改引擎默认行为（主路径多一份内存与总线事件）或再改三处入口；且把审计绑在上游的 TUI 展示模型上（其裁剪策略归上游） | 需改 assembly 默认值或 3 入口 | 否 |
| D 只改护栏：留痕存完整操作，另注册 `after_tool_call` 钩子回写批复（原备选一） | 零上游 | `after_tool_call` 覆盖不到提示词层；批复与决策是两行两文件，仍非"一条记录四项齐全" | 0（但目标落空） | 否（责任人未选） |
| E 不改代码，写查询命令关联两份文件（原备选二） | 最省事 | 找回没落盘的东西（被拒提示词原文、无人可问标记、兜底原因） | 0（但目标落空） | 否（责任人未选） |
| F 规则 id 写进 `reason`（开工评估原设想） | 实现最简 | 违反裁决 2：`reason` 正是确认框、聊天拦截提示、ACP/CLI 输出显示的字；也与护栏包 `format_message` 的既有意图（"用户界面不需要知道命中了哪几条规则"）相悖 | 0 | 否 |
| G 护栏另写暂存文件（按 operation id 命名），iCode 读后删除 | 决策文件完全不变 | 新增一套跨进程文件契约与清理义务，只为规避 F6 钩子详情的原样展示——而责任人已裁决"按现有展示逻辑" | 0 上游，但机制更重 | 否 |
| H 单一接线点放在 `check_operation` 返回处 | 只有 1 处 | 那里拿不到钩子 id 与结果文件原文（规则 id），也分不清"询问后批准"与"直接放行" | 1 处但信息不全 | 否 |
| I 接线处不 `await`，把写入直接甩给线程池（实施期补充） | 不新增等待点，等待清单不用刷新，上游只碰 `manager.py` 一个文件 | 台账行不再保证在门控继续之前落盘：进程被杀或异常退出时可能丢行；写入失败只能在完成回调里看到；测试要等写入完成才能断言，引入时序。对一份审计/排障台账是实打实的弱化 | 1 文件；清单 0 | 否（责任人可改判） |

**R1 结论（能否完全不改上游）**：不能。拦截与答复两个时刻在上游没有任何公开扩展面能在 TUI/ACP/无头
下都观察到（B/C/D 逐一排除）；故取"业务逻辑全部在定制包、上游只留一处惰性桥接函数 + 三处单行调用"的
形态，不改上游既有行与控制流。

**规则 id 的通道选择**：护栏决策文件增加私有键 `_aixcoding_guard`。依据是上游明文契约
`service/hooks/docs/authoring.md`："Unknown keys are ignored. Future Chrys versions may add new keys."
iCode 把结果文件原样解析为字典（`runner.py::_read_result_file`），旁挂字段随之进入内存。它**不进入**
`reason`，所以确认框、聊天拦截提示、ACP `Hook '…' asks: …`、CLI 输出都与现状逐字一致。唯一会显示它的
现有界面是 TUI 钩子运行详情对话框的 Decision 节（`app/tui/screens/dialogs/hook_run.py` 把结果文件按原样
展示）——这是既有展示逻辑，按裁决 3 不做更改。

## 上游改动清单（R2）

| 文件 | 改什么 | 预估行数 | 标记注释位置 |
|---|---|---|---|
| `src/chrys/service/hooks/manager.py` | ① 新增模块级协程 `_guard_decisions(moment, *facts)`：函数内 lazy import 定制包 `decisions.note` + `except Exception` 吞错 + `logger.debug`；② `_run_one_blocking` 末尾、`_report_end(...)` 之后与 `return _BlockingStep(...)` 之前加 1 行调用；③ `_confirm` 正常路径 `await self._report(self._record_confirmation(step.run_id, result.outcome))` 之后加 1 行；④ `_confirm` 取消分支 `await self._report(self._record_confirmation(step.run_id, "interrupted"))` 之后、`raise` 之前加 1 行。**纯新增：不改任何既有行，不改控制流** | +约 15 行（桥接函数 8 行 + 3 处调用各 1 行 + 3 行标记注释 + 空行；git numstat 口径以实施为准，偏差大则停下重申请） | 4 处同文标记 `AIxCoding guard decisions: … (src/chrys/kernel/aixcoding/guard/decisions)`：桥接函数定义上方 1 处，3 个调用点上方各 1 处 |
| `tests/architecture/trajectory_wait_manifest.json`（**实施期补充；责任人 2026-12-03 重签**） | 上游生成物：用守护打印的命令 `uv run python -m tests.support.trajectory_wait_inventory` 重新生成，登记本批次新增的 5 个等待点——记录器 `decisions.note` 的 `asyncio.to_thread`；桥接函数 `_guard_decisions` 对 `decisions.note` 的 `await`；`_confirm` 两处、`_run_one_blocking` 一处对 `_guard_decisions` 的 `await`。规则均为默认 `unresolved`。纯生成、无手写；不改变任何既有等待点的规则 | +13/−2（入库实测；仓库外预演记 +11/−3，差异是两处尾逗号的对齐方式，内容相同） | 无（JSON 无法加注释；该文件属 `_common.py::MARKER_EXEMPTIONS` 既有的生成物豁免） |

接线形态（实施时的目标代码；局部量名以上游现状为准）：

```python
# AIxCoding guard decisions: lazy bridge into the customization package (src/chrys/kernel/aixcoding/guard/decisions)
async def _guard_decisions(moment: str, /, *facts: Any) -> None:
    """Hand a blocking run's block or ask, or an ask's end, to the fork's guard decision log; never raises."""
    try:
        from chrys.kernel.aixcoding.guard import decisions

        await decisions.note(moment, *facts)
    except Exception:
        logger.debug("Noting a guard decision failed", exc_info=True)
```

```python
# 接线点 1 —— _run_one_blocking 末尾
        await self._report_end(self._finish_run(...), trace, ...)        # 上游既有
        # AIxCoding guard decisions: the run's block/ask with what it checked (src/chrys/kernel/aixcoding/guard/decisions)
        await _guard_decisions("run_ended", hook, dispatch.operation, envelope, run.run_id, result, effect, applied)
        return _BlockingStep(run_id=run.run_id, ask=ask, args_changed=args_changed)   # 上游既有

（实施定稿比草图多传 `envelope`——为带上工具调用的 `call_id`；少传 `event`——它与 `hook.event` 恒等，
记录器直接取后者。调用因此保持一行。）

# 接线点 2 —— _confirm 正常路径
        await self._report(self._record_confirmation(step.run_id, result.outcome))    # 上游既有
        # AIxCoding guard decisions: how the ask ended (src/chrys/kernel/aixcoding/guard/decisions)
        await _guard_decisions("answered", step.run_id, result.outcome, result.end_reason)

# 接线点 3 —— _confirm 取消分支
            except asyncio.CancelledError:
                await self._report(self._record_confirmation(step.run_id, "interrupted"))   # 上游既有
                # AIxCoding guard decisions: how the ask ended (src/chrys/kernel/aixcoding/guard/decisions)
                await _guard_decisions("answered", step.run_id, "interrupted", "cancelled")
                raise                                                        # 上游既有
```

**R1 自查（必答）**：

- 业务逻辑是否已全部外置到定制模块？**是**。上游只有惰性桥接与三处传参；判断"是否拦截/询问"、旁挂
  解析、记录构造、截断、落盘、锁、吞错日志全在 `kernel/aixcoding/guard/decisions.py`。
- 接线点是否已最小化（能一处不两处）？**是**。两个时刻在结构上是上游的两个方法（H 方案证明单点信息
  不全）；取消分支与正常路径是上游既有的两个出口，跟随其结构。无新增 import、无全局状态、无事件类型。
- 硬约束核对：上游对定制包的 import 为**函数内 lazy + 全吞错**（`except Exception`，不吞
  `CancelledError`，取消语义不变）；**直接依赖**（import 路径显性）；**最小 ≠ 最隐**（显式调用 + 标记）。

**逐行归属（DEVELOPMENT.md R1 细则二）**：R2 表第 1 行的每一行都是**调用点本身**，无法挪进定制包；
被调逻辑 100% 在定制包。第 2 行是生成物，无可归属逻辑（刷新命令由上游提供）。非迁移批次，细则一
（基线重审）不适用；细则三（消费方视野）：`decisions.note`
是后续批次（如 LLM 调用拦截的决策留痕）可直接复用的公共入口，签名不绑定钩子语义以外的概念。

## 定制目录变更清单（fork 自有，无新增依赖，R11 无涉）

**产品代码 `src/chrys/kernel/aixcoding/guard/`**

| 文件 | 改什么 |
|---|---|
| `decisions.py`（新增） | 记录器：`note(moment, *facts)` 唯一入口。`run_ended`：`effect` 不是 `blocked`/`asked` 立即返回（其余阻塞钩子零开销）；`blocked` 立即写终态行；`asked` 按 `run_id` 暂存。`answered`：取出暂存，写终态行；暂存缺失（极端情况）仍写只含答复的行并标 `incomplete`。落盘：`FileLock` 串行 → 单行 `write`；单字段超 256 KiB 截断并记 `truncated`/原字节数；POSIX 以 0o600 创建；任何 `Exception` 吞掉并写 `aixcoding.detail.guard`。运行期只依赖 foundation（`FileLock`、`get_platform`），对 `service.hooks` 类型的引用只在 `TYPE_CHECKING` 下 |
| `pack/_guard_core.py`（修改） | 每次运行生成 `decision_id`（uuid4）；留痕记录新增 `decision_id`、`operation`（载荷里的 `{id, revision, check}`）、`call_id`；写出的每个 block/ask 决策附 `_aixcoding_guard: {v, decision_id, rules: [{id, disposition}], fallback}`；`_fail_closed` 先写一行留痕（`action: block`、`fallback` 有值、`rules: []`）再写决策，决策同样带旁挂。`reason` 文案、`format_message`/`format_ask_message`、`notify` 路径均不变。保持 py39 语法（子进程用 PATH 上任意 3.9+ 解释器） |
| `pack/_prompt_guard.py` / `pack/_tool_guard.py`（修改） | 仅模块 docstring 提及旁挂字段（行为无变化） |

**测试 `aixcoding/tests/guard/`**

| 文件 | 改什么 |
|---|---|
| `guard_pack_selftest.py` | 新增：block/ask 决策含旁挂且 `decision_id` 与留痕一致；`reason` 不含任何规则 id；fail-closed 写留痕与旁挂；留痕含 `operation`/`call_id` |
| `verify_guard_deployed.py` | 部署副本的 block/ask 决策旁挂存在性检查（期望从"只看 action"扩为"action + 旁挂"） |
| `test_guard_decisions.py`（新增） | 记录器单元测试：各情形的记录构造、截断、旁挂缺失/畸形→`guard: null`、锁与追加、不可写路径吞错且写 detail 日志、`note` 永不抛出 |
| `test_guard_decision_flow.py`（新增） | **行为锚定测试**：真实 `HookManager` + 真实钩子子进程（写 block/ask 决策）走 `check_operation`，不 mock 上游锚点；覆盖 A1–A8、A13。无头以禁用的确认服务（无头引擎建的那一个）锚定，子智能体 / 工作流节点以带 `origin` 的操作经各自的管理器实例锚定；**未写引擎级用例**（引擎夹具在上游 `tests/` 内不可 import，复制量大——理由与边界见 test-plan「A13 的覆盖边界」） |

**文档 `aixcoding/docs/batches/guard-hooks/rule-pack/`**：`README.md`（决策文件格式增旁挂说明）、
`OPERATIONS.md`（排障入口：先查 `guard_decisions.jsonl`，再按 `decision_id` 查证据）。

**不触碰**：`rules.json`、`hooks.yaml`、`guard_install.py`、启动器、`guardctl*`、任何 `app/` 代码、上游
测试、i18n、用户手册（无用户可见界面变化）。

**R13 新增豁免**：无。新增测试落在已获批的 `aixcoding/tests/guard/**` 目录级 RUF 豁免内。

## 对上游隐式行为的假设

（以下游当前代码为已核验事实，非猜测；失效表现即升级时的侦测手段）

1. **结果文件未知键被忽略**（`service/hooks/docs/authoring.md` 明文；`runner.py::_read_result_file` 只要求
   是 JSON 对象，上限 1 MiB）→ 旁挂字段的依据 → 失效表现：上游若开始拒绝或剥离未知键，护栏的
   block/ask 仍按 `action`/`reason` 生效（**拦截功能不受影响**），台账 `guard` 为 `null`（规则未知显式写出）。
   anchor＝`service/hooks/runner.py::_read_result_file`。
2. **`_run_one_blocking` 末尾同时持有 `hook`、`event`、`dispatch.operation`、`run.run_id`、`result`、
   `effect`、`applied`**，且 `_confirm` 两个出口在 `_record_confirmation` 之后不再改变结论 → 接线点的语义
   → 失效表现：上游重构这两个方法时文本冲突（接线行紧贴上游行）或 ty 报错（局部量改名），行为锚定测试
   转红，需人工重挂。anchor＝`HookManager._run_one_blocking`、`HookManager._confirm`。
3. **`HookResult.decision` 是结果文件的原始字典；`HookRunEffect` 含 `blocked`/`asked`；
   `HookRunApplied.not_applied == "failed_blocked"` 标记 `on_error: block` 兜底** → 台账的判定输入 →
   失效表现：ty 报错（显性）。anchor＝`runner.py::HookResult`、`foundation/models/hook_runs.py`。
4. **`HookConfirmationOutcome` 六值词表与 `end_reason` 取值**（`cannot_ask`/`unclaimed`/
   `frontend_unavailable`/`timeout`/`cancelled`/…）→ 台账 `answer` 的取值 → 失效表现：出现新值时台账
   原样记录（读取方须容忍未知值，文档注明）。anchor＝`foundation/models/hook_confirmations.py::
   HookConfirmationOutcome`、`service/hooks/confirmation.py::HookConfirmationService.ask`。
5. **所有门控入口都经 `check_operation → fire → _run_blocking_passes`**（主回合 `turn_hooks.py`、工具
   `hook_dispatch.py`、侧问 `side_questions.py`；子智能体与工作流节点同链）→ 三处接线覆盖全部入口 →
   失效表现：新增不经此链的门控入口时，该入口的拦截不进台账（轨迹仍有 `hook.operation.finished`）。
   anchor＝`service/hooks/manager.py::check_operation`。
6. **门控事件载荷含 `session_id`/`profile`/`operation{id,revision,check}`/`text`/`tool{name,kind,call_id,args}`**
   → 护栏留痕的关联键 → 失效表现：`guard_audit.jsonl` 的新字段为空；台账不受影响（iCode 侧取自
   `HookOperation`）。anchor＝`manager.py::fire`（envelope）、`hook_dispatch.py::_build_payload`。
7. **`<config_dir>/hooks/` 既是钩子目录又是护栏留痕目录**（runner 以 `hooks_dir.parent` 为 `${chrys_home}`；
   护栏 `config_home()` 由载荷路径回溯）→ 台账与留痕同目录 → 失效表现：两文件落在不同目录（各自仍可用；
   可用 `AIXCODING_GUARD_DECISIONS` 覆盖）。anchor＝`service/hooks/runner.py`（`chrys_home`）、
   `foundation/platform::get_platform().config_dir`。
8. **`foundation/util/lock.py::FileLock` 提供跨进程 advisory 锁**（Windows 上多进程追加不原子，台账不能
   靠运气）→ 并发追加串行 → 失效表现：导入/ty 错误（显性）；另一条失效路径是 `FileLock` 打开 `.lock`
   文件本身：它在自己的超时循环**之前** `os.open`，Windows 上别的进程创建/关闭同名文件时会瞬时
   `PermissionError`，超时预算对它不生效 → 记录器对 `PermissionError` 短重试（5 × 20 ms，见
   `decisions._append_locked`），持续失败才丢行并写 detail 日志。
9. **（实施期补充）上游 architecture 守护要求 `src/chrys` 下每个被 `await` 的等待点都登记在
   `tests/architecture/trajectory_wait_manifest.json`**（`tests/support/trajectory_wait_inventory.py::
   manifest_errors`；新增或移动 `await` 即须用该工具的 `main()` 重新生成）→ 上游 `tests/architecture` 套件
   通过 → 失效表现：接线或记录器里的 `await` 增减后守护转红，按守护打印的命令刷新并复核重开的等待点。
   （0.35.2 与 0.38.0 两个基线都有这个守护。）

**预存在行为确认（非本批次引入，不更改）**：① `guard_audit.jsonl` 自身的多进程追加无锁（护栏子进程无法
import `chrys.foundation`），与今日等价，台账不改变它；② 护栏 fail-closed 的 `reason` 文案带引擎异常明细
（`策略引擎异常，{detail}`），明细里可能出现规则 id（如"规则 IN-05 的 disposition 非法"）——那是配置损坏
时的报错详情而非命中规则，今日已如此显示，按裁决 3 不动；③ `confirm_disposition: notify` 的
`system_reminder` 带规则 id，只给模型，不显示给用户。

### 2026-12-07 评审修复（正文改动，按 R10 须责任人重签）

PR #163 peer review 的三条 finding 的处置（不改上游文件，R2 表与 4 处标记不变）：

| finding | 处置 | 落点 |
|---|---|---|
| 1（应修）台账在多钩子场景记录**错误**的操作内容 | **不复现**：本基线上台账记录的就是被拦下的那一版。证据：真实 `HookManager` + 真实钩子子进程，链 `[rewriter(action: modify → rm -rf /important), guard(block)]`，台账 `operation.arguments.command == "rm -rf /important"`、`guard` 旁挂有值。根因侧的结构保证是 `_run_blocking_passes` 每跑完一条改写入参的钩子就 `operation.replace_arguments(_tool_args(envelope))`，于是后一条钩子看到的 envelope 版本与 `HookOperation` 版本恒等；评审建议的"改取 `envelope["tool"]["args"]`"在本基线上是等价改写，且会把台账字段绑到 envelope 里那个**仍会被后续钩子原地改写**的 dict 上——故不改取值来源 | 新增行为锚定用例 `test_the_line_keeps_the_arguments_the_blocking_hook_checked` 锁住不变量；`decisions._operation_content` 只补 docstring 说明"入参取的是被检查的那一版" |
| 2（应修）Windows 下 `FileLock` 瞬时失败导致静默丢行 | 采纳：`_append` 对锁文件 `os.open` 的 `PermissionError` 短重试 5 × 20 ms（不动上游 `lock.py`，R1）；仍失败则照旧放弃一行并写 detail 日志。**本机追加探针未复现 `PermissionError`**（2500 次加锁 0 次），但审阅环境 4/2500、且本地复跑 `aixcoding/tests/guard` 抓到的是另一条**真实**失败：4 进程 × 25 行在 xdist 满载下吃光 2 s 锁预算 → `TimeoutError` → 丢行 | `decisions._append_locked` + 两个常量；用例预算放宽到 60 s；新增两例（重试后成功 / 重试耗尽丢行不抛） |
| 2（附）`crash` 用例在满载下把启动耗时误判成超时 | 采纳：钩子超时 0.5 s → 3 s（脚本仍睡 60 s，超时仍由 timeout 决定） | `test_guard_decision_flow.py` |
| 3（nit）README `end_reason` 词表不全 | 采纳：补 `closed` / `error` / `revision_changed` / `user` / `dismissed` / `cancelled` 与操作自身结束原因，并写明"读取方须容忍未知值" | `guard-hooks/rule-pack/README.md` |

未采纳项的理由如上（finding-1）；若审阅方能给出与本基线不符的复现步骤，再按"取 envelope 版本"改，
但那需要在 `_within_cap` 侧改为快照，以免记录持有 envelope 里会被后续钩子改写的同一个 dict。

## 定制点登记预告

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
|---|---|---|---|---|---|---|
| guard-decision-log:manager-wiring | src/chrys/service/hooks/manager.py | AIxCoding guard decisions | 4 | （批次锚注：假设 1–5） | 中（依赖上游两个私有方法内的局部量与非公开结构） | 〔消费者退役〕上游提供可观察"拦截/询问结论"的公开扩展面（事件或观察者回调），或安全护栏特性整体退役时移除 |

批次锚注：`decisions.note` 的两个调用时刻依赖 `_run_one_blocking` 末尾与 `_confirm` 两个出口的局部量
（假设 2）、`HookResult.decision`/`HookRunEffect`/`HookRunApplied`（假设 3）、`HookConfirmationOutcome`
与 `end_reason`（假设 4）、`check_operation` 单链（假设 5）；旁挂通道依赖结果文件"未知键忽略"契约
（假设 1）。升级时随本批次一并核对。

R2 表第 2 行的 `tests/architecture/trajectory_wait_manifest.json` 是生成物（JSON 无法加标记注释），属
`aixcoding/tools/_common.py::MARKER_EXEMPTIONS` 既有豁免，不另登记定制点。

## 风险与最坏情况

- **决策错了会怎样**：最坏是台账少一行或多一行错的——拦截与询问本身不经过记录器（上游桥接全吞错，
  记录器永不抛出），主流程零影响。旁挂字段被上游忽略是明文契约，最坏退化是 `guard` 为 `null`。
- **敏感数据**：台账含被拦/被询问的完整提示词与工具入参（写文件类工具的入参即文件内容）。范围与
  会话历史相同（会话历史本就落盘），但台账是跨会话单文件、更易整体拷走 → POSIX 0o600、Windows 继承
  `%APPDATA%` 用户目录 ACL；不出网、不进遥测；只记被拦/被询问的调用（放行的不记）。
- **磁盘增长**：追加型、默认**不轮转**（与 `guard_audit.jsonl` 一致，审计记录不静默丢失）。只记拦截与
  询问，单行上限约 256 KiB，典型几 KB；按日均几十次估，年增长在几十 MB 以内。若责任人要求封顶，可在
  同一把锁内加"超 N MiB 轮转保留 1 份"（约 10 行），请签认时表态。
- **并发**：多个 iCode 进程同时写同一文件。Windows 的追加不是原子操作，故每次写入持 `FileLock`
  （超时 2 s）；持锁失败即放弃本行并写 detail 日志（宁缺一行，不卡回合、不出残行）。另有两类
  可**重试**的短暂失败：锁文件 `os.open` 被瞬时拒绝（`PermissionError`，Windows 特有，见假设 8）
  → 5 × 20 ms 短重试；锁本身的 2 s 超时是设计内的放弃路径，**不**重试（重试会把卡顿带进回合）。
  并发测试不与这条放弃策略赛跑：`aixcoding/tests/guard` 的写者用例把预算放宽到 60 s，只赌
  行不丢、不被切碎。
- **进程在询问中途硬崩溃**：暂存的 `asked` 记录随进程丢失，无终态行（与轨迹同况；正常关闭、会话切换、
  中断都会走到接线点 2/3，有记录）。
- **旁挂可被伪造**：其它钩子若也写 `_aixcoding_guard` 可在台账里冒充规则 id。台账同时记录 `hook_id`，
  读取时以 `hook_id` 为准；规则 id 只是排障信息，不参与任何放行判断。
- **升级冲突**：`manager.py` 是上游活跃文件，4 处标记紧贴上游行，合并 0.39+ 时可能文本冲突；冲突时
  按标记归属重挂即可（纯调用，无逻辑）。语义冲突由行为锚定测试侦测。等待清单是生成物，每次合并上游
  后本就重新生成；本批次在清单里多 5 行，上游挪动 `_confirm` / `_run_one_blocking` 里的 `await` 时
  工具会把它们重开，复核后仍是默认规则。
- **回滚**：revert 接线提交（删桥接函数与 3 行调用）+ 删 `decisions.py` + revert 清单刷新即可；护栏包的
  旁挂字段可留（上游忽略，无记录器的 iCode 也不读它）；台账文件由运维直接删除。无数据迁移、无格式变更。

## ADR 判定

（按 DEVELOPMENT.md §6 判定 checklist）

1. 有被认真考虑但否决的备选方案？——**是**（对比表 B–I，含责任人未选的原备选一/二、被裁决否定的 F，
   以及实施期为避开等待清单而评估的 I）。
2. 撤销代价高？——**是**。`guard_decisions.jsonl` 的记录格式与决策文件私有键 `_aixcoding_guard` 是落盘
   /跨进程契约，运维排障口径会依赖它。
3. 约束未来工作模式？——**是**。"规则 id 只走旁挂字段、永不进 `reason`"与"拦截/确认台账由 iCode 侧
   单写"是后来者会问"为什么"的约束。
4. 依赖上游非公开接口或行为？——**是**。接线依赖两个私有方法内的局部量与结构（假设 2），已登记
   anchor；"未知键忽略"是明文契约，不计入。

结论：①–④ 均成立 → 决策记录为
`standards/adr/guard-decision-log--single-ledger-sidecar-channel.md`（草案随本 design 一并呈报）。
