# 测试方案：按模型的思考模式开关与思考强度选择（model-reasoning-effort）

> 活文档：随时更新、不签认；其质量由双 AI 自审（SELF-REVIEW-HOWTO）与行为锚定测试本身保障。

## 测试范围与策略

全部定制测试落在 `aixcoding/tests/`，不依赖上游 `tests/support/`：

- `aixcoding/tests/reasoning/`（新增）：两个新字段的规范化、用户状态的保留与 `chat_options` 合成、单文件重写、从模型 YAML 到请求体的透传链。
- `aixcoding/tests/tui/`（既有目录内新增文件）：`/think` 命令注册与动作、模型标签后缀。
- `aixcoding/tests/acp/`（既有目录内新增文件）：模型行 `_meta`、`session/set_model_reasoning`。
- 既有 `aixcoding/tests/catalog/test_catalog_sync.py` 扩展映射断言；mock 夹具 `aixcoding/mock/model_catalog/config_new.json` 增两个新字段。

层级：单元（定制纯函数）、契约（落盘 YAML 与上游 loader 往返、文件同形）、行为锚定（真调上游符号）、端到端手工（TUI 接 mock 目录、ACP JSON-RPC）。

**行为锚定测试清单**（真调锚点符号、断言其行为，不 mock 锚点本身）：

| anchor | 测试方式 |
|---|---|
| `chat_options` 透传链：loader → `effective_chat_options` → `build_request` → SDK 摊平 `extra_body` | 从写出的模型 YAML 起，真 `load_profile_from_yaml` → 真 `effective_chat_options` → 真 `build_request` → 真实 OpenAI SDK 向测试内回环 HTTP 服务（绑定端口 0）发请求，断言请求体顶层的 `think` 与 `reasoning_effort` |
| loader 忽略未知顶层键 | 真 `load_profile_from_yaml` 读回含三个新键的 YAML，断言 profile 正常且无新属性 |
| 同步整体重写并保留用户状态 | 真 `apply_catalog` 写入带 `reasoning_state` 的文件后再次同步（声明不变与声明变化两种），断言状态保留、`chat_options` 按最新声明重新合成 |
| `_publish` 安装合成后的快照 | 经 `_publish`（或等价路径）后断言 registry 中该 profile 的 `chat_options` 与磁盘文件一致 |
| 单文件重写与同步写出的文件同形 | `rewrite_profile_reasoning` 之后的文件，与“同一状态下由同步写出”的文件逐字节相等 |
| 手动重载重扫模型目录 | 文件重写后真调 `ProfileReload(agent_registry, model_registry).scan()`，断言读到新的 `chat_options` |
| `compute_model_indicator_state`（`screens/main/model_indicator.py`） | 真调该函数，断言各状态下的 `label` 与 `tooltip` |
| `MainSlashCommandRegistry.build`（`screens/main/commands.py`） | 真调 `build()`，断言 `/think` 已注册、`allow_while_running` 为假、`subcommands()` / `initial()` / `action()` 经端口转发到定制函数 |
| `ChrysAcpServer._session_model_state` 与 `_dispatch_ext_method` | 用测试内最小 manager 桩，真调 server 的组装与分派，断言 `_meta.chrys.reasoning` 与返回 payload；上游能力钉死测试保持通过 |
| `read_profile_mapping` | 真调，断言未知顶层键保留在映射中 |

ACP 侧 `reload_settings` 的“重扫后重建”依赖真实引擎，不在定制单测中重复，列入手工验证。

## 覆盖矩阵

| 验收标准（对应 requirements.md） | 测试入口（文件::用例） | 类型 |
|---|---|---|
| 1. 两个新字段落盘与规范化 | `tests/reasoning/test_catalog_reasoning_fields.py::test_translation_normalizes_efforts_and_default`、`::test_malformed_efforts_are_dropped_with_detail_log`、`::test_default_outside_efforts_is_dropped`、`::test_apply_catalog_writes_reasoning_keys_and_reload_keeps_them`；`tests/catalog/test_catalog_sync.py`（扩展既有映射用例） | 单元 / 契约 / 行为锚定 |
| 2. 关闭态 | `tests/reasoning/test_reasoning_compose.py::test_off_composes_think_false`；`tests/reasoning/test_wire_shape.py::test_wire_body_carries_think_false_without_effort` | 单元 / 行为锚定 |
| 3. 开启 + 指定档位 | `tests/reasoning/test_reasoning_compose.py::test_level_composes_think_true_and_effort`；`tests/reasoning/test_wire_shape.py::test_wire_body_carries_think_and_reasoning_effort` | 单元 / 行为锚定 |
| 4. 默认态与现状一致、空数组不带档位 | `tests/reasoning/test_reasoning_compose.py::test_default_state_is_byte_identical_to_today`、`::test_empty_efforts_never_composes_effort` | 单元 / 行为锚定 |
| 5. `reasoning` 缺失或非布尔的模型、用户自建模型、合成降级 | `tests/reasoning/test_reasoning_compose.py::test_reasoning_absent_profile_is_untouched`、`::test_custom_profile_is_untouched`；`tests/reasoning/test_catalog_reasoning_fields.py::test_compose_failure_falls_back_and_sync_still_succeeds` | 行为锚定 / 故障注入 |
| 6. 按模型记忆、同步保留、文件同形 | `tests/reasoning/test_catalog_reasoning_fields.py::test_sync_preserves_reasoning_state_and_recomposes`、`::test_publish_installs_composed_snapshot`；`tests/reasoning/test_reasoning_compose.py::test_rewrite_matches_sync_written_file`、`::test_rewrite_is_atomic_and_refuses_non_server_file`、`::test_profile_reload_scan_reads_rewritten_file`、`::test_remembered_level_outside_new_efforts_falls_back` | 契约 / 行为锚定 |
| 7. `/think` 命令行为 | `tests/tui/test_think_command.py::test_think_is_registered_and_not_allowed_while_running`、`::test_subcommands_and_initial_forward_to_the_port`；`tests/tui/test_think_actions.py::test_options_for_two_or_more_levels`、`::test_options_for_at_most_one_level`、`::test_non_thinking_model_is_rejected`、`::test_invalid_argument_warns`、`::test_busy_screen_refuses_to_change`、`::test_set_rewrites_file_refreshes_and_reloads` | 行为锚定 / 单元 |
| 8. 状态栏后缀 | `tests/tui/test_model_label_suffix.py::test_label_suffix_per_state`、`::test_non_thinking_model_has_no_suffix`、`::test_tooltip_carries_full_text` | 行为锚定 |
| 9. ACP 模型行 `_meta` | `tests/acp/test_reasoning_meta.py::test_meta_carries_efforts_default_and_state`、`::test_non_thinking_model_has_no_meta` | 行为锚定 / 单元 |
| 10. ACP 扩展方法 | `tests/acp/test_set_model_reasoning.py::test_set_rewrites_and_reloads_the_session`、`::test_invalid_effort_is_invalid_params`、`::test_other_model_rewrites_without_rebuild`、`::test_reload_timeout_keeps_saved_state`；上游 `tests/app/acp/test_server_capabilities.py` | 行为锚定 / 单元 |
| 11. 每个 anchor 的行为锚定测试与请求体证据 | 上表“行为锚定测试清单”；`tests/reasoning/test_wire_shape.py` | 行为锚定 / 契约 |
| 12. 门禁全绿 | `verification.md` 记录：ruff check / format、ty 三平台、`scripts/i18n.py check`、`check_docs.py --closure`、`gen_customizations.py --strict`、`check_r2_diff.py`、`check_r3_markers.py`、`verify.py --smart` | 门禁 |
| 13. `reasoning` 字面 `false` 落盘 `think:false`，缺失或非布尔不写 | `tests/reasoning/test_catalog_reasoning_fields.py::test_reasoning_false_composes_think_false`、`::test_missing_or_non_boolean_reasoning_writes_no_chat_options`；`tests/catalog/test_catalog_sync.py`（既有“均不写”用例按新规则调整：仅 `false` 改为写 `think:false`） | 单元 / 行为锚定 |
| 补充（2026-12-28 第二轮修复）：保留字档位、TUI 写阶段兜底与 toast、ACP 重写线程、文件名大小写 | `tests/reasoning/test_catalog_reasoning_fields.py::test_reserved_level_names_are_dropped_with_detail_log`；`tests/tui/test_think_actions.py::test_unexpected_rewrite_error_is_reported_not_raised`、`::test_toasts_with_dynamic_text_disable_markup`；`tests/acp/test_set_model_reasoning.py::test_rewrite_runs_off_the_event_loop`；`tests/reasoning/test_reasoning_compose.py::test_sync_keeps_state_across_file_name_case` | 单元 / 行为锚定 |
| 补充（2026-12-30 交互优化）：有默认档时省略“默认”项并直接选中默认档；标签后缀空格对称 | `tests/tui/test_think_actions.py::test_options_for_two_or_more_levels`、`::test_options_without_named_default_keep_default_row`、`::test_set_rewrites_file_refreshes_and_reloads`、`::test_invalid_argument_warns`；`tests/tui/test_model_label_suffix.py::test_label_suffix_per_state`、`::test_suffix_cache_refreshes_after_rewrite` | 单元 / 行为锚定 |

## 异常与降级路径

- **服务端字段畸形**：`reasoningEffort` 不是数组、含非字符串或空串、`defaultReasoningEffort` 缺失或不在数组内 → 丢弃对应字段并记 detail 日志，同步不失败。
- **用户状态非法或失效**：`reasoning_state` 取值非法，或档位不在最新数组内 → 回落默认并记 detail；写盘时按回落后的结果合成。
- **既有文件读取失败**：写盘前读取旧文件状态失败（不可读、YAML 损坏）→ 该 profile 按“未选择”处理并记 detail；既有标记探测的否决逻辑不变。
- **合成异常**：故障注入使某个 profile 的合成抛错 → 该 profile 回落为 `{"extra_body":{"think":true}}`，同步整体仍成功。
- **单文件重写失败**：目录不可写 → 两阶段写入不留下半成品，原文件不变，错误抛给调用方（TUI 提示、ACP 返回错误）。
- **非服务端拥有的文件**（用户自建模型、无标记）→ `rewrite_profile_reasoning` 拒绝。
- **ACP**：`sessionId` 无效、`think` 非布尔、档位不在数组内 → `invalid_params` / 会话错误；重载超时（manager 桩抛 `AcpSessionError`）→ 返回错误，状态已保存。
- **TUI**：回合运行中或引擎加载中 → 拒绝修改并提示；runtime 未确认 → 提示稍后；非思考模型 → 提示不支持。

## 手工验证步骤（若需）

结果记入 `verification.md`。

状态（2026-12-28）：第 5 步已由脚本对真实引擎执行（隔离配置目录，29 项检查全过，见 `verification.md`）；第 1–4 步由责任人在实机完成（责任人 2026-12-28 告知）。

1. 按 `aixcoding/mock/README.md` 启动 mock 目录服务（dispatch 响应含两个新字段），启动 TUI 并指向该 dispatch 地址，确认模型 YAML 含 `reasoning_efforts` 与 `default_reasoning_effort`。
2. TUI：执行 `/think`，依次选“关闭 / 默认（若未声明默认档）/ 某档位 / 开启”，核对状态栏后缀与 tooltip，并打开模型 YAML 核对 `reasoning_state` 与 `chat_options`；以 `CHRYS_DEBUG_LLM_RAW_HTTP_LOG=1` 运行一轮对话，核对请求体中的 `think` 与 `reasoning_effort`。
3. TUI：切到“关闭”后等待一次目录同步（或重启 TUI 触发启动同步），确认 YAML 里的 `reasoning_state: off` 与合成的 `chat_options` 被保留。
4. TUI：切到档位数组为空的模型，确认 `/think` 只有“关闭 / 开启”；回合运行中确认 `/think` 不可用。
5. ACP：以 `aixcoding-cli acp` 启动进程，脚本依次发送 `initialize`、`session/new`（核对 `models.availableModels[*]._meta.chrys.reasoning` 与 `initialize` 的方法通告）、`_session/set_model_reasoning`（线上方法名带 `_` 前缀，不带会得到 `-32601 Method not found`；核对返回、YAML 变化与 `_chrys/runtime_update`），再发一次非法档位核对 `invalid_params`。
