# 任务清单：流式看门狗默认超时 300 秒提升为 630 秒（stream-stall-timeout）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**2026-12-25 数值调整（已签认、已提交 41bcb1c0；第三轮同行评审 B1/S2/F3 已处置）**：按责任人指示，默认读超时由
600 秒调为 630 秒（略高于服务端网关 600 秒，使服务端超时错误先送达），R2 文件清单不变：

- `schema.py`：`ModelProfile.http_read_timeout` 默认 300 → 630（唯一默认值）；
- `loader.py`：`_coerce_float` 默认值引用 `ModelProfile.http_read_timeout`（去掉第二份字面量 300.0）；
- `screen.py`：TUI 表单留空兜底引用 `str(ModelProfile.http_read_timeout)`（去掉第三份字面量 "300.0"）；
- `tests/service/profiles/models/test_loader.py`：上游默认值断言同步 630.0；
- `aixcoding/tests/stream_stall/test_default_timeout.py`：8 条行为锚定断言同步 630.0（默认值用例改名
  `test_model_profile_default_read_timeout_is_630`）；
- 文档：`requirements.md`、`test-plan.md`、`design.md` 与 ADR（改名为
  `standards/adr/stream-stall-timeout--schema-default-630.md`）同步 630 口径；`verification.md`
  追加 2026-12-25 验证记录，`self-review.md` 追加数值调整说明。

上游改动仍为 4 文件 `+9/−4`。责任人已于 2026-12-25 签认 `design.md` 与新 ADR，`check_docs.py
--closure`、`gen_customizations.py --strict` 在签认后复跑通过（见 `verification.md`），提交 41bcb1c0
已推送更新 PR #197。

第三轮同行评审（Request Changes，快照 41bcb1c0）处置：

- S2（设计与 ADR 低估波及面、文档"待重签"过期）：已修正 `design.md` 波及面对比、ADR 已知波及面与
  页首签认说明、`requirements.md` 开放问题与本文件状态；R2 清单未变，不触发重签。
- S1（TUI 清空字段后占位显示 300）：责任人 2026-12-25 明确不修；保存逻辑已引用 schema 默认值
  （实际保存 630），仅占位提示文字为字面量 300，不改上游文件，R2 保持不变。
- B1（现方案缺少适用的双 AI 自审）：已完成——评审 AI MiniMax-M4（独立于开发 AI DeepSeek-V4.1-Flash）按
  `SELF-REVIEW-HOWTO.md` 评审，结论通过、无 blocker；评审人、轮次、T1-T4 评估、findings 处置与复验结果
  已追加至 `self-review.md`「2026-12-25 评审结论」。建议项 F1/F2/F4/F5 责任人裁决不修，F3 已按裁决修复。

## 待办

- [x] 阅读开发规范与目录规范，确认管线要求
- [x] 首版方案（消费端 4 处接线）设计与实现、双 AI 自审、签认、提交（PR #197，提交 4d72d001 / 213c60f9）
- [x] 2026-12-24 责任人拍板：撤回消费端映射，改为 schema 默认值单一来源方案；签认并提交 a916bc8d
- [x] 撤回旧方案代码（删除 stream_stall.py 与旧定制测试目录，4 处上游接线还原）
- [x] 实现新方案：schema.py 默认 600；loader.py、screen.py 引用 schema 默认值；test_loader.py 断言 600
- [x] 新增定制测试 `aixcoding/tests/stream_stall/test_default_timeout.py`（8 passed）
- [x] 2026-12-25 责任人指示默认值 600 → 630：代码、测试、文档同步
- [x] 责任人重新签认 `design.md` 与 `standards/adr/stream-stall-timeout--schema-default-630.md`（2026-12-25）
- [x] `check_docs.py --closure` 全绿（签认后复跑通过，见 `verification.md`）
- [x] 提交并推送更新 PR #197（41bcb1c0，PR 描述需同步 630）
- [x] 第三轮同行评审 S2：设计/ADR 波及面对比与 plan/ADR 状态字样更正
- [x] 第三轮同行评审 S1：责任人明确不修（占位提示 300 与实际保存 630 不一致，保存逻辑正确）
- [x] 第三轮同行评审 B1：独立 AI 双 AI 自审并追加进 `self-review.md`（评审 AI MiniMax-M4，结论通过、无 blocker）
- [x] 第三轮同行评审 F3：`requirements.md` 已按三种情况文本更正（责任人 2026-12-25 确认，评审增量复审通过）

## 挂起与备忘

- 旧方案（已撤回）的 4 个定制点 id 已移入 design「退役记录」；
  `standards/adr/stream-stall-timeout--legacy-300-to-600.md` 头部状态已改为「被取代（被
  ADR-stream-stall-timeout--schema-default-630 取代）」，正文一字未改（§6 决策更新流程）。
- 已撤回旧方案的环境变量开关、detail 日志与降级机制全部取消；不再有 `AIXCODING_STREAM_STALL_TIMEOUT`。
- TUI 兜底 `screen.py:2431` 的 `or "300.0"` 已改为引用 schema 默认值（责任人 2026-12-24 明确指示）。
- ADR 文件由 `stream-stall-timeout--schema-default-600.md` 改名为 `...-630.md`，旧文件不再保留。
- 只有 1 个默认值来源后，后续调整默认超时只需改 `schema.py` 一处。
- `tests/orchestration/workflows/test_package_trust.py` 在 Windows 长路径下失败为环境既有问题（干净 HEAD
  同样复现），与本批无关。
