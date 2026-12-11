# 测试计划：网关 8 位状态码（`S00…`）与失败文案展示适配（v2 批次）

- 责任人：李海潮
- 状态：草案
- 确认日期：
- 确认意见：

> 行为锚定原则（DEVELOPMENT.md §5）：断言真实行为，禁止 mock 设计依赖的锚点
> （`describe_error` / `failure_facts` / `failure_fields` / `translate_gateway_failure` / `on_error`）。
> 全部落在 `aixcoding/tests/`；既有 `llm-status-code-adaptation` 用例必须保持绿。

## 覆盖矩阵（design 行为 → 用例）

| # | design 位置 | 行为 | 用例（文件::用例） | 断言要点 |
|---|---|---|---|---|
| T1 | §A 码表 | `S00…` 精确码 → 旧名 / 数值 / kind / 可重试 | `llm/test_gateway_status_v2.py::test_unified_codes_map_to_legacy_verdicts` | 全表逐条；R 域 False，其他 S00 True；`S00QQ001` → `QUEUE_FULL` / 429 / `RATE_LIMITED` / True |
| T2 | §A 前缀 | `S00UM…` / `S00UN…` 不穷举 | `…::test_transparent_prefixes` | `S00UM1001` → 502/`SERVER_ERROR`/True；`S00UN504` → 408/`REQUEST_REJECTED`/True；`S00UN502` → 502 |
| T3 | §A 退化 | 未知 `S00…` 按数值退化且记日志，重试按前缀覆盖 | `…::test_unknown_unified_code_degrades_to_status` | 未知 R False；未知非 R True；kind 取自数值；日志含该码 |
| T4 | §B 流内 | `error_code` / `err_code` 都能识别 | `…::test_frame_field_spellings` | 两种拼写结果相同；`llm_code` 按已裁决方案不兼容 |
| T5 | §B 兼容 | 旧形态行为不变 | `…::test_legacy_frame_shapes_unchanged` | 只带旧名 / 只带数字 `code` / 无码：kind、可重试与今天一致 |
| T6 | §C 带外 | 从响应头与契约 A 取码 | `…::test_outband_reads_status_header_and_contract_a` | 头 `x-csas-status-code`、兼容拼写 `x-csas-staus-code`、`error.code` 三条路径 |
| T7 | §C 挂载 | 带外失败挂 carrier（含真实状态/旧名/新码/traceId/retryable） | `…::test_outband_attach_from_exception` | 真实 `APIStatusError` + 头；`facts.providerCode == QUEUE_FULL`、`errorCode == S00QQ001`、`retryable == True` |
| T8 | §C 不覆盖 | 已有 carrier 不被覆盖 | `…::test_attach_does_not_overwrite` | 先挂后挂一次，保留首个 |
| T9 | §E 展示 | 上游文案优先（网关） | `llm/test_gateway_display_v2.py::test_gateway_message_beats_template` | 渲染结果 == 网关 message；中英 renderer 各一次 |
| T10 | §E 展示 | 上游文案优先（**非网关**） | `…::test_provider_message_beats_template` | OpenAI 式 429 + `error.message` → 原文 |
| T11 | §E 回退 | 上游没给文案时仍用模板 | `…::test_no_message_falls_back_to_template` | 仍是 `error.kind.rate_limited` 文案 |
| T12 | §E 重试通知 | 重试横幅同样走原文 | `…::test_retry_notice_uses_provider_text` | `display_fields(retry_notice=True)` |
| T13 | §E 护栏 | 超长文案截断 500 字符 | `…::test_long_provider_text_is_capped` | 长度上限 + 省略号 |
| T14 | §D ACP | 新增 `errorCode`，旧字段逐字不变 | `aixcoding/tests/llm/test_gateway_status_v2.py::test_error_code_added_beside_provider_code` | `providerCode`/`httpStatus`/`kind`/`retryable`/`hint` 与基线相同 |
| T15 | §D 缺席 | 旧形态无 `errorCode` | `aixcoding/tests/llm/test_gateway_status_v2.py::test_error_code_absent_without_carrier` | 字段不出现在 dict 或为 None |
| T16 | §E TUI | UI 追码只作用于 TUI | `tests/app/tui/screens/main/test_error_display.py::test_turn_error_appends_unified_code_to_ui_only` | 真实 `on_error`；聊天/状态栏带 `(S00…)` |
| T17 | §E TUI | display 与 raw 不同时保留两行 | `tests/app/tui/screens/main/test_error_display.py::test_a_turn_error_says_what_went_wrong_then_the_raw_text` | 真实 `on_error` + 录制 presenter |
| T18 | 回归 | 既有批次用例全绿 | `llm/test_gateway_status.py`、`llm/test_model_queue_frames.py` | 旧形态断言不做改动，保持通过 |
| T19 | §A/§C 重试 | R 前缀统一不重试，其他 S00 统一重试 | `llm/test_gateway_status_v2.py::test_retryable_prefix_policy` | `S00RA001`/`S00RP001`/未知 `S00RZ999` False；`S00QQ002`/未知非 R True |
| T20 | §C 分类钩子 | 带外 carrier 的 retryable 驱动真实分类与事实字段 | `llm/test_gateway_status_v2.py::test_outband_retryable_override_reaches_classifier` | `classify_error().retryable`、`failure_facts().retryable`、ACP `retryable` 一致；R False、非 R True |
| T21 | §C 分类钩子 | 非 bool 与异常 carrier 不覆盖原判定 | `…::test_classifier_ignores_invalid_retryable_override` | `1` / `"true"` / 属性读取异常均保持钩子前判定 |
| T22 | §A 码表 | 权威已知码与兼容别名全表逐行断言 | `…::test_unified_codes_map_to_legacy_verdicts` | 覆盖全部 RA/RP、QA/QP 别名、QB（含 QB999）、QQ、UP001–004 行的旧名/数值/kind/retryable |

## requirements 验收 → 用例映射

| 验收条目 | 覆盖用例 |
|---|---|
| §6.1 流内 8 位码 kind 不变、重试按前缀规则、日志有码 | T1–T5、T19、T3 日志断言 |
| §6.2 带外状态沿用真实值、`errorCode` 新码、重试按同一规则 | T6–T8、T14、T20 |
| §6.3 旧形态逐字段一致 | T5、T15、T18 |
| §6.4 ACP 只多 `errorCode` | T14、T15 |
| §6.5 上游无文案时展示不变 | T11 |
| §6.6 上游有文案时展示原文、终态卡单行 | T9、T10、T12、T16 |

## 门禁

- `uv run python aixcoding/tools/verify.py --smart --paths <changed>`（默认验证）
- `uv run ruff check …` / `ruff format --check …` / `ty check` 三平台
- `uv run python aixcoding/tools/gen_customizations.py --strict`（登记行与 marker 对账）
- i18n 目录再生成后 `check_docs.py`
