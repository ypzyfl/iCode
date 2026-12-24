# 测试方案：流式看门狗默认超时 300 秒提升为 600 秒（stream-stall-timeout）

> 活文档：随时更新、不签认；其质量由双 AI 自审（SELF-REVIEW-HOWTO）与行为锚定测试本身保障。

## 测试范围与策略

- 定制测试落点：`aixcoding/tests/stream_stall/test_default_timeout.py`（显式运行）。
- 行为锚定测试（真调上游符号断言行为，**不 mock 锚点本身**，见 DEVELOPMENT.md §5）：
  - `ModelProfile(id=..., name=...)` 默认 `http_read_timeout == 600.0`（锚 `schema.py` 默认值）；
  - `load_profile_from_yaml` 对缺省 YAML 得 600.0（且等于 `ModelProfile.http_read_timeout`，锚
    `loader.py` 的默认参数引用 schema）；显式 `http_read_timeout: 120.0` 保留 120.0；
  - `profile_to_dict` 对默认 profile 省略 `http_read_timeout`、对显式 300.0 写出 300.0（锚
    serializer 的"等于默认值才省略"语义随默认值一起变）；
  - `create_client(default_profile)` 的 SDK 客户端 `timeout.read/write/pool == 600.0`、
    `connect == 10.0`；显式 120 时三者保持 120.0（仅构造不发起网络请求，结束 `aclose()`）；
  - `TurnBindings(stream_attempt_timeout=default_profile.http_read_timeout)` 的
    `_stream_attempt_timeout`、`_attempts._stream_timeout()` 与
    `_build_wire_retry_policy().stall_timeout_seconds` 均为 600.0（锚看门狗两层消费点）；
  - TUI 表单留空兜底：`ModelConfigScreen._build_profile_from_form` 在 `#mc-read-timeout` 为空时
    返回 600.0（锚 `screen.py` 的引用；stub 仅替换 `query_one` / `_kv_list` / `_registry` 等
    协作者，不 mock `ModelProfile`）。
- 上游回归：`tests/service/profiles/models/test_loader.py::test_load_minimal_profile`（默认断言同步
  为 600.0）、`tests/service/profiles/` 与 `tests/app/tui/screens/test_model_config.py` 既有用例。

## 覆盖矩阵

| 验收标准（对应 requirements.md） | 测试入口（文件::用例） | 类型（单元/契约/端到端/行为锚定） |
|---|---|---|
| `ModelProfile.http_read_timeout` 默认 600.0 | `aixcoding/tests/stream_stall/test_default_timeout.py::test_model_profile_default_read_timeout_is_600` | 行为锚定 |
| YAML 缺省加载为 600.0 且跟随 schema 默认值 | `test_default_timeout.py::test_loader_defaults_to_the_schema_default`；上游 `tests/service/profiles/models/test_loader.py::test_load_minimal_profile` | 行为锚定 + 上游回归 |
| YAML 显式 120.0 保留 | `test_default_timeout.py::test_loader_keeps_an_explicit_read_timeout`；上游 `tests/service/profiles/models/test_loader.py::test_load_full_profile`、`::test_numeric_coercion_from_strings` | 行为锚定 + 上游回归 |
| TUI 表单留空保存得 600.0 | `test_default_timeout.py::test_tui_blank_read_timeout_falls_back_to_schema_default` | 行为锚定 |
| 默认 profile 的 `create_client` read/write/pool=600、connect=10；显式 120 保留 | `test_default_timeout.py::test_client_read_timeout_follows_the_profile_default`、`::test_client_keeps_an_explicit_read_timeout` | 行为锚定 |
| 看门狗两层取 600.0 | `test_default_timeout.py::test_turn_bindings_carry_the_profile_default_to_both_watchdogs` | 行为锚定 |
| serializer 默认省略 / 显式 300 写出 | `test_default_timeout.py::test_serializer_omits_only_the_new_default`；上游 `tests/service/profiles/models/test_serializer.py::test_profile_to_dict_defaults_omitted`、`::test_profile_to_dict_non_defaults_emitted` | 行为锚定 + 上游回归 |
| 上游 `test_loader.py` 断言同步 600.0 | `tests/service/profiles/models/test_loader.py::test_load_minimal_profile` | 上游回归 |

## 异常与降级路径

- 无新增降级/异常分支：默认值改动不带 catch/fallback，错误分类与重试链路不变。
- 显式非默认值（如 120、300、900）一律保留，不被默认值覆盖。
- 非法 YAML 值（如 `http_read_timeout: nope`）仍由上游 loader 的 `_coerce_float` 抛
  `ModelProfileLoadError`，行为不变（上游既有用例覆盖）。

## 手工验证步骤（若需）

1. 默认 profile 下发起流式请求，确认日志/行为中看门狗与 httpx 读超时按 600 秒；
   临时把某 profile 的 `http_read_timeout` 设为 5 可观察 5 秒触发
   `Streaming response produced no progress for 5s` 并进入重试/阻塞兜底流程。结果记入 `verification.md`。
