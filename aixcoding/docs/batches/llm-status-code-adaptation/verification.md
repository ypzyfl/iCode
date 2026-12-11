# 验证记录：LLM 网关统一状态码适配

> 活文档：追加不删旧（R7）。每次验证记录命令 + 输出摘要；环境性存量失败须注明根因与归属。

## 2026-11-30 实施（分支 feat/llm-status-code-adaptation）

### 1. 新增/更新的行为锚定测试

```
uv run pytest aixcoding/tests/llm/test_gateway_status.py aixcoding/tests/llm/test_model_queue_frames.py -q
→ 28 passed in 7.79s
```

覆盖（映射 test-plan 覆盖矩阵）：
- 真实 OpenAI SDK 经 httpx.MockTransport 解析 `event:stream_error` 帧（502/STREAM_DATA_ERROR/中文文案）
  → 流以 ProviderResponseError 终止：kind=server_error、retryable=True、message=网关中文、carrier(502)
- `event:queue_rejected`（QUEUE_FULL/traceId）→ retryable=True、carrier(429, trace)
- MODEL_PERMISSION_DENIED → kind=auth_failed、不可重试
- 未知 errCode（409/502）→ status_kind 兜底；越界状态码 + err_code → UNKNOWN/瞬态
- 非网关形态（数值-only、非家族字符串码、空 err_code、无 code）→ 不翻译、原样穿透
- 真实 failure_facts：carrier → status_code=502/err_code/trace_id；无 carrier / 坏 carrier → 三字段 None
- 真实 failure_fields：httpStatus/providerCode/requestId 透出、无 traceId 不发 requestId、既有字段不变
- 真实 ProviderResponseError.from_body：JsonResult 契约 B 顶层中文 message 可达
- detail 通道（aixcoding.detail.gateway_status）：status/errCode/traceId 记录
- 既有 model-queue 测试按新契约更新后全绿（QUEUE_TIMEOUT/QUEUE_CANCELLED 终态、通知时序保持）

### 2. 完整定制套件

```
uv run pytest aixcoding/tests -m "not integration and not gc_calibration" -q
→ 27 failed, 1101 passed, 56 skipped
```

**27 个失败全部为存量环境问题，与本批次无关**：均为
`aixcoding/tests/internal_installer/test_install_internal_mirror_scripts.py` 的 pwsh 参数化变体，
失败断言 `shutil.which("pwsh") is not None`（"pwsh is required for the Windows installer contract"）
——本机未安装 PowerShell 7。本批次改动（错误分类字段 / ACP 字段 / guard 扩展）不触及安装器
脚本与其测试路径；同文件非 pwsh 变体全部通过。

### 3. Lint / 格式 / 类型

```
uv run ruff check <变更文件> → All checks passed!（首跑自动修复 3 处：import 排序/换行）
uv run ruff format --check <变更文件> → 10 files already formatted
uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys
→ 三平台全部 All checks passed!
```

### 4. 统一验证入口

```
uv run python aixcoding/tools/verify.py --smart --paths <本批次 10 个变更文件>
→ FAILED (exit 1)（注意：管道 tail 使完成事件误报 exit 0；以 Summary 为准，30m09s）
  custom    27 failed, 1101 passed, 56 skipped —— 27 个失败均为 internal_installer pwsh 缺失（存量环境，见 §2）
  upstream  44 failed, 28984 passed, 547 skipped（architecture 未运行：前置失败跳过）
```

上游 44 个失败与本批次变更文件无交集（test_search_paths 长路径 / test_worker_bytecode /
test_file_scanner / test_store / test_manager_ask / test_manual_reload / test_package_trust 等
临时文件与长路径类）。隔离复跑取证：`test_long_activation_ids_fit_the_atomic_writer` 等
**单进程（-n0）仍失败**，且输出伴生 `[safe-delete][SAFE_DELETE_BULK_GUARD_ERROR] state lock timeout`
——本机 WorkBuddy 沙箱的文件删除守卫拦截 pytest 临时目录操作所致，属存量环境限制，非并行负载
抖动、非本批次回归。

### 5. 双 AI 评审处置（第 1 轮 findings → 修复 → 第 2 轮增量复审通过）

第 1 轮独立评审 findings 与处置：
- **F1（blocker）** `failure_fields` 的 `httpStatus` 泄漏到非网关失败（上游 4 个测试红）→
  已修：三字段收窄为 `facts.err_code` 闸门（仅网关来源透出）；新增
  `test_failure_fields_omit_contract_fields_without_gateway_origin` 钉住。
- **F2（blocker→待批）** guard 新增 `await _notify` 使 `trajectory_wait_manifest.json` 漂移
  （3 条行号漂移 + 1 条 `unclassified wait nodes: guard_queue_frames:5`，
  `test_trajectory_wait_inventory.py::test_wait_manifest_matches_source` 红）→
  **未写生成物**（R2 未批不动上游）；plan.md 记录批准后命令与逐条复核要求。
- F3 guard docstring、F5 errCode 截断、F7 日志上限 500、F8 test-plan 措辞 → 已修。
- F6 `_FINAL_KINDS` 升级核对 → plan.md 挂起与备忘登记。
- 非流式 httpStatus 范围收缩（F1 处置后果）→ requirements.md / desktop-integration.md 修订，
  待责任人追认。

第 2 轮增量复审（同一评审 AI）：F1/F3/F5/F7 判定"已正确修复"，F2 判定"未处置为正确处置"，
仅余 N1/N2 两个 nit——N1（requestId 截断与 F5 原则不一致）已修（超 128 整体不发），
N2（QUEUE_TIMEOUT 通知 + 通用日志并存）确认为有意设计（非 QUEUE_FULL 一律留档）。

### 6. 修复后复验（R7 证据）

```
uv run pytest aixcoding/tests/llm/test_gateway_status.py aixcoding/tests/llm/test_model_queue_frames.py \
  tests/app/acp/test_server_failures.py tests/app/acp/test_server_extensions.py \
  tests/foundation/errors/test_failure_facts.py tests/orchestration/sub_agents/test_controller.py -q
→ 228 passed（含第 1 轮红的 4 个上游测试）
uv run pytest aixcoding/tests/llm/test_gateway_status.py tests/app/acp/test_server_failures.py \
  tests/app/acp/test_server_extensions.py -q
→ 81 passed（N1 修复后）
uv run ruff check / ruff format --check <变更文件> → 全绿
uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys → 三平台全过
tests/architecture/test_trajectory_wait_inventory.py::test_wait_manifest_matches_source
### 7. F2 处置：R2 增补批准后刷新生成物（2026-11-30）

责任人批准 R2 增补（design.md 增补第 4 行 `tests/architecture/trajectory_wait_manifest.json`）后执行：

```
uv run python -m tests.support.trajectory_wait_inventory
→ 2953 waits, 5 reopened（4 条为行号漂移的原有条目，规则不变仍为 unresolved；
   1 条新增 = guard 网关分支 await _notify，默认规则 unresolved + _notify 委托，
   与既有 3 条 _notify 条目规则类一致——"沿用既有规则"复核通过，manifest diff 仅 +1 行）
uv run pytest tests/architecture/test_trajectory_wait_inventory.py -q -n0
→ 57 passed（架构测试复绿，F2 闭环）
```

### 8. CI govern 失败修复（2026-11-30，PR #157 首轮 CI）

- CI 反馈：govern job 失败于 "Customization registry reconciliation (strict)"（R2/R3 步骤因之跳过）；其余已出结果的 job（Custom tests ubuntu / Guard hooks ubuntu+windows）全部通过。
- 本地复现：`gen_customizations.py --strict` 6 errors——登记行 anchor 与 marker 互相找不到。
- 根因：design.md 登记表的"marker 锚"单元格用了反引号包裹；对账器 `_pick` 对锚只 strip 空白不 strip 反引号（落点列有专门 `.strip("`")`），锚带着反引号成为逐字前缀匹配键，无任何 marker 以反引号开头。
- 修复：锚单元格去反引号（commit 45b9f6ba）；`--strict` 复跑 OK（133 rows / 208 markers / 0 warnings）。
- 附加取证：本地跑 R2/R3 门禁（merge-base origin/main_iCode = 2fd777f6），其 3 个"未标记上游变更"违规全部是本地 `.workbuddy/` 未跟踪文件（工作区噪音，CI 检出无此目录），其余 103 个 fork 分歧文件 marker/豁免全部合规。
- 本地漏跑门禁教训：govern 的 reconciliation 是独立 CI 步骤，实施清单验证时应与 check_docs --closure 一并本地执行。

### 9. 带外 HTTP 错误观察（2026-11-30 增补，方案 A）

```
uv run pytest aixcoding/tests/llm/test_gateway_status.py -q
→ 21 passed（13 既有流式锚定 + 8 新增观察者：契约B/契约A日志、外部 provider 不记、
  2xx 与非 JSON 不记、双回调恒 None、安装幂等、框架全链路（MockTransport 真实 hooks）、
  流式零副作用且无 mismatch 噪音）
uv run pytest aixcoding/tests/llm/test_model_queue_frames.py tests/app/acp/test_server_failures.py \
  tests/app/acp/test_server_extensions.py -q
→ 84 passed（guard/上游受影响面回归）
uv run ruff check / ruff format --check（gateway_status/、llm_call_interception/__init__.py、
  app/aixcoding/startup/、测试文件）→ 全绿
uv run ty check --error-on-warning --python-platform {win32,linux,darwin} src/chrys → 三平台全过
  （首跑暴露：HttpPolicy Protocol 类型层要求全阶段声明 → 观察者补齐 before_request/
   before_response 空实现后复绿）
uv run python aixcoding/tools/gen_customizations.py --strict
→ OK：133 rows / 208 markers / 0 warnings（无新上游 marker）
```

日志落点证据：`aixcoding.detail.gateway_status`（warning）→ `aixcoding.detail.log` 文件专用
通道（ADR-0017 机制）；压缩响应由框架 passthrough 记录留痕（reason=unsupported_content_encoding）。

### 10. 守卫测试更新（观察者启用后如实锁定新契约）

方案 A 的启动接线触发了 PR #153 的三个"默认启动零触碰拦截框架"守卫——该守卫钉于框架
尚无消费者之时；观察者即首个获批消费者，契约按 design 增补节反转：

- `test_entry_wiring.py::test_startup_placement_and_task_registration`：`_TASKS` 断言更新为
  三元组（含 `_install_gateway_outband_observer`），注明批准来源。
- `test_installer.py::test_startup_never_references_http_interception` → 改名
  `test_startup_registers_the_gateway_observer_without_importing_interception_text`：
  `_TASKS` 三元组 + 保留"startup 包源码文本不得引用拦截模块"（tasks.py 经 gateway_status
  间接安装，源码文本仍零引用，该断言原样通过）。
- `test_installer.py::test_default_startup_in_a_fresh_process_never_touches_interception`
  → 改名 `test_startup_wires_the_observer_in_a_fresh_process`：新鲜进程探针契约从
  "拦截包零加载且工厂未包装"反转为"拦截包已加载（含 interceptor）且工厂已包装"
  （startup 必然注册观察者，--version 亦然）。

```
uv run pytest aixcoding/tests/llm_call_interception/test_installer.py \
  aixcoding/tests/diagnostics/test_entry_wiring.py aixcoding/tests/llm/test_gateway_status.py -q
→ 40 passed
uv run pytest aixcoding/tests -m "not integration and not gc_calibration" -q
→ 1110 passed / 27 failed，失败全部为存量环境问题（21 个 internal_installer PowerShell 变体 +
  6 个 telemetry binary_cd 的 Git Bash 路径探测，均与本批次改动零交集，已取证失败堆栈）；
  非存量失败 0。
uv run ruff check / format --check（全部变更文件）→ 全绿
```

### 11. v1.9（2026-12-03，分支 `feat/queue_datelog_disk`）：时间戳落盘 + QUEUE_FULL 收到即推

**统一入口**（真实执行；Summary 块为准）：

```
uv run python aixcoding/tools/verify.py --smart --paths <9 个变更路径>
→ Summary: FAILED (exit 1)
  tests         5013 passed, 74 skipped (exit 0)
  architecture  7 failed, 736 passed, 2 skipped (exit 1)
  custom        37 failed, 1272 passed, 72 skipped (exit 1)
```

**失败全部取证为存量环境/并行偶发，与本批改动零交集**（本批变更面：queue_frames / queue_cancel /
queue_notify / event_handlers 守卫 + aixcoding 测试 3 文件 + acp conftest + 等待清单生成物）：

| 族 | 数量 | 机制（取证方式） | 与本批关系 |
|---|---|---|---|
| `tests/architecture/test_hygiene_test_source_rules.py::test_screen_wait_guard_rejects_a_type_only_wait` | 7 | 守卫报错信息打印 Windows 分隔符 `tests\test_bad.py`，测试正则期望 POSIX `tests/test_bad\.py`；被测文件为守卫自建的合成 tmp 文件 | 零交集；单跑 `-n0` 复现一致（上游守卫 Windows 存量） |
| `aixcoding/tests/internal_installer/…`（`[pwsh]` 变体） | ~30 | 本机缺 PowerShell 7（pwsh），仅存 Windows PowerShell 5.1——v1.8 时代已记录的存量族（当时 27 个，参数化数量随版本漂移） | 零交集 |
| `aixcoding/tests/telemetry/test_binary_cd.py`（6 平台参数） | 6 | Git Bash 路径探测——已记录的存量族 | 零交集 |
| `aixcoding/tests/tools/test_cd_release_versions.py` | 4 | `bash: zip: command not found`（exit 127）——本机 Git Bash 缺 `zip`；新取证的环境族（与 binary_cd 同属 Git Bash 工具链缺口），补记 plan.md 环境注记 | 零交集 |
| `aixcoding/tests/telemetry/test_entrypoints.py::test_tui_restore_fork_and_rollback_replay_only_report_new_execution` | 2（仅并行轮） | **单跑 `-n0` passed**——xdist 满载并行偶发（TUI restore/fork 遥测路径，非本批路径）；单独复跑验证轮未再现 | 零交集；观察记录，不设隔离 |

**本批直接证据**（全部真实执行）：

```
uv run pytest aixcoding/tests/llm/test_model_queue_frames.py \
  aixcoding/tests/acp/test_queue_notify.py aixcoding/tests/llm/test_model_queue_progress.py -q
→ 59 passed in 8.60s
uv run pytest tests/architecture/test_trajectory_wait_inventory.py -q   （清单刷新前）
→ 1 failed（重开 1 wait + 3 行号漂移，守卫给出刷新命令）
uv run python -m tests.support.trajectory_wait_inventory
→ 3247 waits, 7 reopened；git diff 仅 +1 行：QUEUE_FULL 分支的 `await _notify`，
  规则与既有 4 条 `_notify` 委托条目一致（unresolved），逐条复核
uv run pytest tests/architecture/test_trajectory_wait_inventory.py -q   （刷新后）
→ 57 passed
uv run ruff check / ruff format --check（8 个变更文件）→ All checks passed / 9 files already formatted
uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys → All checks passed ×3
```

验收标准对照（requirements v1.9 三组）：接收每帧显式时间（3 行 + 心跳行，测试断言可解析且带时区）、
转发成功显式时间（confirm 锚点，去重不记有锁定）、QUEUE_FULL 收到即推且早于 retry_attempt
（guard 扩展用例 + 时序由 bus 内联契约保证，测试锁定先于 raise）——全部达成；既有行文案与
wire 既有字段零变化（追加式字段 + 既有 59 例回归）。

### 12. PR #162 独立评审整改（2026-12-07，方案 B + F1/F2 本 PR 修）

**文档与登记表（B1/B3）**：登记表 `tui-keep-retry-card-on-retryable-rejection` 预期计数 1→2（twin
group：`:139` import 载体行 + `:2419` 守卫块，成组删除）；v1.9 节标题与 `requirements.md:84` 统一为
已签认表述（头部确认日期 2026-12-03 早已落盘）；design §A1「严格识别」加口径变更注（现行契约在
`model-queue-client/design.md` 2026-12-04 假设 6）。

**F1（中）横幅悬挂**——`on_queue_status` 守卫恒用 `verdict_for(code, None)`：未知码 → `retryable=True`
→ 提前 return（保留重试卡且不撤横幅）；而同一次失败若带数值 408，分类器按已签裁决判终态结束回合，
横幅无人清除。修法：守卫加 `event.rejected in KNOWN_ERR_CODES` 前置条件——只有映射表已知可重试的码
才保留卡片，未知码走既有撤卡/撤横幅路径。可达性核实：拒绝事件仅由 `queue_frames.py` 的
`QUEUE_TIMEOUT`/`QUEUE_FULL` 分支与 `terminal_queue_rejection` 的 `TERMINAL_QUEUE_CODES` 产生，
均在映射表内，故本次为防御性收紧（其他生产者发未知码时不再误判），既有三码行为不变。

**F2（中）时间戳覆盖**——guard 侧首帧行与 RUNNING 放行帧行原先无 `接收时间=`（只有 tracker 三类行与
guard 心跳行有）。修法：两行追加 `（接收时间=<ISO>）`，括号内文案前缀（`网关排队帧（解析后）`、
`网关放行帧（解析后）`）保持不变，满足 v1.9 追加式义务。补测：
`test_guard_lines_stamp_the_first_frame_and_release`（未武装 tracker 链路，两行均断言可解析且带时区）。

**真实执行证据**：

```
uv run pytest aixcoding/tests/llm/test_gateway_status.py aixcoding/tests/llm/test_model_queue_frames.py \
  aixcoding/tests/llm/test_model_queue_progress.py aixcoding/tests/acp/test_queue_notify.py \
  aixcoding/tests/tui/test_queue_status_retry_card_chain.py tests/app/acp/test_server_failures.py \
  tests/app/acp/test_server_extensions.py tests/foundation/errors/test_failure_facts.py -q
→ 227 passed in 15.16s（评审基线 223 + 本 PR 新增 4 例）
uv run ruff check（4 个变更 py）→ All checks passed；ruff format --check → 4 files already formatted
uv run python aixcoding/tools/gen_customizations.py --strict → check OK（144 row / 220 marker / 0 warning）
uv run python aixcoding/tools/check_docs.py 与 --closure → OK
```

**未随本轮处理**：F4（`verdict_for` 表内码 + 不一致数值码的优先级无测试锁定），留 plan.md；B2 追认
（R10 须责任人本人落盘）。

### 13. v1.10（2026-12-10）：排队拒绝与排队横幅互斥

**实现**：`event_handlers.py::on_queue_status` 可重试拒绝分支增加
`self._ui().show_queue_status(-1, 0)`，保留重试卡并清除旧排队横幅/取消按钮；产品代码新增 1 行可执行
语句（含注释调整净 +2 行）。后续真实排队帧仍走既有先撤重试卡、再展示排队分支。

**定向回归**：

```
uv run pytest aixcoding/tests/tui/test_queue_status_retry_card_chain.py \
  aixcoding/tests/llm/test_model_queue_progress.py \
  tests/app/tui/widgets/chat/test_queue_note_row.py \
  tests/app/tui/screens/main/test_queue_cancel_button.py -q
→ 46 passed
uv run ruff check（3 个变更 py）→ All checks passed
uv run ruff format --check（3 个变更 py）→ 3 files already formatted
uv run python aixcoding/tools/gen_customizations.py --strict
→ check OK — 215 registration row(s) / 295 marker(s) / 0 warning
uv run python aixcoding/tools/check_docs.py → OK
git diff --check → 通过
```

**默认验证入口**（Windows GBK 输出问题改用 Python UTF-8 模式）：

```
uv run python -X utf8 aixcoding/tools/verify.py --smart \
  --paths src/chrys/app/tui/screens/main/event_handlers.py \
  aixcoding/tests/tui/test_queue_status_retry_card_chain.py \
  aixcoding/tests/llm/test_model_queue_progress.py
→ Fork verify Summary: FAILED (exit 1)
  upstream tests: 2877 passed, 52 skipped
  custom: 53 failed, 1693 passed, 74 skipped
```

失败归属核查：

- 定制 53 项：PowerShell/pwsh 缺失 27、macOS 打包工具链 12、GBK 解码 6、缺少 zip 6、
  POSIX shell 1、telemetry `test_stream_stall_fallback_starts_a_new_model_request` 超时 1；
  失败清单不含排队相关测试。该 telemetry 超时单跑仍复现，未定位为本次引入，留作独立问题。
- architecture Smart Test 未产出结果行；直接运行 `tests/architecture` 为
  `7 failed, 1338 passed, 3 skipped`，7 项均为既有 Windows 路径分隔符正则问题（plan.md 已记录）。
- 本次排队相关定向回归全部通过；完整门禁未全绿，不将环境/存量失败报告为通过。
- 上述 Summary 数字来自本次执行会话输出；未额外留存原始终端日志。定向测试、静态门禁与失败清单
  均在本次会话中实际执行复验。
