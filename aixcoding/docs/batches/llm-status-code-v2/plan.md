# 任务清单：网关 8 位状态码（`S00…`）与失败文案展示适配（v2 批次）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**2026-12-08：design 已签认（责任人 李海潮，确认日期 2026-12-08），开始实施**——分支
`feat/llm-status-code-v2`（责任人指令创建）。确认意见：上游改动尽量少而集中，或新增定制文件再由上游
导入。据此落地方案：`display.py` **不导入**任何定制模块（走既有 `ProviderSignal.message`）；
`observer.py` 用一处 `try: from chrys.service.aixcoding.gateway_status import …` 钩子，逻辑全在定制侧。

R2 清单已批准：6 个点（3 处复用既有标记块 + 3 个新点）+ i18n 生成物。三个待裁决项按 design 的暂定值
执行（`S00QQ005` 可重试、`INVALID_MODEL` 不跟随改 400、展示为通用口径）。

**2026-12-09 当前状态**：实现、2 个 blocker 修复与直接相关验证已完成；`verification.md` 已补齐，
`self-review.md` 已记录两轮评审并由责任人于 2026-12-09 签认。复验：相关定制套件 148 passed、
上游回归 224 passed，Ruff / Format / Ty 三平台 / 定制登记对账通过。剩余 4 个 minor 见自审记录。

**2026-12-09 请求头增补**：已在现有模型 HTTP interception request hook 中统一追加
`X-CSAS-Channel` / `X-CSAS-Client-Version` / `X-CSAS-OS` / `X-CSAS-Arch`；覆盖 policy 处理后最终请求，
失败不破坏模型调用。相关拦截套件 164 passed，独立复审 0 blocker。

## 待办

- [x] `requirements.md`（需求 + 裁决 + 验收）
- [x] `design.md`（签认，2026-12-08）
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
- [ ] 提交（逐条授权，不推送）

## 挂起事项

- 桌面接口文档由责任人开发完成后另行产出（本批次不做）。
- 若网关日后把非流式 HTTP 统一成 500，需另开增补补"carrier 的 kind 覆盖"钩子（design §C 注记）。
