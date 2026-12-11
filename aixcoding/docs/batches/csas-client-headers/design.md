# 设计：CSAS 客户端请求头统一注入

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认。校验：uv run python aixcoding/tools/check_docs.py
-->

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-11
- 确认意见：无特殊意见（可选；审阅中形成的判断、附加条件或保留）

## 方案概述

复用既有 HTTP 拦截框架（母批次 `llm-call-interception`）的 request hook，在 policy 处理之后、传输之前统一盖章四个 CSAS 客户端头。业务逻辑全部外置到定制模块 `client_headers.py`，接线仅为 request hook 内一行调用。完整管线：

```
启动期（既有，app/aixcoding/startup/tasks.py）
  └─ gateway_status.install_outband_observer()
       └─ llm_call_interception.set_http_policy(OutbandGatewayObserver())
            └─ installer.install_http_interception()      # 运行时包装上游私有工厂，一次性幂等
                 chrys.service.llm.clients._build_profile_http_client

每次构建客户端（包装后的工厂）
  ├─ enable_hooks=False → 原样返回（模型探测路径，无钩子、不盖章）
  └─ installer._install_client_hooks(client)
       ├─ 已挂载（client marker）或无注册策略 → 跳过
       └─ hooks.build_http_hooks(provider, model)
            event_hooks["request"]  自定义钩子插在 raw_http_log 钩子之前
            event_hooks["response"] 自定义钩子追加在末尾

请求时（request hook，传输前、按序）
  ① await _handle_request(request)      # policy 拦截/重写（既有）
  ② stamp_client_headers(request)       # 本批次：四个 X-CSAS-* 头（policy 后、raw 日志前）
  ③ raw_http_log 钩子记录盖章后的请求（CHRYS_DEBUG_LLM_RAW_HTTP_LOG=1 可见）
```

头契约（`client_headers.client_header_values()`）：

| 头 | 取值 |
|---|---|
| `X-CSAS-Channel` | `current_channel()`：telemetry `desktop_prompt` 上下文在场且未关闭 → 取其渠道类型；缺席或已关闭 → `detect_channel()`；类型不在 allowlist `{desktop, cli, plugin, web}` → 回退 `cli`；导入失败或模块面异常（真实 telemetry 模块形状与假设不符）→ 回退 `cli`（仅渠道头降级，其余三头照发） |
| `X-CSAS-Client-Version` | `chrys.__version__`（引擎版本口径，不用桌面/IDE 版本） |
| `X-CSAS-OS` | `platform.system().lower()` 映射：linux→Linux、darwin→MacOS、windows→Windows；未知名原样小写 |
| `X-CSAS-Arch` | `platform.machine().lower()` 映射：x86_64/amd64→x64、arm64/aarch64→arm64；未知名原样小写 |

写入方式：`httpx.Headers(...)` 规范化后 `request.headers.update(...)`——同名头（任意大小写/重复）替换为单值，其他头保留。失败语义：盖章任何异常吞掉并写 `aixcoding.detail` 卷 debug 日志，请求原样发出（宁缺毋错）。

## 备选方案对比

| 方案 | 优点 | 缺点 | 升级冲突面（R1） | 结论 |
|---|---|---|---|---|
| A. 既有拦截 request hook 内追加盖章 | 零上游接触；复用既有时序（policy 后、传输前）；一处接线覆盖全部模型请求 | 盖章随拦截钩子生效——仅在有注册策略时挂钩子（本树生产由 gateway_status 启动期注册承载） | 0（改动全在定制包内） | **选定** |
| B. 各 wire client（chat_completions / responses / anthropic…）分别注入 | 不依赖拦截机制 | 接触点分散多处，遗漏一处即漏盖章；升级冲突面大 | 高（多文件×多行） | 否决 |
| C. 上游 `clients.py` 工厂内直接加头 | 实现直接 | 上游源码改动，R2+R3 报批，每次升级必冲突 | 最高 | 否决（R1 非侵入不成立） |

R1 自查：业务逻辑全部外置定制模块（`client_headers.py`）；接线点复用既有 request hook 单点追加一行，能一处不两处。

## 对上游隐式行为的假设

1. 上游 `chrys.service.llm.clients._build_profile_http_client(enable_hooks=…)`：`enable_hooks=False` 语义为"完全无钩子"（模型探测未完成配置的路径）→ 我方盖章钩子随同一开关跳过 → 假设失效表现：探测请求被盖章（raw http log 可观测）。
2. httpx `event_hooks` 的 request hook 在请求头定型后、传输前按序执行 → 盖章值随最终请求发出且覆盖 policy 重写 → 失效表现：头缺失/时序错乱（`test_request_headers_are_stamped_after_policy_replacement` 行为锚定）。
3. httpx `Headers.update` 按规范化名大小写不敏感替换同名头、保留其他头 → 契约"替换不追加" → 失效表现：同名头重复（`get_list` 长度 > 1，行为锚定）。
4. `chrys.__version__` 是引擎版本唯一口径 → 失效表现：版本头与发布物不符。
5. 拦截框架"晚注册边界"（母批次已留档）：钩子在建 client 时挂载，注册前已建的 client 不被追溯盖章 → 失效表现：早期请求漏盖（生产注册在启动期，窗口极小）。

## 定制点登记预告

不适用：本批零上游 marker——改动全部位于既有定制包 `src/chrys/service/aixcoding/llm_call_interception/`（`client_headers.py` 新增、`hooks.py` 追加一行调用）与定制测试 `aixcoding/tests/llm_call_interception/test_client_headers.py`，点级登记无对象（口径同母批次 llm-call-interception）；私有工厂 anchor 与行为锚定由母批次 ADR/假设与本批 test-plan 承载。

## 风险与最坏情况

- **渠道误标**：telemetry 缺省 `cli`；desktop 构建上 prompt 异常回退 `cli` → 网关度量口径偏差，不影响功能。回滚：摘除 `stamp_client_headers(request)` 调用行与模块即完全回滚，无配置/数据/上游迁移。
- **头契约与网关期望不符**（拼写/大小写/取值）→ 网关忽略或拒绝；契约已沉淀为 ADR（本目录 design ADR 判定），联调以 verification 真机记录为准。
- **摘取分支合入顺序**：本分支先合则 `llm-status-code` 主线后续 rebase 时请求头文件需以本分支为准手工合流——双 AI 自审后本分支含两处**有意分叉**（测试零豁免改造；渠道探测异常面收敛为契约降级），冲突非空但语义单向；后合则同理以本分支为准。摘取当时的逐字节一致性证据见 verification.md 首节。
- **测试进程污染**：`build_http_hooks` 经 `set_http_policy` 注册即包装全局工厂——沿用母批次既有的 autouse 恢复夹具口径；本批测试不新增全局注册路径（policy 设置的既有夹具不在本批文件内）。

## ADR 判定

1. 有被认真考虑但否决的备选——是（B/C），属实现落点选择，随上表留档，不出 ADR；
2. 撤销代价高——**是**：四个头的名称、取值口径与渠道 allowlist 是**对外契约**（网关侧按头解析），下发后难以更改 → 出 ADR；
3. 约束未来工作模式——是：后续新增渠道必须按 allowlist 扩展并同步网关 → 同一 ADR 承载；
4. 依赖上游非公开接口——是（私有工厂），由母批次 ADR/假设承载，本批假设节引用不重复登记。

→ 出 `ADR-csas-client-headers--wire-header-contract`（全局池 `standards/adr/`）：头契约的决策时点快照。
