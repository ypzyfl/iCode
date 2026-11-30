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
