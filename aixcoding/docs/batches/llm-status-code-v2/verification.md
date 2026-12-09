# 验证记录：网关 8 位状态码（`S00…`）与失败文案展示适配（v2 批次）

> 活文档（不签认）。本记录补充于 2026-12-09，验证基线为 `b79be1be`。命令均在 Windows、Python 3.14.10 开发机实际执行；失败项如实记录。

## 2026-12-09 定制行为测试

```bat
uv run pytest aixcoding/tests/llm/test_gateway_status_v2.py aixcoding/tests/llm/test_gateway_display_v2.py aixcoding/tests/llm/test_gateway_status.py aixcoding/tests/llm/test_model_queue_frames.py aixcoding/tests/llm/test_model_queue_cancel.py -n0 -q -p no:cacheprovider -m "not integration and not gc_calibration"
```

结果：**142 passed in 3.78s**。

覆盖：8 位码映射、UM/UN 前缀、未知码退化、流内字段拼写、旧形态兼容、带外响应头/契约 A、carrier 挂载与不覆盖、ACP 字段、上游文案优先、模板回退、重试通知、长文案截断、排队日志双码。

## 2026-12-09 上游回归测试

```bat
uv run pytest tests/foundation/errors/test_display.py tests/foundation/errors/test_failure_facts.py tests/foundation/i18n/test_catalog_oracle.py tests/app/acp/test_server_failures.py tests/app/tui/screens/main/test_error_display.py tests/app/tui/screens/test_model_config_test_button.py -n0 -q -p no:cacheprovider -m "not integration and not gc_calibration"
```

结果：**224 passed in 39.15s**。

覆盖：错误展示、失败事实、i18n oracle、ACP 失败字段与 hint、TUI 错误/重试/子 Agent 暂停追码、模型配置测试按钮。

## 2026-12-09 Lint 与格式

```bat
uv run ruff check --no-fix src/chrys/service/aixcoding/gateway_status src/chrys/service/aixcoding/llm_queue/queue_frames.py src/chrys/app/aixcoding/startup src/chrys/service/llm/observer.py src/chrys/foundation/models/failures.py src/chrys/foundation/errors/facts.py src/chrys/foundation/errors/display.py src/chrys/app/acp/errors.py src/chrys/app/tui/screens/main/event_handlers.py aixcoding/tests/llm/test_gateway_status_v2.py aixcoding/tests/llm/test_gateway_display_v2.py aixcoding/tests/llm/test_gateway_status.py aixcoding/tests/llm/test_model_queue_frames.py aixcoding/tests/llm/test_model_queue_cancel.py tests/foundation/errors/test_display.py tests/foundation/errors/test_failure_facts.py tests/foundation/i18n/test_catalog_oracle.py tests/app/acp/test_server_failures.py tests/app/tui/screens/main/test_error_display.py tests/app/tui/screens/test_model_config_test_button.py tests/foundation/i18n/_error_catalog_oracle_ids.py
uv run ruff format --check src/chrys/service/aixcoding/gateway_status src/chrys/service/aixcoding/llm_queue/queue_frames.py src/chrys/app/aixcoding/startup src/chrys/service/llm/observer.py src/chrys/foundation/models/failures.py src/chrys/foundation/errors/facts.py src/chrys/foundation/errors/display.py src/chrys/app/acp/errors.py src/chrys/app/tui/screens/main/event_handlers.py aixcoding/tests/llm/test_gateway_status_v2.py aixcoding/tests/llm/test_gateway_display_v2.py aixcoding/tests/llm/test_gateway_status.py aixcoding/tests/llm/test_model_queue_frames.py aixcoding/tests/llm/test_model_queue_cancel.py tests/foundation/errors/test_display.py tests/foundation/errors/test_failure_facts.py tests/foundation/i18n/test_catalog_oracle.py tests/app/acp/test_server_failures.py tests/app/tui/screens/main/test_error_display.py tests/app/tui/screens/test_model_config_test_button.py tests/foundation/i18n/_error_catalog_oracle_ids.py
```

结果：Ruff **All checks passed**；Format **27 files already formatted**。

## 2026-12-09 类型检查

```bat
uv run ty check --error-on-warning --python-platform win32 src/chrys
uv run ty check --error-on-warning --python-platform linux src/chrys
uv run ty check --error-on-warning --python-platform darwin src/chrys
```

结果：三平台均 **All checks passed**。

## 2026-12-09 定制点登记对账

```bat
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：**214 registration rows / 294 markers / 0 warnings**，对账通过。

## 2026-12-09 统一验证入口

```bat
uv run python aixcoding/tools/verify.py --smart --paths src/chrys/service/aixcoding/gateway_status src/chrys/service/aixcoding/llm_queue/queue_frames.py src/chrys/app/aixcoding/startup src/chrys/service/llm/observer.py src/chrys/foundation/models/failures.py src/chrys/foundation/errors/facts.py src/chrys/foundation/errors/display.py src/chrys/app/acp/errors.py src/chrys/app/tui/screens/main/event_handlers.py aixcoding/tests/llm/test_gateway_status_v2.py aixcoding/tests/llm/test_gateway_display_v2.py aixcoding/tests/llm/test_gateway_status.py aixcoding/tests/llm/test_model_queue_frames.py aixcoding/tests/llm/test_model_queue_cancel.py tests/foundation/errors/test_display.py tests/foundation/errors/test_failure_facts.py tests/foundation/i18n/test_catalog_oracle.py tests/app/acp/test_server_failures.py tests/app/tui/screens/main/test_error_display.py tests/app/tui/screens/test_model_config_test_button.py tests/foundation/i18n/_error_catalog_oracle_ids.py
```

结果：**未通过**。定制全量套件在本机遇到既有环境失败（缺 `pwsh`、Windows 无 macOS symlink 权限），随后 `verify.py` 在输出含替换字符时触发 GBK `UnicodeEncodeError`，未进入完整 Summary。该结果不作为本批次回归通过证据；直接相关测试结果见前两节。

## 2026-12-09 静态复核探针

```bat
uv run python -c "from chrys.service.aixcoding.gateway_status.codes import verdict_for; print(verdict_for('S00QQ008', None)); print(verdict_for('S00QQ099', 429))"
```

结果：

```text
GatewayVerdict(status=400, kind=<ErrorKind.REQUEST_REJECTED: 'request_rejected'>, retryable=False, unified_code='S00QQ008', err_code='')
GatewayVerdict(status=429, kind=<ErrorKind.RATE_LIMITED: 'rate_limited'>, retryable=True, unified_code=None, err_code='S00QQ099')
```

该输出暴露两项待整改问题，详见 `self-review.md`：`S00QQ008` 未保留规范要求的旧码 `INVALID_REQUEST`；未知 `S00QQ099` 的 `unified_code` 为 `None`，带外路径无法按原码记录未知码日志。

## 2026-12-09 文档校验

```bat
uv run python aixcoding/tools/check_docs.py
uv run python aixcoding/tools/check_docs.py --closure
```

结果：默认校验 **OK**；closure 仅剩 **1 个错误**：`self-review.md` 仍为草案，按 R10 必须由责任人整改复审并签认后才能关闭。缺失文件错误已消除。

## 2026-12-09 Blocker 修复复验

### 1. 行为测试

```bat
uv run pytest aixcoding/tests/llm/test_gateway_status_v2.py -n0 -q -p no:cacheprovider
uv run pytest aixcoding/tests/llm/test_gateway_status_v2.py aixcoding/tests/llm/test_gateway_display_v2.py aixcoding/tests/llm/test_gateway_status.py aixcoding/tests/llm/test_model_queue_frames.py aixcoding/tests/llm/test_model_queue_cancel.py -n0 -q -p no:cacheprovider -m "not integration and not gc_calibration"
```

结果：目标文件 **39 passed**；相关定制套件 **148 passed**。

新增覆盖：`S00QQ008 → INVALID_REQUEST`、共享旧码反向映射保持 `S00QA001`、未知码流内/带外保留与日志、未知码不输出 `providerCode`、带外已知 S00 码正确记录旧码。

### 2. 上游回归

```bat
uv run pytest tests/foundation/errors/test_display.py tests/foundation/errors/test_failure_facts.py tests/foundation/i18n/test_catalog_oracle.py tests/app/acp/test_server_failures.py tests/app/tui/screens/main/test_error_display.py tests/app/tui/screens/test_model_config_test_button.py -n0 -q -p no:cacheprovider -m "not integration and not gc_calibration"
```

结果：**224 passed**。

### 3. 静态门禁

```bat
uv run ruff check --no-fix <5 个修改的 Python 文件>
uv run ruff format --check <5 个修改的 Python 文件>
uv run ty check --error-on-warning --python-platform {win32,linux,darwin} src/chrys
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：Ruff、Format、Ty 三平台、定制登记对账全部通过。

### 4. 修复后探针

```bat
uv run python -c "from chrys.service.aixcoding.gateway_status.codes import verdict_for, unified_code_of; print(verdict_for('S00QQ008', None)); print(verdict_for('S00QQ099', 429)); print(unified_code_of('INVALID_REQUEST'))"
```

结果：

```text
GatewayVerdict(status=400, kind=<ErrorKind.REQUEST_REJECTED: 'request_rejected'>, retryable=False, unified_code='S00QQ008', err_code='INVALID_REQUEST')
GatewayVerdict(status=429, kind=<ErrorKind.RATE_LIMITED: 'rate_limited'>, retryable=True, unified_code='S00QQ099', err_code='')
S00QA001
```

## 2026-12-09 CSAS 客户端请求头增补

### 1. 请求头与拦截套件

```bat
uv run pytest aixcoding/tests/llm_call_interception -n0 -q -p no:cacheprovider -m "not integration and not gc_calibration"
```

结果：**164 passed**。

覆盖：四个头取值、OS/架构映射、desktop/CLI/plugin/web 渠道值、closed/invalid 回退、policy 替换 headers 后再次盖章、大小写重复头去重、元数据失败仍到达 transport、原 Headers 身份保持。

### 2. 网关状态回归

```bat
uv run pytest aixcoding/tests/llm/test_gateway_status_v2.py aixcoding/tests/llm/test_gateway_status.py -n0 -q -p no:cacheprovider -m "not integration and not gc_calibration"
```

结果：**61 passed**。

### 3. 静态门禁

```bat
uv run ruff check --no-fix <3 个修改的 Python 文件>
uv run ruff format --check <3 个修改的 Python 文件>
uv run ty check --error-on-warning --python-platform {win32,linux,darwin} src/chrys/service/aixcoding/llm_call_interception
```

结果：Ruff、Format、Ty 三平台全部通过。

### 4. 独立复审

- 初评发现 2 个 blocker：盖章时机过早、plugin/web 渠道来源不完整。
- 修复：改为 policy 处理后盖章；渠道 allowlist 支持四值，closed/invalid 回退 CLI。
- 增量复审结论：**0 blocker**；plugin/web 当前无生产来源，不构成当前 blocker，未来接入时补来源链路测试。
