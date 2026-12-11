# ADR-csas-client-headers--wire-header-contract：模型请求统一携带 CSAS 客户端身份头

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认；被取代时由新 ADR 回指，本文状态行改为：被取代（被 ADR-<batch-slug>--<decision-slug> 取代）——括号内即后继 ID（check_docs 按此格式校验）。
校验：uv run python aixcoding/tools/check_docs.py
-->

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-11
- 确认意见：无特殊意见（可选；审阅中形成的判断、附加条件或保留）

> 本文为决策时点快照；现行规则以 `DEVELOPMENT.md`（R1/R9/§9）为准（技术契约决策，无单一规范条款对应）。

## 背景

CSAS 网关需要按客户端形态区分模型请求来源（渠道度量与治理），要求客户端在每个模型 HTTP 请求上自带身份标识。决策时点（2026-12-09，原 `llm-status-code` 工作分支）：拦截框架（llm-call-interception 批次）已就绪，存在统一 HTTP 客户工厂这一单一收口点；telemetry 上下文（desktop 渠道状态）尚在另一分支，CLI 基座需自包含可用。

## 决策

每个经统一工厂构建且启用 hooks 的模型 HTTP 请求统一携带四个头，契约如下（写定不改，扩展须新 ADR 取代）：

| 头 | 值 |
|---|---|
| `X-CSAS-Channel` | 渠道类型，allowlist `{desktop, cli, plugin, web}`；判定顺序：telemetry `desktop_prompt` 上下文（在场且未关闭）→ `detect_channel()` → allowlist 校验 → 回退 `cli`；telemetry 缺失或模块面异常（真实模块形状与假设不符）→ `cli`（仅渠道头降级，其余三头照发） |
| `X-CSAS-Client-Version` | 引擎版本 `chrys.__version__`（不用桌面/IDE 版本） |
| `X-CSAS-OS` | `linux→Linux`、`darwin→MacOS`、`windows→Windows`；未知系统名原样小写 |
| `X-CSAS-Arch` | `x86_64/amd64→x64`、`arm64/aarch64→arm64`；未知架构名原样小写 |

盖章时点固定为拦截 request hook 内、policy 处理之后（策略不能伪造客户端身份，policy 重写的同名头被盖章覆盖）；写入为 httpx 规范化替换（同名头单值化，其他头保留）；盖章失败吞掉并写 `aixcoding.detail` 卷 debug 日志，请求原样发出。

## 理由

- 单一收口点（工厂钩子）一处接线覆盖全部模型请求，零上游接触（R1）；各 wire client 分散注入遗漏面大、上游工厂内直改升级必冲突，均否决（对比表见批次 design）。
- 版本口径取引擎版本：CLI 与 desktop 共用一套口径，避免双版本语义；桌面/IDE 版本如需上报另立头（届出新 ADR）。
- 失败不阻断（§9 降级优先）：身份头是度量数据，宁缺毋错，不得影响模型调用可用性。

## 后果

- 网关侧按上表解析；头名、取值映射与 allowlist 一经下发即为对外契约，变更须新 ADR 取代并同步网关。
- 后续新增渠道类型：扩 allowlist（`_CHANNELS`）+ 网关同步，判定顺序不变。
- 盖章随拦截钩子生效（仅在有注册策略时挂钩子；本树生产由 gateway_status 启动期注册承载）——拦截框架退场时本契约的接线随之迁移，届时按升级流程裁决。
