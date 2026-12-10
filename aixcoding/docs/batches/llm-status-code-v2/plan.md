# 任务清单：网关 8 位状态码（`S00…`）与失败文案展示适配（v2 批次）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**2026-12-08：design 已签认（责任人 李海潮，确认日期 2026-12-08），开始实施**——分支
`feat/llm-status-code-v2`（责任人指令创建）。确认意见：上游改动尽量少而集中，或新增定制文件再由上游
导入。据此落地方案：`display.py` **不导入**任何定制模块（走既有 `ProviderSignal.message`）；
`observer.py` 用一处 `try: from chrys.service.aixcoding.gateway_status import …` 钩子，逻辑全在定制侧。

R2 清单已批准，具体文件、行数与登记点以 `design.md` 当前 R2 表为准；i18n 生成物随改动再生成。
当时三个待裁决项按 design 的暂定值执行；后续 `S00QQ005` 与展示范围已裁决，目前仅 `INVALID_MODEL`
是否由 404 改 400 仍待裁决。

**2026-12-09 当前状态**：实现、2 个 blocker 修复与直接相关验证已完成；`verification.md` 已补齐，
`self-review.md` 已记录两轮评审并由责任人于 2026-12-09 签认。复验：相关定制套件 148 passed、
上游回归 224 passed，Ruff / Format / Ty 三平台 / 定制登记对账通过。剩余 4 个 minor 见自审记录。

**2026-12-09 请求头增补**：已在现有模型 HTTP interception request hook 中统一追加
`X-CSAS-Channel` / `X-CSAS-Client-Version` / `X-CSAS-OS` / `X-CSAS-Arch`；覆盖 policy 处理后最终请求，
失败不破坏模型调用。相关拦截套件 164 passed，独立复审 0 blocker。

**2026-12-10 重试规则增补（最终复审通过）**：责任人确认 `S00R` 系列不重试，
其他 `S00…` 码均重试；`S00QB007` 由服务端移除。D8/D9 与 T19–T22 已实施，权威 UP/QB999 码表缺口
已补齐，相关套件 267 passed。`event_handlers.py` 已按实际快照修正为 `+46/−13`，排队拒绝判定纳入 R2
描述；责任人已于确认意见⑦追认，`verifier` 最终增量复审 0 blocker。

## 待办

- [x] `requirements.md`（需求 + 裁决 + 验收）
- [x] `design.md`（2026-12-10 已签认，确认意见⑦追认 R2 行数修正）
- [x] `test-plan.md`（覆盖矩阵）
- [x] 实施 D1：定制核心 —— `gateway_status/codes.py` 两层码表 + `carrier.py` 增 `unified_code`
- [x] 实施 D2：`translate.py` 支持 `error_code` / `err_code` / 旧式 `code`（`llm_code` 按裁决视为笔误不兼容）+ 日志带码
- [x] 实施 D3：`outband.py` 读 `x-csas-status-code`（兼容拼写）与契约 A 的 `error.code`
- [x] 实施 D4：新增 `gateway_status/attach.py`（带外 carrier 挂载）+ 上游 `observer.py` 一处导入钩子（R2 新点）
- [x] 实施 D5：展示 —— `display.py` msg + 优先分支（R2 新点）；`event_handlers.py` 去重（R2 新点）
- [x] 实施 D6：ACP —— `failures.py` / `facts.py` / `acp/errors.py`（复用既有标记块）
- [x] 实施 D7：i18n 目录再生成（新增 `error.kind.provider_text`）
- [x] 行为锚定测试（`aixcoding/tests/`，禁 mock 锚点；矩阵见 test-plan）
- [x] 直接相关验证：定制 148 passed、上游 224 passed；ruff / format / ty 三平台 / `gen_customizations --strict` 通过
- [x] `verification.md` 落盘证据（R7）
- [x] `self-review.md` 责任人签认（2026-12-09，2 个 blocker 已修复，4 个 minor 见自审记录）
- [x] CSAS 客户端请求头增补（`llm_call_interception/client_headers.py` + request hook + 行为测试）
- [x] 2026-12-10 重试规则方案更新（确认意见⑦追认 R2 行数修正）
- [x] 实施 D8：`codes.py` 统一重试前缀规则 + `carrier/translate/attach` 传递 `retryable`
- [x] 实施 D9：上游 `classify.py` 读取 carrier 的 `retryable`（R2 新点）
- [x] 补充 T19–T22、ACP 排队 `errorCode`、TUI 排队重试卡与 `ExchangeRecorder.failed` 端到端测试
- [x] 直接相关验证：定制 267 passed、上游 806 passed、分层 223 passed；静态门禁通过
- [x] R2 行数修正重新签认（确认意见⑦）
- [x] `verifier` 最终增量复审（0 blocker）
- [ ] 提交（逐条授权，不推送）

## 挂起事项

- 桌面接口文档由责任人开发完成后另行产出（本批次不做）。
- 若网关日后把非流式 HTTP 统一成 500，需另开增补补"carrier 的 kind 覆盖"钩子（design §C 注记）。
