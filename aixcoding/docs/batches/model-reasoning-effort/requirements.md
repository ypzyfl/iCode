# 需求：按模型的思考模式开关与思考强度选择（model-reasoning-effort）

> 活文档：随时更新、不签认（git 留痕）；意图确认由 design 签认承载。

## 背景与问题

服务端 dispatch 接口（`/llm/api/v1/continue-config/dispatch`）在模型项的 `completionOptions` 中新增两个字段：

- `reasoningEffort`：该模型接受的思考等级数组。数组为空表示该模型不支持分级，客户端不得传 `reasoning_effort`。
- `defaultReasoningEffort`：该模型的默认思考等级。

请求侧规则（服务端文档）：

- `think` / `reasoning`（布尔）是思考开关。发起请求时无论开启还是关闭都必须传：开启传 `true`，关闭传 `false`。
- `reasoning_effort`（字符串）是档位，可以不传：开启而不指定档位时，服务端按该模型的默认等级处理；一旦传入，档位优先级最高，覆盖 `think` 与默认等级。
- 取值以 dispatch 返回的数组为准，一切以服务端返回的数据为准；档位中已删除 `none`，关闭只由 `think=false` 表达。

iCode 现状：

- 目录同步（PR #184，`madr/2026-12-15-model-catalog-reasoning-think.md`）只在 `completionOptions.reasoning` 为字面 `true` 时写入 `chat_options = '{"extra_body":{"think":true}}'`；新增的两个字段当前在 `translate_models_payload()` 的别名表处被静默丢弃。
- 因此思考模型恒为“开启 + 服务端默认档”：用户既不能关闭，也不能选择强度。
- TUI 没有任何入口；iCode 作为引擎侧经 ACP 被桌面端使用时，也没有传递思考状态的通道（ACP 模型列表每行只有 `modelId / name / description`）。
- 上游 iCode 没有“思考强度”概念，唯一通道是模型 profile 的 `chat_options` 透传。

## 目标与非目标

- **目标**
  1. 落盘：目录同步把 `reasoningEffort`、`defaultReasoningEffort` 写入每个服务端下发模型的 YAML。命名沿用既有落盘规则（下划线）：`reasoning_efforts`、`default_reasoning_effort`。
  2. 请求：按用户选择传递参数。
     - 关闭：`extra_body.think = false`，不带 `reasoning_effort`。
     - 开启：`extra_body.think = true`，带 `reasoning_effort = <档>`；不指定档位或数组为空时只带 `think = true`、不带 `reasoning_effort`。
     - `reasoning` 为字面 `false` 的模型：`extra_body.think = false`，不提供思考入口。
  3. 记忆：按模型记住用户的选择；切换模型时，思考状态随模型切换；TUI、ACP、无头 `run` 共用同一份记忆，重启后保留。
  4. TUI：`/think` 命令查看与设置；状态栏模型标签显示当前档位或“思考关闭”。
  5. ACP 引擎侧透传：模型列表每行携带档位数组、默认档与当前状态；新增一个扩展方法供桌面端设置某模型的思考状态，发起调用的会话立即重建生效。
  6. 对齐成熟 CLI 的共同模式（Claude Code、OpenCode、Codex、Qwen Code）：档位表随模型走，独立命令加常显状态，按模型记忆，关闭是独立于档位的维度，切换对下一回合生效。
- **非目标**
  - 不给上游 `ModelProfile` 增加字段；不改上游模型配置屏与模型选择器。
  - 不实现切换热键、“仅本会话”作用域、在 `/model` 选完模型后弹档位第二步。
  - 不支持细粒度整数档位 `chat_template_kwargs.reasoning_effort`。
  - 不为用户自建（非服务端下发）模型提供思考开关，仍可手写 `chat_options`。
  - 不新增 headless / ACP 的启动参数（如 `--effort`）。
  - 除“字面 `false` 落盘 `think:false`”这一项扩展外，不改变 `completionOptions.reasoning` 的既有落盘规则。
  - 不改用户手册（`docs/` 与 `aixcoding/manual/` 由手册负责人同步）；本批向桌面端交付一份对接说明。

## 用户场景

1. 用户在 TUI 使用 DeepSeek V4.1，想省额度：输入 `/think` 选“关闭”。状态栏模型标签变为“… · 关闭”，下一回合的请求体带 `think:false`、不带 `reasoning_effort`。重启后仍是关闭。
2. 同一用户切到 Qwen 3.6（档位数组为空）：`/think` 只列出“关闭 / 开启”，不出现档位；切回 DeepSeek V4.1 时恢复为“关闭”。
3. 用户执行 `/think high`：下一回合请求体带 `think:true` 与 `reasoning_effort:"high"`；状态栏显示“… · high”。
4. 桌面端经 ACP 使用 iCode：从模型列表的 `_meta` 读到档位并渲染开关，调用扩展方法把 DeepSeek V4.1 设为 `high`。之后用户在 TUI 打开同一模型，状态栏显示“… · high”。

## 验收标准

- [ ] 1. 目录同步后，`completionOptions` 带 `reasoningEffort` / `defaultReasoningEffort` 的下发模型，其 YAML 含 `reasoning_efforts`（去重保序的非空字符串数组）与 `default_reasoning_effort`。缺失或畸形的值被丢弃并记 detail 日志；`default` 不在数组内时忽略该字段并记 detail 日志；数组为空时不写 `default_reasoning_effort`。
- [ ] 2. 思考关闭：模型 YAML 的 `chat_options` 为 `{"extra_body":{"think":false}}`；经上游选项入口后，请求选项 `extra_body.think is False` 且不含 `reasoning_effort`。
- [ ] 3. 思考开启 + 指定档位：模型 YAML 的 `chat_options` 为 `{"extra_body":{"think":true},"reasoning_effort":"<档>"}`；经上游选项入口后，请求选项 `extra_body.think is True` 且 `reasoning_effort == <档>`。
- [ ] 4. 默认态：模型 YAML 的 `chat_options` 与现状逐字节一致（`{"extra_body":{"think":true}}`，不含 `reasoning_effort`）；档位数组为空的模型在开启时不带 `reasoning_effort`。
- [ ] 5. `reasoning` 缺失或为非布尔值的模型、用户自建模型不受影响；合成出现异常时该模型回落为现状值并记 detail 日志，同步不失败。
- [ ] 6. 用户选择保存在该模型 YAML 的 `reasoning_state`，目录同步整体重写时保留并重新合成，进程重启后保留；切换模型后，新模型按自己的记忆生效。记忆的档位不在服务端最新数组中时回落为默认态，并记 detail 日志。用户切换写出的文件与同步写出的文件逐字节同形。
- [ ] 7. `/think` 出现在 slash 命令表。无参时列出可选项并标记当前值；带参时直接设置；非法档位被拒绝并提示。档位数不超过 1 时只列“关闭 / 开启”；档位数不少于 2 且声明了默认档（默认档在档位数组内）时不列“默认”项，未选或状态为 `default` 时面板直接选中默认档（`/think default` 不再是合法值）；未声明默认档时保留“默认”项。非思考模型执行时提示当前模型不支持思考设置。
- [ ] 8. 状态栏模型标签的后缀：关闭时为 ` · 关闭`；开启时为 ` · <档>`（默认态显示服务端默认档，档位未知时为 ` · 思考`）；非思考模型不追加后缀。分隔点前后各一个空格。tooltip 带一行完整文案。
- [ ] 9. ACP：`session/new` 与 `session/load` 返回的 `models.availableModels[i]._meta.chrys.reasoning` 含档位数组、默认档与当前状态；非思考模型不携带该键。
- [ ] 10. ACP 扩展方法：设置后返回生效状态，发起调用的会话重建并以新状态运行；非法参数返回 `invalid_params`；方法在 `initialize` 的能力通告中声明，能力钉死测试保持通过。
- [ ] 11. 每个上游 anchor 都有行为锚定测试（真调上游符号、断言行为，不 mock 锚点本身）；真实 HTTP 请求体的形状（`think` 与 `reasoning_effort` 落在请求体顶层）有测试证据。
- [ ] 12. 门禁全绿：ruff check / format、ty 三平台、i18n 检查、`check_docs.py --closure`、`gen_customizations.py --strict`、`check_r2_diff.py`、`check_r3_markers.py`、`verify.py --smart`。
- [ ] 13. `completionOptions.reasoning` 为字面 `false` 的模型，YAML 的 `chat_options` 为 `{"extra_body":{"think":false}}`，不带档位声明，`/think` 提示不支持；`reasoning` 缺失或为非布尔值时不写 `chat_options`，与现状一致。

## 开放问题

- 责任人答复中的“deepseek v4 和 4.1false”，按“DeepSeek V4 与 DeepSeek V4.1（示例中的 V4.1 Flash）”理解，待责任人确认。内网实际模型集为 Qwen 3.6（档位数组为空）、DeepSeek V4、DeepSeek V4.1；glm 不在内网，文档中的 glm 例外无需处理。
- ACP 扩展方法名与 `_meta` 字段名为暂定（`session/set_model_reasoning`、`_meta.chrys.reasoning`），待与桌面端商定后定稿；对接说明随本批交付。
- 命令名 `/think` 为暂定（参考实现多用 `/effort`）。
- 责任人 2026-12-25 重申：请求无论开启还是关闭都必须传 `think`。两项均已裁决（责任人 2026-12-25）：
  - `completionOptions.reasoning` 为字面 `false` 的模型补传 `think:false`（验收标准 13）；缺失或非布尔值维持不带。
  - LAST_WORDS 沿用现有逻辑，不改动：其兜底路径经上游白名单过滤，在“关闭”态与默认态不带 `think`，由服务端按模型默认处理；另两条路径沿用正式请求的选项，本就携带。
