# LLM 请求链路统一错误码说明（错误码 ↔ 错误信息一一对应）

本文档定义 LLM 请求链路的**统一错误码**（多级编码，错误码与错误信息一一对应）
与**数值状态码**（沿用既有的 status / llm_status / response_status 落库分类）。

错误码依据 `com.bocsoft.csas.extension.llm.config.LlmTelemetryConstants` 中的错误场景拆分而来，
取代原「一个 errCode 对应多条文案」的一对多定义方式。

> 核心原则：
>
> 1. 错误码由四个级别拼接而成（无分隔符），见「一、错误码编码规则」；
> 2. **错误码与错误信息一一对应**：每个错误码只有一条错误信息（动态模板视为模板级一一对应），
>    不再出现一个错误码携带多条不同文案；
> 3. **数值状态码沿用原统一方案（一对多）**：一个数值 code 可对应多条 `S00…` 错误码与文案，
>    `S00…` 错误码与错误信息保持一一对应；
> 4. 数值段位沿用原约定：**2xx 成功**，**4xx 本服务（网关自身）失败**，**5xx 上游（模型 / nginx）错误与全局兜底**；
> 5. **`999` 一定是通用报错**：任一分业务域末三位 `999` 的编码（如 `S00UM999` / `S00UN999`）专门用于兜底，凡无法归入具体错误码的场景统一归入对应分类的 `999` 码。

---

## 一、错误码编码规则

### 1.1 四级结构

| 级别 | 内容 | 说明 | 示例 |
| --- | --- | --- | --- |
| 一级 | `S` | 固定一级标识 | `S` |
| 二级 | `00` | 固定二级（服务 / 模块标识，为 00） | `00` |
| 三级 | `XX` | 两位大写字母；首字母标识业务域（见 1.2），次字母标识域内子类 | `QA` |
| 四级 | `NNN` | 三位数字；网关自身错误与 U 域 `UP` 为固定序号（001 起），UM / UN 透传类为动态拼接；末三位 `999` 为通用兜底（见 1.4） | `001` |

完整示例：

| 错误码 | 拆解 |
| --- | --- |
| `S00QA001` | `S` + `00` + `QA` + `001`（网关业务校验：model 不能为空，数值 422） |
| `S00UM100` | `S` + `00` + `UM` + `100`（模型透传报错，末三位取模型原始错误码） |
| `S00UN504` | `S` + `00` + `UN` + `504`（模型前 nginx 报错，末三位取网关 HTTP 状态码） |
| `S00UP001` | `S` + `00` + `UP` + `001`（模型调用异常：非流式请求超时，固定码） |
| `S00UM999` | `S` + `00` + `UM` + `999`（模型透传通用兜底：未返回错误码 / 响应无法解析） |

### 1.2 三级首字母分类（业务域）

| 首字母 | 业务域 | 说明 |
| --- | --- | --- |
| `A`、`B` | 保留 | 预留 |
| `C` ~ `F` | 桌面端 | 客户端（IDE 等）错误 |
| `G` | 网页端 | 网页端错误 |
| `H` | 插件端 | 插件端错误 |
| `I` ~ `K` | 端侧保留 | 端侧预留 |
| `L` | iCode | iCode 错误 |
| `M` | 默认引擎（pi）侧 | 默认引擎（pi）引擎侧错误 |
| `N` ~ `P` | 引擎侧保留 | 引擎侧预留 |
| `Q` ~ `T` | 网关 | 网关服务自身错误（当前服务采用） |
| `R` | 端侧-通用校验问题 | 端侧-通用校验问题 |
| `U` ~ `X` | 网上上游 | 上游（模型 / 模型前 nginx）错误 |
| `Y`、`Z` | 保留 | 预留 |

### 1.3 本服务（网关服务）使用的三级编码

当前服务为**网关服务**，三级编码使用两个业务域：

- **网关域 `Q`**：网关自身错误，域内子类从以下起始字母递推：
  - `QB` —— 网关业务通用【系统级别】错误（网关自身：SSE 连接超时、客户端断连 / 停止、取消失败、兜底、限流；模型调用异常见 `UP`）；
  - `QQ` —— 网关业务【排队】相关错误。
- **网关域 `R`**：端侧-通用校验问题：

  - `RA` —— 网关业务通用【业务校验】错误【流创建前】；
  - `RP` —— 网关业务【权限校验】错误【流创建前】；
- **上游域 `U`**：面向模型与模型前 nginx 的错误：
  - `UM` —— 模型透传报错（模型返回可解析错误码时使用，动态拼接在 `UM` 后面，透传型）；
  - `UN` —— 模型前 nginx 报错（模型 web 网关拦截产生的错误页，透传型）；
  - `UP` —— 模型调用异常（网关调用模型过程中的系统异常：超时 / 失败 / 流式返回超时；模型未返回可透传错误码，固定码）。

> 桌面端（`C`~`F`）、网页端（`G`）、插件端（`H`）、iCode（`L`）、默认引擎（pi）侧（`M`）
> 等非网关业务域错误由各自侧定义；保留域（`A`/`B`/`Y`/`Z` 及未分配字母）不在本服务定义。

### 1.4 四级（末级）数字规则

- **固定序号（ `QB` / `RA`/ `RP` / `QQ` / `UP`）**：从 `001` 起顺序分配，每个错误码对应**唯一一条**
  错误信息（一一对应），不再出现一个错误码多条文案；`UP` 为 U 域内固定序号（模型调用异常，见 3.5）。
- **动态拼接（`UM` / `UN`，透传类）**：
  - `UM`：`S00UM` + 模型原始错误码（优先取 `error.code` / `error_code`）；模型未返回错误码时
    取上游 HTTP 状态码；仍缺失时以 `999` 兜底；
  - `UN`：`S00UN` + 模型前 nginx / 网关 HTTP 状态码（如 `502` / `504`，天然三位）；无法获取
    状态码时以 `999` 兜底。
- **`999` 通用兜底**：任一分类末三位为 `999` 的编码（如 `S00UM999` / `S00UN999`）一定是
  **通用报错**，专门用于兜底；凡上游未返回错误码、响应无法解析（非 JSON 且非 nginx HTML）、
  场景无法识别等，统一归入对应分类的 `999` 码。
- **一一对应原则**：网关自身错误（`QA`/`QB`/`RP`/`QQ`）固定码与固定文案一一对应；
  透传类（`UM`/`UN`）每个上游错误事件（上游错误码 + 原始信息）生成唯一的 `S00UM…` / `S00UN…`
  及对应文案，天然一一对应。
- **数值状态（一对多）**：数值状态码沿用原统一方案（2xx 成功、4xx 本服务失败、5xx 上游与兜底），
  一个数值可对应多条 `S00…` 错误码；`S00…` 错误码与错误信息保持一一对应（见第二章）。

---

## 二、数值状态码（落库保留）

错误码用于 `errCode` / `errorCode` 字段；**数值状态码继续沿用原统一方案**，用于四张表
`status` / `llm_status` / `response_status` 落库分类：**一个数值 code 可对应多条 `S00…` 错误码
（一对多）**，`S00…` 错误码与错误信息保持一一对应；
数值段位沿用原约定：**2xx 成功、4xx 本服务（网关自身）失败、5xx 上游（模型 / nginx）错误与全局兜底**。

### 2.1 落库字段

以下字段在落库时**必须使用同一套数值状态码**，同一请求场景在各表中数值完全一致，
可直接通过 `status` 一列查询：

| 字段 | 表 |
| --- | --- |
| `status` | `api_usage_extras` |
| `llm_status` | `telemetry_event_logs` |
| `response_status` | `llm_proxy_raw_call_logs` |
| `status` | `api_usages` |

### 2.2 数值状态码一览（沿用原统一方案，一对多）

| 分段 | 数值范围 | 归属 | 说明 |
| --- | --- | --- | --- |
| 2xx | 200 / 201 / 202 | 成功 | 正常 / 已展示（预留）/ 已采纳；无错误码与文案（见 3.8） |
| 4xx | 400 / 403 / 408 / 409 / 418 / 422 / 429 / 499 | 本服务（网关自身）失败；408 亦承载上游超时类（UP / UN） | 沿用原固定状态码，一个数值可对应多条 `S00…` 错误码 |
| 5xx | 500 / 502 | 上游 / 兜底 | 502 上游错误（UP / UM / UN）；500 全局兜底与 /cancel 取消失败 |

> 数值 code 与 `S00…` 错误码为**一对多**关系：同一数值可对应多条错误码与文案，
> `S00…` 错误码与错误信息保持一一对应（对照见下方表与第三章 Codebook）。

**数值状态码 ↔ `S00…` 错误码对照（一对多）**：

| 数值 code | 常量（原方案） | 含义 | 对应 `S00…` 错误码（一对多） |
| --- | --- | --- | --- |
| 200 | `STATUS_NORMAL` | 正常完成 | —（成功，无错误码） |
| 201 | `STATUS_SHOWN` | 已展示（预留，暂未启用） | — |
| 202 | `STATUS_ACCEPTED` | 代码补全空输出，视作采纳 | — |
| 400 | `STATUS_TOO_LONG`（预留语义） | 配置 / 参数类错误：队列侧 model 未配置、/cancel 参数校验 | `S00QA004` / `S00QQ008` |
| 403 | `STATUS_FORBIDDEN` | 权限 / 时段 / 黑名单拒绝 | `S00RP001` ~ `S00RP005` |
| 404 | —（沿用 HTTP 语义） | /cancel 未找到排队请求 | `S00QQ007` |
| 408 | `STATUS_TIMEOUT` | 超时类：模型调用超时、SSE 超时、排队等待超时、网关超时 HTML | `S00UP001` / `S00UP003` / `S00UP006` / `S00QB005` / `S00QB010` / `S00QQ002` / `S00UN…`（网关超时） |
| 409 | —（沿用 HTTP 语义） | 排队重复 / 排队被取消 / 已在执行 | `S00QQ003` / `S00QQ004` / `S00QQ006` |
| 418 | `CLIENT_STOP` | 用户主动停止（历史沿用码） | `S00QB007` |
| 422 | `STATUS_VALIDATION_ERROR` | 参数校验失败：model 为空、模型配置未找到 / 重复 | `S00QA001` / `S00QA002` / `S00QA003` |
| 429 | `STATUS_RATE_LIMITED` | 限流拒绝 / 队列已满 | `S00QB012` / `S00QB013` / `S00QQ001` |
| 499 | `NETWORK_ERROR` | 客户端网络异常断开（历史沿用码） | `S00QB008` |
| 500 | —（沿用 HTTP 语义） | 全局兜底（BusinessException）/ /cancel 取消失败 | `S00QB011` / `S00QB009` |
| 502 | `STATUS_UPSTREAM_ERROR` | 上游错误：非 2xx、网关错误 HTML、模型调用失败、流式失败、模型透传 | `S00UP002` / `S00UP004` / `S00UM…` / `S00UN…`（网关错误） |

**上游侧（UP / UM / UN）**：`UP` 模型调用异常沿用原数值（超时 **408** / 失败 **502**）；`UM…`
模型透传报错统一取 **502**；`UN…` 模型前 nginx 网关错误按网关错误 **502** / 网关超时 **408**
判定（原 `STREAM_GATEWAY_TIMEOUT`=408 / `STREAM_DATA_ERROR`=502 语义，见 3.5 / 3.6 / 3.7）。

> 说明：
>
> 1. 数值状态码与 `S00…` 错误码为**一对多**关系：同一数值可对应多条错误码与文案，
>    `S00…` 错误码与错误信息保持一一对应（见第三章）；
> 2. 4xx / 5xx 数值与 HTTP 标准状态码区间重叠，**含义以本文档为准**；
>    客户端优先按 `S00…` 错误码与文案分支，数值 code 用于落库查询与响应状态；
> 3. 非流式响应中数值 code 与原统一方案一致；SSE 流式保持 HTTP 200，数值 code 写在帧内 `error.code`。

---

## 三、错误码 ↔ 错误信息对照表（Codebook · 唯一权威）

本节为错误码与错误信息的**唯一对应关系**。动态模板标记「动态：…」，调用方按模板渲染；
固定码文案不得改动；各表「旧 errCode / 常量」列保留原常量名，便于对照查询。

### 3.1 QB —— 网关业务通用【系统级别】错误（网关自身问题）

> 模型调用异常（原 `S00QB001`~`S00QB004` / `S00QB006`）已迁至 3.5 `UP`（U 域 · 模型调用异常），
> 原编号随迁（`S00UP001`~`S00UP004` / `S00UP006`）。

| 错误码 | 数值状态 | 错误信息（一一对应） | 覆盖场景 | 旧 errCode / 常量 |
| --- | --- | --- | --- | --- |
| `S00QB005` | 408 | `网关流式连接客户端超时。请稍后重试。` | SseEmitter 空闲超时（onTimeout） | `EMITTER_TIMEOUT` |
| `S00QB007` | 418 | `客户端主动停止。` | 用户主动停止（broken pipe，沿用历史码 418 用户中断） | `CLIENT_STOP` |
| `S00QB008` | 499 | `客户端网络异常断开。请稍后重试。` | 网络异常断开与无法识别断连兜底（reset / forcibly closed / unreachable / no route to host，沿用历史码 499） | `NETWORK_ERROR` |
| `S00QB009` | 500 | `取消排队失败。` | /cancel 接口内部失败 | `CANCEL_FAILED` |
|             |          |                                        |                                                              |                               |
| `S00QB999` | 500 | `未知错误。`【兜底】 | 全局兜底 BusinessException（不落库；响应 code 取 retcode，默认 500，原始 `<msg>` 放入 detail 排障字段） | `MSG_BIZ_EXCEPTION_PREFIX` |
| `S00QB012` | 429 | `请求过于频繁。请稍后再试。` | 限流模块 QPS 拒绝 | `RlLimitRejectResponseWriter` |
| `S00QB013` | 429 | `请求过于频繁。请稍后再试。` | 限流模块 RPM 拒绝 | `RlLimitRejectResponseWriter` |
| `S00QB014`+ | — | （预留） | | |

### 3.2 RA —— 网关业务通用【业务校验】【端侧问题】

| 错误码      | 数值状态 | 错误信息（一一对应）                       | 覆盖场景                                                | 旧 errCode / 常量 |
| ----------- | -------- | ------------------------------------------ | ------------------------------------------------------- | ----------------- |
| `S00RA001`  | 422      | `model 不能为空`                           | 入口 model 为空（v1/v2/v3 拦截）；prepareExecution 防御 | `INVALID_REQUEST` |
| `S00RA002`  | 422      | 动态：`未找到生效模型配置: <modelKey>`     | 未找到生效模型配置（流式落库）                          | —（原 code=null） |
| `S00RA003`  | 422      | 动态：`存在重复生效的模型配置: <modelKey>` | 存在重复生效的模型配置（流式落库）                      | —（原 code=null） |
| `S00RA004`  | 400      | `模型未配置或不存在`                       | 队列侧 model 配置校验                                   | `INVALID_MODEL`   |
| `S00RA005`+ | —        | （预留）                                   |                                                         |                   |

### 3.3 RP —— 网关业务【权限校验】【端侧问题】

| 错误码 | 数值状态 | 错误信息（一一对应） | 覆盖场景 | 旧 errCode / 常量 |
| --- | --- | --- | --- | --- |
| `S00RP001` | 403 | `您没有该模型的访问权限。` | 无模型访问权限 | `MODEL_PERMISSION_DENIED` |
| `S00RP002` | 403 | `您没有该路径的访问权限。` | 无路径访问权限 | `URL_PERMISSION_DENIED` |
| `S00RP003` | 403 | `该模型当前时段不可用。` | 不在模型可用时段 | `MODEL_TIME_WINDOW_VIOLATION` |
| `S00RP004` | 403 | `当前请求被拒绝。` | 黑名单命中（限流模块，type = `blacklist_rejected`） | `BLACKLIST_REJECT` |
| `S00RP005` | 403 | `用户未开通API访问权限。` | token 未开通 API 访问权限 | `API_ACCESS_DENIED` |
| `S00RP006`+ | — | （预留） | | |

### 3.4 QQ —— 网关业务【排队】相关错误

| 错误码 | 数值状态 | 错误信息（一一对应） | 覆盖场景 | 旧 errCode / 常量 |
| --- | --- | --- | --- | --- |
| `S00QQ001` | 429 | `模型排队已满。请稍后再试。` | 队列已满 | `QUEUE_FULL` |
| `S00QQ002` | 408 | `排队等待超时。请稍后再试。` | 排队等待超时 | `QUEUE_TIMEOUT` |
| `S00QQ003` | 409 | `排队请求重复。` | 相同 request_id 重复 | `QUEUE_DUPLICATE` |
| `S00QQ004` | 409 | `排队请求已取消。` | 排队被取消 | `QUEUE_CANCELLED` |
| `S00QQ005` | —（未归码） | `排队后调用模型失败。` | 排队后续作失败（流式） | `QUEUE_CONTINUATION_ERROR` |
| `S00QQ006` | 409 | `模型请求已开始执行，无法取消。` | /cancel：请求已在执行 | `REQUEST_ALREADY_RUNNING` |
| `S00QQ007` | 404 | `未找到可取消的排队请求。` | /cancel：未找到排队请求 | `REQUEST_NOT_FOUND` |
| `S00QQ008` | 400 | `参数校验未通过。请检查参数配置。` | /cancel：参数校验（原文案「model 和 request_id 不能为空」已收敛） | `INVALID_REQUEST`（与 QA001 拆分） |
| `S00QQ009`+ | — | （预留） | | |

### 3.5 UP —— 模型调用异常（固定码）

`UP` 为 U 域内固定序号子类：网关调用模型过程中的系统异常（超时 / 失败 / 流式返回超时），
模型未返回可透传错误码，故用固定码承载；模型返回结构化错误码时走 `UM`（见 3.6），
nginx HTML 错误页走 `UN`（见 3.7）。

| 错误码 | 数值状态 | 错误信息（一一对应） | 覆盖场景 | 旧 errCode / 常量 |
| --- | --- | --- | --- | --- |
| `S00UP001` | 408 | `模型请求超时。请稍后重试。` | 非流式调用异常·超时；流式入口 catch·超时 | `UPSTREAM_TIMEOUT` |
| `S00UP002` | 502 | `模型请求失败。请稍后重试。` | 非流式调用异常·非超时（如上游响应为空）；流式入口 catch·非超时 | `UPSTREAM_ERROR` |
| `S00UP003` | 408 | `模型流式请求超时。请稍后重试。` | 流式上游 onError·超时 | `UPSTREAM_STREAM_TIMEOUT` |
| `S00UP004` | 502 | `模型流式请求失败。请稍后重试。` | 流式上游 onError·失败 | `UPSTREAM_STREAM_ERROR` |

### 3.6 UM —— 模型透传报错（动态）

编码规则：`S00UM` + 模型原始错误码（优先 `error.code` / `error_code`）；模型未返回错误码时
取上游 HTTP 状态码；仍缺失时以 `999` 兜底（`S00UM999`，通用兜底）。
数值状态码：按原方案统一为 **502**（上游错误，`STATUS_UPSTREAM_ERROR` 语义）。
错误信息：统一使用**固定文案**，不向客户端透传上游原文；上游原始信息放入响应 `detail` 排障字段。

| 场景 | 错误码（模板） | 数值状态 | 错误信息（一一对应） | 旧 errCode / 常量 |
| --- | --- | --- | --- | --- |
| 非流式：上游非 2xx（无 HTML 错误页） | `S00UM<上游错误码/HTTP码>` | 502 | `模型请求失败。请稍后重试。` | `UPSTREAM_NON_2XX` |
| 流内通用错误 `{"error":{...,"message":...}}` | `S00UM<error.code>` | 502 | `模型流式返回错误。请稍后重试。` | `STREAM_DATA_ERROR` |
| 流内 TMTP 错误（msg / errMsg 格式） | `S00UM<上游错误码>`（缺失 `S00UM999`） | 502 | `模型流式返回错误。请稍后重试。` | `STREAM_DATA_ERROR` |
| 流内 `error_code` / `error_msg` 格式 | `S00UM999S00UM<error_code>` | 502 | `模型流式返回错误。请稍后重试。` | `STREAM_DATA_ERROR` |
| 流内非 JSON 文本（非 nginx HTML，无法解析） | `S00UM999`（通用兜底） | 502 | `模型流式返回错误。请稍后重试。` | `STREAM_DATA_ERROR` |

### 3.7 UN —— 模型前 nginx 报错（动态）

编码规则：`S00UN` + 模型前 nginx / 网关 HTTP 状态码（天然三位，如 `502` / `504`）；无法获取
状态码时以 `999` 兜底（`S00UN999`，通用兜底）。
数值状态码：按原方案判定——网关错误 **502**（`STATUS_UPSTREAM_ERROR`），网关超时 **408**（`STATUS_TIMEOUT`）。
错误信息：统一使用**固定文案**，不向客户端透传 nginx 原文；上游原始信息放入 `detail` 排障字段。

| 场景 | 错误码（模板） | 数值状态 | 错误信息（一一对应） | 旧 errCode / 常量 |
| --- | --- | --- | --- | --- |
| 非流式：上游网关错误 HTML（非超时） | `S00UN<502 等>` | 502 | `模型侧网关错误。` | `UPSTREAM_GATEWAY_ERROR` |
| 非流式：上游网关超时 HTML | `S00UN<504 等>` | 408 | `模型侧网关超时。请稍后重试。` | `UPSTREAM_GATEWAY_TIMEOUT` |
| 流式：非 JSON 文本为 nginx HTML 错误页（含网关超时标记） | `S00UN<504/502 等>` | 408 / 502 | `模型侧网关错误。` | `STREAM_GATEWAY_TIMEOUT` / `STREAM_DATA_ERROR` |
| 无法获取 nginx 状态码（通用兜底） | `S00UN999` | 502 | `模型侧网关错误。` | — |

> 说明：`UN` 错误码末三位为 nginx 原始 HTTP 状态码（事实值，如 504）；数值状态码按原方案收敛为
> 408（网关超时）/ 502（网关错误），不再透传原始 HTTP 码。

### 3.8 成功状态码（无错误码）

| 数值 | 常量 | 含义 | 错误码 / 文案 |
| --- | --- | --- | --- |
| 200 | `STATUS_NORMAL` | 正常完成（非流式 2xx、流式 2xx） | 无 |
| 201 | `STATUS_SHOWN` | 已展示（预留，暂未启用） | 无 |
| 202 | `STATUS_ACCEPTED` | 代码补全（chatType=3）空输出，视作采纳 | 无 |

---

## 四、场景速查（按请求阶段）

> 仅列「场景 → 错误码 / 数值状态」速查；错误信息唯一对应关系见第三章 Codebook。

### 4.1 SSE 建立前（含非流式请求）的错误

| 场景 | 错误码 | 数值状态 |
| --- | --- | --- |
| model 为空（入口拦截） | `S00QA001` | 422 |
| 未找到生效模型配置 | `S00QA002` | 422 |
| 存在重复生效的模型配置 | `S00QA003` | 422 |
| 无模型访问权限 | `S00RP001` | 403 |
| 无路径访问权限 | `S00RP002` | 403 |
| 不在模型可用时段内 | `S00RP003` | 403 |
| 黑名单命中 | `S00RP004` | 403 |
| token 未开通 API 访问权限 | `S00RP005` | 403 |
| 上游非 2xx（无 HTML 错误页） | `S00UM<上游错误码>` | 502 |
| 上游非 2xx 且未返回错误码 / 无法解析（兜底） | `S00UM999` | 502 |
| 上游网关错误 HTML（非超时） | `S00UN<HTTP码>` | 502 |
| 上游网关超时 HTML | `S00UN<HTTP码>` | 408 |
| 模型调用异常·超时 | `S00UP001` | 408 |
| 模型调用异常·非超时 | `S00UP002` | 502 |
| 非流式 2xx 成功 | — | 200 |

### 4.2 SSE 流式过程中的错误

| 场景 | 错误码 | 数值状态 |
| --- | --- | --- |
| 流内模型错误（error / TMTP / error_code 格式） | `S00UM<上游错误码>`（缺失 `S00UM999`） | 502 |
| 流内非 JSON 文本（非 nginx HTML，无法解析） | `S00UM999` | 502 |
| 流内 nginx HTML 错误页（含网关超时标记） | `S00UN<HTTP码>` | 408 / 502 |
| 无法识别 nginx 状态码（兜底） | `S00UN999` | 502 |
| 模型流式请求超时 | `S00UP003` | 408 |
| 模型流式请求失败 | `S00UP004` | 502 |
| SSE 连接超时 | `S00QB005` | 408 |
| 用户主动停止（broken pipe） | `S00QB007` | 418 |
| 客户端网络异常断开 | `S00QB008` | 499 |
| 流式返回超时（断连判定） | `S00UP006` | 408 |
| 流式 2xx 正常完成 | — | 200 |
| 代码补全空输出，视作采纳 | — | 202 |

### 4.3 排队链路（含 /cancel）

| 场景 | 错误码 | 数值状态 |
| --- | --- | --- |
| 队列已满 | `S00QQ001` | 429 |
| 排队等待超时 | `S00QQ002` | 408 |
| 相同 request_id 重复 | `S00QQ003` | 409 |
| 排队被取消 | `S00QQ004` | 409 |
| 排队后续作失败（流式） | `S00QQ005` | —（未归码） |
| 队列侧 model 未配置 | `S00QA004` | 400 |
| /cancel：参数为空 | `S00QQ008` | 400 |
| /cancel：请求已在执行 | `S00QQ006` | 409 |
| /cancel：未找到排队请求 | `S00QQ007` | 404 |
| /cancel：取消失败 | `S00QB009` | 500 |

### 4.4 全局兜底与限流

| 场景 | 错误码 | 数值状态 |
| --- | --- | --- |
| TimeoutException 全局兜底 | `S00QB010` | 408 |
| BusinessException 全局兜底 | `S00QB011` | 500（不落库） |
| 限流 QPS 拒绝 | `S00QB012` | 429 |
| 限流 RPM 拒绝 | `S00QB013` | 429 |

---

## 五、错误响应体示例

> 示例中 `3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c`、`1735300000000` 等为示例值，
> 实际运行时分别为动态生成的 traceId（UUID 去横线）与时间戳；`<modelKey>` 为模型 key 占位。

全链路存在**两种响应体契约**，按返回方区分：

- **契约 A（error 结构）**：字段为 `error.code`（**字符串错误码，新方案为 `S00…`**）/
  `error.message` / `error.traceId`，**用于流式 SSE 帧内部**（排队被拒、流式错误结束帧等）。
- **契约 B（JsonResult 结构）**：字段为 `success=false` / `code`（**数值状态码，唯一**）/ `message` /
  `timestamp` / `result` / `e`，**非流式统一采用（目标契约）**；全局异常兜底与限流 / 黑名单现状即为此结构。

> `S00…` 错误码与数值 `code` 并存：JsonResult 的 `code` 为数值状态码（沿用原统一方案，与落库一致；
> 非流式 HTTP 状态统一 500，`S00…` 错误码经响应头 `x-csas-status-code` 透传），
> `S00…` 错误码同时由服务端内部落库 / 审计（如 `publishRejectedUsageLog` / `raw_call_logs`），
> 如需透传可放入 `e` 字段。

#### 5.1 非流式校验 / 前置校验 / 上游错误（JsonResult 契约 B）

| 字段名      | 短说明                    |
| :---------- | :------------------------ |
| `success`   | 是否成功（false）         |
| `message`   | 错误提示文本              |
| `code`      | 数值状态码（如 422，沿用原统一方案） |
| `timestamp` | 时间戳（毫秒）            |
| `result`    | 数据体（错误时为 null）   |
| `e`         | 错误详情（带堆栈信息）    |

**HTTP/1.1 422**
Content-Type: application/json
**x-csas-status-code: S00QA001**

```json
{
  "success": false,
  "message": "model 不能为空",
  "code": 422,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

前置校验（无模型访问权限 / 时段外）：

**HTTP/1.1 403**
Content-Type: application/json
**x-csas-status-code: S00RP001**

```json
{
  "success": false,
  "message": "您没有该模型的访问权限。",
  "code": 403,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

**HTTP/1.1 403**
Content-Type: application/json
**x-csas-status-code: S00RP003**

```json
{
  "success": false,
  "message": "该模型当前时段不可用。",
  "code": 403,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

非流式模型调用异常（超时 / 非超时）：

**HTTP/1.1 408**
Content-Type: application/json
**x-csas-status-code: S00UP001**

```json
{
  "success": false,
  "message": "模型请求超时。请稍后重试。",
  "code": 408,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

**HTTP/1.1 502**
Content-Type: application/json
**x-csas-status-code: S00UP002**

```json
{
  "success": false,
  "message": "模型请求失败。请稍后重试。",
  "code": 502,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

非流式模型透传报错（上游 HTTP 500，S00UM…；模型返回错误码 1001）：

**HTTP/1.1 502**
Content-Type: application/json
**x-csas-status-code: S00UM1001**

```json
{
  "success": false,
  "message": "模型请求失败。请稍后重试。",
  "code": 502,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

非流式模型前 nginx 报错（S00UN504，数值 408）：

**HTTP/1.1 408**
Content-Type: application/json
**x-csas-status-code: S00UN504**

```json
{
  "success": false,
  "message": "模型侧网关超时。请稍后重试。",
  "code": 408,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

#### 5.2 【兼容老版本排队】非流式排队被拒

**修改后（目标）：契约 B（JsonResult 结构）**

> `error` 对象为兼容老版本保留：`code` 常量与 `message` 沿用旧文案；新文案以顶层 `message`
> 与第三章 Codebook 为准。

**HTTP/1.1 429**
Content-Type: application/json
**x-csas-status-code: S00QQ001**

```json
{
  "success": false,
  "message": "模型排队已满。请稍后再试。",
  "code": 429,
  "timestamp": 1735300000000,
  "result": null,
  "e": null,
  "error": {
      "code": "QUEUE_FULL",
      "message": "模型排队已满，请稍后重试",
      "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
  	}
}
```

**HTTP/1.1 408**
Content-Type: application/json
**x-csas-status-code: S00QQ002**

```json
{
  "success": false,
  "message": "排队等待超时。请稍后再试。",
  "code": 408,
  "timestamp": 1735300000000,
  "result": null,
  "e": null,
  "error": {
      "code": "QUEUE_TIMEOUT",
      "message": "排队等待超时",
      "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
    }
}
```

**HTTP/1.1 409**
Content-Type: application/json
**x-csas-status-code: S00QQ003**

```json
{
  "success": false,
  "message": "排队请求重复。",
  "code": 409,
  "timestamp": 1735300000000,
  "result": null,
  "e": null,
  "error": {
      "code": "QUEUE_DUPLICATE",
      "message": "相同 request_id 的请求正在处理或排队中",
      "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
    }
}
```

**HTTP/1.1 409**
Content-Type: application/json
**x-csas-status-code: S00QQ004**

```json
{
  "success": false,
  "message": "请求排队已取消。",
  "code": 409,
  "timestamp": 1735300000000,
  "result": null,
  "e": null,
  "error": {
      "code": "QUEUE_CANCELLED",
      "message": "请求排队已取消",
      "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
  	}
}
```

排队侧 model 未配置（HTTP 400）：

**HTTP/1.1 400**
Content-Type: application/json
**x-csas-status-code: S00QA004**

```json
{
  "success": false,
  "message": "模型未配置或不存在",
  "code": 400,
  "timestamp": 1735300000000,
  "result": null,
  "e": null,
  "error": {
      "code": "INVALID_MODEL",
      "message": "模型未配置或不存在",
      "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
  	}
}
```

#### 5.3 取消排队接口 `/cancel`

| 场景 | HTTP | `code` | `message` | `err_code` |
| --- | --- | --- | --- | --- |
| 参数为空 | 400 | 400 | `参数校验未通过。请检查参数配置。` | `S00QQ008` |
| 请求已在执行，无法取消 | 409 | 409 | `模型请求已开始执行，无法取消。` | `S00QQ006` |
| 未找到可取消的排队请求 | 404 | 404 | `未找到可取消的排队请求。` | `S00QQ007` |
| 取消失败 | 500 | 500 | `取消排队失败。` | `S00QB009` |

#### 5.4 流式统一错误结束帧（SSE）

SSE 帧说明：代码中 emitter.send(SseEmitter.event().data(" …")) 在内容前显式拼接了一个空格，
wire 上表现为 data: {…}（冒号后首个空格为协议分隔符，其后的空格属于 data 内容）；下方示例按此还原。

流内错误、上游流异常 / 超时、SSE 超时、前置校验、入口 catch 均走同一帧结构
（sendStreamErrorAndComplete，具名事件 event:stream_error），帧体为标准 OpenAI
chat.completion.chunk（choices[0].finish_reason=stop），错误信息统一放 error 对象：

- **code**：数字数值状态码（本服务 4xx / 上游 5xx，唯一，与落库 status 一致）；
- **llm_code**：字符串错误码（S00…），一一对应；
- **message**：面向客户端的中文错误信息（第三章 Codebook 中的错误信息）；
- **detail**：排障用原始信息（上游原文 / 异常细节，动态，缺失为 null；UM / UN 的上游原文仅放入此字段
  便于排障，message 为固定文案）。

**HTTP/1.1 200 OK**
**Content-Type: text/event-stream**

```json
event:stream_error

data: {
  "id": "chatcmpl-3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c",
  "object": "chat.completion.chunk",
  "created": 1735300000,
  "model": "<modelKey>",
  "event": "stream_error",
  "choices": [
    {
      "index": 0,
      "delta": {},
      "finish_reason": "stop"
    }
  ],
  "error": {
    "code": 500（非固定值）,
    "error_code": "S00UM1001",
    "message": "模型流式返回错误。请稍后重试。",
    "detail": "API quota exceeded"
  }
}

data: [DONE]
```

各场景 error 对象取值（对照第四章，全部来自 LlmProxyService）：

| 触发场景                       | error.code（数字）     | **error.llm_code** | error.message                                                | error.detail（排障，动态）     |
| :----------------------------- | :--------------------- | :----------------- | :----------------------------------------------------------- | :----------------------------- |
| 流内模型错误（error.message）  | 上游HTTP码（缺失 500） | S00UM<error.code>  | 模型流式返回错误。请稍后重试。                               | error.message 原文             |
| 流内 TMTP（msg / errMsg）      | 上游HTTP码（缺失 500） | S00UM<上游错误码>（缺失 S00UM000） | 模型流式返回错误。请稍后重试。                    | msg / errMsg 原文              |
| 流内非 JSON 文本（非 nginx HTML） | 500                    | S00UM000           | 模型流式返回错误。请稍后重试。                               | 原文（截断 200 字符）          |
| 流内 nginx 超时 HTML           | 504                    | S00UN504           | 模型侧网关错误。                                             | HTML 解析原文                  |
| 流内 nginx 错误 HTML（非超时） | 502                    | S00UN502           | 模型侧网关错误。                                             | HTML 解析原文                  |
| 模型流式请求失败（onError）    | 413                    | S00UP004           | 模型流式请求失败。请稍后重试。                               | 异常链原文                     |
| 模型流式请求超时（onError）    | 412                    | S00UP003           | 模型流式请求超时。请稍后重试。                               | 异常链原文                     |
| SSE 连接超时（onTimeout）      | 414                    | S00QB005           | 网关流式连接客户端超时。请稍后重试。                         | SseEmitter timeout（英文原文） |
| 前置校验（无模型权限）         | 430                    | S00RP001           | 您没有该模型的访问权限。                                     | 同 message                     |
| 前置校验（时段外）             | 432                    | S00RP003           | 该模型当前时段不可用。                                       | 同 message                     |
| 流式入口 catch（超时）         | 410                    | S00UP001           | 模型请求超时。请稍后重试。                                   | 异常链原文                     |
| 流式入口 catch（非超时）       | 411                    | S00UP002           | 模型请求失败。请稍后重试。                                   | 异常链原文                     |

**说明：**

- id 为 chatcmpl-<traceId>；created 为秒级时间戳（动态）；model 为路由后的模型 key（前置校验场景为 unknown）。
- choices[0].delta 为空对象、finish_reason=stop，随后必推 [DONE]；OpenAI 兼容字段齐全，
  客户端可完全按正常流结束解析（见 buildStreamErrorChunk 注释）。
- **llm_code** 一律为 S00… 错误码（第三章 Codebook），与 error.code 数值状态码并存。

#### 5.5 排队被拒帧与排队位置帧（SSE）

排队被拒（HTTP 恒为 200，具名事件 `queue_rejected` + `[DONE]`）：

**HTTP/1.1 200 OK**
**Content-Type: text/event-stream**

```json
event:queue_rejected
data:{
  "event": "queue_rejected",
  "error":{
    "code": "QUEUE_CONTINUATION_ERROR",
    "error_code": "S00QQ005",
    "message": "排队后调用模型失败。",
    "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
  }
}

data: [DONE]
```

> 出处：`LlmQueueService#pushStreamReject`；`S00QQ002`（441）/ `S00QQ003`（442）/ `S00QQ004`（443）
> 仅替换 `code` / `message`，结构同上（文案见 3.4）。

排队位置帧（辅助参考，非错误场景）：

```json
event:queue_status
data:{"position":2,"queueSize":5}
```

> 出处：`LlmQueueService#pushQueueStatus`；排队期间随位置变化重复推送，与错误帧（`queue_rejected`）事件名区分。

