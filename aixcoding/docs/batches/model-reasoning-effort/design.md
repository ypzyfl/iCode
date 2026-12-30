# 设计：按模型的思考模式开关与思考强度选择（model-reasoning-effort）

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认。校验：uv run python aixcoding/tools/check_docs.py
-->

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-28
- 确认意见：无特殊意见

## 方案概述

两段结构：**目录同步在写盘时合成请求参数（定制，零上游）→ TUI 与 ACP 最小接线**。请求链路（`ModelProfile.chat_options` → `effective_chat_options` → 请求体）零上游改动，引擎读到的模型文件就是成品。

```
服务端 dispatch：completionOptions { reasoning, reasoningEffort[], defaultReasoningEffort }
   │  catalog.py（定制，既有）：规范化两个新字段；写盘前按“服务端声明 + 用户状态”合成 chat_options
   ▼
模型 YAML <id>.yaml（服务端拥有；同步每次整体重写，并在重写时保留用户状态、重新合成）
   chat_options: '{"extra_body":{"think":false}}'          ← 合成结果；未选择时为 '{"extra_body":{"think":true}}'，与现状一致
   reasoning_efforts: [low, high, xhigh, max]               ← 服务端声明（新增顶层键）
   default_reasoning_effort: high                           ← 服务端声明（新增顶层键）
   reasoning_state: off                                     ← 用户状态（新增顶层键；未选择时不写）
   synced_from_server: true                                 ← 既有
   │  上游原样读取：loader → ModelProfile.chat_options → effective_chat_options → 请求体
   ▼
请求体：think + reasoning_effort
   ▲                                   ▲
   │                                   │
 /think（TUI）                        session/set_model_reasoning（ACP）
 写状态 → 同一写入器原子重写该文件      写状态 → 重写该文件 → manager.reload_settings(sessionId)
 → 走 /reload 同一路径的重载
```

要点：

1. **合成规则**（写入 `chat_options` 的值，紧凑 JSON，键序 `extra_body` → `reasoning_effort`）：

   | 用户状态 | 写入的 `chat_options` |
   |---|---|
   | 未选择，或 `default` | `{"extra_body":{"think":true}}`（与现状逐字节一致） |
   | `off` | `{"extra_body":{"think":false}}` |
   | 某档位，且仍在服务端数组内 | `{"extra_body":{"think":true},"reasoning_effort":"<档>"}` |
   | 某档位，但不在数组内（服务端已调整） | 回落 `default` 并记 detail 日志 |

   非思考模型：`completionOptions.reasoning` 为字面 `false` 时写 `{"extra_body":{"think":false}}`，不带档位声明，也不提供思考入口（责任人 2026-12-25 裁决，扩展 PR #184“仅字面 `true` 落盘”的规则）；`reasoning` 缺失或为非布尔值时不写 `chat_options`，与现状一致。

2. **目录同步**（`src/chrys/service/aixcoding/models/catalog.py`，既有定制文件）：
   - `translate_models_payload()` 读取 `completionOptions.reasoningEffort` 与 `defaultReasoningEffort`：元素须为非空字符串，去重保序；畸形值丢弃并记 detail；与保留字（`off` / `default` / `on`）同名的档位同样丢弃并记 detail（否则该档位永远无法被无歧义地选择）；`default` 不在数组内则丢弃并记 detail；数组为空不写默认档。声明随翻译结果以旁路字段带出，不进 `items`（`parse_catalog` 按 `fields(ModelProfile)` 白名单过滤未知键）。
   - `ModelCatalog` 新增冻结字段 `reasoning: tuple[tuple[str, ReasoningSpec], ...] = ()`（元组而非 dict，保持可哈希）；`parse_catalog` 的无版本号重建处显式带上。
   - `apply_catalog()` 写盘前先读既有服务端拥有文件里的 `reasoning_state`（复用既有的标记探测那一遍读取，不增加磁盘 I/O；状态按 `os.path.normcase` 后的文件名匹配，重写时若用了另一大小写的 id——ACP 传入的 `modelId`、手改过的文件名——在大小写不敏感的文件系统上不会因此丢掉用户选择），按新声明校验后逐 profile 合成 `chat_options`，再经唯一写入器 `_write_profile(path, profile, spec, state)` 落盘；该写入器同时注入 `reasoning_efforts` / `default_reasoning_effort` / `reasoning_state` 与既有的 `synced_from_server`。
   - `_publish` 安装到 registry 的快照使用合成后的 items，保证运行中进程与磁盘一致。
   - `_coerce_version` 只哈希服务端声明（不含用户状态），版本号反映目录内容，不随用户切换变化。
   - 防御：单个 profile 的合成异常回落为 `{"extra_body":{"think":true}}` 并记 detail，绝不让同步失败。
3. **切换时重写单个文件**（`catalog.py` 新增 `rewrite_profile_reasoning(profile_id, state)`）：定位 `<id>.yaml`（须带服务端拥有标记）→ 读声明并校验状态 → 经 `load_profile_from_yaml` 取回 profile、替换 `chat_options` → 走同一写入器两阶段原子落盘。因此用户切换写出的文件与同步写出的文件逐字节同形。同步写盘与单文件重写共用模块级写锁串行执行：两者经同一个 `<id>.yaml.tmp` 暂存，且同步须在写入时读到切换刚保存的状态（双 AI 自审 S1，责任人 2026-12-25 指示修复）。
4. **TUI**：
   - `/think` 选择型命令（仿上游 `/approval`）：`action=actions.set_think`、`subcommands=actions.think_options`、`initial=actions.current_think`，逻辑全部在 `src/chrys/app/aixcoding/tui/think_actions.py`（新增，app 档，经 Protocol 访问主屏，仿 `LoginActionHost`）。
     - 无参：面板列出可选项，`●` 标记当前值；带参：直接设置；非法值：警告提示。
     - 选项集合：档位数 ≥ 2 → `off`（关闭）/ 各档位；声明了默认档（默认档在档位数组内）时不列 `default`（默认）项，未选或 `default` 状态直接选中默认档；未声明默认档时保留 `default` 项。档位数 ≤ 1 → `off`（关闭）/ `on`（开启，内部即 `default`）；非思考模型 → 提示当前模型不支持思考设置。
     - 设置流程：校验并确认当前空闲 → `rewrite_profile_reasoning`（重写阶段的任何异常都转成失败提示并记 detail，不让异常离开命令动作）→ 立即刷新模型标签 → 调用主屏既有的 `_start_manual_reload`（即 `/reload` 路径：重扫模型文件并重建引擎）→ 提示。内插服务端档位名或错误文本的提示以 `markup=False` 发送。
     - `allow_while_running=False`，且设置前检查回合运行、引擎加载中或忙则拒绝：与上游“回合运行中拒绝切换模型”一致；手动重载在运行中本就会被拒，先检查可避免“文件已改而引擎未重建”。运行中切换列为后续批次。
   - 状态栏模型标签后缀：`compute_model_indicator_state` 两处 `label=details.name` 改用带后缀的名字。后缀：关闭 ` · 关闭`；开启且有档位 ` · <档>`（默认态显示服务端默认档）；档位未知 ` · 思考`；非思考模型无后缀；分隔点前后各一个空格以保持对称。上游宽终端按 26 格截断，后缀最短 6 格（随档位名长度增长）；tooltip 追加一行完整文案。后缀读自模型 YAML，按文件 `(st_mtime_ns, st_size)` 做进程内缓存。
5. **ACP 引擎侧透传**（`src/chrys/app/aixcoding/acp/reasoning.py`，新增；payload 决策在定制包，literal 留 `server.py`，仿 `queue_notify.py`）：
   - 模型列表：`session/new` / `session/load` 的 `models.availableModels[i]._meta.chrys.reasoning = { efforts: [...], defaultEffort?: "...", think: bool, reasoningEffort: string | null, state: string }`；非思考模型不携带该键。`state` 为用户的选择（`off` / `default` / 某档位，未选择时为 `default`）：默认态与显式选择默认档的 `reasoningEffort` 相同，靠 `state` 区分（双 AI 自审 S2，责任人 2026-12-25 指示增补）。SDK `ModelInfo` 已预留 `_meta`，不改 SDK。
   - 新增扩展方法 `session/set_model_reasoning`（暂名；线上方法名为 `_session/set_model_reasoning`，SDK 只把 `_` 开头的请求转给扩展分派）：参数 `{ sessionId, modelId?, think: bool, reasoningEffort?: string | null }`，`modelId` 缺省为该会话当前模型。流程：校验（档位必须在该模型数组内，否则 `invalid_params`）→ `rewrite_profile_reasoning`（经 `asyncio.to_thread` 执行，不阻塞 ACP 事件循环）→ 若 `modelId` 是该会话当前模型，调用既有 `manager.reload_settings(session_id)`（先把模型注册表从磁盘重扫再重建；不写会话 pin；回合运行中会等到回合结束再重建，该等待无时间上限，重建回执另有 60 秒超时；超时返回错误但状态已保存）→ `_send_runtime_update` → 返回 `{ sessionId, modelId, reasoning: {...} }`。
   - 作用域按模型：与 TUI 共用同一份模型 YAML；同一进程内其它会话在下一次重建时生效。
   - `ACP_EXTENSION_API_VERSION` 不变（仅在既有方法语义不兼容变更时递增）。
   - 桌面端对接说明 `desktop-acp-reasoning.md` 随本批交付（批次目录内，定制文档）。
6. **i18n**：命令描述与 man 文案因 `SlashCommandDef` 强类型而借壳 `msg()`（key 以 `aixcoding.tui.commands.description.think` / `aixcoding.tui.man.think.body` 命名，仿 `/login` 的 D2 例外）；面板选项、后缀、提示均为纯中文常量（ADR-0010）。

## 备选方案对比

### 轴一：服务端新字段落盘

| 方案 | 优点 | 缺点 | 升级冲突面（文件数×行数×耦合度，R1） | 结论 |
|---|---|---|---|---|
| **A（采纳）**：同步时写入模型 YAML 顶层定制键 | 零上游；`synced_from_server` 标记即同形态先例；loader 忽略未知键已有契约测试 | 读回需经 `read_profile_mapping`，`ModelProfile` 不携带 | 0（定制文件内） | 采纳 |
| B：给上游 `ModelProfile` 加字段 | 类型化、所有路径可见 | 触碰核心 schema，需同改 loader、serializer、模型屏表单透传、ACP 读写 | 4 个以上上游文件，耦合 schema 契约 | 否决：升级冲突面大，且 `catalog-field-mapping` 已有同类否决 |

### 轴二：记住用户选择

| 方案 | 优点 | 缺点 | 升级冲突面 | 结论 |
|---|---|---|---|---|
| **A（采纳）**：写在同一个模型 YAML 的顶层键 `reasoning_state`，同步重写时保留并重新合成 | 一个文件一次原子写入，选择与合成结果不会不一致；重启后保留；零上游 | 用户状态进入服务端拥有的文件；同步写路径需承担“保留并重新合成” | 0（定制文件内） | 采纳（选 C 后的连带调整） |
| B：定制自管的独立状态文件 | 模型 YAML 可保持纯服务端数据 | 在“写盘时合成”方案下，切换要写两个文件，出现状态文件与 YAML 不一致的时间窗，需回滚逻辑 | 0，但多一套一致性处理 | 否决 |
| C：上游 settings.yaml 新键 | 走上游设置体系 | 需改上游 settings spec、设置面板、文档；ADR-0022 已把定制配置移出 Settings | 多文件 | 否决 |

### 轴三：请求时注入

| 方案 | 优点 | 缺点 | 升级冲突面 | 结论 |
|---|---|---|---|---|
| **C（采纳）**：同步写盘时合成最终 `chat_options` | 请求链路零上游；PR #184“直接写 chat_options”思路的自然延伸；打开模型文件即可看到将发送的参数 | 用户状态进入服务端拥有的文件；合成逻辑位于目录同步写路径；切换需重写 YAML 并重载；`chat_options` 变化会改变会话兼容指纹 | 0（请求链路） | 采纳（责任人 2026-12-25 选定） |
| A：`effective_chat_options` 末尾一处显式钩子 | 全路径共用的唯一入口；服务端数据、用户选择、组合三者分离；同步路径保持被动 | 新增 1 个上游挂点文件 | 1 文件约 +6 行 | 否决：责任人更看重请求链路零上游 |
| B：HTTP 拦截器改写请求体 | 零上游 | 拦截点只见 model 字符串；每请求解析 JSON；policy 单槽需改组合注册；属静默 patch | 0，但语义耦合最深 | 否决 |
| D：上游原生的会话级选项覆盖通道 | 语义最正统 | 需改 settings、三条构建路径与持久化 | 最大 | 否决（非目标） |

### 轴四：TUI 界面

| 方案 | 优点 | 缺点 | 升级冲突面 | 结论 |
|---|---|---|---|---|
| **A（采纳）**：`/think` 选择型命令 + 状态栏标签后缀 | 不新增控件；复用上游选择型命令与建议列表；四家参考实现都有独立命令与常显状态 | 运行中不可用 | `commands.py` 约 +25、`screen.py` 约 +7 / 改 1、`model_indicator.py` 约 +11 / 改 2，均紧贴既有挂点或单个纯函数 | 采纳（责任人 2026-12-25 选定） |
| B：`/think` 打开定制对话框 | 上游再少约 10 行 | 定制侧多一个控件及其 pilot 测试 | 更少上游、更多定制 | 否决 |
| C：再加切换热键与 `/model` 内嵌第二步 | 最接近参考实现 | 需改上游绑定表及其守卫白名单、模型选择器 | 明显更大 | 否决（后续批次） |

### 轴五：ACP 透传

| 方案 | 优点 | 缺点 | 升级冲突面 | 结论 |
|---|---|---|---|---|
| **A（采纳）**：模型行 `_meta` + 新增扩展方法 | 不改 SDK；方法只需元组与分派两处；复用既有 `reload_settings` 触发重建 | 新增对外契约 | `server.py` 约 +17 | 采纳（责任人 2026-12-25 选定“按模型、契约我方提”） |
| B：`modelId$<档>` 后缀约定（ZCode 宿主做法） | 不新增方法 | 需解析后缀并向 registry 提供合成 profile 或改 resolver | 牵动模型解析链 | 否决 |
| C：新增事件与引擎控制处理器（原生会话级覆盖） | 会话级语义完整 | 需改 `foundation/events`、`controls.py`、manager，并触及封闭的会话 pin 键集合 | 4 个以上上游文件 | 否决（按模型作用域已满足需求） |

## 上游改动清单（R2；无上游改动则删除本节）

请求链路（`service/`、`orchestration/`、`kernel/`）零改动。上游改动只有 TUI 命令接线与 ACP 通道两类。

| 文件 | 改什么 | 预估行数 | 标记注释位置 |
|---|---|---|---|
| `src/chrys/app/tui/screens/main/commands.py` | `/think` 命令：`SlashCommandActionPort` 增 3 个方法（`think_options` / `current_think` / `set_think`）；`SlashCommandActions` 增 3 个带默认值的字段（沿用同 dataclass 的 workspace 字段先例，避免改动上游测试构造点）与 3 个包装方法；模块顶部 import 文案常量；命令表增 1 条 `SlashCommandDef` | 约 +25 | `# AIxCoding tui: /think`（5 处同文本，紧贴 `/login` 既有 5 处挂点） |
| `src/chrys/app/tui/screens/main/screen.py` | `_new_slash_command_actions`：lazy import `think_actions`，增 3 个 lambda 接线 | 约 +7 / 改 1 | `# AIxCoding tui: /think`（lazy import 行，相邻 lambda 共用） |
| `src/chrys/app/tui/screens/main/model_indicator.py` | `compute_model_indicator_state`：`import contextlib`；在 tooltip 组装后以 `contextlib.suppress(Exception)` 内 lazy import `model_label_suffix`，两处 `label=details.name` 改用带后缀的名字，tooltip 追加一行 | 约 +11 / 改 2 | `# AIxCoding tui: /think label suffix (src/chrys/app/aixcoding/tui/think_actions)` |
| `src/chrys/app/acp/server.py` | 模块顶部 import 定制函数（与紧邻的 `queue_notify` 同形）；`ACP_EXTENSION_METHODS` 增 `"session/set_model_reasoning"`；`_dispatch_ext_method` 增一个分支（取参、调用定制函数、`_send_runtime_update`、返回）；`_session_model_state` 每行经定制函数填 `_meta` | 约 +19 | `# AIxCoding acp: model reasoning passthrough (src/chrys/app/aixcoding/acp/reasoning)`（3 处：import、方法元组、分派）与 `# AIxCoding acp: model reasoning passthrough meta (src/chrys/app/aixcoding/acp/reasoning)`（1 处；同文件两行登记需不同锚前缀，见 plan.md 挂起与备忘） |
| `src/chrys/app/acp/doc/frontend-api.md` | Session control 表增 1 行；Session models 节追加 `_meta.chrys.reasoning` 说明与方法契约段（含线上方法名 `_session/set_model_reasoning` 的说明） | 约 +19 | `<!-- AIxCoding acp: model reasoning passthrough -->` |
| `locales/chrys.pot` | `scripts/i18n.py extract` 生成 2 条（命令描述、man 正文） | 生成产物（机械） | 已在 `_common.MARKER_EXEMPTIONS` |
| `locales/zh-Hans/LC_MESSAGES/chrys.po` | 上述 2 条的中文翻译 | 登记产物（机械） | 已在 `_common.MARKER_EXEMPTIONS` |
| `tests/foundation/i18n/_catalog_oracle_ids.py` | 固定 id 集合增 2 个 key | +2 | `# AIxCoding tui: /think keys` |
| `tests/app/tui/screens/test_slash_commands.py` 等上游 TUI 测试 | 仅当实现触及其钉死断言时跟随（调研未发现钉死命令清单的用例，预计不改） | +0–15（若改） | `# AIxCoding tui: /think ...`（若改） |
| `tests/app/acp/test_server_extensions.py` | 可选：为 `_meta.chrys.reasoning` 增一条断言（能力钉死测试自动通过，无需修改） | +0–10（若改） | `# AIxCoding acp: model reasoning passthrough ...`（若改） |

R1 自查（必答）：

- **能否完全不改上游？** 请求链路能，本设计即零改动。不能绕开的两处：① slash 命令、端口与其接线是上游 `MainSlashCommandRegistry` 的固定结构，运行时注入注册表属静默 patch；② ACP 方法必须在 `initialize` 通告且被能力钉死测试扫描到。
- **业务逻辑是否已全部外置？** 是。字段规范化、用户状态保留、`chat_options` 合成、单文件重写、命令选项与校验、标签后缀、ACP 校验与 payload 均在定制包；上游只留 import、端口成员声明与调用。
- **接线点是否已最小化？** 是。`commands.py` 与 `screen.py` 的接线落在 `/login` 既有挂点同一批位置（Protocol、dataclass、包装方法、命令表、`_new_slash_command_actions`），不新增冲突区；ACP 落在既有元组、分派链与单一组装函数。
- **逐行归属**：`commands.py` 25 行中 12 行是端口三件套的声明与转发（上游结构的必要开销），10 行为命令定义与文案 import，3 行为分隔空行；`screen.py` 7 行为 import 拆行与 lambda 接线；`model_indicator.py` 11 行为守卫、取后缀与两处 label 改用；`server.py` 19 行中 3 行为 import、其标记与分隔空行、2 行为方法声明及其标记、12 行为分派样板及其标记（与 `session/set_config_option` 同形）、2 行为模型行组装。无一行是可以挪进定制包的业务逻辑。
- **硬约束**：降级可接受的挂点对定制包的 import 为函数内 lazy + `contextlib.suppress(Exception)`（`model_indicator.py`）；结构性接线失败应显式呈现，用模块顶部直接 import、不吞错（`commands.py` 顶部 import 的是文案常量，与 `/login` 同形；`server.py` 顶部 import 分派所需的函数，与紧邻的 `queue_notify` 同形）；`screen.py` 的 lazy import 属接线形式而非降级手段。直接依赖、显式小 diff，标记注释按 R3。

## 对上游隐式行为的假设

1. **`chat_options` 原样透传**：`parse_chat_options` 解析 JSON（`options.py:166-195`）→ `effective_chat_options` 保留 `extra_body` 与顶层键（`options.py:230-310`）→ `build_request` 仅剔除 `_NOT_FORWARDED`（`chat_completions/request.py:41`、`:59`）→ SDK 把 `extra_body` 摊平为请求体顶层。失效表现：网关收不到 `think` / `reasoning_effort`。验证：行为锚定测试从模型 YAML 起，经真实 loader、`effective_chat_options`、`build_request` 与真实 SDK 向回环服务发请求，断言请求体顶层键。
2. **TUI 手动重载会重扫模型文件并重建**：`on_settings_reload` 在 `manual` 分支执行 `ProfileReload(...).scan`（`controls.py:755-760`；`service/profiles/reload.py:74-90`，文件指纹变化即重读），`reject_running=manual`（`controls.py:568-587`）即运行中被拒；`_start_manual_reload` 在工作流模式、主题编辑器打开时拒绝（`screen.py:2950-2957`）。失效表现：切换后引擎仍用旧选项。
3. **ACP `reload_settings` 先重扫磁盘再重建**：`_reload_settings_locked` 调 `load_all()` 后发布非手动 `SettingsReload(follow_process_model=False)`（`session_manager.py:1387-1431`），不写会话模型 pin。失效表现：ACP 会话不按新状态运行。
4. **registry 按 id 覆盖**：`register` 以 `profile.id` 为键覆盖（`registry.py:72-80`），重扫后同 id 的新 profile 对象生效。失效表现：重载后仍读到旧对象。
5. **同步每次整体重写服务端拥有的 YAML**（`catalog.py:443-445`，指纹只是记录不是跳过机制）→ 用户状态必须由同步在重写时保留并重新合成。失效表现：用户选择每 15 分钟被冲掉。
6. **写盘前已读取每个既有的服务端拥有文件**：`_server_owned_names` / `_probe_server_marker` 经 `read_profile_mapping` 读完整映射（`catalog.py:862-901`）→ 保留用户状态不增加磁盘读取。失效表现：无（仅性能）。
7. **`_publish` 经 `install_snapshot` 整体替换 registry 的 profile**（`registry.py:152-168`；`catalog.py:1346-1368`）→ 安装的快照必须是合成后的 items。失效表现：运行中进程的 registry 与磁盘不一致。
8. **运行中的引擎保持构建时配置，同步回调不触发重建**（catalog-sync 批次假设 7）→ 切换后显式重载。
9. **loader 忽略模型 YAML 的未知顶层键**（`loader.py:202-272` 逐键显式读取；`read_profile_mapping` 保留未知键，`file_scan.py:33-43`），`synced_from_server` 即靠此存在。失效表现：模型加载报错。
10. **`profile_to_dict` 省略等于默认值的字段**（`serializer.py:21-41`）→ 单文件重写必须经与同步相同的写入器，才能与同步写出的文件逐字节同形。
11. **会话兼容指纹包含 `chat_options` 哈希**（`service/session/persistence.py:145-165`）→ 切换会改变指纹；只用于 Responses 服务端续接的兼容判定，本网关为本地存储。失效表现：恢复旧会话时出现指纹不一致提示。
12. **LAST_WORDS 的三条请求路径**：扩展正式请求与独立旁路调用沿用正式请求的选项（`kernel/client.py:596-654`，`side_options = dict(self._options)`），携带 `think`；只有第三级兜底经白名单过滤，丢掉整个 `extra_body`、保留顶层 `reasoning_effort`（`last_words.py:123-147`、`:1924-1932`）。已知行为：兜底调用在“关闭”态与默认态不带 `think`，由服务端按模型默认处理；责任人 2026-12-25 裁决沿用现有逻辑，不改动。
13. **ACP SDK `ModelInfo.field_meta`（alias `_meta`）为协议保留的扩展位**（`acp/schema.py:794-812`）。失效表现：客户端读不到 `_meta.chrys.reasoning`。
14. **选择型命令的 `subcommands` 在调用时求值、`initial` 只用于初始高亮、`action(arg)` 收到原始参数串且不校验成员**（`commands.py:794-853`；`suggestions.py:1360`、`:1556`、`:1591`）。失效表现：选项过期或非法值未被拦截；校验由定制函数负责。
15. **模型标签为纯 `str`，宽终端 26 格、窄终端 12 格后省略号截断**（`status_bar.py:63`、`:65`、`:496-500`；10 格是 profile 标签 `_NARROW_PROFILE_TAG_CELLS`，不是模型标签）。失效表现：后缀被截断；完整文案在 tooltip。
16. **回合运行中上游拒绝切换模型**（`screen.py:2906-2924`）。本批 `/think` 与之一致（`allow_while_running=False`）。
17. **ACP 能力钉死测试按 AST 比对元组与分派字面量**（`tests/app/acp/test_server_capabilities.py:34-97`），`ACP_EXTENSION_API_VERSION` 仅在不兼容语义变更时递增（`server.py:207-212`）。失效表现：新增方法未通告。
18. **`ModelCatalog` 为冻结 dataclass，`parse_catalog` 的无版本号重建逐字段重造**（`catalog.py:198-207`、`:649-653`）。失效表现：新字段在重建时丢失。

## 定制点登记预告

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
|---|---|---|---|---|---|---|
| model-reasoning-effort:think-command | src/chrys/app/tui/screens/main/commands.py | AIxCoding tui: /think | 5 | `SlashCommandActionPort`；`SlashCommandActions`；`MainSlashCommandRegistry.build`；`SlashCommandDef(action, subcommands, initial, allow_while_running)` | 低：上游调整命令端口结构时跟随 | 〔上游等价〕上游命令表原生提供思考开关与强度选择 |
| model-reasoning-effort:think-command-wiring | src/chrys/app/tui/screens/main/screen.py | AIxCoding tui: /think | 1 | `MainScreen._new_slash_command_actions` | 低：上游改命令动作构造处时跟随 | 随 `think-command` |
| model-reasoning-effort:model-label-suffix | src/chrys/app/tui/screens/main/model_indicator.py | AIxCoding tui: /think label suffix | 1 | `compute_model_indicator_state` 两处 `label=details.name`（active / locked） | 低：上游重排指示器状态机组装时跟随 | 〔上游等价〕上游模型标签原生显示思考状态 |
| model-reasoning-effort:acp-set-reasoning | src/chrys/app/acp/server.py | AIxCoding acp: model reasoning passthrough | 3 | 模块顶部 import；`ACP_EXTENSION_METHODS`；`_dispatch_ext_method`；参数 helper `_string_param` / `_bool_param` / `_optional_string_param`；`AcpSessionManager.reload_settings` | 低：上游改分派结构或 manager 重载签名时跟随 | 〔上游等价〕ACP 原生提供按模型的思考状态设置 |
| model-reasoning-effort:acp-model-meta | src/chrys/app/acp/server.py | AIxCoding acp: model reasoning passthrough meta | 1 | `_session_model_state`；`acp.schema.ModelInfo.field_meta`；`AcpSessionManager.list_model_profiles` | 低：上游改模型列表组装时跟随 | 随 `acp-set-reasoning` |
| model-reasoning-effort:acp-doc | src/chrys/app/acp/doc/frontend-api.md | AIxCoding acp: model reasoning passthrough | 1 | 文档与 `server.py` 的同步约定 | 低：纯文档 | 随 `acp-set-reasoning` |
| model-reasoning-effort:i18n-oracle-ids | tests/foundation/i18n/_catalog_oracle_ids.py | AIxCoding tui: /think keys | 1 | 纯注释 marker（i18n id 固定集） | 低：随命令 msg 变更 | 随 `think-command` |
| model-reasoning-effort:think-man-index | tests/app/tui/i18n/test_command_suggestions_i18n.py | AIxCoding tui: /think man index expectation | 1 | `MainSlashCommandRegistry.build`；`ManPageDialog._render_page`（`/man` 索引页完整等值断言） | 低：上游调整 man 索引格式或命令清单时跟随 | 随 `think-command` |

## 风险与最坏情况

- **用户状态进入服务端拥有的文件**（选 C 的既定取舍）：缓解为单一事实来源——`reasoning_state` 与合成结果同在一次原子写入里落盘；同步每次重写都从既有文件保留状态并按最新声明重新合成。模型管理屏与 ACP 对这些文件的拒绝改删规则不变，只有目录同步自己的写入器会写它们。
- **合成逻辑位于同步写路径**：防御式实现——读用户状态失败按“未选择”处理，单个 profile 合成异常回落为现状值并记 detail，同步不失败；测试用故障注入断言同步仍成功。
- **切换 = 文件重写 + 重载**：重写两阶段原子；`/think` 先确认空闲再写，避免文件已改而引擎未重建；重载在罕见场景被拒（工作流模式、主题编辑器打开）时状态已保存，下一次重建生效。ACP 在回合运行中调用会等到回合结束（无时间上限），重建回执 60 秒超时后返回错误但状态已保存。
- **registry 与磁盘一致性**：`_publish` 必须安装合成后的快照（假设 7），否则运行中的 TUI 进程会在下一次重建时回到未合成的值；测试断言 registry 中的 `chat_options` 与磁盘一致。
- **跨进程生效窗口**：思考状态存模型文件。另一个 iCode 进程（如同时在运行的 TUI）要等它自己重载（`/reload`）或下一次目录同步之后，请求侧才用新状态；在那之前它的状态栏标签可能已显示新状态（标签直接读文件）。已写入 `desktop-acp-reasoning.md`。
- **服务端删除模型或关闭其思考开关**：同步删除该文件，或整体重写为不带档位声明的形态，`reasoning_state` 随之消失；该模型重新出现时按未选择处理。
- **会话兼容指纹随切换变化**（假设 11）：只影响 Responses 服务端续接的兼容判定，本网关为本地存储。
- **请求体形状未经真实抓包**：来自代码注释。实施第一步先写“YAML → 真实 loader → 请求体”的行为锚定测试；若假设不成立，只需调整合成出来的 JSON 形状。
- **后缀被截断**：模型名很长或窄终端时后缀不可见；完整文案在 tooltip，`/think` 面板始终可见当前值。
- **服务端调整档位数组**：记忆的档位不在新数组内时，同步重新合成为默认值并记 detail；TUI 与 ACP 读到的都是最新数组。
- **LAST_WORDS 兜底路径**：“关闭”态与默认态下，该兜底调用不带 `think`，由服务端按模型默认处理（假设 12）；责任人裁决沿用现有逻辑，属已知边界。
- **桌面端契约未定**：方法名与字段名为暂定；对接说明随批交付，定稿前以本设计的名称实现，改名只影响字符串常量与文档。
- **最坏情况**：合成的 `chat_options` 不被网关接受时，该模型的请求报错；回滚 = 还原本批 diff，下一次同步把 `chat_options` 重写为现状值，残留的顶层键被 loader 忽略并在同步时消失。

## ADR 判定

1. 有被认真考虑但否决的备选方案？**是**——五个轴各有被否决方案（见备选方案对比；请求时注入的 A 案与 B 案为被否决项）。
2. 撤销代价高？**是**——数据格式（模型 YAML 的三个顶层定制键与合成后的 `chat_options`）与对外契约（ACP 扩展方法与 `_meta.chrys.reasoning`）。
3. 约束未来工作模式，后来者会问“为什么”？**是**——思考请求参数只经目录同步的写入器合成，不在请求链路加钩子、不在 HTTP 层改写；用户状态存在模型 YAML 里并由同步保留；ACP 透传走扩展方法而非 model id 后缀。
4. 依赖上游非公开接口或行为？**是**——假设 1–18 均为非公开行为，已逐条登记；其中 1、2、5、7、9、10 配行为锚定测试；3（ACP `reload_settings` 先重扫再重建）依赖真实引擎，定制单测以 manager 桩覆盖分派，重扫与重建本身以脚本对真实引擎的端到端验证覆盖（2026-12-28，见 `verification.md`）；其余以升级核对与手工验证覆盖。

→ 出全局 ADR：`standards/adr/model-reasoning-effort--sync-composed-chat-options.md`。
