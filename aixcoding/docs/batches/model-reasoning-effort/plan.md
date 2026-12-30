# 任务清单：按模型的思考模式开关与思考强度选择（model-reasoning-effort）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**2026-12-30 交互优化（`b583a3db`，文档增量待提交）**：责任人 2026-12-30 指示并已提交推送两项优化：① 档位数 ≥ 2 且声明了默认档（默认档在档位数组内）时，`/think` 不再列出 `默认` 项，未选或 `default` 状态直接选中默认档（`/think default` 随之不在合法值内）；未声明默认档仍保留 `默认` 项。② 模型标签后缀改为前后对称：` · 关闭`、` · 思考`、` · <档>`。改动限定制文件（`think_actions.py`、定制测试与活文档 `requirements.md`），零上游代码改动、R2 清单未变，按本批增量补记录；`design.md` 仅同步非 R2 正文口径，按 DEVELOPMENT §4.1 签认分档不重签。增量评审（独立上下文只读子智能体）无功能 blocker，其 suggestion/nit 已同步：`/man` 文案与 `locales` 两条已批生成产物同步更新、测试补默认档拒绝与未声明默认档后缀用例、文档与 docstring 订正。验证：定向 26 passed、i18n 命令建议测试 8 passed，ruff check / format、ty 三平台、i18n check / compile、`check_docs.py --closure`、`gen_customizations.py --strict`、`check_import_boundaries.py` 均通过（详见 `verification.md` 同日节）。下一步：提交本次文档与文案增量并推送。

**2026-12-29 同行复审（PR #202）处置（P2 修复随本提交入库）**：复审的两条发现均经探针复现属实。P2（解析阶段调用合成函数、不受写盘阶段降级保护）已修复：`translate_models_payload` 直接写常量 `THINK_ON_CHAT_OPTIONS`（与原值逐字节等价），并新增回归用例把故障注入提前到 `parse_catalog` 之前；定制全量 `49 failed, 1999 passed, 58 skipped`（49 条为既有环境限制）、`tests/architecture` 1400 passed、ty / ruff / 定制清单通过。P1（ACP `modelId` 大小写不同时改写成功但会话不重载）属实且为本批新引入，责任人裁决不修代码——服务端下发的模型 id 统一小写，触发前提是调用方改写 id 的大小写，正常客户端不会出现；处置为在对接说明写明 `modelId` 须与通告值逐字符一致（备选方案留档于"挂起与备忘"）。旧 mADR 的追加经核对为纯追加，符合 append-only。下一步：责任人对 P1 方案裁决 → 授权提交并推送 → 更新 PR 描述（现为 3 个提交，描述仍写"单提交、37 文件"）→ 回复审人。

**2026-12-29 第四轮异构评审完成并处置（记录随本提交入库）**：DeepSeek V4 Pro 独立评审（与 GLM 系不同源）结论无 blocker，方案方向与实现经独立再评估成立；F1（ACP 目录忙的错误码不对称）与 F4（升级 runbook 未点名 `catalog.py`）按责任人裁决以文档处置——对接说明补一句、`UPGRADE-RUNBOOK.md` 已知冲突高发区表补一行；F2（`state` 名复用）、F3（`.yml` 带标记文件的存量边界）留档不修。本轮不改代码。记录见 `self-review.md` 与 `verification.md` 同日各节。

**2026-12-29 合并 main_aixcoding_cli 完成（随合并提交入库）**：`git merge --no-commit --no-ff main_aixcoding_cli`（main 侧 `f1225aa0`，较共同祖先 `f93ddc2d` 多 658 个提交，iCode 0.40.1 / 0.40.2 / 0.41.0 升级及主线定制批次）冲突处置完毕：3 个文本冲突全部取两侧并集解决（`models/catalog.py`、`commands.py`、`frontend-api.md`）；自动合并造成的 4 处语义破损修复（两个 `_apply_catalog_locked` 定义、`_publish` 未安装合成快照、暂存循环两参 `_write_profile` 兼容、`rewrite_profile_reasoning` 补跨进程目录锁），并按第三轮独立评审 S1 补 `_publish` 指纹复核注释；合并引入的 3 条测试失败（替身会话非 `ManagedSession` 实例）已修复，修复后该文件 5 passed。`/think` 实机冒烟 9/9 通过（真实 `ChrysApp` + 真实引擎、隔离环境、未发 prompt）。门禁与测试（2026-12-29 主 `.venv`，S1 之后）：ruff check / format、ty 三平台、`gen_customizations.py --strict`（191 登记 / 284 marker，增量来自主线登记）、`check_docs.py --closure`、import boundaries、i18n check、`uv lock --check` 全过；定制全量 `49 failed, 1998 passed, 58 skipped`（49 条均为既有环境限制，与 2026-12-28 基线逐类一致）；上游定向 67 passed；Smart Test（本次 5 个改动文件）`19127 passed / 1 failed`（唯一失败是上游带 `@CI_LINUX_ONLY` 的扫描用例在 Windows 下的路径分隔符问题，与合并无关）；`tests/architecture` 全量 `1400 passed / 3 skipped`；`uv build` 与 wheel 探测通过。R2 清单未变（`server.py` 相对 main 仅本批已签认的 4 处带标记 hunk），不触发 `design.md` 重签。第三轮独立评审无 blocker（3 suggestion / 3 nit；S1 已修，S2 归属已订正），记录见 `self-review.md` 同日一节；完整证据见 `verification.md` 同日一节。责任人 2026-12-29 裁决：批准合并并更新文档；合并后用户手册全命令表没有 `/think`，本批不处理（手册由其他同事整理），但 `/think` 功能正常、命令可用由实机冒烟保证。下一步：提交并推送后按 DEVELOPMENT.md §7 组装 PR 描述并提 PR。

**2026-12-28 责任人重签 `design.md` 与 ADR（待授权提交）**：责任人 2026-12-28 重签 `design.md` 与 ADR（确认日期均为 2026-12-28），签认后发生的正文变更由此获得签认：R2 表行数实测回填、`server.py` import 行标记使 `acp-set-reasoning` 计数 2→3、`frontend-api.md` 补线上方法名说明、ACP 流程文字（线上方法名、等待语义）。重签后复跑：`check_docs.py` / `--closure` OK、`gen_customizations.py --strict` 183 登记 / 276 marker、R2/R3（按 CI 基线 `1fe4b1cd`，本批上游文件全部批准，error 仅来自未跟踪杂物）。提交前预检按 CI 口径执行：修复后完整定制套件 1918 passed / 49 failed（全部环境既有）/ 58 skipped；`tests/architecture` 全量 1336 passed / 7 failed（已知 Windows 路径分隔符问题）；i18n 流水线幂等；`uv lock --check`、`uv build`、`check_wheel.py` 通过（见 `verification.md` 同日“提交前预检”一节）。上游全量套件未在本地整体重跑（证据为两轮 Smart Test）。下一步：责任人下达提交指令 → 清理或排除杂物 → 显式路径提交（`--no-verify`）→ 推送 → 按 DEVELOPMENT.md §7 组装 PR 描述并提 PR。

**2026-12-28 独立复核与第二轮修复完成（待责任人裁决 R2 重签、待授权提交）**：独立复核（6 路只读审查并行 + 真实引擎端到端探针 + 全量门禁重跑）结论：代码层无 blocker，流程收尾项 4 条。按责任人 2026-12-28 逐项指示完成修复：对接文档线上方法名（`_session/set_model_reasoning`）、ACP 重写移出事件循环线程、TUI 写阶段异常兜底、toast `markup=False`、保留字档位过滤、文档订正（C10–C13）、S1–S4 增量复审（C14，由当前会话模型完成）。复核中新发现并修复一个真实缺陷：重写时用了另一大小写的 id（ACP 传入的 `modelId`、手改过的文件名）会在下一次同步时丢掉用户选择（`reasoning_states` 改按 `normcase` 匹配）。新增 5 条用例，定向测试 207 passed；修复后真实引擎 ACP 端到端 29/29。责任人 2026-12-28 告知：TUI 实机手工验证已由其完成；用户手册由手册负责人负责（交接要点见“挂起与备忘”）。证据见 `verification.md` 同日一节，评审记录见 `self-review.md` 同日一节。下一步：责任人对 R2 表签认后的变更作出重签裁决 → 下达提交指令（先清理或排除工作区杂物）→ 组装 PR 描述并提 PR。

**2026-12-25 自审次要项 S1–S4 已修复（待责任人知悉、待组装 PR）**：按责任人指示修复 `self-review.md` 首轮的 4 条 suggestion——S1 `catalog.py` 模块级写锁串行化同步写盘与单文件重写；S2 ACP 报文增补 `state` 字段并同步 `frontend-api.md`、`desktop-acp-reasoning.md`、`design.md`；S3 三处读路径失败补 detail 日志；S4 `design.md` R2 表文字与行数同步。修复后验证见 `verification.md` 末节（本批测试 74 passed、`test_layering` 223 passed、ruff / ty 三平台 / 定制清单 / 文档闭环均通过）。注意：S2 使暂定的桌面端契约多一个字段，`design.md` 正文（非 R2 批准对象）随之更新；本轮修复与复核由评审 AI 本人完成，增量未经另一模型评审。N1–N4 维持不修。下一步：手工验证（建议合并前）、组装 PR 描述并提 PR；git 写操作逐条等授权。

**2026-12-25 双 AI 自审已签认（待组装 PR）**：责任人已签认 `self-review.md`（李海潮 2026-12-25，确认意见：无特殊意见），`check_docs.py --closure` 通过。双 AI 自审闭环：首轮评审无 blocker，S1–S4 与 N1–N4 作为未修的次要项留档于 `self-review.md`。剩余待办：手工验证（建议合并前补跑）、组装 PR 描述并提 PR；git 写操作逐条等授权。

**2026-12-25 双 AI 自审首轮完成（待责任人拍板）**：评审 AI（WorkBuddy AI · GLM-5.4，与开发模型不同源）按 `SELF-REVIEW-HOWTO` 完成三阶段评审，未发现 blocker；4 条 suggestion（S1 同步与单文件重写共用暂存名且无互斥、S2 ACP 报文无法区分默认态与显式档位、S3 三处读路径吞错无日志、S4 design R2 表文字与实际行数偏差）与 4 条 nit 记录于 `self-review.md`（草案，未签认）。评审复跑：本批定制测试 70 passed、受影响上游测试 160 passed、`gen_customizations.py --strict` 183 登记 / 275 marker、`check_docs.py` OK、`scripts/i18n.py check` 通过。下一步：责任人逐条拍板修 / 不修 → 修复 → 同一评审 AI 复审增量 → 签认 `self-review.md`。

**2026-12-25 验证完成（待自审）**：`design.md` 与 ADR 已由责任人签认（李海潮 2026-12-25）。W1–W4 已实现；`verification.md` 已记录全部门禁与定向测试证据：ruff check / format、ty 三平台、`scripts/i18n.py check`、`gen_customizations.py --strict`（183 登记 / 275 marker / 0 warning）、`check_import_boundaries.py`、`check_docs.py`（OK）、R2/R3（本批 9 个上游文件全过；剩余 error 为工作区既有的 7 个未跟踪杂物文件）、定制套件分目录复跑 1909 passed / 49 failed（全部环境既有）/ 58 skipped、受影响上游测试定向运行全绿（architecture 7 条为 Windows 路径分隔符环境问题）。`check_docs.py --closure` 仅余 `self-review.md` 待下一步产出；手工验证未在沙箱执行（证据与步骤见 `verification.md`）。下一步：双 AI 自审 → `self-review.md` → 责任人签认。

**2026-12-25 实施阶段（W1–W4 完成，进入验证与记录）**：`design.md` 与 ADR 已由责任人签认（李海潮 2026-12-25）。W1 目录落盘与合成、W2 读取辅助与请求体验证、W3 TUI（`/think` 与状态栏后缀、i18n）、W4 ACP（模型行 `_meta.chrys.reasoning`、扩展方法 `session/set_model_reasoning`、`frontend-api.md`、`desktop-acp-reasoning.md`）已实现并通过定向测试；`gen_customizations.py --strict`、ruff check / format、ty（linux）通过。下一步：跑全部门禁并写 `verification.md`、更新 test-plan 手工验证结果。

**2026-12-25 设计阶段（已签认）**：需求已与责任人商定——请求时注入采用“目录同步写盘时合成 `chat_options`”（轴三 C，请求链路零上游）、TUI 采用“`/think` 命令 + 状态栏显示”、ACP 采用“按模型、契约我方提”、走完整管线。分支 `feat/model-reasoning-effort`（基于 `main_aixcoding_cli` 的 `f93ddc2d`）。

## 待办

- [x] 责任人审阅 `requirements.md`（含暂定项：内网模型集的理解、ACP 方法与字段名、命令名 `/think`）
- [x] 责任人签认 `design.md` 与 `standards/adr/model-reasoning-effort--sync-composed-chat-options.md`
- [x] 冻结契约：`ReasoningSpec`、状态取值、`compose_chat_options` 的输出形状、`rewrite_profile_reasoning(profile_id, state)` 的签名与错误、`/think` 端口三件套、ACP 方法参数与 payload（写入本文件后派发）
- [x] 第一波（并行，文件范围不重叠）：
  - [x] W1 目录落盘与合成：`catalog.py` 两个新字段的规范化、`ModelCatalog.reasoning`、`apply_catalog` 保留用户状态并合成、`_write_profile` 注入顶层键、`_publish` 安装合成后快照、`rewrite_profile_reasoning`、`reasoning` 字面 `false` 落盘 `think:false`；测试 `aixcoding/tests/reasoning/test_catalog_reasoning_fields.py`、`test_reasoning_compose.py`，扩展并调整 `tests/catalog/test_catalog_sync.py`，mock 夹具
  - [x] W2 读取辅助与请求体验证：新增 `service/aixcoding/models/reasoning.py`（`ReasoningSpec`、状态规范化、读声明与状态、供 TUI / ACP 复用的查询函数）；测试 `test_wire_shape.py`（先写它验证假设 1）
- [x] 第二波（并行，依赖第一波契约）：
  - [x] W3 TUI：新增 `app/aixcoding/tui/think_actions.py`；上游 `commands.py`、`screen.py`、`model_indicator.py` 接线；i18n（pot / po / oracle）；测试 `test_think_command.py`、`test_think_actions.py`、`test_model_label_suffix.py`
  - [x] W4 ACP：新增 `app/aixcoding/acp/reasoning.py`；上游 `server.py`（方法元组、分派、模型行 `_meta`）与 `frontend-api.md`；测试 `test_reasoning_meta.py`、`test_set_model_reasoning.py`；桌面端对接说明 `desktop-acp-reasoning.md`
- [x] 集成：请求链路无上游改动，无需接线；合并后重跑受影响测试与静态检查（分支上的验证见 `verification.md`；2026-12-29 合并 `main_aixcoding_cli` / iCode 0.41.0 后完成：冲突 3 个文件取两侧并集解决，4 处自动合并语义破损修复并按评审 S1 补注释，合并引入的 3 条测试失败修复；门禁与测试在主 `.venv` 复跑通过——治理与静态门禁全过，定制全量 `49 failed, 1998 passed, 58 skipped`（49 条均为既有环境限制），上游定向 67 passed，`/think` 实机冒烟 9/9；R2 清单未变。证据见 `verification.md` 同日一节）
- [x] Verifier 只读审查 → 问题定向派回 → 复验（2026-12-28：6 路只读审查并行 + 真实引擎端到端探针；问题按责任人指示修复，修复补丁经只读复审，见 `self-review.md` 同日记录）
- [x] 验证并记录 `verification.md`：`verify.py --smart`、ruff check / format、ty 三平台、`scripts/i18n.py check`、`check_docs.py --closure`、`gen_customizations.py --strict`、`check_r2_diff.py`、`check_r3_markers.py`（`verify.py --smart` 被沙箱策略拦截，按其组成拆分为定制套件分目录复跑 + 受影响上游测试定向运行；`--closure` 仅余 `self-review.md`；2026-12-28 复核时统一入口已按原样重跑，见 `verification.md`）
- [x] 手工验证（test-plan.md）：第 5 步（ACP JSON-RPC）由脚本对真实引擎执行（2026-12-28，隔离配置目录，29 项检查全过）；第 1–4 步（TUI 实机）由责任人完成（责任人 2026-12-28 告知）
- [x] 双 AI 自审（换与开发不同的 AI）→ `self-review.md` → 责任人签认（首轮评审无 blocker；S1–S4 已修复，N1–N4 中 N3 已于 2026-12-28 修复，N1、N2、N4 维持不修）
- [x] 责任人裁决：R2 表在签认后的变更是否重签 `design.md`（行数实测回填；`server.py` 新增 import 标记使登记计数 `acp-set-reasoning` 2→3；`frontend-api.md` 补线上方法名说明）——已重签：`design.md` 与 ADR 确认日期均为 2026-12-28；重签后治理门禁复跑通过
- [x] 责任人下达提交指令后：先清理或排除工作区杂物（`$null`、`NUL`、`ci_tmp.json`、`mock_gateway.py`、`aixcoding/docs/.gen_report.txt`、`.workbuddy*` 等），再按显式路径提交（2026-12-29 责任人批准合并，按显式路径提交；工作区当前未跟踪的 5 个路径——根目录 `SKILL名称校验与来源优先级梳理.md`、`aixcoding/docs/batches/llm-status-code-adaptation/` 下 `client-error-codes.md`、`desktop-wire-reference-v3.md`、`retry-logic.md`、`aixcoding/docs/pr/`——属他人未提交内容，未清理、不入提交；其中根目录那个文件会让本地 R2/R3 各报 1 条 ERROR，CI 不受影响）
- [ ] 组装 PR 描述（DEVELOPMENT.md §7 格式）→ 提 PR（PR #202 已创建，目标 `main_aixcoding_cli`；描述是否已按 §7 组装由责任人确认）

## 挂起与备忘

- 请求时注入方案的变更记录：首版设计为“`effective_chat_options` 一处钩子”，责任人 2026-12-25 比较后改选“同步写盘时合成”；连带调整：用户状态从独立状态文件改为写在同一个模型 YAML 的顶层键 `reasoning_state`。
- 已裁决并写入设计（责任人 2026-12-25）：
  - `completionOptions.reasoning` 为字面 `false` 的模型落盘 `{"extra_body":{"think":false}}`，扩展 PR #184 的规则，范围仅限字面 `false`；缺失或非布尔值维持不写。
  - LAST_WORDS 沿用现有逻辑，不改动上游（此前的“兜底路径也补传”指示按最新裁决作废）。其兜底路径在“关闭”态与默认态不带 `think`，由服务端按模型默认处理。
- ACP 扩展方法名 `session/set_model_reasoning` 与 `_meta.chrys.reasoning` 为暂定，待与桌面端商定；定稿前按暂定名实现，改名只涉及字符串常量与文档。
- “deepseek v4 和 4.1false”按 DeepSeek V4 与 V4.1（Flash）理解，待责任人确认。
- 运行中切换思考状态、切换热键、在 `/model` 选完模型后弹档位：列为后续批次。
- 用户手册（`docs/` 与 `aixcoding/manual/`）由手册负责人同步，本批不改（责任人 2026-12-28 确认）。**交接要点（供手册负责人取用）**：
  - `/think`：无参列出可选项并标记当前值；带参直接设置（`/think off`、`/think <档位>`，未声明默认档时另有 `/think default`）；档位数不少于两个时列出关闭与各档位（未声明默认档时另有“默认”），不超过一个时只有关闭与开启；非思考模型提示“当前模型不支持思考设置”；回合运行中不可用；设置立即写入当前模型配置并在重载后对下一回合生效。
  - 状态栏模型标签后缀：` · 关闭`、` · <档位>`（默认态显示服务端默认档）、` · 思考`（档位未知）；非思考模型无后缀；鼠标悬停的完整文案。
  - 思考状态按模型记住，切换模型时各模型用各自的状态；重启后保留。
  - ACP 对接说明见批次目录 `desktop-acp-reasoning.md`（线上方法名 `_session/set_model_reasoning`）。
- 2026-12-28 第二轮修复记录：`server.py` 模块顶部 import 行补 `# AIxCoding acp: model reasoning passthrough` 标记（登记 `acp-set-reasoning` 计数 2→3，R2 表 server.py 行数 17→19）；`frontend-api.md` 补线上方法名说明（17→19）。两处均属 R2 表签认后的变更，责任人已于 2026-12-28 重签。
- i18n 流水线（`scripts/i18n.py extract → update → check`）不得与 pytest 并发运行；脚本经 `uv run python` 执行。
- 实施中若触及 R2 表之外的 upstream 文件（含上游测试）或超出预估行数：停下，重新申请。
- 实施记录（2026-12-25）：`server.py` 同文件两行登记（`acp-set-reasoning` 计数 2、`acp-model-meta` 计数 1）无法共用同一 marker 锚（`gen_customizations.py` 按锚前缀最长优先匹配，同锚会把 3 处全归第一行）；模型行 marker 文本改为 `# AIxCoding acp: model reasoning passthrough meta (...)`，design.md 的登记预告与 R2 表标记列同步注明（R2 批准的上游改动对象未变，不涉及重签）。`commands.py` 的 3 个新 `SlashCommandActions` 字段带默认值（沿用同 dataclass 的 workspace 字段先例），避免改动 R2 表外的 3 处上游测试构造点。
- 实施记录（2026-12-25，验证阶段）：新增 `/think` 进入注册表后，上游 `tests/app/tui/i18n/test_command_suggestions_i18n.py::test_manual_pages_render_english_byte_identically_and_translate_at_display` 的 `/man` 索引完整等值断言必然变化；按设计 R2 表“等上游 TUI 测试｜仅当实现触及其钉死断言时跟随｜+0–15（若改）｜`# AIxCoding tui: /think ...`（若改）”与 `tui` 批次先例，期望块追加 `/think` 一行 + marker 注释一行（共 +2 行），并在 design.md 登记预告增行 `model-reasoning-effort:think-man-index`（计数 1，现 183 登记 / 275 marker）。R2 清单未变，无需重签。
- git 写操作逐条授权。已执行：建分支、特性提交 `6bbe624d` 及推送、2026-12-28 `git merge --no-commit --no-ff main_aixcoding_cli`；其后的合并提交与推送按责任人 2026-12-29 的原指令（签认后更新文档、提交并推送）执行。
- 手册缺口（责任人 2026-12-29 裁决）：合并 iCode 0.41.0 后用户手册的全命令表没有 `/think`。本批不处理，用户手册由其他同事整理；但必须保证 `/think` 功能正常、命令可用（已由 2026-12-29 实机冒烟 9/9 兑现）。上方“交接要点”仍可供手册负责人取用。
- 事实订正（第三轮评审 S2 的归属）：`aixcoding/tests/catalog/test_catalog_sync.py` 里 `_fail_on_second_write` / `_fail_first_write` 两个替身的 `*args, **kwargs` 形参不是本次合并引入——本分支原提交（HEAD `6bbe624d`）已是该形态，main 与祖先 `f93ddc2d` 都是两参。留档便于以后再合并时识别这是本侧内容而非 main 漂移。
- 行为知悉项（合并带来的两处行为变化，2026-12-29）：① `_publish` 新增新鲜度校验——apply_catalog 返回后、指纹复核前的一次合法思考状态改写会让本次发布被丢弃：内存保留上一份快照，文件保留用户选择，下一轮同步安装文件当前状态；② `rewrite_profile_reasoning` 在目录被另一进程占用时快速失败为 `ModelCatalogError("模型目录暂不可写，请稍后重试。")`（与 `apply_catalog` 同序取 `model_directory_lock`）。
- 存量观察（非本次引入）：`fetch_catalog` 里两行相近的 GET 日志自祖先提交即存在（`f4dbf024` 引入），第二行带完整 endpoint，与上方“日志只留路径”的注释意图相悖；本次未动，如需清理另开微改动。
- 第三轮独立评审为独立上下文的只读子智能体（模型由其定义决定、未单独核实，按与开发子智能体同源对待），并非异构模型评审——责任人 2026-12-29 裁决补做：第四轮异构评审（DeepSeek V4 Pro）无 blocker，见 `self-review.md` 同日一节。
- 存量边界留档（第四轮评审 F3，责任人 2026-12-29 裁决不修）：`_scan_server_owned` 的 normcase 键含扩展名，盘上若有带标记的 `<id>.yml` 服务端文件（仅手改可能产生），下次同步查不到其思考状态、回落默认；后果自愈且无损。
- 跟进项（不在本批范围）：ACP 对"目录忙"返回 `internal_error`，桌面端目前只能靠消息文本识别可重试状态；机器可读的重试信号属契约变更，待与桌面端商定后另做。
- **P1 裁决：不修代码（同行复审 PR #202；属实、本批新引入；责任人 2026-12-29 裁决）**：`app/aixcoding/acp/reasoning.py::apply_model_reasoning` 以 `target == current` 判断是否重载，比较区分大小写。触发需同时满足：调用方传入的 `modelId` 与通告的 id 只有大小写不同、文件系统大小写不敏感（Windows 默认）、该模型是会话当前模型。后果：改写成功、回复成功，但会话不重载（下一回合仍用旧设置，直到下次重建），且盘上文件名的大小写被改写（后续同步按 normcase 仍能保住用户状态，不丢数据）。不修的依据：服务端下发的模型 id 经 `derive_profile_id` 统一小写，会话当前模型的 id 必为小写；触发前提是调用方改写 id 的大小写，正常客户端原样回传通告值不会出现。TUI `/think` 不受影响（用的是引擎给的规范 id）。处置：对接说明写明"`modelId` 须与通告值逐字符一致"及误传时的实际行为。
  - 留档备选（桌面端将来需要大小写容错时再议）：方案 A——按模型目录里的实际文件名解析规范 id（对 `*.yaml` 做 normcase 匹配的小助手，约 10 行定制代码），读、改写、比较都用规范 id，可同时消除"不重载"与"文件名大小写翻转"，大小写敏感文件系统上零行为变化，线上契约不变；方案 B——只把比较改为 `os.path.normcase` 相等，一行解决 Windows 上的不重载，但 macOS 默认文件系统同样大小写不敏感而 normcase 是恒等，仍不覆盖，文件名翻转的副作用保留。两者都需按文件系统大小写语义分支的用例（先例：`test_sync_keeps_state_across_file_name_case`），不涉及上游文件与 R2。
- PR 描述需随提交更新：PR #202 的变更导览仍写"单提交 `6bbe624d`，37 文件"，实际已含合并提交与两次文档 / 修复提交；`aixcoding/docs/madr/2026-12-15-model-catalog-reasoning-think.md` 的追加经核对为纯追加 1 行并指向新 ADR，符合 append-only。
- R2/R3 基线坑（合并提交前后含义不同）：CI 用 `git merge-base origin/main_iCode HEAD`——合并提交入库后该表达式得到新分叉点 `03f6e411`（正确基线）；提交之前 HEAD 仍是合并前的提交，该表达式得到旧分叉点 `1fe4b1cd`，会把 main 带入的上游内容误报为未批准（非真实违规）。本地核对显式传 `--base <合并后分叉点>`（本次为 `03f6e411`，完整哈希见 `verification.md` 同日门禁表），且需先 `git fetch origin main_iCode`（2026-12-29 首次 fetch 因 TLS 握手瞬时失败，重试成功；镜像 `origin/main_iCode` = `7b89078e`）。
- 冒烟环境事实（2026-12-29，供以后写同类冒烟参考）：Textual `run_test()` 默认 `notifications=False` 会整体关闭 toast，必须传 `notifications=True` 才会真实渲染，且 `RecordingNotificationDriver` 只记录桌面通知、捕获不到应用内 toast；Textual 8.2.7 的 `Static` 读内容用 `.content`。
