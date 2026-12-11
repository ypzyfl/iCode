# 需求：CSAS 客户端请求头统一注入

> 活文档：随时更新、不签认（git 留痕）；意图确认由 design 签认承载。

## 背景与问题

网关（CSAS）侧需要按客户端形态（desktop / cli / plugin / web）、版本、操作系统与架构识别每个模型请求的来源，用于渠道度量与治理。模型请求统一经 HTTP 客户工厂发出，此前没有任何客户端身份标识头。

本批次内容自 `llm-status-code` 分支整体摘出、独立成支交付：该分支同时承载网关 8 位状态码适配、重试策略等工作；为与其他任务并行推进，请求头部分单独拉出分支（`feat/llm-csas-client-headers`），分支内只保留请求头相关内容。

## 目标与非目标

- 目标：
  - 每个经统一 HTTP 客户工厂构建且启用 hooks 的客户端发出的模型 HTTP 请求，统一携带四个 CSAS 客户端头：`X-CSAS-Channel` / `X-CSAS-Client-Version` / `X-CSAS-OS` / `X-CSAS-Arch`。
  - 盖章发生在拦截 request hook 的 policy 处理之后：policy 换掉的头以盖章值为准，请求策略不能伪造客户端身份。
  - 盖章失败不破坏模型调用（降级优先，DEVELOPMENT.md §9）。
  - 在无 telemetry 上下文的 CLI 基座上自包含可用（渠道缺省 `cli`）。
- 非目标：
  - 响应侧网关状态码适配（`gateway_status` 的带外归因、8 位码翻译、TUI/ACP 展示、重试规则）——留在 `llm-status-code` 主线分支，本分支不携带。
  - 桌面/IDE 版本上报（版本口径固定为引擎 `chrys.__version__`，见 design 契约）。
  - 拦截框架与请求策略语义的任何变更（本批次只消费既有 request hook 时序）。

## 用户场景

1. CLI 会话发起对话：所有模型请求带 `X-CSAS-Channel: cli`、引擎版本与本机 OS/Arch。
2. desktop 集成（telemetry 上下文在场的构建）：渠道取 desktop 会话渠道（desktop/cli/plugin/web），非法或已关闭渠道回退 `cli`。
3. 模型配置测试按钮等非会话探测请求：同样经工厂盖章，渠道口径一致（`enable_hooks=False` 的探测路径除外，见 design 假设①）。

## 验收标准

- [ ] A1 每个经工厂构建且启用 hooks 的客户端发出的模型请求携带四个 `X-CSAS-*` 头，值满足契约（渠道 allowlist、OS/Arch 映射、引擎版本）。
- [ ] A2 请求中已有的同名头（任意大小写/重复）被盖章值替换，其他头保留；盖章在 policy 重写之后执行，policy 伪造的同名头被覆盖。
- [ ] A3 盖章元数据构建抛错时请求原样发出：不新增头、不破坏调用、`aixcoding.detail` 卷留 debug 日志。
- [ ] A4 无 telemetry 上下文时渠道回退 `cli`；desktop 提示上下文在场且未关闭时渠道取其渠道类型；上下文已关闭或缺省时取 `detect_channel()` 的结果；渠道类型不在 allowlist 时回退 `cli`。
- [ ] A5 `enable_hooks=False` 的客户端（模型发现探测路径）不带自定义钩子、不被盖章。
- [ ] A6 测试套件零 skip/xfail 豁免标记：telemetry 路径经 import 缝隙注入 stub 确定性覆盖，任何树上全绿。
- [ ] A7 分支内容仅含请求头相关改动（源分支其余工作——状态码/重试/队列/skills 等——不出现在本分支）。

## 开放问题

- telemetry context 所在分支合入主线后，`current_channel()` 按契约自动接通真实渠道（模块面异常也已降级到 `cli`，不会丢头）；合入时在 verification.md 追加真机记录，并顺带核对真实模块面与本批 stub 假设一致。
