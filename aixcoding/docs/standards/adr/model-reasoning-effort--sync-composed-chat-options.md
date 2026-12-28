# ADR-model-reasoning-effort--sync-composed-chat-options：思考状态存模型 YAML，由目录同步在写盘时合成 chat_options

<!--
签认规则（R10）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认后修改正文需重新签认；被取代时由新 ADR 回指，本文状态行改为：被取代（被 ADR-<batch-slug>--<decision-slug> 取代）——括号内即后继 ID（check_docs 按此格式校验）。
校验：uv run python aixcoding/tools/check_docs.py
-->

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-28
- 确认意见：无特殊意见

> 本文为决策时点快照；现行规则以 `DEVELOPMENT.md` R1（非侵入优先）与 `DIRECTORY.md` §3（按 tier 落位）为准。

## 背景

服务端 dispatch 在模型的 `completionOptions` 中新增 `reasoningEffort`（该模型接受的思考档位数组）与 `defaultReasoningEffort`（默认档），并要求客户端按用户选择传递 `think`（布尔，无论开启还是关闭都要传）与 `reasoning_effort`（档位）。iCode 现状是：思考模型恒为“开启 + 服务端默认档”，用户不能关闭也不能选强度；TUI 没有入口；作为引擎侧经 ACP 被桌面端使用时也没有传递通道。上游 iCode 没有“思考强度”概念，唯一通道是模型 profile 的 `chat_options` 透传。

约束：

- 目录同步每次都整体重写服务端拥有的模型 YAML，同步之外写入这些文件的内容每 15 分钟会被冲掉。
- 请求选项只在引擎构建期由 `effective_chat_options(profile)` 求值，该函数只拿到 `ModelProfile`，上游没有会话级或回合级的 chat options 覆盖通道。
- 责任人要求上游改动少而集中，优先新增定制包、经导入形式接线；比较“请求入口钩子”与“同步写盘时合成”两案后，选定后者（请求链路零上游）。
- ACP 侧作用域为“按模型”，契约由我方提出。

## 决策

1. **落盘**：服务端声明的档位与默认档由目录同步写入模型 YAML 的顶层定制键 `reasoning_efforts`（字符串数组）与 `default_reasoning_effort`，与既有 `synced_from_server` 标记同处注入；上游 `ModelProfile` 与 loader 对这些键无感知。不给上游 `ModelProfile` 增加字段。`completionOptions.reasoning` 为字面 `false` 的模型落盘 `chat_options = {"extra_body":{"think":false}}`；`reasoning` 缺失或为非布尔值时仍不写。
2. **记忆**：用户选择写在同一个模型 YAML 的顶层键 `reasoning_state`（取值 `off | default | <档>`，未选择时不写该键）。目录同步每次重写文件时保留该状态，并按最新声明校验与重新合成。不设独立状态文件，不进上游 settings。
3. **请求侧**：请求链路零上游改动。`chat_options` 由目录同步的唯一写入器在写盘时合成：未选择或 `default` 写 `{"extra_body":{"think":true}}`（与此前逐字节一致）；`off` 写 `{"extra_body":{"think":false}}`；指定档位且仍在数组内时写 `{"extra_body":{"think":true},"reasoning_effort":"<档>"}`；档位失效回落默认并记 detail 日志。用户切换时经同一写入器原子重写该文件，再触发重载。不在上游 `effective_chat_options` 加钩子，不在 HTTP 层改写请求体。
4. **入口**：TUI 为 `/think` 选择型命令加模型标签后缀，切换后走 `/reload` 同一路径的手动重载；ACP 为模型列表每行的 `_meta.chrys.reasoning` 加扩展方法 `session/set_model_reasoning`（线上方法名 `_session/set_model_reasoning`），重建经上游既有的 `reload_settings`。不以 model id 后缀编码档位，不新增引擎事件或会话 pin 键。

## 理由

- **为什么请求链路选“同步写盘时合成”而不是“入口钩子”**：两案落到网关的请求体相同。入口钩子的优点是服务端数据、用户选择与组合三者分离、同步路径保持被动，代价是新增一个上游挂点文件；责任人更看重请求链路零上游，且本方案是 PR #184“直接写 `chat_options`”既有思路的延伸——打开模型文件即可看到将发送的参数。由此接受三项代价：用户状态进入服务端拥有的文件；合成逻辑位于目录同步的写路径；切换会改变会话兼容指纹。
- **为什么不用 HTTP 拦截器改写请求体**：拦截点只知道 model 字符串、看不到 profile 身份；每个请求都要解析再序列化 JSON；既有 policy 是单槽，需改成组合注册；属于静默 patch，升级时语义冲突最难发现。
- **为什么不把用户选择放在独立状态文件**：在“写盘时合成”之下，切换要写两个文件，状态文件与模型 YAML 之间出现不一致的时间窗并需要回滚逻辑；同步本来就要在每次重写时读回用户选择，放在同一个文件里一次原子写入即可，且选择与合成结果永不分离。
- **为什么不改上游 `ModelProfile`**：需同改 schema、loader、serializer、模型屏表单透传与 ACP 读写，升级冲突面最大；而服务端声明的数据只有定制代码消费。`synced_from_server` 标记已证明“顶层定制键 + loader 无感知”可行并有契约测试。
- **为什么重写必须经过同步的同一写入器**：`profile_to_dict` 省略等于默认值的字段，另行拼装 YAML 会与同步写出的文件不同形；同一写入器保证用户切换写出的文件与下一次同步写出的逐字节一致。
- **为什么重载用手动重载 / `reload_settings`**：只有它们会在重建前重扫模型目录，读到重写后的文件；非手动重载不重扫，引擎会继续用 registry 里的旧对象。重新 pin 同一模型会让会话从此不再跟随进程默认模型，是与“只改思考状态”无关的副作用，不用。
- **为什么 `reasoning: false` 的模型也落盘**：责任人要求请求无论开启还是关闭都传 `think`；`false` 只有“关闭”一种状态，补传与之一致且不增加上游改动。`reasoning` 缺失或为非布尔值时无法判断模型是否支持思考，贸然传 `false` 可能关掉本该有的思考，故维持不写。这扩展了 PR #184“仅字面 `true` 落盘”的规则，范围仅限字面 `false`。
- **为什么状态按模型而不按会话**：需求是“按模型记住、切换模型时跟随”；按会话需要改上游封闭的会话 pin 键集合与引擎控制逻辑，改动面明显变大，且 `effective_chat_options(profile)` 拿不到会话身份。

## 后果

- 目录同步的写入器成为模型 YAML 的唯一写入者，承担“保留用户状态并重新合成”；实现须防御式：读状态失败按未选择处理，单个 profile 合成异常回落现状值并记 detail，同步永不因此失败。`_publish` 安装到 registry 的快照必须是合成后的内容。
- 用户切换后必须显式重载才生效：TUI 走 `/reload` 路径（运行中被拒，故 `/think` 先确认空闲），ACP 走 `reload_settings`（运行中等到回合结束再重建，该等待无时间上限；重建回执 60 秒超时）。
- 实施的第一步是行为锚定测试：从模型 YAML 起，经真实 loader、`effective_chat_options`、`build_request` 与真实 OpenAI SDK 向回环服务发请求，验证“`extra_body` 被摊平为请求体顶层”。
- 升级 iCode 上游时须核对设计文档登记的 18 条隐式行为假设，尤其是重载是否仍重扫模型目录、`install_snapshot` 的整体替换语义、loader 对未知键的处理。
- 以后新增“按模型的用户偏好”沿用“模型 YAML 顶层定制键 + 同步写入器合成 + 重载生效”的形态，不改 `ModelProfile`，不在请求链路加钩子。
- ACP 扩展方法与 `_meta` 字段为对外契约，名称待与桌面端商定；定稿前按暂定名实现，改名只涉及字符串常量与文档。对接说明随批次交付。
- 已知边界：LAST_WORDS 的兜底路径经上游白名单过滤，不带 `extra_body.think`，在“关闭”态与默认态下由服务端按模型默认处理；另两条路径沿用正式请求的选项，本就携带。责任人裁决沿用现有逻辑，不改动上游。
- 运行中切换思考状态、切换热键、在 `/model` 选完模型后弹档位，均不在本决策范围，留给后续批次。
