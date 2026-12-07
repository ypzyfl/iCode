# ADR-llm-status-code-adaptation--gateway-status-wire-contract：网关统一状态码的 ACP 透出契约与承载决策

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-11-30
- 确认意见：（可选；审阅中形成的判断、附加条件或保留）

> 本文为决策时点快照；现行规则以 `DEVELOPMENT.md §3（R1/R2）` 为准。

## 背景

C 端 LLM 代理网关定义了统一状态码规范（数值码 200/202/403/408/418/422/429/499/502 等 +  
字符串 errCode 家族），B 端 TUI（iCode）作为其 OpenAI 兼容客户端需把失败的结构化信息经 ACP  
传给桌面端（agent_studio_new）。桌面端已实现 §3.0 wire contract 的读取逻辑  
（`acpRequestErrorDetails`）：从错误 `data` 顶层读 `httpStatus`（int 100–599）、`providerCode`  
（白名单 `^[A-Za-z0-9._:-]{1,64}$`）、`requestId`（≤128）并映射到其错误码体系。责任人裁决  
（2026-11-30）：**桌面端代码完全不改**；带内流式错误（网关 2xx + error 帧）的数值统一码  
现状到不了桌面（`FailureFacts.status_code` 对带内场景恒为 None）。

## 决策

1. **字段名冻结为桌面 §3.0 契约词汇**：ACP 失败响应 `data` 新增/填充三个字段——  
   `httpStatus`（数值统一状态码）、`providerCode`（网关字符串 errCode）、`requestId`  
   （网关 traceId，有则传）。字段名不是 iCode 自造词汇，而是复用桌面端既有读取逻辑的字段名；  
   一经桌面团队按此对接即对外冻结，变更须新 ADR 并经桌面团队确认。
2. **数值统一码复用 `FailureFacts.status_code` 承载**（不新增第四个数值字段）：`status_code`  
   语义扩展为"模型服务应答的 HTTP 状态，或带内场景下网关声明的统一状态码"——统一码本身是  
   HTTP 语义数值（418/499 为 HTTP 风格自定义码），与既有语义不冲突；`err_code`/`trace_id`  
   以可选新字段加入 `FailureFacts`。
3. **网关 errCode → ErrorKind/retryable 映射落定制模块**（`gateway_status/codes.py`），  
   不动上游分类器表（`_IN_BAND_CODE_KINDS` 等）；未知 errCode 按数值码经 `status_kind`  
   归类，向前兼容网关后续新增码。

## 理由

- **决策 1 被否决的备选**：自造字段名（如 `gatewayStatus`/`errCode`）——桌面读取逻辑不认识  
  新字段名，须改桌面代码，与"桌面零改动"硬约束直接冲突，死。仅靠桌面 message sniff  
  （`Error code: 429` 正则）——无法承载字符串 errCode 与 traceId，格式脆弱，死。
- **决策 2 被否决的备选**：`FailureFacts` 新增 `gateway_status` 数值字段与 `status_code` 并存——  
  两个字段表达同一语义（HTTP 风格数值状态），消费方（ACP 层、桌面）需二选一逻辑，徒增歧义；  
  死。改 `Error` 事件加字段——事件类型是更宽的上游接触面且所有构建点（多处）都要跟着改，违反  
  R1 最小接线，死。
- **决策 3 被否决的备选**：errCode 收编进上游 `_IN_BAND_CODE_KINDS`——映射表是网关私有词汇，  
  进上游分类器等于把 B端-特定知识写入升级敏感区（provider.py 逻辑改写，非接线），每次升级高冲突，  
  死。

## 后果

- iCode 侧按 design.md R2 三点实施；`FailureFacts.status_code` docstring 的语义扩展随之固化。
- 桌面端零改动即可接收：`httpStatus` 401/403→auth.required、429→model.rate_limited、  
  402→model.quota_exhausted 现有映射生效；其余统一码落 `prompt.turn_failed` 桶，  
  `providerCode`/`engineMessage`（网关中文文案）透传 `details.acpError`。
- 映射表的演进义务归定制批次（`gateway_status/codes.py`）：网关加码/改语义时更新映射表并补测试，  
  不产生上游 diff。
- 交接文档 `batches/llm-status-code-adaptation/desktop-integration.md` 是桌面团队的唯一对接依据，  
  其字段表与本文决策 1 一致；文档更新（非决策变更）不需重签本文。
