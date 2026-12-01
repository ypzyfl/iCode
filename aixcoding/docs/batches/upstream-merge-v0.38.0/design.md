# 设计：追上游 v0.38.0（upstream-merge-v0.38.0）

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认。校验：uv run python aixcoding/tools/check_docs.py
-->

- 责任人：周彬
- 状态：已确认
- 确认日期：2026-12-01
- 确认意见：无特别意见

## 方案概述

按 `standards/UPGRADE-RUNBOOK.md` 在 **`main_aixcoding_cli_with_icode_0.38.0`** 分支上把
基线从上游 0.35.2 升至 **v0.38.0**（merge 目标 ref = release commit
`1fe4b1cd01b2e56f049db39d16af2ba4aad381fe`，责任人 2026-11-30 裁决；本次 release tag =
镜像头 `main_iCode`，三者同一）。分支定位与后续用途见 requirements.md「背景与问题」。

```
上游 v0.38.0 = 1fe4b1cd（= v0.38.0 tag = main_iCode = origin/main_iCode，已核实）
        │
        ▼
main_aixcoding_cli_with_icode_0.38.0 @a0529a56（= origin/main_aixcoding_cli，0/0）
        │  git merge 1fe4b1cd → 19 文件 / 27 hunk 解冲突（停在合并中间态，不自动提交）
        │  → 语义适配 D1（initialization_build.py，auto-merge 带入无文本冲突）
        │  → 重生成 trajectory_wait_manifest.json → 三层核对 → verify.py --smart（将升级为 --full）
        ▼
升级实证（冲突清单 / 处置 / 测试结果）→ 责任人裁决"合并代价是否可接受"
```

与 runbook §0/§1 标准动作的差异与说明：

- **镜像无需再动**：本地 `main_iCode` = `origin/main_iCode` = `1fe4b1cd`（实时 `ls-remote` 核实）；
  本地与 `origin` 均无 `v0.38.0` tag，release 身份经 `git ls-remote --tags
  https://github.com/openJiuwen-ai/iCode.git` 核实，merge 使用完整 SHA；
- **merge 停在冲突态**（责任人裁决 ④）：`git merge 1fe4b1cd` 不自动提交，解冲突、验证、
  汇报后再单独请示 commit；
- **不另拉特性分支**：本分支本身就是为升级尝试新建的分支（非 `main_aixcoding_cli` 本体）；
- 升级前基线全绿（2026-11-30）：`gen_customizations --strict` 130 行 / 205 marker / 22 design /
  24 退役 / 0 warning；`check_docs --closure` OK（32 ADR / 53 design / 52 self-review）；
- **手册解耦**（沿用 v0.35.2 裁决）：`aixcoding/manual/` 内容本批次不同步；仅核对捆绑机制键
  `BUNDLED_DOCS_PATH` / `BUNDLED_DOCS_PREFIX` / force-include 目标——区间**零改动**（已核实）；
- **同事两条分支的参照价值（2026-11-30 评审后修正）**：
  - `origin/main_aixcoding_cli_0.38.1 @8a38dd15`（zzz18621142490-creator）：基于
    `main_aixcoding_cli_0.35.2` 线，冲突解在 11 个共享文件上完整保留了定制标记，**可参照**。
    但按 `src/chrys/*/aixcoding/` 包文件清单实测：其分支**缺少**当前主线的 14 个定制文件
    （`llm_call_interception/` ×5、`llm_queue/` ×3、`kernel/aixcoding/queue_progress.py`、
    `app/aixcoding/{acp,cli}` 的 queue 模块等）——即 `llm-call-interception` / `model-queue-client` /
    `model-queue-progress` 三个批次均不在其分支；反之其分支**多出** 17 个 `telemetry` 包文件
    （直改上游 telemetry 路线，非本批次范围）。故 7 个 queue-progress 接线文件**无参照**。
  - **`origin/main_aixcoding_cli_0.38.0 @99e1c3a6`（同一作者，2026-11-30 10:32）：与本批次最相关的
    参照**——父 2 = `a5eaba94`（主线 #155，**含 queue-progress 三批次**），父 1 = `b2327b46`
    （0.35.2 线已合上游 0.37）。该分支上 Smart Test **FAILED：128 个失败（上游 112 + 定制 16）**，
    根因分析见 `fork/temp/2026-11-30-smart-test-0.38.0-merge-regression-analysis.md`（责任人侧调查
    报告）。其结论直接适用于本批次：**~95 个上游失败是真实合并适配缺口**（`tests/support/
    initialization_build.py` 严格签名夹具 vs 我方 `builder.py` 的 `on_queue_status` 透传，语义冲突、
    git 判无冲突），另 ~33 个为本机环境噪音（见"风险"节）。本设计据此新增 **D 组处置**
    （见下）。该分支的失败同时印证：**git 合并成功 ≠ 升级成功**，`verify.py --smart` 必须在
    合并结果上跑。
  - 逐文件对照结论见「同事解法参照对照」表，其中 **1 处判定不可照搬**（context_management.py）。

### 干跑实测（merge-tree --write-tree，2026-11-30，未动工作区）

区间 1235 文件、+132013/−16294，冲突 **19 文件 / 27 hunk**（v0.35.2 批次 1 处）。
我方在 19 个文件上的改动**全部为纯新增钩子行**（除 `panel.py` −1、`context_management.py` −3、
`documentation.py` −5、`Code.yaml`/`QA.yaml` 各 −1、`test_hooks.py` −2、
`test_command_suggestions_i18n.py` −5 外零删除），上游则为大改（`panel.py` +1589/−183、
`screen.py` +825/−103、`app.py` +336/−132）。冲突形态 = "我方插入点 vs 上游同点重构"，
处置原则 = **接受上游新结构，在其上重放我方标记行**（runbook §2：不允许整体接受一方）。

#### A 组：queue-progress 接线（7 文件 / 8 hunk，无同事参照）

| # | 文件（hunk） | 在册定制点 | 两侧改动 | 处置意见 | 预期 marker |
|---|---|---|---|---|---|
| A1 | `src/chrys/orchestration/engine/build/construction.py`（import 区） | `model-queue-progress:publish` | 我方 `from chrys.kernel.aixcoding.queue_progress import make_queue_status_publisher`；上游新增 `from chrys.foundation.util.abandonable import run_abandonable` | **并存**：两行 import 均保留，按上游 import 排序位置插入我方行。函数体内 `on_queue_status=make_queue_status_publisher(bus, session.session_id)` 调用点（上游 `build_agent_fn(...)` 调用）auto-merge 通过，需 merge 后核对该调用仍存在 | 2（不变） |
| A2 | `src/chrys/orchestration/session_host.py`（import 区） | `model-queue-progress:headless-event-type` | 我方 `from chrys.foundation.util.session_ids import SESSION_SHORT_ID_LEN, session_short_id` + `GatewayQueueStatus` import；上游**删除**了 `session_ids` import（该符号已内联/迁移） | **保留我方 `GatewayQueueStatus` import，接受上游删除 `session_ids` import**。需 merge 后核对上游是否仍需要 `session_short_id`——若上游已不再引用则我方亦不应保留；`_HEADLESS_RUN_EVENT_TYPES` 白名单中的 `GatewayQueueStatus` 项 auto-merge 通过（第 2 个 marker），核对在位 | 2（不变） |
| A3 | `src/chrys/service/llm/clients.py`（`create_client` 签名） | `model-queue-progress:factory-passthrough` | 我方在 `*` 之后加 `on_queue_status` 参数；上游在同位置新增 `request_role` / `request_scope` | **并存**：`*` 后依次为上游 `request_role`、`request_scope`，再接我方 `on_queue_status`（keyword-only 顺序不影响调用）。其余 4 个 marker（`queue_cancel_http` 组装、`_assemble_stack` 透传）auto-merge 通过，核对在位。`request_role/scope` 为发给模型服务的请求头元数据，与我方回调正交 | 5（不变） |
| A4 | `src/chrys/app/cli/progress.py`（import 区） | `model-queue-progress:cli-line` | 我方 `from chrys.app.aixcoding.cli.queue_line import QueueLineNote`；上游新增 `from chrys.app.cli.headless import warning_text` | **并存**：两行 import 均保留。`TurnProgress.handle` 体内 5 个 marker auto-merge 通过，核对在位 | 6（不变） |
| A5 | `src/chrys/app/acp/server.py`（import 区 ×2） | `model-queue-progress:acp-notification` | hunk1：我方 `queue_notify` import vs 上游新增 `workspace_commands` import 块；hunk2：我方 `GatewayQueueStatus` import vs 上游新增 `once_close.finish_close` import | **并存**：三处 import 均保留，按分组位置插入。`ext_notification` 白名单 / `_handle_chrys_extension_event` 分支 / `TurnStarted` 重置 3 个 marker auto-merge 通过，核对在位 | 5（不变） |
| A6 | `src/chrys/app/tui/widgets/chat/panel.py`（`_turn_waits` 函数体） | `model-queue-progress:waiting-row-visibility` | 我方：`agent_running` 检查后插入 `queue_note` 短路分支，随后沿用旧算法 `last = next(reversed(children)…)； return waits_after(last)`；上游：**重写**等待行定位算法（`_process_controller.waiting_live_rows()` + `_transcript_occurrences` 出现序号 + 折叠段两槽扫描，并新增 `_waiting_occurrence` / `record_transcript_occurrences` / `apply_transcript_order` 三个方法）。hunk1（import）：上游删除了 `QueueNoteChanged, WaitingRow` 的 import（仅留 `waits_after`） | **最高风险项**。处置：(a) import 行恢复为 `from chrys.app.tui.widgets.chat.waiting_row import QueueNoteChanged, WaitingRow, waits_after`——需先核对上游新文件体是否仍引用 `WaitingRow`（`_transcript_end` 中 `isinstance(entry, WaitingRow)`，auto-merge 通过，应仍需要）；(b) `_turn_waits` 采用**上游新函数体整体**，仅在 `agent_running`/`replay_in_progress` 检查之后、上游新算法之前**重放我方 `queue_note` 短路分支**（语义不变：有排队提示即视为等待中）；(c) `on_queue_note_changed` 方法整体保留，置于 `_turn_waits` 之后。签名与两处调用点（`_show_waiting_row` / `_sync_waiting_row`）上游未变。`QueueNoteChanged` / `queue_note` 定义在 `waiting_row.py`（我方扩展，该文件上游区间零改动，auto-merge 结果已核实 12 处标记存活） | 2（不变） |

> **A6 实施核对结果（2026-11-30，独立评审 blocker 2 处置后修正）**：(a) 上游 0.38.0 新文件体**已零引用**
> `WaitingRow`（`_transcript_end` 的 `isinstance(entry, WaitingRow)` 亦被上游移除），import 实际恢复为
> `from chrys.app.tui.widgets.chat.waiting_row import QueueNoteChanged, waits_after`——**不含 `WaitingRow`**，
> 否则 ruff F401。(b)(c) 按上文执行。另：上游新增的 `apply_transcript_order` 方法末尾
> `self._sync_waiting_row()` 须**原样保留**（AI 首轮解冲突时误判为"已重放方法体的重复行"删除，经评审
> 发现后恢复；教训见 verification §12.1）。
| A7 | `tests/app/tui/screens/test_prompt_shortcut_send.py`（`Builds.create_client` 替身签名） | `model-queue-progress:test-double` | 我方替身加 `on_queue_status: Any = None`；上游替身加 `request_role` / `request_scope` | **并存**：`*` 后三者均保留，与 A3 的真实签名一致 | 1（不变） |

A 组淘汰检查预判：上游区间所有 "queue" 提交（steer/cancel 排队消息、`queued composer ownership`）
均指 **TUI 消息队列**，与我方 **gateway 侧模型并发队列**（`GatewayQueueStatus`、队列位置提示、
取消排队）语义不同，**不构成等价实现**；`model-queue-client:queue-cancel` 的 removal_condition
已有"2026-11-24 责任人确认网关无法感知客户端断连"在案。预判 A 组零淘汰候选，最终以 merge 后
`--report` 全景复核为准。

#### D 组：语义冲突点（auto-merge 带入、无文本冲突——2026-11-30 评审新增，**阻塞级**）

> 来源：Deepseek-V4-Pro 独立评审发现 1 + `99e1c3a6` 回归报告 §3.1。此类冲突**不进 19 文件
> 文本冲突清单**（两侧改的是不同文件，git 判无冲突），只在合并结果上跑测试才暴露；
> 两个父提交各自全绿。排查方法 = 以"我方新增形参的所有调用方"为线索 `git grep` 全部替身。

**证据链（merge-tree 结果树 `c2c16406` 实测）**：源码中 `create_client(` 共 7 个调用方，**仅
`src/chrys/orchestration/engine/build/builder.py:549`（`_acquire`）传 `on_queue_status=`**
（第 554 行，marker `AIxCoding queue-progress: build passthrough`，auto-merge 通过）。上游 0.37
新增 `tests/support/initialization_build.py`（merge-base 与我方 HEAD 均**不存在**该文件，随 merge
带入），其 `_client()`（第 38–49 行）为**严格手写签名**，`*` 后仅 `request_role` / `request_scope`，
`install()`（第 83 行）用 `create_autospec(module.create_client, side_effect=_client)` 同时替换
`builder` 与 `children` 两个模块的 `create_client` → `builder` 路径传入 `on_queue_status` 时
`_client()` 抛 `TypeError: got an unexpected keyword argument 'on_queue_status'`。

| # | 文件 | 在册定制 | 性质 | 处置意见 | 预期 marker |
|---|---|---|---|---|---|
| D1 | `tests/support/initialization_build.py` | **新定制点 `C181`**（本批次登记；旧式编号，与升级批次先例 C133/C139/C143/C144 一致——新式 `<batch>:<point>` 在带点号的升级批次目录下结构性不可用，见下方登记口径） | 上游新增测试夹具，严格签名不含我方形参 | `_client()` 签名 `*` 后补 `on_queue_status: Any = None`（与 `request_role` / `request_scope` 并列，位置在上游两参之后），并在 import 区加 `from typing import Any`（上游现有 import 无 `typing`）。按 R3 在该形参行加单行 marker `# AIxCoding queue-progress: test double accepts the callback` | **+1**（新 marker） |

**同类替身全仓排查结论（merge-tree 结果树 `tests/` 全量 `git grep "create_client"`，排除法）**：

| 替身位置 | 形态 | 判定 |
|---|---|---|
| `tests/support/initialization_build.py::_client` | 严格 keyword-only，无 `**kwargs`；patch `builder` + `children` | **需适配（D1）** |
| `tests/app/tui/screens/test_prompt_shortcut_send.py::Builds.create_client` | 严格，但已是 A7 文本冲突，按 A7 并存 | 已覆盖 |
| `tests/app/features/buddy/test_replies.py:121 / 200 / 283` | 严格 keyword-only（`session_id` / `parent_session_id` / `session_dir` / `request_role`），无 `**kwargs`；patch `chrys.service.llm.clients.create_client` | **无需适配**：buddy 路径不经 `builder`，调用方不传 `on_queue_status`（7 个调用方中仅 `builder.py` 传） |
| `tests/app/cli/test_run_hook_output.py:41` / `test_run_streaming.py:49` | `**_routing: object` 吞参 | 安全 |
| `tests/app/acp/test_chrys_in_chrys.py:351` | `**kwargs: Any` 吞参 | 安全 |
| `tests/app/cli/test_workspaces.py:190` | `fail_restore(*args, **kwargs)` 转发真实函数 | 安全 |
| `tests/app/{acp,cli}/test_initialization.py`、`test_workspace_sessions.py`、`test_diff_preview_engine.py`、`test_fresh_turn_authority.py`、`test_rollback_window.py`、`test_session_handler.py`、`test_sub_agent_replay_counters.py`、`test_session_takeover.py`、`features/session_title/test_updater.py` | `create_autospec(create_client, side_effect=[…] / return_value=…)`：autospec 复制**真实**签名（合并后含 `on_queue_status`） | 安全 |
| `tests/app/cli/test_rsi_headless.py:238` | `**_kwargs: Any` 吞参 | 安全 |

**D1 登记口径（2026-11-30 核对工具匹配规则后修正）**：`gen_customizations.py` 的匹配键是
(落点, marker 锚) 且**按文件**匹配（`longest-anchor-first per file`），一个登记行只对应一个文件——
D1 与 A7 是不同文件，**不能**并入 `model-queue-progress:test-double` 孪生组，须作为**本批次新
定制点**登记。**id 采用旧式 `C181`**（责任人 2026-11-30 裁决，选项 A）：新式
`<batch-slug>:<point-slug>` 在本批次目录下**结构性不可用**——`gen_customizations.py` 的
`SEMANTIC_ID_RE = [a-z0-9]+(?:-[a-z0-9]+)*:…` 不接受点号，且第 299 行强制 batch 前缀 ==
目录名，而升级批次目录按既有惯例带版本点号（`upstream-merge-v0.38.0`）；前 4 个升级批次
（v0.33.0 / v0.34.0 / v0.35.1 / v0.35.2）因此全部使用旧式 `C###`（C133 / C139 / C143 / C144），
新式 id 在带点号目录下全库零先例。`C181` = 当前高水位 `C180` 的下一个，未占用。落点
`tests/support/initialization_build.py`，anchor `_client()`（`InitializationBuild.install` 经
`create_autospec` 替换 `builder.create_client`），risk 低，removal_condition「随
model-queue-progress:factory-passthrough」。该 design 的责任人是李海潮（非本批次责任人），
新点落本批次 design 可避免跨责任人重签；`model-queue-progress/design.md` 登记表**不动**。
marker 文本与 A7 同文本（`AIxCoding queue-progress: test double accepts the callback`），不含批次
后缀——旧式 `C###` 下无"前缀必须等于目录名"约束，匹配按文件分组不构成跨文件冲突（复审已核实）。

> **规范缺口留档（非本批次处理）**：DEVELOPMENT.md §5「新 id 前缀必须等于 design 所在批次目录」
> 与升级批次目录带点号的惯例冲突，导致升级批次只能用旧编号。建议另立 madr 轻量决策记录或 ADR
> 处理（选项 B 改目录名 / 选项 C 改工具正则），本批次仅在 verification.md 留痕。

#### B 组：共享定制（11 文件 / 17 hunk，同事解法可参照）

| # | 文件（hunk） | 在册定制点 | 两侧改动 | 处置意见 | 同事解法 | 预期 marker |
|---|---|---|---|---|---|---|
| B1 | `src/chrys/app/tui/app.py`（`main()` registry 加载） | `C034`（catalog-sync）、`C172`（auto-update） | 我方：`registry.load_all()` 之前插入 `sync_catalog_blocking()`；上游：改为 `if selected is not None: registry.load_all_readonly()` / `else: registry.load_all()` 分支（新增 `--workspace` 选中即只读模式） | **采用上游 if/else 结构，将我方 catalog 同步块移到 if/else 之后**（agent profile 预检完成、`ModelProfileRegistry()` 之前），只读模式下同样执行同步（同步只写模型 catalog，与 agent profile 只读无冲突）。`start_sync_runtime` / `stop_sync_runtime` 两处（`_on_successful_turn`）auto-merge 通过。`C172` auto-update 块 auto-merge 通过 | 可参照（同事即此解） | 2（不变） |
| B2 | `src/chrys/app/tui/screens/main/commands.py`（`SlashCommandActions` 字段） | `C008`、`C009–C012` | 我方：`warn` 之后加 `open_login` / `perform_account_logout` 两个无默认值字段；上游：同位置加 4 个带默认值的 `*_workspace_*` 字段 | **并存**：我方两个无默认值字段须保持在上游带默认值字段**之前**（dataclass 规则），顺序：`warn` → 我方 2 字段 → 上游 4 字段。其余 4 个 marker（import / protocol stub / 方法 / `SlashCommandDef`）auto-merge 通过 | 可参照（同事即此解） | 5（不变） |
| B3 | `src/chrys/app/tui/screens/main/screen.py`（import 区） | `model-queue-progress:cancel-button-screen-handler` | 我方：`queue_cancel_button` import + `RightClickScreenCopyMixin` + `QUIT_BINDING, localized_binding`；上游：新增 `workspace_text` / `cancel_textual_mouse_chain` / `BACK_BINDING` / `COPIED_TITLE` | **采用上游 import 块整体 + 重放我方 `queue_cancel_button` import**（带 marker） | 部分参照（同事无 queue import） | 1（不变） |
| B4 | `src/chrys/app/tui/screens/main/screen.py`（`on_unmount`） | `C017`（+ `C013`/`C016` auto-merge） | 我方：`on_unmount` 开头取消 `_login_silent_check_task`；上游：`on_unmount` 开头加 `self._release_history_selection()` | **并存**：我方登录任务取消块在前，上游 `_release_history_selection()` 紧随其后，其余保持上游 | 可参照（同事即此解） | 1（不变） |
| B5 | `src/chrys/service/context/providers/context_management.py`（`_INSTRUCTIONS` ×2） | `C053` | 我方：0.35.2 版长文案 + `{APP_DISPLAY_NAME}` 品牌替换 ×2（f-string）；上游：提示词**整体压缩重写**（`## System reminders` 段缩短，`### Important` 段删除，并新增 `_AUTOMATIC_COMPACTION` / `_MANUAL_COMPACTION` 两个常量） | **实证（2026-11-30）**：上游 0.38.0 的 `_INSTRUCTIONS` 全文**既无 `iCode` 字面量，也无任何产品自引用句**（"When the user explicitly asks about X's reminder mechanism…" 一类句子被整体删除）——我方 `{APP_DISPLAY_NAME}` 替换在上游新文案上**无操作可做**，`C053` 退化为"零替换"。处置意见：**采用上游新文案原文**（普通 `"""` 字符串，`{compaction}` 占位符保持上游原样，不再是 f-string），**不保留** `APP_DISPLAY_NAME` import 与 marker——`C053` 登记行**退役候选**，呈报责任人裁决（见"升级决策交付物"第 2 条对比分析）。裁决前本文件按上游原文解冲突；若责任人裁决保留，则需改回 f-string 并指定自引用句落点（上游新文案无可插入的自然位置，须新增文案——属定制功能新增，超出升级批次范围）。`C053` removal_condition 为「随 C050」，其去留随品牌组整体裁决 | **不可照搬**：同事保留了我方 0.35.2 旧长文案（仅改为 f-string），等于静默回退上游有意的 token 压缩，且该文案引用的 `### Important` 段语义已被上游废弃 | **退役（责任人 2026-11-30 裁决）** |
| B6 | `src/chrys/service/context/providers/documentation.py`（×2） | `C051`、`C052` | 我方：`{APP_DISPLAY_NAME}` 品牌替换 + 扩写说明；上游：两段文案均压缩重写（`chrys is its internal name` 句删除，`iCode checkout` 保留） | **采用上游新文案 + 品牌替换**：上游新文案含 `iCode` 字面量 3 处（`## iCode documentation` / `You run inside iCode {__version__}` / `in an iCode checkout`）与 `iCode questions` 1 处，逐处替换为 `{APP_DISPLAY_NAME}`，保持 f-string。不保留我方 0.35.2 扩写文本 | 部分参照：同事保留了我方扩写文本（同样是回退上游压缩），本设计**不采纳**其文案，仅采纳其"品牌替换 + f-string"手法 | 2（不变） |
| B7 | `src/chrys/service/profiles/agents/builtins/Code.yaml`（身份句） | `C060` | 我方：`You are an expert coding assistant named "AIxCoding". You help users write…`（0.35.2 句式）；上游：`You are iCode, a coding assistant. Deliver the requested change and evidence…` | **采用上游新句 + 最小品牌替换**：`You are a coding assistant named "AIxCoding". Deliver the requested change and evidence that it works. …`（其余句子逐字保留上游） | 可参照（同事即此解） | 2（不变） |
| B8 | `src/chrys/service/profiles/agents/builtins/QA.yaml`（身份句） | `C061` | 同 B7 | `You are a read-only assistant named "AIxCoding" for questions about code, architecture, and usage. …`（其余逐字保留上游） | 可参照（同事即此解） | 2（不变） |
| B9 | `src/chrys/service/skills/adapter.py`（`SKILLS_STATIC_PROMPT` 约束段） | `C057` | 我方：上游旧文案中 `user's file/network/process privileges` → `{app}` 占位符；上游：整段压缩重写 | **采用上游新文案 + 占位符**：上游新句 `scripts retain the user's file/network/process privileges and most environment variables` → `…and most of the {app} process environment variables` | 可参照（同事即此解） | 1（不变） |

> **B9 实施核对结果（2026-12-01，PR #158 peer review 发现与 C053 判断标准不一致，责任人选 (a) 退役）**：上游 0.38.0 新句
> `…and most environment variables.` **无 `iCode`、无产品自引用**——与 B5/C053 同一前提（"上游无自引用则需求在上游层面自然
> 满足"）。C4 在该句重新插回 `of the {app} process` 属品牌替换惯性，与 C053 退役逻辑不一致。**处置改为采用上游原文**：
> `adapter.py` 该句恢复上游原文、删 marker；`provider.py` 两次 `.format()` 去掉 `app=`、删 `APP_DISPLAY_NAME` import 与 marker；
> 定制测试 `test_c057_c058_skill_prompt_probe_and_render_bind_app` 删除；`C057`/`C058` 移入 `branding-and-command/design.md`
> 退役记录（该 design 按 R10 重签）。上文"采用上游新文案 + 占位符"与对比五第 2 条作废。
| B10 | `src/chrys/service/skills/adapter.py`（`_collect_skill_paths` docstring） | `C163-C166` | 我方：`Auto-loaded locations, in scan order (first root wins name clashes):` + 两条 `.aixcoding` 根说明；上游：仍为 `Auto-loaded locations:` | **保留我方句式**（我方新增了扫描顺序语义，上游未改此句），docstring 中 `.aixcoding` 两条说明 auto-merge 通过 | 可参照（同事即此解） | 4（不变，含函数体 2 处） |
| B11 | `src/chrys/service/skills/adapter.py`（`create_skills_provider` 签名与 docstring） | 同上 | 我方：`project_skills_enabled` 参数 + docstring 补 `.aixcoding/skills` 说明；上游：拆出 `_prepare_skill_paths(config, runtime, *, workdir_skills_enabled)` 新函数，参数**更名** `project_` → `workdir_` | **采用上游新结构**（`_prepare_skill_paths` 签名 + docstring），核对我方 `.aixcoding` 说明句是否仍适用于新 docstring（上游新 docstring 较短，若无合适落点则不强行插入——该说明为纯注释、非登记 marker）；**`workdir_skills_enabled` 更名须同步核对** `cwd_aixcoding_skill_paths(config, runtime)` 签名（定制包内，上游不可见）与 `_collect_skill_paths` 调用是否仍传 `project_skills_enabled=`（上游已改，auto-merge 通过的部分需核对无 `TypeError`） | 可参照（同事即此解） | — |
| B12 | `tests/app/cli/test_approvals.py`（usage 断言） | `C097` | 我方：`assert …startswith("usage: aixcoding-cli approval ")`；上游：改为先取 `help_text` 再断言 4 项（含 `--workspace` / `--workdir DIR` / `not --project`） | **采用上游新断言块 + 品牌替换**：`help_text.startswith("usage: aixcoding-cli approval ")`，其余 3 项上游断言逐字保留 | 可参照（同事即此解） | 1（不变） |
| B13 | `tests/app/cli/test_hooks.py`（validate 提示文案断言） | `C100-C101` | 我方：`Project hooks:` + `aixcoding-cli hook validate`；上游：`Working directory hooks:` + 多处文案变化 | **采用上游新文案 + 仅替换品牌词**：`Working directory hooks: … 'run 'aixcoding-cli hook validate' for details)`，`Project` → `Working directory` 跟随上游（上游术语变更，非品牌） | 可参照（同事即此解） | 2（不变） |
| B14 | `tests/app/tui/i18n/test_command_suggestions_i18n.py`（`/man` 索引期望） | `C024`（+ `C086` auto-merge） | 我方：`/sessions` 行后插入 `/login` / `/logout` 两行；上游：`/sessions` 描述改为 `Browse saved sessions or open one by ID` | **采用上游 `/sessions` 新描述 + 保留我方两行** | 可参照（同事即此解） | 8（不变） |

#### C 组：生成产物（1 文件 / 2 hunk）

| # | 文件 | 性质 | 处置意见 |
|---|---|---|---|
| C1 | `tests/architecture/trajectory_wait_manifest.json` | 守卫生成产物（`uv run python -m tests.support.trajectory_wait_inventory`），JSON 不可携带 marker，auto-update 批次 design §4 第 2 行先例 | **不手工合并**：解完 A/B 两组 22 个 hunk 后，以**上游版本为基础**运行守卫重新生成（守卫会同时收录上游新增等待点与我方定制等待点）；生成结果须通过 `tests/architecture` 套件 |

### 已预见的语义适配点（auto-merge 通过但需核对）

| 文件 / 产物 | 在册定制 | 上游区间变化 | 核对口径 |
|---|---|---|---|
| `AGENTS.md` | `C001` / `C130` / `C131` | 上游重写（干跑树 5 marker 存活 = 我方 HEAD 5） | 三段逐段人工比对入口段完整性 |
| `pyproject.toml` | `C002` / `C003` / `C103` / `C132` / `C141` / `C154` / `C157` / `C173` | 依赖全部精确钉版（`>=` → `==`）、新增 `lxml==6.2.0`、version 0.35.2→0.38.0（干跑树 8 marker 存活 = 我方 HEAD 8） | 上游自身变更不属我方 R2；merge 后 `uv sync --frozen` 对齐；`lxml` 为上游新增运行时依赖（走 §8，非 R11） |
| `uv.lock` | — | +262/−223 | `uv sync --frozen` |
| `src/chrys/app/tui/screens/main/event_handlers.py` / `subscriptions.py` / `view_adapter.py` / `ports.py` / `main_screen_presenter.py` / `engine/build/builder.py` / `llm/observer.py` | `model-queue-progress:tui-handler` 等 6 点 | auto-merge 通过 | `model-queue-progress` 定制测试全套机检 |
| `src/chrys/service/llm/chat_completions/client.py` | `model-queue-client:queue-cancel` / `queue-frame-guard` | auto-merge 通过 | `model-queue-client` 定制测试 |
| `src/chrys/app/tui/widgets/chat/waiting_row.py` | `model-queue-progress:waiting-row` / `waiting-row-cancel` / `queue-note-row-tests` | 上游区间**零改动**（已核实干跑树 12 marker 存活） | A6 对接正确性由 `tests/app/tui/widgets/chat/test_queue_note_row.py` 机检 |
| `src/chrys/app/cli/app.py` | `C004` | auto-merge 通过 | startup hooks 定制测试 |
| `src/chrys/app/acp/session_manager.py` | `C178` | auto-merge 通过 | `model-config-restore` 定制测试 |
| `src/chrys/app/tui/screens/models/screen.py` | `C174–C177` | auto-merge 通过（F4 禁用相关） | `catalog-sync` 定制测试 + TUI 冒烟 F4 |
| `src/chrys/foundation/platform/__init__.py` | `C158` | auto-merge 通过 | `skills-aixcoding-dirs` 定制测试 |
| `locales/chrys.pot` / `zh-Hans/LC_MESSAGES/chrys.po` | R2 表生成/登记产物（`C027` 借壳 key） | 上游新增/变更文案条目 | 与 4 个借壳 key 零交叠核对；merge 后重走 i18n 管线验证 hash 幂等 |
| `tests/conftest.py` | `C159-C160` | auto-merge 通过 | `skills-aixcoding-dirs` 定制测试 |
| `tests/support/tui_helpers.py` | `C029` | auto-merge 通过 | tui 定制测试 |

环境与机制核查：

- `.python-version` 零变化（3.14.10）；`uv.lock` 大改随 merge 带入，`uv sync --frozen` 对齐即可
  （上游 `lxml==6.2.0` 为 CPython 3.14 Windows wheel 钉版，上游提交 `98b31020` 说明）；
- `BUNDLED_DOCS_PATH`（`foundation/documentation.py`）、`BUNDLED_DOCS_PREFIX`（`scripts/check_wheel.py`）
  区间**零改动**，`C154–C157` 捆绑契约无暴露；
- 上游区间**零触及** `src/chrys/*/aixcoding/` 与根 `aixcoding/`（已核实 1235 文件清单无匹配）；
- `verify.py --smart` 委托上游 `chrys_test --smart` + 定制全套；上游 pytest addopts 变化需 merge 后核对
  （v0.35.2 批次已确认 `-n 8 --dist=worksteal` 调度继承，本次若有变化在 verification 记录）。

## 备选方案对比

| 方案 | 优点 | 缺点 | 升级冲突面（R1） | 结论 |
|---|---|---|---|---|
| A. merge release commit `1fe4b1cd`，27 hunk 按"接受上游结构 + 重放标记行"逐点处置 + D1 语义适配（本设计） | 保留全部在册定制；同事 11 文件解法可参照；实证数据完整 | A6 需在重写算法中重新落位；B5 有 1 处登记点语义退化待裁决 | 中（实测 19 文件 + 1 语义点） | **选定**（责任人已裁决目标 ref 与管线） |
| B. 等待后续版本再升级 | 可能少一次升级成本 | 违反 §8 节奏条款；债务继续累积（已跨三版本） | 更大 | 否决 |
| C. 整体采用同事 `8a38dd15` 的解法 | 省去 11 文件的分析 | 其分支不含 queue-progress 定制，7 文件无解；`context_management.py` / `documentation.py` 回退了上游有意的提示词压缩 | — | 否决（责任人已裁决"可参照不可照搬"） |
| D. 先把 `main_aixcoding_cli_0.38.1` 合入本分支再 merge 上游 | 复用其冲突解 | 引入一条基于旧主线的分叉历史（269 独有提交），冲突面不减反增 | 更大 | 否决（责任人已裁决不对齐） |
| E. rebase 定制提交到 v0.38.0 | 历史线性 | 改写已发布历史，纪律禁止 | — | 否决 |

## 上游改动清单（R2）

**本批次我方对上游文件的改动 = merge 冲突解 19 文件（A/B/C 组）+ 语义适配 1 文件（D 组）+
全量验证后增补 5 文件（E 组，上游 `tests/`）+ 品牌化专项复盘增补 2 文件（E8/E9）= 27 文件**。
A/B/C 组全部落在既有在册定制点（27 个登记 id）；新增定制点 **8 个**（`C181`–`C188`，除 `C187` 为上游 `src/` 外全部为上游 `tests/` 文件）。
**已裁决路径**（2026-11-30 两轮签认）strict 终态 → **135 行 / 210 marker / 23 design /
25 退役**（−1 `C053` 退役 +6 新增，design 数 +1 因本批次首次有登记行）。逐文件"改什么 / 几行"即上表「干跑实测」A/B/C/D 四组的"处置意见"列，预估行数：

| 文件 | 改什么（相对上游 `1fe4b1cd` 的净效果） | 预估行数 | 标记注释位置 |
|---|---|---|---|
| `src/chrys/orchestration/engine/build/construction.py` | 插入 queue_progress import 2 行（marker + import）+ `on_queue_status=` 实参 1 行 + 绑定说明注释 2 行（Kimi-K3.1-Pro blocker 1：publisher 改绑 `target.session_id`，与同函数 `build_agent_fn(session_id=target.session_id)` 一致；上游 0.38.0 新增 `target = staged.restore_session or session`） | +6 | 既有 `AIxCoding queue-progress: publish queue status` |
| `src/chrys/orchestration/session_host.py` | 插入 GatewayQueueStatus import 2 行（含 marker）+ auto-merge 带入的 `_HEADLESS_RUN_EVENT_TYPES` 白名单 marker 3 行 | +5（实测净差；设计期预估 +2） | 既有 `AIxCoding queue-progress: headless event type` |
| `src/chrys/service/llm/clients.py` | `create_client` 签名加 `on_queue_status` 1 行（含 marker 2 行）+ 其余透传（auto-merge） | +21/−1（= 我方现净差） | 既有 `AIxCoding queue-progress: client factory passthrough` ×5 |
| `src/chrys/app/cli/progress.py` | 插入 queue_line import 2 行 + `TurnProgress.handle` 体内 4 行（auto-merge） | +15 | 既有 `AIxCoding queue-progress: CLI line` ×6 |
| `src/chrys/app/acp/server.py` | 插入 2 处 import 4 行 + 白名单/分支/重置 3 行（auto-merge） | +18 | 既有 `AIxCoding queue-progress: ACP notification` ×5 |
| `src/chrys/app/tui/widgets/chat/panel.py` | import 恢复 `QueueNoteChanged, WaitingRow`；`_turn_waits` 新函数体内插入 queue_note 短路 7 行；保留 `on_queue_note_changed` 5 行 | +14/−1 | 既有 `AIxCoding queue-progress: queued turn waits behind status cards` ×2 |
| `tests/app/tui/screens/test_prompt_shortcut_send.py` | 替身签名加 `on_queue_status` 1 行 | +2 | 既有 `AIxCoding queue-progress: test double accepts the callback` |
| `src/chrys/app/tui/app.py` | catalog 同步块移位 + auto-update 块（auto-merge） | +31 | 既有 `AIxCoding catalog: startup sync + poll wiring` / `AIxCoding update` |
| `src/chrys/app/tui/screens/main/commands.py` | 2 字段 + import/stub/方法/Def（auto-merge） | +30 | 既有 `AIxCoding tui: /login /logout` ×5 |
| `src/chrys/app/tui/screens/main/screen.py` | queue-cancel import 1 行 + `on_unmount` 6 行 + 其余（auto-merge） | +42 | 既有 `AIxCoding tui: …` ×6 / `AIxCoding queue-progress: cancel-queue button handler` ×2 |
| `src/chrys/service/context/providers/context_management.py` | **`C053` 退役（已裁决）**：按上游新文案原文解冲突，零品牌替换；净效果 = 上游原文（−1 行 `APP_DISPLAY_NAME` import、−1 marker、−3 行替换） | 0 ~ −5 | `AIxCoding branding: reminder instructions self-reference` → 移入 `branding-and-command/design.md` 退役记录 |
| `src/chrys/service/context/providers/documentation.py` | 上游新文案品牌替换 5 处（prefix 第 1 行 ×2、第 2 行 ×2、后段 `checkout` ×1）+ import 1 行 + 2 marker | +6/−3（实测净差；设计期预估 +11/−5） | 既有 `AIxCoding branding: LLM prompt self-reference` / `prompt tail self-reference` |
| `src/chrys/service/profiles/agents/builtins/Code.yaml` | 身份句品牌替换 1 行 + marker 1 行 | +2/−1 | 既有 `AIxCoding branding: built-in agent self-reference` |
| `src/chrys/service/profiles/agents/builtins/QA.yaml` | 同上 | +2/−1 | 同上 |
| `src/chrys/service/skills/adapter.py` | marker 1 行 + `{app}` 占位 1 处 + docstring 句式 + `.aixcoding` 根接入（auto-merge） | +28/−3（实测净差；设计期预估 +29/−2，B9 修复后） | 既有 `AIxCoding branding: skill trust notice placeholder` / `AIxCoding skills: …` ×4 |
| `tests/app/cli/test_approvals.py` | usage 断言品牌替换 1 行 + marker 1 行 | +2/−1 | 既有 `AIxCoding branding: approval usage line` |
| `tests/app/cli/test_hooks.py` | 提示文案品牌替换 2 行 + marker | +4/−2 | 既有 `AIxCoding branding: hook validate hint text` ×2 |
| `tests/app/tui/i18n/test_command_suggestions_i18n.py` | `/login` `/logout` 两行 + 上游 `/sessions` 新描述 | +9/−5 | 既有 `AIxCoding tui: /man index expectation …` ×8 |
| `tests/architecture/trajectory_wait_manifest.json` | 守卫重新生成（不手工编辑） | 生成物 | 免 marker（JSON） |
| **D1** `tests/support/initialization_build.py`（`C181`） | `_client()` 签名 `*` 后加 `on_queue_status: Any = None`（含 marker 1 行）+ `from typing import Any` | +2（实测净差；设计期预估 +3） | **新** `AIxCoding queue-progress: test double accepts the callback`（与 A7 同文本，不同文件） |
| **E1** `tests/app/cli/test_workspace_cli.py`（`C182`） | 第 46 行 usage 断言 `icode workspace add-folder` → `aixcoding-cli workspace add-folder` + marker | +1/−1 | **新** `AIxCoding branding: workspace usage line` |
| **E2** `tests/app/cli/test_workspaces.py`（`C183`） | 第 412–415 行：argv[0] `icode` → `aixcoding-cli`（argparse prog 来源）、`program` 期望 `icode`/`icode run` → `aixcoding-cli`/`aixcoding-cli run` + marker（2 行注释） | +4/−3（实测净差；设计期预估 +1/−3） | **新** `AIxCoding branding: workspace usage line` |
| **E3** `tests/app/tui/screens/test_fork_session_dialog.py`（`C184`） | 第 128/130 行 `f"icode -s {fork_id}"` → `f"aixcoding-cli -s {fork_id}"` ×2 + marker | +1/−2 | **新** `AIxCoding branding: fork command uses the user command` |
| **E4** `tests/service/workspaces/test_registry.py`（`C185`） | 第 192 行 `newer version of iCode` → `AIxCoding` + marker | +1/−1 | **新** `AIxCoding branding: newer-version registry message` |
| **E5** `tests/service/skills/test_adapter.py`（`C186`） | 新增 `_isolated_skills_config()` helper（5 行含 2 行 marker 注释），显式关闭**两级** aixcoding 根（`auto_load_aixcoding_user_skills=False, auto_load_aixcoding_cwd_skills=False`——评审 Kimi suggestion 5：HOME 根此前仅因假 platform 缺 `aixcoding_dir` 抛 `AttributeError` 被降级跳过，非设计意图）；两处精确列表断言的 `SkillsConfig(...)` 改用该 helper | +8/−2 | **新** `AIxCoding skills: the product-owned .aixcoding roots` |
| **E6**（定制包，不占 R2） `src/chrys/service/aixcoding/llm_call_interception/installer.py` | `build_with_interception` 补 `follow_redirects: bool = True` / `enable_hooks: bool = True` 并透传 `current(...)`（上游 0.38.0 给 `_build_profile_http_client` 新增两参；`model_list.py` discovery 以 `enable_hooks=False` 直接调用，未透传即 `TypeError`）；**且 `enable_hooks=False` 时跳过 `_install_client_hooks`**（评审 Kimi blocker 2：上游契约 "Discovery disables redirects and all hooks"，探针实证此前仍装定制 hooks） | +8 | 既有定制点（`llm-call-interception` 批次） |
| **E7**（定制测试，不占 R2） `aixcoding/tests/branding/test_branding_runtime.py` | `test_c051_c052` 改为锚定上游新文案品牌位置；新增 `test_c052_…_names_the_brand_checkout`；`test_c053_…` 改为负向锚定（退役守卫：`_INSTRUCTIONS` 既无 `iCode` 亦无 `AIxCoding`） | +9/−6 | — |
| **E8** `src/chrys/service/profiles/agents/prompt_migration.py`（`C187`，2026-12-01 品牌化专项复盘增补） | 第 101 行 `raise OSError(f"…requires a newer iCode version; …")`——内置提示词迁移日志版本过新时的运行时错误，用户可见；改为 `{APP_DISPLAY_NAME}` 插值 + `from chrys.foundation.branding import APP_DISPLAY_NAME` + marker | +3/−1 | **新** `AIxCoding branding: prompt migration journal version error` |
| **E9** `tests/service/profiles/agents/test_builtin_prompts.py`（`C188`） | 第 537 行 `pytest.raises(OSError, match="version 2 requires a newer iCode version")`——上游 0.36–0.38 新增测试，精确断言 E8 的消息文本；品牌替换后同步改为 `AIxCoding` + marker | +1/−1 | **新** `AIxCoding branding: prompt migration error text` |

merge 带入的上游自身变更（版本行、依赖钉版、`lxml`、CI、docs、src/tests 等）不属我方改动；
R2/R3 以**合并后的新 merge-base**（merge commit 后 `git merge-base origin/main_iCode HEAD` =
`1fe4b1cd`，即 post-merge fork point）跑——两工具比较的是 `git diff <base>` 到**当前工作树**，
base 取上游头才能使上游合入内容不计入我方改动（`check_r2_diff.py` docstring 原文口径）；
**不是**合并前的分叉点 `2fd777f6`（该 base 下上游 1263 文件全部被误算为我方改动，R2 1137 /
R3 1149 error）。实测 base `1fe4b1cd`：R2 OK（105 上游净差文件全在授权池）/ R3 OK（102 检查、
3 豁免）。

**R1 自查**：本批次零新增接线点、零新增业务逻辑——全部改动是既有定制点在新上游结构中的
**原位重放**；业务逻辑已在定制包内（`*/aixcoding/`），上游只留钩子行。接线点数量与分布不变。

配套适配（非上游文件，不占 R2）：

- `aixcoding/docs/standards/UPGRADE-RUNBOOK.md`：收尾更新头部基线（0.35.2 → 0.38.0）；
- 本批次目录文档与 verification 留痕。

若 merge 后验证暴露新的上游测试品牌断言冲突或结构层失效（如 `workdir_skills_enabled`
更名导致定制包调用 `TypeError`）：停下按 R2 增补报批后再动。

## 对上游隐式行为的假设

| 假设 | 我方依赖方式 | 失效表现与对策 |
|---|---|---|
| `ChatPanel._turn_waits` 重写后，"有排队提示即等待中"的短路语义仍成立（上游新算法只在**无** queue_note 时执行） | A6：短路分支置于新算法之前 | `test_queue_note_row.py` / `test_queue_cancel_button.py` 红 → 核对 `_show_waiting_row` 调用时机与 `row.queue_note` 生命周期 |
| `QueueNoteChanged` / `queue_note` / `set_queue_note`（`waiting_row.py`，我方扩展）与上游新 `panel.py` 无命名冲突；上游 `_transcript_end` 仍引用 `WaitingRow` | A6 import 恢复 | `NameError` / `ImportError` → 以 dry-run 树为据核对上游引用 |
| 上游 `create_client` 新增资源所有权约束（"register `client.aclose` with its one close owner before next await"）不改变 `build_agent_fn(...)` 的 `on_queue_status` 形参契约 | A1 / A3 | `model-queue-progress` 定制测试红 → 核对 `builder.py` 的 `build_agent` 签名（`model-queue-progress:build-passthrough` auto-merge 通过） |
| `request_role` / `request_scope` 为请求头元数据，与 `on_queue_status` 回调正交、无执行顺序耦合 | A3 / A7 | 定制测试红 → 核对 `_assemble_stack` / `WireCallObserver` 构造顺序 |
| 上游删除 `session_ids` import 后，`session_host.py` 不再引用 `session_short_id` / `SESSION_SHORT_ID_LEN` | A2 | `F821` ruff 红 → 删除我方残留 import；若上游仍引用则保留 |
| `_HEADLESS_RUN_EVENT_TYPES` 白名单语义未变（漏加即 ACP / CLI 两前端静默失效） | A2（第 2 个 marker auto-merge） | `test_*headless*` 定制测试红 → 核对白名单位置 |
| `main()` 新增 `--workspace` 只读分支（`load_all_readonly`）下，catalog 同步（只写模型 catalog 文件）不与 agent profile 只读模式冲突 | B1 | 只读模式下启动报错 → 核对 `sync_catalog_blocking` 写入路径与 `selected` 语义 |
| `SlashCommandActions` 为 dataclass，无默认值字段必须先于带默认值字段 | B2 | `TypeError: non-default argument follows default argument` → 调整字段顺序 |
| `skills/adapter.py` 的 `project_skills_enabled` → `workdir_skills_enabled` 更名不波及定制包 `cwd_aixcoding_skill_paths(config, runtime)` 签名（其不接收该参数） | B11 | `TypeError` → 核对 `_collect_skill_paths` 调用点，必要时回 R2 报批 |
| 上游 `context_management.py` 新文案不含 `iCode` 自引用，`C053` 退化为零替换 | B5（已裁决退役，2026-11-30） | 已呈报责任人裁决退役；登记行移入 `branding-and-command/design.md` 退役记录 |
| `trajectory_wait_manifest.json` 守卫在合并后树上可正常运行且同时收录上游新增与我方定制等待点 | C1 | `tests/architecture` 红 → 核对守卫输出与上游新增等待点（上游版本 +505 行）是否被覆盖 |
| `main_iCode` 头 = release tag（本次三者同一），merge 结果与 R2/R3 base 不受镜像领先影响 | 全局 | diff 区间异常 → 核对 R2/R3 base 是否为合并后 merge-base `1fe4b1cd`（合并前分叉点 `2fd777f6` 仅用于核对 merge 本身） |

## 定制点登记预告

本批次**新增 8 个定制点**（D1 `C181` + 全量验证暴露的 `C182–C186` + 品牌化专项复盘的 `C187–C188`），**3 处退役**（`C053` 随 C050 组；`C057`/`C058` 随 C050 组，2026-12-01 peer review 后裁决）。
责任人 2026-11-30 签认裁决：①`C053` 退役 ②D1 新增定制点批准 ③anchor 文字漂移不修订源 design。
**2026-11-30 追加（verification §8 四项裁决，均按 AI 建议处理）**：④品牌断言遗漏 4 处 →
`C182–C185`；⑤`test_adapter.py` 隔离 fixture 补我方开关 → `C186`；⑥`installer.py` 签名漂移修复
（定制包内，不占 R2，无新登记）；⑦定制锚定测试 3 处改写（`aixcoding/tests/`，不占 R2）。
本表因 R2 清单变更需责任人重签。

> 登记表围栏已于签认后解除（2026-11-30）。所有 marker 均已落码，`--strict` 预期
> **135 行 / 210 marker / 23 design / 27 退役**（2026-12-01 E8/E9 增补 + C057/C058 退役后）。

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
|---|---|---|---|---|---|---|
| C181 | tests/support/initialization_build.py | AIxCoding queue-progress: test double accepts the callback | 1 | `_client()`（`InitializationBuild.install` 经 `create_autospec` 替换 `builder.create_client`，严格签名须与 `clients.create_client` 的 `on_queue_status` 形参对齐） | 低 | 随 model-queue-progress:factory-passthrough（该形参退役或上游夹具改为 `**kwargs` 吞参时一并退役） |
| C182 | tests/app/cli/test_workspace_cli.py | AIxCoding branding: workspace usage line | 1 | `test_new_then_list_text_and_json` 的 `capsys` 输出断言（上游 0.36–0.38 新增硬编码 `icode workspace add-folder`） | 低 | 随 C050/C103（品牌或命令品牌政策变更时裁决） |
| C183 | tests/app/cli/test_workspaces.py | AIxCoding branding: workspace usage line | 1 | `test_workspace_and_workdir_are_mutually_exclusive[tui]` 的 argv[0]（argparse prog 来源）与 `program` 期望同步；`[run]` 变体的 `program` 期望 | 低 | 随 C050/C103 |
| C184 | tests/app/tui/screens/test_fork_session_dialog.py | AIxCoding branding: fork command uses the user command | 1 | `test_tab_failure_keeps_full_command_and_replaces_the_open_action` 的 `#fork-session-command` 渲染与剪贴板断言（`f"aixcoding-cli -s {fork_id}"` ×2，相邻同特性共用一个 marker） | 低 | 随 C050/C103 |
| C185 | tests/service/workspaces/test_registry.py | AIxCoding branding: newer-version registry message | 1 | `test_unreadable_registry_refuses_membership_write[newer-version]` 的 `registry_newer_version` 文案参数（上游硬编码 `newer version of iCode`） | 低 | 随 C050 |
| C186 | tests/service/skills/test_adapter.py | AIxCoding skills: the product-owned .aixcoding roots | 1 | `_isolated_skills_config()` helper：`SkillsConfig(auto_load_aixcoding_user_skills=False, auto_load_aixcoding_cwd_skills=False, **overrides)`，被 `test_workspace_skill_paths_follow_workspace_gates_and_keep_unspecified_list` ×4 与 `test_workspace_skill_paths_read_workspace_and_alias_roots_once`（CI symlink 可用时运行，本机 skip）两处精确列表断言消费；上游 `_isolate_auto_skill_dirs` 只重定向 `config_dir` / `user_agents_dir`，其假 platform 无 `aixcoding_dir` / `app_data_dir` 字段——HOME 级根此前仅因 `AttributeError` 被 adapter 宽带降级跳过（非设计意图），本 helper 显式关闭两级根，隔离不再依赖异常降级（评审 Kimi-K3.1-Pro suggestion 5） | 低 | 随 C163-C166 / C161（两级 aixcoding 技能根退役，或上游 isolation fixture 扩展覆盖两级的 platform 字段时一并退役） |
| C187 | src/chrys/service/profiles/agents/prompt_migration.py | AIxCoding branding: prompt migration journal version error | 1 | `_load_journal` 中 `version > 1` 分支的 `raise OSError(f"…requires a newer {APP_DISPLAY_NAME} version; …")`（内置提示词迁移日志版本过新；上游 0.36–0.38 新增，2026-12-01 品牌化专项复盘发现的区间唯一用户可见硬编码遗漏） | 低 | 随 C050 |
| C188 | tests/service/profiles/agents/test_builtin_prompts.py | AIxCoding branding: prompt migration error text | 1 | `test_newer_journal_version_is_preserved_and_explained` 的 `pytest.raises(OSError, match=…)` 文本（精确断言 `C187` 的消息；上游 0.36–0.38 新增） | 低 | 随 C187 |

D1 的 anchor **必须配行为锚定测试**（DEVELOPMENT.md §5：每个 anchor 至少一个真实调用所依赖上游
符号、禁止 mock 该符号本身的测试）——merge 后 `tests/app/acp/test_workspace_sessions.py` 等
使用 `InitializationBuild` 的上游测试即是天然的行为锚定（它们真实调用 `builder.build_agent` →
`create_client` 替身），D1 适配正确性由这些测试转绿机检；不另写定制测试（`aixcoding/tests/`
不 import 上游 `tests/support/`，§9）。**最小复现顺序**（复审建议）：merge + D1 落地后，先单跑
`tests/app/acp/test_workspace_sessions.py` 与 `tests/app/cli/test_initialization.py` 确认
`on_queue_status` TypeError 清零，再进全量 `verify.py --smart`——避免 26 分钟后才发现 D1 未覆盖。

`C053` 退役（`context_management.py` `_INSTRUCTIONS` 自引用替换）：上游 0.38.0 压缩后该常量
**无 `iCode` 字面量、无任何产品自引用句**（已实证），我方替换失去落点；其 removal_condition 为
「随 C050」，**责任人 2026-11-30 裁决退役**。退役落档 = `branding-and-command/design.md` 登记表
`C053` 行移入退役记录小节（id 永不复用），该 design 按 R10 重签（R2 清单变更）——重签由责任人
本人执行，AI 移行后呈报。

预期 strict 终态（已裁决路径，2026-12-01 E8/E9 增补 + C057/C058 退役后）：**135 行 / 210 marker / 23 design / 27 退役**
（−3 `C053`/`C057`/`C058` 退役 +8 新增 `C181`–`C188`；design 数 +1 因本批次首次有登记行）。

各登记点 anchor 描述漂移已知（`model-queue-progress:waiting-row-visibility` 的 anchor
`ChatPanel._turn_waits` 函数体被上游重写，但符号名与签名未变；`C163-C166` 的
`project_skills_enabled` 参数名随上游更名为 `workdir_skills_enabled`）——符号仍在，`--strict`
机检以 (落点, marker 锚) 为键不受影响；是否修订源 design 的 anchor 文字描述，按 v0.35.2 批次
B3(a) 先例**提请责任人不修改**（marker 锚与计数不变，本节与 verification.md 留痕即可）。

## 既有定制点存活核对矩阵（runbook §3 结构层展开）

输入 = 升级前 `gen_customizations --report` 时点快照（130 行 / 205 marker / 22 design / 24 退役）。
上游区间触及 1235 文件，与 marker 落点交集共 **51 个文件**（含 19 个冲突文件）；按来源 design 分组：

| 来源 design（登记行数） | 暴露与结论 |
|---|---|
| model-queue-progress（18） | **7 文件冲突**（A 组）+ 6 文件 auto-merge（builder / observer / event_handlers / subscriptions / view_adapter / ports / presenter / frontend-api.md）；`waiting_row.py` 与两个新测试文件区间零改动。全部 18 点依赖 A 组处置正确性，定制测试全套机检 |
| model-queue-client（2） | `chat_completions/client.py` auto-merge 通过；定制测试机检 |
| llm-call-interception | 落点区间零改动（该批次落点在 `aixcoding` 包内与 `startup` 相关文件，待 merge 后 `--report` 复核） |
| agents-md-note（1） | `AGENTS.md` 上游重写，干跑树 3 marker 存活；逐段人工比对 |
| tui（18） | `main/screen.py`（B3/B4 冲突）、`commands.py`（B2 冲突）、`app_header.py` / `chrys.tcss` / `diff/screen.py` / `logs/screen.py` auto-merge；`C023–C029` 测试落点 auto-merge |
| catalog-sync（15） | `tui/app.py`（B1 冲突）、`models/screen.py` auto-merge；定制测试 + TUI 冒烟 F4 |
| branding-and-command（48） | 8 文件冲突（B5–B10、B12–B14）；其余 40 行 auto-merge，`-G iCode` 全区间筛查新增品牌断言 |
| skills-aixcoding-dirs（8） | `skills/adapter.py`（B10/B11 冲突）、`loader.py` / `schema.py` / `platform/__init__.py` / `conftest.py` auto-merge；`workdir_` 更名核对 |
| auth（2）+ auth-logging（1） | `wire_client.py` / `cli/app.py` auto-merge 通过，无暴露 |
| auto-update（3） | `tui/app.py`（`C172` auto-merge）、`trajectory_wait_manifest.json`（C1 重生成） |
| model-config-restore（6） | `acp/session_manager.py` / `models/screen.py` / `test_session_manager_profiles.py` / `_profile_config_catalog_oracle_ids.py` auto-merge |
| logo-branding（6） | `cli/serve.py` / `test_serve.py` auto-merge |
| guard-hooks（2）+ guard-switches | `startup.py` auto-merge；`pyproject.toml` 8 marker 存活 |
| user-manual（4） | `pyproject.toml` `C154–C157` 存活；捆绑机制键区间零改动；**manual 内容 knowingly 保持 0.35.x，待独立手册批次** |
| upstream-merge-v0.33.0 / v0.34.0 / v0.35.1 / v0.35.2 | `C135` 落点 `test_prompt_shortcut_send.py` 与 A7 同文件；`C144` / `C143` / `C079–C081` 等落点 auto-merge，marker 存活 |
| diagnostics（1） | `logs/screen.py` auto-merge 通过 |
| ruff-test-exemptions（1） | `pyproject.toml` per-file-ignores 行存活 |
| 其余（catalog-auth-gating / catalog-custom-coexist / environment-config / logging-coverage / logging-routing-fixes 等） | 落点区间零改动或 auto-merge 通过，无暴露 |
| 机检兜底 | strict（135/210/23/27）+ `test_panel_anchor.py` + 定制全套 + `verify.py --smart`（合并结果上跑，升级 `--full`） |

## 同事解法参照对照（`origin/main_aixcoding_cli_0.38.1 @8a38dd15`）

| 文件 | 同事解法 | 本设计判定 |
|---|---|---|
| `tui/app.py` | catalog 同步移到 if/else 之后 | **采纳** |
| `commands.py` | 我方字段 + 上游 4 字段并存 | **采纳** |
| `screen.py` | 登录任务取消块 + `_release_history_selection()` 并存 | **采纳**（queue import 另行并存） |
| `context_management.py` | 保留我方 0.35.2 旧长文案（改 f-string） | **不采纳**：回退上游有意的提示词压缩；改为"上游新文案 + 品牌替换"，并呈报 `C053` 退化裁决 |
| `documentation.py` | 保留我方扩写文本（改 f-string） | **不采纳文案、采纳手法**：上游新文案 + `{APP_DISPLAY_NAME}` 替换 |
| `Code.yaml` / `QA.yaml` | 上游新句 + `named "AIxCoding"` | **采纳** |
| `skills/adapter.py` | 上游新 prompt + `{app}` 占位；docstring 保留我方句式；`_prepare_skill_paths` 新结构 | **采纳** |
| `test_approvals.py` / `test_hooks.py` / `test_command_suggestions_i18n.py` | 上游新断言 + 品牌替换 | **采纳** |
| `trajectory_wait_manifest.json` | 手工合并（+116/−15） | **不采纳**：改为守卫重新生成（auto-update 批次先例） |

## 升级决策交付物（runbook §5）

1. **冲突点全清单 + 逐点处理意见**：干跑 27 hunk（上表 A/B/C）+ 语义冲突 1 处（D 组），merge 后
   按实际补全；auto-merge 语义核对点见"语义适配点"表；
2. **定制化改变清单**：
   - 需新增：**8 处**——D1 `C181`（上游严格签名夹具对齐我方 `on_queue_status` 形参）+
     全量验证暴露的 `C182–C186`（上游 0.36–0.38 新增测试的硬编码品牌 ×4 / isolation fixture ×1）+
     品牌化专项复盘的 `C187–C188`（上游 0.36–0.38 新增运行时错误消息 ×1 及其测试断言 ×1），
     详见 R2 表 E1–E5 与「定制点登记预告」；
   - 建议删除：预判 1 处退化候选（`C053`，B5），附上游实现 vs 我方需求对比：
     上游 0.38.0 的 `_INSTRUCTIONS` 压缩后已无"当用户询问 X 的提醒机制"自引用句，
     我方 `{APP_DISPLAY_NAME}` 替换失去落点；我方定制需求是"提示词中的产品自引用须为
     AIxCoding"——上游新文案既无 `iCode` 亦无自引用，需求在上游层面**已自然满足**，
     登记行是否退役由责任人裁决；
   - 需适配：A6（`_turn_waits` 新算法重放）、B11（`workdir_skills_enabled` 更名核对）、D1；
   - 手册内容 **knowingly 不适配**：独立手册批次跟进；
   - **淘汰检查逐组结论载体**：merge 后以 `--report` 全景为输入，按 22 个来源 design（+本批次）
     分组出表落入 verification.md，逐组 hit/not-hit 与依据，最终决策交责任人；
3. **裁决记录**：verification.md 追加不删旧（开工 / 目标 ref / B5 退化 / D1 新增 / 任何增补处置）；
4. **runbook §6 收尾交付**：`--report` 时点快照附 verification.md；anchor/risk 按来源 design
   分组重评（预期 A6 / B11 两处 anchor 文字描述漂移，符号未变）。

## 风险与最坏情况

- **最大风险：`panel.py` `_turn_waits` 重写与 queue_note 短路语义错位**——对策 = 短路分支
  置于新算法之前 + `test_queue_note_row.py` / `test_queue_cancel_button.py` + TUI 冒烟
  实际触发排队场景；
- **语义冲突（D 组）是本升级的主要失败面**：`99e1c3a6` 回归报告实证——两个父提交各自全绿，合并
  结果 128 个失败（上游 112 + 定制 16），其中 ~95 个为 D1 根因。对策 = D1 已纳入 R2 清单；同类
  替身已全仓排查（见 D 组排除表）；**`verify.py --smart` 必须在合并结果上、push 之前跑**
  （报告 §5 建议第 3 条，runbook 流程固化待责任人裁决是否纳入本批次）；
- **Smart Test 将升级为 `--full`**（报告 §2.3 实证）：merge 带入 `.python-version`（本次零变化）/
  `pyproject.toml` / `tests/conftest.py` / `uv.lock` 变化，上游选择器据此升级全量——
  `99e1c3a6` 实测 41047 用例 / 26 分钟（`tests/` 1570s + 定制 55s，architecture 未跑）。本批次
  预算同量级，且 architecture 套件在 `tests/` 绿后串行追加；
- **失败归因分类表（预置，避免把环境噪音误判为合并回归）**，基线 = `99e1c3a6` 报告 §3 / §6：

  | 类别 | 现象 | 定性 | 处置 |
  |---|---|---|---|
  | 真实合并缺口 | `TypeError: … unexpected keyword argument 'on_queue_status'` | 代码 | D1 修复后应清零；仍有则排查其他严格替身 |
  | 真实合并缺口（疑似） | `.pot` 版本头 `0.37.0` 与 0.38 不一致 | 待定性 | 本批次 i18n 管线（extract→update→compile→check）重走后复核 |
  | 本机环境 | `test_binary_cd` Git Bash 路径推导（`ucrt64\bin\bash.exe` 不存在） | 环境 | 记录在案，不改代码 |
  | 本机环境 / 沙箱 | `test_cd_release_versions` 裸名 `bash` 解析到 `wsl.exe` 被拦截 | 环境 | 记录在案 |
  | 本机环境 | 盘符大小写断言（`D:\` vs `d:\`） | 环境 | 大写盘符启动（既有配方） |
  | 未定性 | `test_install_ps1_rejects_invalid_version` 失败路径 `returncode=0` | 待定性 | 报告 §5 第 4 条待责任人裁决，本批次不处理 |
  | 满载噪音 | `TimeoutExpired` / `served not met after 15s` / `test_install_scripts` flaky | 环境 | 单文件复跑归因 |

- **`workdir_skills_enabled` 更名波及定制包**：`cwd_aixcoding_skill_paths` 不接收该参数
  （预判安全），merge 后以 `skills-aixcoding-dirs` 定制测试实证；
- **只读 workspace 模式与 catalog 同步**：预判无冲突（同步只写模型 catalog），TUI 冒烟覆盖；
- **依赖钉版 + `lxml`**：`uv sync --frozen` 若离线缺 wheel，按团队环境记录处理（不设
  `UV_PYTHON`，不 `--extra all`）；
- **手册内容滞后**：0.36–0.38 行为与 0.35.x 手册存在语义差，本批次接受窗口期，移交独立手册批次；
- **回滚**：merge 停在冲突态时可 `git merge --abort` 零残留；commit 后回滚 = 丢弃分支从
  `main_aixcoding_cli` 重来（本分支非主线，无 PR 回滚负担）。

## ADR 判定

按 §6 checklist 逐项：①否决的备选（B/C/D/E）为 runbook/纪律既定路径与责任人已裁决项的常规
排除，非新决策；②撤销代价低（分支级可丢弃）；③不约束未来工作模式（B5 若裁决退役，属
`branding-and-command` 批次登记行变更，按 R10 重签该 design 即可，无需新 ADR；D1 为既有
`on_queue_status` 形参的测试夹具对齐，随 `factory-passthrough` 退役，无新模式）；
④D1 依赖上游 `tests/support/initialization_build.py` 的 `_client()` 严格签名——这是**上游测试
基础设施的非公开细节**（上游可随时重构该夹具），但该依赖与 A7 `model-queue-progress:test-double`
同性质且已由该批次 ADR 判定覆盖（随 `factory-passthrough`），本批次不新增依赖类别。
**结论：不出 ADR。**
