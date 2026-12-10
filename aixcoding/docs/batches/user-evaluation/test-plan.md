# 测试方案：用户评价弹窗（user-evaluation）

> 活文档：随时更新、不签认；其质量由双 AI 自审（SELF-REVIEW-HOWTO）与行为锚定测试本身保障。

## 测试范围与策略

| 层级 | 内容 | 落点 |
|---|---|---|
| 单元 | 状态文件读写与降级（含读取降级的详细日志）；弹出条件与抑制时间计算；接口地址、请求体、结果归类；操作系统名称 | `aixcoding/tests/evaluation/test_evaluation_state.py`、`test_evaluation_rules.py`、`test_evaluation_client.py` |
| 界面 | 弹窗的必填校验、提示文案、字数限制、提交期间的交互、关闭时带回「不再提醒」状态 | `aixcoding/tests/evaluation/test_evaluation_dialog.py` |
| 流程 | 启动延迟检查、轮次触发检查、不重复弹出、提交成功与失败的处理、登录失效的引导 | `aixcoding/tests/evaluation/test_evaluation_flow.py` |
| 契约 | mock 服务的成功响应、401 和失败模式 | `aixcoding/tests/mock/test_evaluation_server.py` |
| 接线 | 上游两个接线点的标记和调用方式 | 现有的 R2、R3 检查脚本，以及 `gen_customizations.py --strict` |

原则：评价功能出错时静默降级，因此每条异常路径都要有「不抛出、不弹窗」的断言。
测试中使用临时目录作为状态文件位置，并注入时钟，不依赖真实时间和用户目录。

## 覆盖矩阵

| 验收标准 | 测试入口 | 类型 |
|---|---|---|
| A1 启动后延迟 8 秒检查一次 | `test_evaluation_flow.py::test_startup_check_waits_eight_seconds_then_checks_once` | 单元（注入可等待对象，不实际等待） |
| A2 轮次正常完成触发检查，失败和中断不触发 | `test_evaluation_flow.py::test_completed_turn_triggers_a_check`、`test_evaluation_flow.py::test_interrupted_turn_is_not_counted` | 单元 + 行为锚定（U1） |
| A3 弹窗显示时不检查 | `test_evaluation_flow.py::test_no_check_while_dialog_shown` | 单元 |
| A4 首次检查只记录时间；四个条件全部满足才弹出 | `test_evaluation_rules.py::test_first_check_only_records_time`、`::test_show_needs_every_condition`、`::test_minimum_completed_turns_matches_requirement` | 单元 |
| A5 三种抑制时长及到期后再弹 | `test_evaluation_rules.py::test_show_arms_three_day_suppression`、`::test_dont_remind_extends_suppression_to_fourteen_days`、`::test_submit_success_suppresses_fourteen_days`、`::test_shows_again_after_suppression_expires` | 单元 |
| A6 未登录时累计轮次但不弹窗 | `test_evaluation_rules.py::test_turns_count_when_logged_out_but_no_popup` | 单元 |
| A7 轮次从 0 累计，不补算 | `test_evaluation_rules.py::test_counter_starts_at_zero` | 单元 |
| A8 弹窗包含全部字段和控件 | `test_evaluation_dialog.py::test_dialog_contains_all_fields`；`::test_scores_render_as_readable_digits_in_every_app_theme`（在真实应用及其主题下，两行评分渲染出的文字含 1–10，未选中与选中的对比度均不低于 3.0；对应人工验证发现的「评分按钮不可见」） | 界面 |
| A9 评分提示文案 | `test_evaluation_dialog.py::test_score_hints_follow_the_spec_table` | 界面 |
| A10 时间分配未填写视为未填；两端之和为 100 | `test_evaluation_dialog.py::test_share_inputs_fill_each_other_to_a_hundred`、`::test_share_over_a_hundred_is_not_a_value` | 界面 |
| A11 点击提交时校验，不通过才显示提示且不提交 | `test_evaluation_dialog.py::test_submit_validates_when_pressed_and_lists_the_problems`（点击前提示为空；点击后列出尚未填写的必填项，填完后清空）、`::test_share_over_a_hundred_is_not_a_value` | 界面 |
| A12 提交期间不能重复提交或关闭 | `test_evaluation_dialog.py::test_submitting_blocks_resubmit_and_close` | 界面 |
| A13 成功提示与 1.2 秒后关闭 | `test_evaluation_dialog.py::test_submitting_blocks_resubmit_and_close` | 界面 |
| A14 失败时保留内容并可重试 | `test_evaluation_dialog.py::test_failure_keeps_content_for_retry` | 界面 |
| A15 登录失效时关闭并引导重新登录 | `test_evaluation_flow.py::test_unauthorized_closes_and_opens_login` | 单元 |
| A16 请求方法、请求头和 11 个字段 | `test_evaluation_client.py::test_request_carries_headers_and_eleven_fields`、`::test_payload_carries_the_eleven_wire_fields` | 单元（用可注入的 HTTP 客户端记录请求） |
| A17 成功判定 | `test_evaluation_client.py::test_success_requires_status_success_and_code`、`::test_network_error_is_failure` | 单元 |
| A18 各环境接口地址 | `test_evaluation_client.py::test_url_per_environment` | 单元 |
| A19 判断失败或状态读写失败时不弹窗、不提示 | `test_evaluation_rules.py::test_state_write_failure_means_no_popup`、`test_evaluation_flow.py::test_flow_errors_are_silent` | 单元 |
| A20 评价弹窗显示优先级最高 | `test_evaluation_flow.py::test_shows_on_top_of_other_modals_without_waiting`（真实的评价弹窗压在另一个模态屏幕之上；Esc 关闭后下层弹窗回到最上层） | 界面 |
| A21 本地环境可弹窗，mock 接收提交 | `test_evaluation_server.py::test_accepts_any_token_without_login_state`、`::test_rejects_missing_token_with_401`；手工验证 | 契约 + 手工 |
| A22 用户手册 | 不适用：本批次不更新用户手册（责任人裁决），手册中不得有评价弹窗的页面或索引条目 | 检查：`git diff HEAD --stat -- aixcoding/manual` 无输出；手册中不存在 `guides/daily-use/evaluation.md` |
| A23 上游改动不超过清单 | `check_r2_diff.py`、`check_r3_markers.py`、`gen_customizations.py --strict`、`tests/architecture/test_trajectory_wait_inventory.py`（生成物 `tests/architecture/trajectory_wait_manifest.json` 与源码一致） | 检查 |
| A24 日志分层且不含敏感内容 | `test_evaluation_client.py::test_logs_exclude_token_and_body`、`::test_request_and_response_logged_to_detail_only` | 单元（捕获日志记录后逐条断言） |

## 行为锚定测试

| 假设 | 测试方式 |
|---|---|
| U1 回调只在正常完成时触发 | 直接调用上游 `RunFinalizer._run_success_callback(failed=...)`：`failed=True` 时不调用回调，`failed=False` 时调用一次。不替换该方法本身 |
| U3 `chrys.__version__` | 断言请求体的 `version` 等于 `chrys.__version__` |
| U4、U5 登录会话 | 使用真实的 `LoginSession` 配合内存凭证后端和可注入的 HTTP 客户端：服务端拒绝后 `stored_token` 为空；网络错误后凭证仍在 |
| U6 弹窗叠加 | 在测试应用中先推送一个模态屏幕，再运行真实的弹窗显示流程，断言屏幕栈依次为主屏、该模态、评价弹窗；Esc 后该模态重新位于最上层 |

U1 中「中断的轮次不会以 `failed=False` 调用回调」需要在完整运行中确认，列入人工验证。

## 异常与降级路径

| 场景 | 预期 |
|---|---|
| 状态文件不存在、内容损坏、无法写入 | 文件不存在按默认值处理且不记日志（首次运行的正常情况）；内容损坏、无法读取、字段类型不符同样降级为默认值，但各写一条详细日志，只记原因和异常类型，不含文件内容；写入失败时不弹窗，不抛出异常 |
| 屏幕上已有其它模态弹窗时条件满足 | 照常弹出并显示在最上层；关闭后其它弹窗不受影响（design 弹出条件第 7 步） |
| 启动检查或轮次检查中任意环节抛出异常 | 被流程入口捕获，只写详细日志 |
| 接口返回 401 | 归类为登录失效 |
| 接口返回其它非 2xx 状态、`success` 为 `false`、`code` 不是 200 | 归类为提交失败 |
| 网络异常、超时、响应不是 JSON | 归类为提交失败 |
| 本地没有登录凭证 | 不发起请求，关闭弹窗并引导重新登录 |
| 应用在弹窗显示后直接退出 | 3 天抑制已在显示前写入，下次启动不会弹出 |

## 手工验证步骤

1. 启动 mock：`uv run python -m aixcoding.mock`。本机 `uv run` 不可用时（PATH 中先找到
   Python 2.7），改用 `.venv/bin/python -m aixcoding.mock`，启动后应显示
   `model_catalog on http://127.0.0.1:7777` 和 `update on http://127.0.0.1:7778`。
2. 另开终端：`AIXCODING_ENVIRONMENT=local uv run aixcoding-cli`（本机改用
   `.venv/bin/aixcoding-cli`），完成登录。
3. 删除 `~/.chrys/aixcoding-evaluation.json` 后启动，确认 8 秒后不弹窗，状态文件记录了首次检查时间。
4. 正常完成 5 轮回答，确认第 5 轮结束后弹出评价弹窗，界面与设计稿一致；满意度、效率提升
   两行的 1–10 数字清晰可读，选中项有明显的底色高亮，右侧提示文字完整显示。
5. 不填必填项，确认「提交评价」可点击；点击后文本框下方提示还缺哪些必填项，且不发起提交。
   逐项填写后提示中的对应项消失，全部填完后提示清空。再次点击提交，确认成功提示并在
   1.2 秒后关闭。
6. 重启应用，确认不再弹出；把状态文件中的 `suppress_until` 改为 `0` 后可再次触发。不要删除这个
   字段：三个字段中任何一个缺失或类型不对，整个状态会被视为无法读取并重置为默认值
   （已完成轮次归零、首次检查时间清除），详细日志中会有一条「读取用户评价状态失败」记录。
7. 勾选「不再提醒」后关闭，确认状态文件记录了 14 天抑制。
8. 把 mock 切到失败模式和 401 模式，分别确认「提交失败，请稍后重试」和重新登录引导。
9. 在更新提示弹窗出现期间完成一轮回答，确认评价弹窗直接显示在更新提示之上；关闭评价弹窗后，
   更新提示仍然显示且可以正常操作。

结果记入 verification.md。
