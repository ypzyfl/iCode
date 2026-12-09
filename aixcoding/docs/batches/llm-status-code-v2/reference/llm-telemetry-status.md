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
> 4. 数值段位沿用原约定：**2xx 成功**，**4xx 本服务（网关自身）失败**，**5xx 上游（模型 / nginx）错误与全局兜底**。

---

## 一、错误码编码规则

### 1.1 四级结构

| 级别 | 内容 | 说明 | 示例 |
| --- | --- | --- | --- |
| 一级 | `S` | 固定一级标识，定死不变 | `S` |
| 二级 | `00` | 固定二级（服务 / 模块标识，当前定死为 00） | `00` |
| 三级 | `XX` | 两位大写字母；首字母标识业务域（见 1.2），次字母标识域内子类 | `QA` |
| 四级 | `NNN` | 三位数字；网关自身错误为固定序号（001 起），UM / UN 透传类为动态拼接（见 1.4） | `001` |

完整示例：

| 错误码 | 拆解 |
| --- | --- |
| `S00QA001` | `S` + `00` + `QA` + `001`（网关业务校验：model 不能为空，数值 400） |
| `S00UM1001` | `S` + `00` + `UM` + `1001`（模型透传报错，末三位取模型原始错误码） |
| `S00UN504` | `S` + `00` + `UN` + `504`（模型前 nginx 报错，末三位取网关 HTTP 状态码） |

### 1.2 三级首字母分类（业务域）

| 首字母 | 业务域 | 说明 |
| --- | --- | --- |
| `A`、`B` | 保留 | 预留 |
| `C` ~ `F` | 桌面端 | 客户端（IDE 等）错误 |
| `G`、`H` | 网页端 | 网页端错误 |
| `I` ~ `P` | 引擎侧 | 引擎侧错误 |
| `Q` ~ `T` | 网关 | 网关服务自身错误（当前服务采用） |
| `U` ~ `X` | 网上上游 | 上游（模型 / 模型前 nginx）错误 |
| `Y`、`Z` | 保留 | 预留 |

### 1.3 本服务（网关服务）使用的三级编码

当前服务为**网关服务**，三级编码使用两个业务域：

- **网关域 `Q`**：网关自身错误，域内子类从以下起始字母递推：
  - `QA` —— 网关业务通用【业务校验】错误【流创建前】；
  - `QB` —— 网关业务通用【系统级别】错误（包含超时等）；
  - `QP` —— 网关业务【权限校验】错误【流创建前】；
  - `QQ` —— 网关业务【排队】相关错误。
- **上游域 `U`**：面向模型与模型前 nginx 的错误（透传型）：
  - `UM` —— 模型透传报错（问题在模型侧，原样透传，错误码拼接在 `UM` 后面）；
  - `UN` —— 模型前 nginx 报错（模型 web 网关拦截产生的错误页）。

> 桌面端（`C`~`F`）、网页端（`G`/`H`）错误由客户端侧定义；引擎侧（`I`~`P`）与保留域
> （`A`/`B`/`Y`/`Z`）不在本服务定义。

### 1.4 四级（末级）数字规则

- **固定序号（`QA` / `QB` / `QP` / `QQ`）**：从 `001` 起顺序分配，每个错误码对应**唯一一条**
  错误信息（一一对应），不再出现一个错误码多条文案。
- **动态拼接（`UM` / `UN`，透传类）**：
  - `UM`：`S00UM` + 模型原始错误码（优先取 `error.code` / `error_code`）；模型未返回错误码时
    取上游 HTTP 状态码；仍缺失时以 `000` 兜底；
  - `UN`：`S00UN` + 模型前 nginx / 网关 HTTP 状态码（如 `502` / `504`，天然三位）。
- **一一对应原则**：网关自身错误（`QA`/`QB`/`QP`/`QQ`）固定码与固定文案一一对应；
  透传类（`UM`/`UN`）每个上游错误事件（上游错误码 + 原始信息）生成唯一的 `S00UM…` / `S00UN…`
  及其唯一的「模型侧报错：…」/「模型web网关报错：…」文案，天然一一对应。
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
| 2xx | 200 / 201 / 202 | 成功 | 正常 / 已展示（预留）/ 已采纳；无错误码与文案（见 3.7） |
| 4xx | 400 / 403 / 408 / 409 / 418 / 422 / 429 / 499 | **本服务**（网关自身） | 沿用原固定状态码，一个数值可对应多条 `S00…` 错误码 |
| 5xx | 500 / 502 | 上游 / 兜底 | 502 上游错误（UM / UN）；500 全局兜底与 /cancel 取消失败 |

> 数值 code 与 `S00…` 错误码为**一对多**关系：同一数值可对应多条错误码与文案，
> `S00…` 错误码与错误信息保持一一对应（对照见下方表与第三章 Codebook）。

**数值状态码 ↔ `S00…` 错误码对照（一对多）**：

| 数值 code | 常量（原方案） | 含义 | 对应 `S00…` 错误码（一对多） |
| --- | --- | --- | --- |
| 200 | `STATUS_NORMAL` | 正常完成 | —（成功，无错误码） |
| 201 | `STATUS_SHOWN` | 已展示（预留，暂未启用） | — |
| 202 | `STATUS_ACCEPTED` | 代码补全空输出，视作采纳 | — |
| 400 | `STATUS_TOO_LONG`（预留语义） | 配置 / 参数类错误：队列侧 model 未配置、/cancel 参数校验 | `S00QA004` / `S00QQ008` |
| 403 | `STATUS_FORBIDDEN` | 权限 / 时段 / 黑名单拒绝 | `S00QP001` ~ `S00QP005` |
| 404 | —（沿用 HTTP 语义） | /cancel 未找到排队请求 | `S00QQ007` |
| 408 | `STATUS_TIMEOUT` | 超时类：上游超时、SSE 超时、排队等待超时、网关超时 HTML | `S00QB001` / `S00QB003` / `S00QB005` / `S00QB006` / `S00QB010` / `S00QQ002` / `S00UN…`（网关超时） |
| 409 | —（沿用 HTTP 语义） | 排队重复 / 排队被取消 / 已在执行 | `S00QQ003` / `S00QQ004` / `S00QQ006` |
| 418 | `CLIENT_STOP` | 用户主动停止（历史沿用码） | `S00QB007` |
| 422 | `STATUS_VALIDATION_ERROR` | 参数校验失败：model 为空、模型配置未找到 / 重复 | `S00QA001` / `S00QA002` / `S00QA003` |
| 429 | `STATUS_RATE_LIMITED` | 限流拒绝 / 队列已满 | `S00QB012` / `S00QB013` / `S00QQ001` |
| 499 | `NETWORK_ERROR` | 客户端网络异常断开（历史沿用码） | `S00QB008` |
| 500 | —（沿用 HTTP 语义） | 全局兜底（BusinessException）/ /cancel 取消失败 | `S00QB011` / `S00QB009` |
| 502 | `STATUS_UPSTREAM_ERROR` | 上游错误：非 2xx、网关错误 HTML、流式失败、模型透传 | `S00QB002` / `S00QB004` / `S00UM…` / `S00UN…`（网关错误） |

**上游透传（UM / UN）**：`S00UM…` / `S00UN…` 的数值 code 按原方案收敛为统一值——
模型透传报错（`S00UM…`）取 **502**；模型前 nginx 网关错误（`S00UN…`）按网关错误 **502** /
网关超时 **408** 判定（原 `STREAM_GATEWAY_TIMEOUT`=408 / `STREAM_DATA_ERROR`=502 语义，见 3.5 / 3.6）。

> 说明：
>
> 1. 数值状态码与 `S00…` 错误码为**一对多**关系：同一数值可对应多条错误码与文案，
>    `S00…` 错误码与错误信息保持一一对应（见第三章）；
> 2. 4xx / 5xx 数值与 HTTP 标准状态码区间重叠，**含义以本文档为准**；
>    客户端优先按 `S00…` 错误码与文案分支，数值 code 用于落库查询与响应状态；
> 3. 非流式响应中数值 code 与原统一方案一致；SSE 流式保持 HTTP 200，数值 code 写在帧内 `error.code`。

### 2.3 状态判断辅助方法

- `isSuccessStatus(int)`：`>= 200 && < 300` 为成功类状态；
- `isErrorStatus(int)`：`>= 400` 为失败类状态。

---

## 三、错误码 ↔ 错误信息对照表（Codebook · 唯一权威）

本节为错误码与错误信息的**唯一对应关系**。动态模板标记「动态：…」，调用方按模板渲染；
固定码文案不得改动。旧 `errCode` / 常量 → 新错误码的迁移对照见「五」。

### 3.1 QA —— 网关业务通用【业务校验】错误（流创建前）

| 错误码 | 数值状态 | 错误信息（一一对应） | 覆盖场景 | 旧 errCode / 常量 |
| --- | --- | --- | --- | --- |
| `S00QA001` | 422 | `model 不能为空` | 入口 model 为空（v1/v2/v3 拦截）；prepareExecution 防御 | `INVALID_REQUEST` |
| `S00QA002` | 422 | 动态：`未找到生效模型配置: <modelKey>` | 未找到生效模型配置（流式落库） | —（原 code=null） |
| `S00QA003` | 422 | 动态：`存在重复生效的模型配置: <modelKey>` | 存在重复生效的模型配置（流式落库） | —（原 code=null） |
| `S00QA004` | 400 | `模型未配置或不存在` | 队列侧 model 配置校验 | `INVALID_MODEL` |
| `S00QA005`+ | — | （预留） | | |

### 3.2 QB —— 网关业务通用【系统级别】错误（包含超时等）

| 错误码 | 数值状态 | 错误信息（一一对应） | 覆盖场景 | 旧 errCode / 常量 |
| --- | --- | --- | --- | --- |
| `S00QB001` | 408 | `上游请求超时或失败` | 非流式调用异常·超时；流式入口 catch·超时 | `UPSTREAM_TIMEOUT` |
| `S00QB002` | 502 | `上游服务调用失败` | 非流式调用异常·非超时（如上游响应为空）；流式入口 catch·非超时 | `UPSTREAM_ERROR` |
| `S00QB003` | 408 | `上游流式请求超时` | 流式上游 onError·超时 | `UPSTREAM_STREAM_TIMEOUT` |
| `S00QB004` | 502 | `上游流式请求失败` | 流式上游 onError·失败 | `UPSTREAM_STREAM_ERROR` |
| `S00QB005` | 408 | `SSE 连接超时` | SseEmitter 空闲超时（onTimeout） | `EMITTER_TIMEOUT` |
| `S00QB006` | 408 | `模型返回超时` | 客户端断连判定为超时 | `MODEL_TIME_OUT` |
| `S00QB007` | 418 | `客户端主动停止` | 用户主动停止（broken pipe，沿用历史码 418 用户中断） | `CLIENT_STOP` |
| `S00QB008` | 499 | `客户端网络异常断开` | 网络异常断开与无法识别断连兜底（reset / forcibly closed / unreachable / no route to host，沿用历史码 499） | `NETWORK_ERROR` |
| `S00QB009` | 500 | `取消排队失败` | /cancel 接口内部失败 | `CANCEL_FAILED` |
| `S00QB010` | 408 | `系统异常: 上游模型服务响应超时，请稍后重试` | 全局兜底 TimeoutException（不落库） | `MSG_SYSTEM_EXCEPTION_TIMEOUT` |
| `S00QB011` | 500 | 动态：`业务异常: <msg>` | 全局兜底 BusinessException（不落库；响应 code 取 retcode，默认 500） | `MSG_BIZ_EXCEPTION_PREFIX` |
| `S00QB012` | 429 | `QPS 请求过于频繁，请稍后再试` | 限流模块 QPS 拒绝 | `RlLimitRejectResponseWriter` |
| `S00QB013` | 429 | `请求量超过每分钟限制，请稍后再试` | 限流模块 RPM 拒绝 | `RlLimitRejectResponseWriter` |
| `S00QB014`+ | — | （预留） | | |

### 3.3 QP —— 网关业务【权限校验】错误（流创建前）

| 错误码 | 数值状态 | 错误信息（一一对应） | 覆盖场景 | 旧 errCode / 常量 |
| --- | --- | --- | --- | --- |
| `S00QP001` | 403 | `您没有该模型的访问权限` | 无模型访问权限 | `MODEL_PERMISSION_DENIED` |
| `S00QP002` | 403 | `您没有该路径的访问权限` | 无路径访问权限 | `URL_PERMISSION_DENIED` |
| `S00QP003` | 403 | `当前不在该模型的可用时段内` | 不在模型可用时段 | `MODEL_TIME_WINDOW_VIOLATION` |
| `S00QP004` | 403 | `请求地址已被列入黑名单` | 黑名单命中（限流模块，type = `blacklist_rejected`） | `BLACKLIST_REJECT` |
| `S00QP005` | 403 | `该token未开通API访问权限` | token 未开通 API 访问权限 | `API_ACCESS_DENIED` |
| `S00QP006`+ | — | （预留） | | |

### 3.4 QQ —— 网关业务【排队】相关错误

| 错误码 | 数值状态 | 错误信息（一一对应） | 覆盖场景 | 旧 errCode / 常量 |
| --- | --- | --- | --- | --- |
| `S00QQ001` | 429 | `模型排队已满，请稍后重试` | 队列已满 | `QUEUE_FULL` |
| `S00QQ002` | 408 | `排队等待超时` | 排队等待超时 | `QUEUE_TIMEOUT` |
| `S00QQ003` | 409 | `相同 request_id 的请求正在处理或排队中` | 相同 request_id 重复 | `QUEUE_DUPLICATE` |
| `S00QQ004` | 409 | `请求排队已取消` | 排队被取消 | `QUEUE_CANCELLED` |
| `S00QQ005` | —（未归码） | `排队后调用大模型失败` | 排队后续作失败（流式） | `QUEUE_CONTINUATION_ERROR` |
| `S00QQ006` | 409 | `请求已开始执行，无法取消` | /cancel：请求已在执行 | `REQUEST_ALREADY_RUNNING` |
| `S00QQ007` | 404 | `未找到可取消的排队请求` | /cancel：未找到排队请求 | `REQUEST_NOT_FOUND` |
| `S00QQ008` | 400 | `model 和 request_id 不能为空` | /cancel：参数校验（按链路归属划入排队取消链路） | `INVALID_REQUEST`（与 QA001 拆分） |
| `S00QQ009`+ | — | （预留） | | |

### 3.5 UM —— 模型透传报错（动态）

编码规则：`S00UM` + 模型原始错误码（优先 `error.code` / `error_code`）；模型未返回错误码时
取上游 HTTP 状态码；仍缺失用 `000` 兜底。
数值状态码：按原方案统一为 **502**（上游错误，`STATUS_UPSTREAM_ERROR` 语义）。
错误信息统一为：`模型侧报错：` + 模型具体报错信息（上游原文）。

| 场景 | 错误码（模板） | 数值状态 | 错误信息（动态模板） | 旧 errCode / 常量 |
| --- | --- | --- | --- | --- |
| 非流式：上游非 2xx（无 HTML 错误页） | `S00UM<上游错误码/HTTP码>` | 502 | 动态：`模型侧报错：<上游响应原文/摘要>`；无原文时 `模型侧报错：上游返回非成功状态(HTTP <code>)` | `UPSTREAM_NON_2XX` |
| 流内通用错误 `{"error":{...,"message":...}}` | `S00UM<error.code>` | 502 | 动态：`模型侧报错：<error.message 原文>` | `STREAM_DATA_ERROR` |
| 流内 TMTP 错误（msg / errMsg 格式） | `S00UM<上游错误码>`（缺失 `S00UM000`） | 502 | 动态：`模型侧报错：<msg>`（缺省回退 `errMsg`）；均缺失时 `模型侧报错：未知 TMTP 错误` | `STREAM_DATA_ERROR` |
| 流内 `error_code` / `error_msg` 格式 | `S00UM<error_code>` | 502 | 动态：`模型侧报错：<error_msg 原文>` | `STREAM_DATA_ERROR` |
| 流内非 JSON 文本（非 nginx HTML） | `S00UM000` | 502 | 动态：`模型侧报错：<原文（截断 200 字符）>` | `STREAM_DATA_ERROR` |

### 3.6 UN —— 模型前 nginx 报错（动态）

编码规则：`S00UN` + 模型前 nginx / 网关 HTTP 状态码（天然三位，如 `502` / `504`）。
数值状态码：按原方案判定——网关错误 **502**（`STATUS_UPSTREAM_ERROR`），网关超时 **408**（`STATUS_TIMEOUT`）。
错误信息统一为：`模型web网关报错：` + 具体报错信息。

| 场景 | 错误码（模板） | 数值状态 | 错误信息（动态模板） | 旧 errCode / 常量 |
| --- | --- | --- | --- | --- |
| 非流式：上游网关错误 HTML（非超时） | `S00UN<502 等>` | 502 | 动态：`模型web网关报错：上游网关错误(HTTP <code> <reason>)`（reason 为空则无尾部空格） | `UPSTREAM_GATEWAY_ERROR` |
| 非流式：上游网关超时 HTML | `S00UN<504 等>` | 408 | 动态：`模型web网关报错：上游网关超时(HTTP <code> <reason>)` | `UPSTREAM_GATEWAY_TIMEOUT` |
| 流式：非 JSON 文本为 nginx HTML 错误页（含网关超时标记） | `S00UN<504/502 等>` | 408 / 502 | 动态：`模型web网关报错：上游网关超时(HTTP 504 Gateway Time-out)` / `上游网关错误(HTTP 502 Bad Gateway)` | `STREAM_GATEWAY_TIMEOUT` / `STREAM_DATA_ERROR` |

> 说明：`UN` 错误码末三位为 nginx 原始 HTTP 状态码（事实值，如 504）；数值状态码按原方案收敛为
> 408（网关超时）/ 502（网关错误），不再透传原始 HTTP 码。

### 3.7 成功状态码（无错误码）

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
| 无模型访问权限 | `S00QP001` | 403 |
| 无路径访问权限 | `S00QP002` | 403 |
| 不在模型可用时段内 | `S00QP003` | 403 |
| 黑名单命中 | `S00QP004` | 403 |
| token 未开通 API 访问权限 | `S00QP005` | 403 |
| 上游非 2xx（无 HTML 错误页） | `S00UM<上游错误码>` | 502 |
| 上游网关错误 HTML（非超时） | `S00UN<HTTP码>` | 502 |
| 上游网关超时 HTML | `S00UN<HTTP码>` | 408 |
| 调用异常·超时 | `S00QB001` | 408 |
| 调用异常·非超时 | `S00QB002` | 502 |
| 非流式 2xx 成功 | — | 200 |

### 4.2 SSE 流式过程中的错误

| 场景 | 错误码 | 数值状态 |
| --- | --- | --- |
| 流内模型错误（error / TMTP / error_code 格式） | `S00UM<上游错误码>` | 502 |
| 流内 nginx HTML 错误页（含网关超时标记） | `S00UN<HTTP码>` | 408 / 502 |
| 上游流式请求超时 | `S00QB003` | 408 |
| 上游流式请求失败 | `S00QB004` | 502 |
| SSE 连接超时 | `S00QB005` | 408 |
| 用户主动停止（broken pipe） | `S00QB007` | 418 |
| 客户端网络异常断开 | `S00QB008` | 499 |
| 断连判定为超时（模型返回超时） | `S00QB006` | 408 |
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

## 五、旧 errCode / 常量 → 新错误码迁移对照

| 旧 errCode / 常量 | 新错误码 | 拆分说明 |
| --- | --- | --- |
| `INVALID_REQUEST` | `S00QA001` / `S00QQ008` | model 为空 → QA001；/cancel 参数校验 → QQ008 |
| `INVALID_MODEL` | `S00QA004` | 队列侧模型配置校验 |
| `MODEL_PERMISSION_DENIED` | `S00QP001` | |
| `URL_PERMISSION_DENIED` | `S00QP002` | |
| `MODEL_TIME_WINDOW_VIOLATION` | `S00QP003` | |
| `BLACKLIST_REJECT` | `S00QP004` | |
| `API_ACCESS_DENIED` | `S00QP005` | |
| `UPSTREAM_NON_2XX` | `S00UM<上游错误码/HTTP码>` | 透传型，动态 |
| `UPSTREAM_GATEWAY_ERROR` | `S00UN<HTTP码>` | 透传型，动态 |
| `UPSTREAM_GATEWAY_TIMEOUT` | `S00UN<HTTP码>` | 透传型，动态 |
| `UPSTREAM_TIMEOUT` | `S00QB001` | |
| `UPSTREAM_ERROR` | `S00QB002` | |
| `STREAM_DATA_ERROR` | `S00UM<上游错误码>` / `S00UN<HTTP码>` | 拆分：模型侧 JSON / TMTP / error_code / 非 JSON 文本 → UM；nginx HTML → UN |
| `STREAM_GATEWAY_TIMEOUT` | `S00UN<HTTP码>` | 流内 nginx 网关超时 |
| `UPSTREAM_STREAM_TIMEOUT` | `S00QB003` | |
| `UPSTREAM_STREAM_ERROR` | `S00QB004` | |
| `EMITTER_TIMEOUT` | `S00QB005` | |
| `MODEL_TIME_OUT` | `S00QB006` | |
| `CLIENT_STOP` | `S00QB007` | |
| `NETWORK_ERROR` | `S00QB008` | |
| `CANCEL_FAILED` | `S00QB009` | |
| `QUEUE_FULL` | `S00QQ001` | |
| `QUEUE_TIMEOUT` | `S00QQ002` | |
| `QUEUE_DUPLICATE` | `S00QQ003` | |
| `QUEUE_CANCELLED` | `S00QQ004` | |
| `QUEUE_CONTINUATION_ERROR` | `S00QQ005` | |
| `REQUEST_ALREADY_RUNNING` | `S00QQ006` | |
| `REQUEST_NOT_FOUND` | `S00QQ007` | |
| `MSG_SYSTEM_EXCEPTION_TIMEOUT` | `S00QB010` | |
| `MSG_BIZ_EXCEPTION_PREFIX` | `S00QB011` | 兜底模板「业务异常: <msg>」 |
| —（原 code=null）未找到生效模型配置 | `S00QA002` | 补齐错误码 |
| —（原 code=null）重复生效模型配置 | `S00QA003` | 补齐错误码 |
| `STATUS_NORMAL` / `STATUS_SHOWN` / `STATUS_ACCEPTED` | —（成功，无错误码） | |

> 历史落库数值说明：数值状态码即原统一方案（408 / 502 / 403 等），与 `S00…` 错误码为一对多关系
> （对照见第二章 2.2），存量数据沿用原数值，无需改写。

---

## 六、错误响应体示例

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

#### 6.1 非流式校验 / 前置校验 / 上游错误（JsonResult 契约 B）

| 字段名      | 短说明                    |
| :---------- | :------------------------ |
| `success`   | 是否成功（false）         |
| `message`   | 错误提示文本              |
| `code`      | 数值状态码（如 422，沿用原统一方案） |
| `timestamp` | 时间戳（毫秒）            |
| `result`    | 数据体（错误时为 null）   |
| `e`         | 错误详情（带堆栈信息）    |

**HTTP/1.1 500**
Content-Type: application/json
**x-csas-staus-code: S00QA001**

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

**HTTP/1.1 500**
Content-Type: application/json
**x-csas-staus-code: S00QP001**

```json
{
  "success": false,
  "message": "您没有该模型的访问权限",
  "code": 403,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

**HTTP/1.1 500**
Content-Type: application/json
**x-csas-staus-code: S00QP003**

```json
{
  "success": false,
  "message": "当前不在该模型的可用时段内",
  "code": 403,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

非流式上游调用异常（超时 410 / 非超时 411）：

**HTTP/1.1 500**
Content-Type: application/json
**x-csas-staus-code: S00QB001**

```json
{
  "success": false,
  "message": "上游请求超时或失败",
  "code": 408,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

**HTTP/1.1 500**
Content-Type: application/json
**x-csas-staus-code: S00QB002**

```json
{
  "success": false,
  "message": "上游服务调用失败",
  "code": 502,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

非流式模型透传报错（上游 HTTP 500，S00UM…；模型返回错误码 1001）：

**HTTP/1.1 500**
Content-Type: application/json
**x-csas-staus-code: S00UM1001**

```json
{
  "success": false,
  "message": "模型侧报错：API quota exceeded",
  "code": 502,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}
```

非流式模型前 nginx 报错（S00UN504，数值 504）：

**HTTP/1.1 500**
Content-Type: application/json
**x-csas-staus-code: S00UN504**

```json
{
  "success": false,
  "message": "模型web网关报错：上游网关超时(HTTP 504 Gateway Time-out)",
  "code": 408,
  "timestamp": 1735300000000,
  "result": null,
  "e": null
}

```

#### 6.2 【兼容老版本排队】非流式排队被拒

**修改后（目标）：契约 B（JsonResult 结构）**

**HTTP/1.1 500**
Content-Type: application/json
**x-csas-staus-code: S00QQ001**

```json
{
  "success": false,
  "message": "模型排队已满，请稍后重试",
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

**HTTP/1.1 500**
Content-Type: application/json
**x-csas-staus-code: S00QQ002**

```json
{
  "success": false,
  "message": "排队等待超时",
  "code": 408,
  "timestamp": 1735300000000,
  "result": null,
  "e": null,
  "error": {
      "code": "QUEUE_TIMEOUT",
      "message": "排队等待超时",
      "ttraceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
    }
}
```

**HTTP/1.1 500** 
Content-Type: application/json
**x-csas-staus-code: S00QQ003**

```json
{
  "success": false,
  "message": "相同 request_id 的请求正在处理或排队中",
  "code": 409,
  "timestamp": 1735300000000,
  "result": null,
  "e": null,
  "error": {
      "code": "QUEUE_DUPLICATE",
      "message": "相同 request_id 的请求正在处理或排队中",
      raceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
    }
}
```

**HTTP/1.1 500** 
Content-Type: application/json
**x-csas-staus-code: S00QQ004**

```json
{
  "success": false,
  "message": "请求排队已取消",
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

### 6.3 取消排队接口 `/cancel`

| 场景 | HTTP | `code` | `message` | `err_code` |
| --- | --- | --- | --- | --- |
| 参数为空 | 400 | 400 | `model 和 request_id 不能为空` | `S00QQ008` |
| 请求已在执行，无法取消 | 409 | 409 | `请求已开始执行，无法取消` | `S00QQ006` |
| 未找到可取消的排队请求 | 404 | 404 | `未找到可取消的排队请求` | `S00QQ007` |
| 取消失败 | 500 | 500 | `取消排队失败` | `S00QB009` |

#### 6.4 流式统一错误结束帧（SSE）

SSE 帧说明：代码中 emitter.send(SseEmitter.event().data(" …")) 在内容前显式拼接了一个空格，
wire 上表现为 data: {…}（冒号后首个空格为协议分隔符，其后的空格属于 data 内容）；下方示例按此还原。

流内错误、上游流异常 / 超时、SSE 超时、前置校验、入口 catch 均走同一帧结构
（sendStreamErrorAndComplete，具名事件 event:stream_error），帧体为标准 OpenAI
chat.completion.chunk（choices[0].finish_reason=stop），错误信息统一放 error 对象：

- **code**：数字数值状态码（本服务 4xx / 上游 5xx，唯一，与落库 status 一致）；
- **llm_code**：字符串错误码（S00…），一一对应；
- **message**：面向客户端的中文错误信息（第三章 Codebook 中的错误信息）；
- **detail**：排障用原始信息（上游原文 / 异常细节，动态，缺失为 null；
  UM / UN 的原文已并入 message，detail 可置 null 或保留原文便于排障）。

**HTTP/1.1 200 OK**
**Content-Type: text/event-stream**

```json
event:stream_error

data: {
“id”: “chatcmpl-3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c”,
“object”: “chat.completion.chunk”,
“created”: 1735300000,
“model”: "<modelKey>”,
“event”: “stream_error”,
“choices”: [
    {
        “index”: 0,
        “delta”: {},
    	“finish_reason”: “stop”
    }
  ],
“error”: {
    “code”: 500,
    “error_code”: “S00UM1001”,
    “message”: "模型侧报错：API quota exceeded”,
    “detail”: “API quota exceeded”
  }
}

data: [DONE]
```

各场景 error 对象取值（对照第四章，全部来自 LlmProxyService）：

| 触发场景                       | error.code（数字）     | **error.llm_code** | error.message                                                | error.detail（排障，动态）     |
| :----------------------------- | :--------------------- | :----------------- | :----------------------------------------------------------- | :----------------------------- |
| 流内模型错误（error.message）  | 上游HTTP码（缺失 500） | S00UM<error.code>  | 动态：模型侧报错：<error.message 原文>                       | error.message 原文             |
| 流内 TMTP（msg / errMsg）      | 上游HTTP码（缺失 500） | S00UM<上游错误码>  | 动态：模型侧报错：<msg/errMsg>；缺省 模型侧报错：未知 TMTP 错误 | msg / errMsg 原文              |
| 流内 nginx 超时 HTML           | 504                    | S00UN504           | 动态：模型web网关报错：上游网关超时(HTTP 504 Gateway Time-out) | HTML 解析原文                  |
| 流内 nginx 错误 HTML（非超时） | 502                    | S00UN502           | 动态：模型web网关报错：上游网关错误(HTTP 502 Bad Gateway)    | HTML 解析原文                  |
| 上游流式请求失败（onError）    | 413                    | S00QB004           | 上游流式请求失败                                             | 异常链原文                     |
| 上游流式请求超时（onError）    | 412                    | S00QB003           | 上游流式请求超时                                             | 异常链原文                     |
| SSE 连接超时（onTimeout）      | 414                    | S00QB005           | SSE 连接超时                                                 | SseEmitter timeout（英文原文） |
| 前置校验（无模型权限）         | 430                    | S00QP001           | 您没有该模型的访问权限                                       | 同 message                     |
| 前置校验（时段外）             | 432                    | S00QP003           | 当前不在该模型的可用时段内                                   | 同 message                     |
| 流式入口 catch（超时）         | 410                    | S00QB001           | 上游请求超时或失败                                           | 异常链原文                     |
| 流式入口 catch（非超时）       | 411                    | S00QB002           | 上游服务调用失败                                             | 异常链原文                     |

**说明：**

- id 为 chatcmpl-<traceId>；created 为秒级时间戳（动态）；model 为路由后的模型 key（前置校验场景为 unknown）。
- choices[0].delta 为空对象、finish_reason=stop，随后必推 [DONE]；OpenAI 兼容字段齐全，
  客户端可完全按正常流结束解析（见 buildStreamErrorChunk 注释）。
- **llm_code** 一律为 S00… 错误码（第三章 Codebook），与 error.code 数值状态码并存。

### 6.5 排队被拒帧与排队位置帧（SSE）

排队被拒（HTTP 恒为 200，具名事件 `queue_rejected` + `[DONE]`）：

**HTTP/1.1 200 OK**
**Content-Type: text/event-stream**

```json
event:queue_rejected
data:{
	“event”: “queue_rejected”,
	"error":{
		"code":"QUEUE_CONTINUATION_ERROR",
        "error_code":"S00QQ005",
		"message":"排队后调用大模型失败",
		"traceId":"3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
	}
}

data:  [DONE]
```

> 出处：`LlmQueueService#pushStreamReject`；`S00QQ002`（441）/ `S00QQ003`（442）/ `S00QQ004`（443）
> 仅替换 `code` / `message`，结构同上（文案见 3.4）。

排队位置帧（辅助参考，非错误场景）：

```json
event:queue_status
data:{"position":2,"queueSize":5}
```

> 出处：`LlmQueueService#pushQueueStatus`；排队期间随位置变化重复推送，与错误帧（`queue_rejected`）事件名区分。

---

## 附：代码侧落地提示

1. `LlmError` 枚举：常量名（即 errCode）替换为 `S00…` 编码（与第三章一一对应），`message` 同步收敛；

2. `STREAM_DATA_ERROR` 需按来源拆分：模型侧 JSON / TMTP / error_code / 非 JSON 文本 → `S00UM…`；
   nginx HTML → `S00UN…`；

3. `buildStreamErrorChunk`：`err_code` 入参改传 `S00…`，`error.message` 取第三章对应文案
   （`UM` / `UN` 为「模型侧报错：…」/「模型web网关报错：…」动态模板）；

4. `LlmQueueService` / `QueuedLlmInvoker`：`QUEUE_*` → `S00QQ…`，`INVALID_MODEL` → `S00QA004`，
   `CANCEL_FAILED` → `S00QB009`；

5. 限流模块（`RlLimitRejectResponseWriter`）QPS / RPM → `S00QB012` / `S00QB013`；

6. **数值状态码唯一化**：每个错误唯一 4xx/5xx 数值 code（本服务 4xx、上游透传 5xx），落库与响应统一使用；
   需同步新增常量以替代原 `STATUS_TIMEOUT`（408）/ `STATUS_UPSTREAM_ERROR`（502）/ `STATUS_FORBIDDEN`（403）
   等复用码（历史沿用码 418 / 499 保留）。

   

7. 后端改动汇总

   【非流式】

   1、报错  httpcode 统一报错：500

   2、请求头新增字段、示例：x-csas-status-code: S00QA001

   3、兼容老版本排队展示，响应体中新增原有：  
   "error": {
         "code": "QUEUE_FULL",
         "message": "模型排队已满，请稍后重试",
         "traceId": "3f9c1a2b4d5e4f6a8b7c9d0e1f2a3b4c"
     	}

   【流式】
   4、【通用】报错帧：

   （4.1）、外层新增：event:stream_error

   （4.2）、data 第一层新增：“event”: “stream_error”,

   （4.3）、

   “error”: {
       “code”: 500（固定值）,
       “error_code”: “S00UM1001”,
       “message”: "模型侧报错：API quota exceeded”,
       “detail”: “API quota exceeded”
     }

   5、【排队】报错帧：

   （5.1）、data 内第一层新增：	“event”: “queue_rejected”,

   （5.3）、“error” 第内一新增：    "error_code":"S00QQ005",
