# 测试方案：升级至 iCode v0.41.0

## 测试范围与策略

以合并前 `94acea8b` 为定制行为基准，以上游 `03f6e411` 为新增行为基准。
使用临时账号目录、模型目录及本地网关替身，直接调用被验证的宿主符号。新增回归放在定制测试目录。

## 覆盖矩阵

| 验收标准 | 测试入口 | 通过条件 |
|---|---|---|
| A1 版本与来源 | 合并中查看 MERGE_HEAD，提交后核对父提交及与 origin/main_iCode 的共同祖先。执行 `uv lock --check`、`uv run aixcoding-cli --version` | 正式版 SHA 正确，版本 0.41.0，锁文件一致 |
| A1、A3 构建 | `uv build` 后用 `uv run python scripts/check_wheel.py` 检查本轮实际 wheel 文件 | 单一命令 aixcoding-cli，逐文件核对定制手册、jiuwenbox 引擎和策略 YAML |
| A2 结构 | `git diff --check`、`git ls-files -u`，对照 design 的 R2 表与定制登记报告，完整阅读合并后的接线 | 无未合并项和冲突标记，所有定制点有处理记录 |
| A3 CLI 与沙箱 | `tests/app/cli/test_app.py`、`tests/foundation/sandbox/test_startup_configuration_runtime.py`、`aixcoding/tests/logging_coverage/` | 核查沙箱先于定制启动，run、acp、TUI、serve、sandbox 参数正确，启动任务仅运行一次 |
| A3 模型 | `aixcoding/tests/catalog/test_catalog_sync.py`、`aixcoding/tests/catalog/test_read_only_gate.py`、`tests/app/tui/screens/test_models_dialog_deletion.py`、`tests/app/acp/test_session_manager_profiles.py` | 真实 registry 和临时 YAML 验证服务端、插件与用户模型共存，见下节 |
| A3 网关与队列 | `aixcoding/tests/auth/`、`aixcoding/tests/llm/test_gateway_status_v2.py`、`aixcoding/tests/llm/test_model_queue_cancel.py`、`aixcoding/tests/llm/test_model_queue_progress.py`、`aixcoding/tests/acp/test_queue_notify.py`、`aixcoding/tests/tui/test_queue_status_retry_card_chain.py` | 最终模型头与登录凭据正确，无 trace 和循环持有 trace 时仍能上报网关码。队列通知去重，取消与状态恢复正确 |
| A3 TUI 与技能 | `tests/app/tui/i18n/test_command_suggestions_i18n.py`、`aixcoding/tests/skills/test_aixcoding_skill_paths.py`、`aixcoding/tests/diagnostics/test_panel_anchor.py` | 登录和插件命令均可调用，逻辑配置目录、桌面共享目录和 F6 日志页正确 |
| A3 品牌和工具行为 | `aixcoding/tests/branding/test_branding_runtime.py`、`tests/orchestration/invoker/test_runtime_recipes.py`、`tests/service/agent_middleware/test_extension_tool_hooks.py` | 正常收集，自动和手动压缩提示均无品牌自称，子代理提示隔离，扩展失败消息与返回结果分别符合契约 |
| A4 治理 | 按升级手册 §4 执行 check_docs --closure、check_import_boundaries、gen_customizations --strict、check_r2_diff、check_r3_markers | 合并中核对正式版与合并结果，提交后以新 merge-base 运行 R2/R3。报告中逐项解释登记数量变化 |
| A4 静态与生成物 | Ruff check --no-fix、format --check、ty 三平台、i18n check、`uv run python -m tests.support.trajectory_wait_inventory` | 检查通过，核对重开等待项与规则，再次生成无意外变化 |
| A5 全量与交付 | `uv run python aixcoding/tools/verify.py --full`、手工验证、self-review.md、PR checks | 分别记录上游和定制测试结果。处理新增回归，复核基线失败。AIxCoding quality gate 和 AIxCoding upstream gate 均通过 |

## 异常与降级路径

- 用户模型用异名 `.yml`、同 ID 的 `.yaml` 和 `.yml`、只有内存记录、同服务端 ID 等场景。
  执行 apply_catalog → _publish → source_paths → 删除 → 重新加载，验证全部目标来源与其他文件内容。
  验证快照替换只增一次 revision，未传来源的旧调用可用，插件模型仍可选，刷新后服务端模型仍受保护。
- F4 选中用户模型后模拟后台接管，再保存或删除。TUI 与 ACP 都必须在首次写盘前拒绝。验证空列表、隐藏的默认模型和账户目录切换。
- 以 extra_body 覆盖模型名，覆盖空值和非法类型。验证终态请求头与登录、登出、凭据读取失败时的降级。
  验证取消排队、重试、恢复会话期间的状态展示和失败上报次数。

## 自查增补的回归验证

| 场景 | 验收条件 |
|---|---|
| B1 插件绑定 | 用临时凭据和内存 HTTP 传输驱动正式客户端，覆盖 Chat、Responses 和 Anthropic。登录状态、混合大小写的 token 头、可选拦截策略和重试均不得引入登录凭据，保留绑定密钥与请求追踪头 |
| B1 取消排队 | 插件收到排队帧后中断，取消端点零调用。相同主机的普通模型按原有凭据优先级和尝试 ID 正常取消 |
| B2 陈旧来源 | 同步覆盖异名来源后，旧注册表通过 ACP 和 F4 发起删除均失败。对比全部文件内容，确认无误删、未移除目标注册项 |
| B2 逐次校验 | 同 ID 多来源、外部改写 ID、损坏 YAML、缺失来源、规范路径回退和切换目录。任一归属不明时整批拒绝，已缺失的文件保持原有清理语义 |
| B2 并发 | 控制同步写盘与删除的交错顺序，检查互斥与超时。等待或拒绝期间不覆盖新归属，不在注册表锁内读写磁盘 |
| B3 服务端冲突 | 使用真实目录发布，分别加入同 ID 的同名 .yml、异名 .yml 和后读的 .yaml。同步、重启和重载后检查有效配置及别名文件字节 |
| B4 编辑保持 | 对含多处别名及旧 .yml 的用户模型执行保存。验证 ACP 编辑、规范文件损坏后重载、规范文件移除后重载、插件保留与整批删除 |
| B5 F4 默认项 | 挂载实际 Textual 页面，分别验证最后一个用户项、多个用户项、空白项、插件和隐藏服务端项，以及名称、无效和无关的指针。验证后端重载标志和实际写入值 |
| B6 排队取消 | 用内存传输对照请求体、模型头和取消报文，包含无覆盖、调用级覆盖、extra_body 覆盖、两者并存与中文。排队时发起一次取消，其余场景沿用原行为 |
| B7 品牌预期 | 保持 CLI 人类可读与 JSON 回归中的语言、会话和错误断言，核对分叉会话三种沙箱参数。另在仓库外的临时目录中单独运行嵌套 ACP 集成测试，确认子进程、审批、提问、结果和用量 |

本轮根据责任人要求先逐项验证，结束时通过 `aixcoding/tools/verify.py --smart --paths` 汇总相关测试。
记录定制测试、上游选择数量、各套件状态和失败复核。Smart 结果与发布前的全量验证分别记录。

## 手工验证步骤

1. 在隔离配置下启动 `uv run aixcoding-cli`，检查标题、登录徽标、/login、/logout 和 /plugins 命令。
2. 模型选择器查看三类模型。F4 新建、编辑、删除用户模型，触发刷新并重启复核。
3. F6 查看 aixcoding 日志，F8 打开定制手册。启动带沙箱参数的会话，核对其状态和启动失败提示。
4. 使用能返回队列帧的测试端点观察提示、取消和恢复。无法执行的步骤在 verification 中单列。
