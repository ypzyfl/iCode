# 测试方案：CSAS 客户端请求头统一注入

> 活文档：随时更新、不签认；其质量由双 AI 自审（SELF-REVIEW-HOWTO）与行为锚定测试本身保障。

## 测试范围与策略

落点：`aixcoding/tests/llm_call_interception/test_client_headers.py`（单文件覆盖单元 + MockTransport 契约两层）。

- **行为锚定（真 httpx，禁 mock 锚点）**：锚点是 httpx 的 `event_hooks` 时序（request hook 在 policy 重写后、传输前执行）与 `Headers.update` 的大小写不敏感替换语义——用真 `httpx.AsyncClient` + `MockTransport` 端到端断言，不用 stub 代替 httpx。
- **telemetry 协作模块**：可选兄弟模块（在本树缺失，另有分支承载），属锚点之外的协作对象，允许 stub——经 `client_headers.importlib` 这一 import 缝隙注入 `ModuleType` 假上下文（真 `contextvars.ContextVar` 承载 prompt 状态），三条降级路径（ImportError、模块面漂移异常、detect 回退）在任意树上确定性覆盖。
- **零豁免**（本批任务约束，R13③）：不用 `skipif`/`skip`/`xfail`——原 4 个 telemetry 条件跳过用例全部改造为 stub 注入版。
- **回退路径可区分**（peer review 变异测试后补强）：桩的 `detect_channel()` 返回值刻意取非 `cli` 的合法值——末位兜底也是 `cli`，返回 `cli` 时分不清"咨询了检测"与"探测失败"。映射参数行整体替换了 `_platform_info()`，所以另有一条测试驱动真实的 `_platform_info()`。日志断言用 `setLevel` 而非直接写 `level` 属性（logging 按级别缓存启用结果）。

## 覆盖矩阵

| 验收标准（requirements.md） | 测试入口（文件::用例） | 类型 |
|---|---|---|
| A1 四头随模型请求发出、值满足契约（OS/Arch 映射） | `test_client_header_values_map_platform`（6 组参数，含 aarch64 与未知系统/架构回退） | 单元 |
| A1 OS/Arch 名在映射前转小写（`Darwin`→MacOS、`AMD64`→x64） | `test_platform_names_are_lowercased_before_mapping`（3 组参数，驱动真实 `_platform_info()`） | 单元 |
| A1 传输层可见四头 | `test_request_hook_stamps_headers_before_transport` | 契约（MockTransport） |
| A2 同名头大小写不敏感替换、其他头保留 | `test_stamp_client_headers_overrides_case_insensitively_and_preserves_others` | 单元（真 httpx.Headers） |
| A2 盖章在 policy 重写之后执行 | `test_request_headers_are_stamped_after_policy_replacement` | 契约（真 policy 注入） |
| A3 盖章失败不破坏请求 | `test_stamp_failure_does_not_break_the_request`、`test_header_failure_still_reaches_transport` | 单元 + 契约 |
| A3 盖章失败在 detail logger 留一条带异常信息的 debug 记录 | `test_stamp_failure_leaves_a_trace_in_the_detail_log` | 单元 |
| A4 desktop 渠道取 prompt、版本用引擎口径 | `test_desktop_scope_uses_desktop_channel_and_engine_version`（stub 注入） | 单元 |
| A4 四种渠道形态均被接受 | `test_current_channel_accepts_all_supported_shapes`（4 组参数，stub 注入） | 单元 |
| A4 已关闭/缺省 prompt → 取 `detect_channel()` 的结果 | `test_absent_or_closed_prompt_takes_the_detected_channel`（2 组参数，detect 桩返回 `plugin`） | 单元 |
| A4 渠道类型不在 allowlist → 回退 `cli`（prompt 在场时不咨询 detect；detect 返回非法类型同样回退） | `test_off_allowlist_channel_types_fall_back_to_cli`（2 组参数） | 单元 |
| A4 telemetry 缺失（ImportError）回退 cli | `test_missing_telemetry_falls_back_to_cli`（stub 注入） | 单元 |
| A4 模块面漂移（非 ImportError 异常）仅渠道头降级 | `test_drifted_telemetry_shape_falls_back_to_cli`（stub 注入） | 单元 |
| A5 `enable_hooks=False` 不盖章 | 母批次 `aixcoding/tests/llm_call_interception/test_installer.py::test_disabled_hooks_stay_empty_under_a_live_policy`（真上游工厂行为锚定：disabled 客户端 `event_hooks["request"] == []`，无钩子即无盖章） | 承接既有（行为锚定） |

## 异常与降级路径

- 元数据构建抛错 → 请求原样发出 + detail logger 的 debug 记录（带异常信息；A3 三条用例）。该记录是否落进 detail 文件卷由 diagnostics 按名称路由，属 logging-routing 批次的锚定范围。
- telemetry 模块缺失/导入失败/模块面漂移（任意属性访问异常）→ 渠道 `cli`，仅渠道头降级、其余三头照发（宁缺毋错，不阻断）。
- `desktop_prompt` 已关闭或缺省 → 走 `detect_channel()`；prompt 在场但渠道类型非法 → 直接回退 `cli`（不咨询 detect）；detect 返回非法类型同样回退 `cli`。

## 手工验证步骤（若需）

1. `CHRYS_DEBUG_LLM_RAW_HTTP_LOG=1` 起一次 CLI 对话，抓 raw http log：确认每个模型请求带四个 `X-CSAS-*` 头、`X-CSAS-Channel: cli`、版本与 `chrys.__version__` 一致。
2. 摘取一致性：`git diff --exit-code feat/llm-csas-client-headers llm-status-code -- src/chrys/service/aixcoding/llm_call_interception/ aixcoding/tests/llm_call_interception/test_client_headers.py`——摘取当时逐字节一致（见 verification.md 首节）；自双 AI 评审后两处**有意分叉**为预期差异：测试零豁免改造（仅测试文件）、渠道探测异常面收敛为契约降级（仅 `client_headers.py` 的 `current_channel()`），其余内容仍应与源分支一致。
