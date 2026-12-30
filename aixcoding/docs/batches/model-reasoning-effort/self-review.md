# 自评审记录：按模型的思考模式开关与思考强度选择（model-reasoning-effort）

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-25
- 确认意见：无特殊意见
- 评审 AI：WorkBuddy AI · GLM-5.4（独立第二 AI，与开发会话不同模型）
- 开发 AI：WorkBuddy AI（开发会话，页面未标注具体模型）

> 记录档：签认一次，后续追加评审记录不触发重签。

## 2026-12-25 评审结论：首轮完成，无 blocker，次要项待责任人拍板

- 轮次：1 轮（首轮评审；尚无修复与复审）
- 方案与实现评估（技术评审摘要）：
  - 大方向表态：方向正确——把“服务端声明 + 用户选择”在目录同步写盘时合成为最终 `chat_options`，使模型 YAML 成为唯一事实来源，TUI / ACP / 无头 `run` 与请求链路都零改动即可读到成品；代价是切换需“重写文件 + 重载”，本批以 `/think` 先确认空闲再写来兑现。
  - 关键决策逐条意见：
    - 写盘时合成而非请求链路加钩子（轴三 C）｜同意：独立复评被否决的“`effective_chat_options` 末尾钩子”方案，它只多 1 个上游挂点但让状态在请求时才成形、模型文件不再自解释；权衡反转条件是将来需要“仅本会话”作用域或模型不再由服务端下发，本批均不成立。
    - 用户状态存同一模型 YAML 的 `reasoning_state`（轴二 A）｜同意：与合成结果同一次原子写入，不存在双文件不一致窗口；同步重写时从既有文件保留并按最新声明重新合成（`catalog.py:1119`、`:1166-1175`）。
    - `/think` 选择型命令 + 标签后缀（轴四 A）｜同意：逻辑全部在 `think_actions.py`，上游三文件只留端口声明、lambda 接线与一处 `suppress` 包裹的后缀调用。
    - ACP 走模型行 `_meta` + 扩展方法（轴五 A）｜有保留：见 S2，`reasoningEffort` 上报的是“生效档位”，默认态与显式选择同一档位时线路径上无法区分。
    - 档位规则阈值（档位数 ≥ 2 才出现“默认”与各档位）｜值的依据为 design 定案，实现与需求场景 2 一致。
  - T1-T4 要点：
    - T1：13 条验收标准逐条有对应实现与测试入口，非目标（热键、会话级作用域、自建模型、启动参数）未被越界实现。
    - T2：五个决策轴的取舍成立；“是否有更优做法”的结论为未发现需要改变方案形态的更优做法，局部改进见 S1–S4。
    - T3：主路径（翻译 → 解析 → 合成 → 写盘 → registry 发布 → loader 读回）与错误路径（畸形声明、失效档位、合成异常、非服务端文件、写入失败）均读通；`_publish` 安装的是合成后的快照（`catalog.py:1568-1573`），内存与磁盘一致。曾怀疑 `_meta.chrys.reasoning.reasoningEffort: null` 会被 SDK 的 `exclude_none` 剔除而与文档矛盾，按 SDK 的序列化参数实测后确认 `null` 正常上线，该怀疑不成立。
    - T4：标签后缀每次刷新只做一次 `stat`（进程内按文件指纹缓存），`_refresh_model_indicator` 仅在模型变化等 2 处触发，非逐 token 热路径；ACP 模型行读取只发生在 `session/new` / `session/load`。升级脆弱点集中在 `SlashCommandActions` 字段与 ACP 分派链，均已有 marker 与登记行。
  - 临时项与例外：本批无写死 / 绕行 / 降级类临时方案；ACP 方法名与 `_meta` 字段名为暂定契约，已在 design“风险与最坏情况”与 `desktop-acp-reasoning.md` 头部说明。
- blocker 处置：无。
- 未修项（次要问题，待责任人拍板修 / 不修）：
  - S1｜`src/chrys/service/aixcoding/models/catalog.py:1183-1186`、`:1306-1311`｜目录同步与 `rewrite_profile_reasoning` 共用暂存名 `<id>.yaml.tmp` 且无互斥：同步线程正在暂存时用户切换，可能让切换报“写入失败”而状态实际已保存（且引擎未重载），或让同步用扫描时的旧状态覆盖刚写入的选择。窗口为每 15 分钟一次同步的数十毫秒。建议在 `catalog.py`（定制文件，零上游）加一把模块级锁包住同步的“扫描→替换”与单文件重写。
  - S2｜`src/chrys/app/aixcoding/acp/reasoning.py:34-41`｜`reasoningPayload.reasoningEffort` 为生效档位：用户选“默认”与显式选“默认档”返回相同报文，桌面端无法把“默认”一项标记为当前值。契约尚为暂定，建议此时增补一个表示用户选择的字段（如 `state`），定稿后再加即属契约变更。
  - S3｜`src/chrys/service/aixcoding/models/reasoning.py:250-251`、`src/chrys/app/aixcoding/acp/reasoning.py:97-98`、`src/chrys/app/aixcoding/tui/think_actions.py:203-204`｜三处 `except Exception: return None` 无日志：模型文件读取失败或目录解析失败时一律表现为“不支持思考设置”（TUI）或模型行不带 `_meta`（ACP），原因不可查。实际触发面很小（文件损坏时上游 loader 会先报错），建议各补一条 detail 日志。
  - S4｜`aixcoding/docs/batches/model-reasoning-effort/design.md` R2 表｜与实现有两处文字偏差：`SlashCommandActions` 的 3 个新字段写作“必填”，实现为带默认值（避免改动 R2 表外的上游测试构造点，plan.md 已留实施记录）；预估行数 21 / 4 / 7 / 12，实际为 25 / 6 / 9 / 15（均在“约”的范围内）。建议同步表格文字；R2 批准对象未变，是否需要重签由责任人确认。
  - N1｜`aixcoding/tests/catalog/test_catalog_sync.py:568`｜用例名仍为 `test_chat_options_written_only_for_literal_true_reasoning`，而其已同时覆盖字面 `false` 写 `think:false`，名称与行为不符。
  - N2｜`src/chrys/app/aixcoding/tui/think_actions.py:154-156`｜`_start_manual_reload` 在工作流模式或主题编辑器打开时会拒绝重载，此时用户先看到拒绝警告、再看到“已切换思考状态”，而新状态要到下一次重建才生效；提示语未说明这一点（design 已接受该行为）。
  - N3｜`src/chrys/service/aixcoding/models/reasoning.py:106-129`｜档位数组未剔除保留字：若服务端下发名为 `off` 的档位，选择它会被合成为 `think:false`。当前服务端无此取值。
  - N4｜`src/chrys/app/aixcoding/tui/think_actions.py:211-217`｜后缀缓存以 `(st_mtime_ns, st_size)` 为指纹，同长度档位间的切换若落在文件系统时间戳精度内会读到旧值；NTFS / ext4 下实际不可达。

> 本评审为独立第二 AI 评审，与开发 AI 不同源；仍可能共盲，终裁在责任人。

## 2026-12-25 补记：S1–S4 修复记录（按责任人 2026-12-25 指示）

> 记录档追加，不触发重签。本节的修复与复核由评审 AI 本人（WorkBuddy AI · GLM-5.4）完成，增量部分不满足“评审 AI 与修复 AI 不同源”，复核手段为新增测试与门禁复跑，见 `verification.md` 同日一节。

- S1 → 已修复：`catalog.py` 新增模块级 `_profile_write_lock`，`apply_catalog` 与 `rewrite_profile_reasoning` 改为持锁调用原函数体（`_apply_catalog_locked` / `_rewrite_profile_reasoning_locked`），同步的“扫描 → 写入”与单文件重写串行执行。新增 `test_model_file_writers_exclude_each_other`（两种先后顺序各一例）。
- S2 → 已修复：`reasoning_payload` 增补 `state` 字段（`off` / `default` / 某档位，未选择时为 `default`）；`frontend-api.md`、`desktop-acp-reasoning.md`（含“当前值读 `state`”的渲染建议）与 `design.md` 同步。`test_reasoning_meta.py` 新增默认态与显式同档位的对照断言，`test_set_model_reasoning.py` 期望同步。
- S3 → 已修复：`read_reasoning_file`、ACP 与 TUI 两处目录解析失败各补一条 detail 日志（ACP 模块的日志文案用英文，因该目录不在 `RUF001` 豁免范围内，未新增豁免）。新增 `test_unreadable_model_file_degrades_with_a_detail_record`、`test_directory_failure_degrades_with_a_detail_record`。
- S4 → 已修复：`design.md` R2 表的“必填字段”改为“带默认值的字段”，预估行数改为实际值（25 / 7 / 11 / 17），逐行归属同步。
- 未修项：N1–N4 维持不修（责任人未指示）。

## 2026-12-28 增量复审：S1–S4 修复（责任人指定由当前会话模型复审）

> 记录档追加，不触发重签。评审 AI：ZCode · GLM-5.4（当前会话模型；责任人 2026-12-28 指定）。工作区未提交，S1–S4 的修复无法单独切成一份 diff，复审对象是四处修复点的现状；交叉核对依据为当日重跑的门禁、对真实引擎的端到端探针与修复前/修复后对照探针（`verification.md` 同日一节）。

- S1（同步与单文件重写共用写锁）→ 复审通过：`_profile_write_lock` 覆盖同步的“扫描旧文件 → 合成 → 写暂存 → `os.replace`”全程与单文件重写的“读 → 校验 → 写 → 替换”全程；`_write_profile` 与 `os.replace` 全仓库仅这两处持锁调用；`test_model_file_writers_exclude_each_other` 两种先后序钉死。遗留 nit（不修）：`_publish` 在锁外，重写落在“同步 replace 之后、`install_snapshot` 之前”时会短暂安装重写前的快照，由随后的重载重扫自愈。
- S2（ACP 报文增补 `state`）→ 复审通过：`reasoning_payload` 的 `state` / `reasoningEffort` 语义与 `frontend-api.md`、`desktop-acp-reasoning.md`、`design.md` 一致；真实引擎实测默认态与显式同档位可由 `state` 区分。
- S3（读路径失败补 detail 日志）→ 复审通过：三处降级各有 detail 记录；`test_unreadable_model_file_degrades_with_a_detail_record`、`test_directory_failure_degrades_with_a_detail_record` 当日复跑通过；ACP 模块日志为英文，未新增 RUF001 豁免。
- S4（design R2 表文字与行数）→ 部分通过：R2 表行数与 `git diff --numstat` 一致；但签认后回填实测行数属 R2 清单变更，责任人是否重签在案无答复——升级为待拍板项（见 `plan.md` 待办）。R1 自查句“上游对定制包的 import 均为函数内 lazy”漏改（`server.py` 为模块顶部 import），已在下节第二轮订正。

## 2026-12-28 第二轮：独立复核与修复（ZCode · GLM-5.4；与开发会话、首轮评审不同会话）

> 记录档追加，不触发重签。本轮由三方分担：6 个只读审查者并行复核，协调者按责任人逐项指示修复，另一个只读审查者复审修复补丁。

- 轮次：2 轮（复核 → 修复 → 修复补丁复审）。
- 复核方式：6 路只读审查并行（目录同步读侧、目录同步写侧、TUI、ACP、请求链路与测试有效性、流程合规）、真实引擎 ACP 端到端探针（隔离配置目录）、全量门禁重跑、同步写盘路径探针。
- 方案与实现评估：方向正确、实现与签认设计一致；请求链路（三条构建路径与副调用均经 `effective_chat_options`，全链无按 profile id 的缓存）经代码追踪、回环请求体测试与独立探针三重证实。无 blocker。
- 本轮发现并已修复（均以修复前/修复后对照或探针证实；新增用例见 `test-plan.md` 覆盖矩阵补充行）：
  1. 对接文档的请求示例缺线上 `_` 前缀：ACP SDK 只把 `_` 开头的请求转给扩展分派，真实引擎对不带前缀的调用返回 `-32601`。已改示例，并在 `frontend-api.md` 与对接说明补线上方法名说明。
  2. ACP 重写在事件循环线程上同步执行（撞上目录同步持锁会卡住整个循环）→ `asyncio.to_thread`；新增 `test_rewrite_runs_off_the_event_loop`。
  3. TUI `/think` 只捕获 `ModelCatalogError`，其它写阶段异常会穿出命令动作使应用退出 → 调用点兜底转失败提示并记 detail；新增 `test_unexpected_rewrite_error_is_reported_not_raised`。首轮审查提出的“孤立代理字符触发 `UnicodeEncodeError`”经探针证伪（YAML 序列化会转义，两条写路径均正常），故未改写侧 `except`。
  4. 内插服务端档位名或错误文本的 toast 未关 markup → `markup=False`；新增 `test_toasts_with_dynamic_text_disable_markup`。
  5. 档位名为保留字 `off` / `default` / `on` 时会被误合成（N3，范围扩到 `default` 与 `on`）→ 规范化时剔除并记 detail；新增 `test_reserved_level_names_are_dropped_with_detail_log`。N3 就此关闭。
  6. **新发现的真实缺陷**：重写时若用了另一大小写的 id（ACP 传入的 `modelId`、手改过的文件名），在大小写不敏感的文件系统上重写成功并把该大小写留在文件名里，下一次同步按精确文件名查找读不到用户状态，把用户选择当“未选择”整体重写掉。探针用责任人手改文件的文件名大小写（`deeseekV4.1`，目录派生的 id 为全小写）调重写后复现。修复：`reasoning_states` 按 `os.path.normcase` 存取；新增 `test_sync_keeps_state_across_file_name_case`。
  7. 文档订正：ACP 运行中调用的等待语义（无时间上限，重建回执 60 秒超时）、错误码口径（重载超时与重建失败为 `invalid_params`，写入失败或未预期异常为 `internal_error`）、跨进程生效窗口、服务端删除模型时状态随之消失、`design.md` 四处（ACP 锚定测试声明、R1 自查句、轴四表行数、假设 15 窄终端 12 格）、`madr/2026-12-15-model-catalog-reasoning-think.md` 回指被扩展、`server.py` import 行补标记（登记计数 2→3）。
- 修复补丁的只读复审结论：代码与测试可以验收；8 项改动中 7 项通过、文档 1 项有保留通过，保留意见（对接说明两处措辞、异常无消息时的提示尾部空白）已随手订正。
- 未修项与后续：
  - N1（用例名与行为不符）、N2（重载被拒仍提示已切换）、N4（后缀缓存指纹）维持不修。
  - 后续小任务（涉及上游文件，需另行 R2 申请，不在本批范围）：模型管理屏按精确大小写过滤服务端拥有的模型（`server_owned_profile_ids()` 与 `models/screen.py` 的列表过滤），另一大小写的服务端文件会以“自定义”面貌出现在列表里；破坏性操作仍被拒绝，仅呈现问题。
  - TUI 标签后缀缓存以 `str(path)` 为键，同一文件以不同大小写请求会留两个条目（仅内存冗余）。
- 待责任人拍板：R2 表签认后的变更是否重签 `design.md`（行数实测回填、`server.py` import 标记带来的登记计数 2→3、`frontend-api.md` 行数）；ADR 正文两处措辞订正是否一并重签。
- 2026-12-28 补记：责任人已重签 `design.md` 与 ADR（确认日期均为 2026-12-28），上一项关闭；重签后 `check_docs.py` / `--closure`、`gen_customizations.py --strict`、R2/R3 复跑通过（见 `verification.md` 同日“提交前预检”一节）。

## 2026-12-29 第三轮：合并 main_aixcoding_cli 的冲突解决评审

> 记录档追加，不触发重签。评审对象为合并 `main_aixcoding_cli`（iCode 0.41.0）的冲突解决与语义修复；验证证据见 `verification.md` 同日一节。

- 评审执行者与方式：协调者派发的独立只读子智能体（**独立上下文**；子智能体的模型由其定义决定、未单独核实，按与两名开发子智能体同源对待，因此不计为异构模型评审——如实记录，是否补异构评审由责任人定）。手段：三方逐行 diff、AST 级重复定义检查、全仓锁点扫描、新用例红性实证（去掉目录锁后 rewrite 成功且文件字节变化，即修复前必红）、`gen_customizations.py --strict`、目标测试 179 条全绿。
- 方案与实现评估：冲突处置统一取两侧并集，主线新增的跨进程目录锁、新鲜度复核与服务器指纹结构和本批的 reasoning 合成、进程内写锁串行化正确叠加；自动合并造成的 4 处语义破损（重复 `_apply_catalog_locked` 定义、`_publish` 未安装合成快照、暂存循环两参兼容、`rewrite_profile_reasoning` 缺目录锁）均有对应修复，其中目录锁修复由新增用例的红性实证支撑；`server.py` 相对 main 仅本批已签认的 4 处带标记 hunk，无新增上游改动，R2 清单未变。结论：无 blocker，可交付签认；3 条 suggestion、3 条 nit。
- suggestion 处置：
  - S1 → 已修复（责任人 2026-12-29 指示）：`_publish` 指纹复核处补注释，说明 apply_catalog 返回后、复核前发生的一次合法思考状态改写同样会让本次发布被丢弃——内存保留上一份快照，文件保留用户选择，下一轮同步安装文件当前状态。该注释本身未再送评审，由门禁与定制清单对账覆盖（marker 计数仍 284）。
  - S2 → 已记录并订正归属：核对后确认 `aixcoding/tests/catalog/test_catalog_sync.py` 两个 `_write_profile` 替身（`_fail_on_second_write` / `_fail_first_write`）的 `*args, **kwargs` 形参不是本次合并引入——本分支原提交（HEAD `6bbe624d`）已是该形态，main 与祖先 `f93ddc2d` 都是两参；订正记录见 `verification.md` 同日一节。
  - S3（流程）→ 已处置：两个测试文件当时未暂存，已暂存。
- nit（未修）：
  - N1：`rewrite_profile_reasoning` 外层 detail 日志文案与抛给用户的文案同文（`apply_catalog` 用的是 poll 语境的“下次同步将重试”）→ 不修。
  - N2：`_apply_catalog_locked` 内 `state` 名在循环体与 `CatalogState` 之间复用（两侧并集的痕迹，功能正确）→ 不修。
  - N3：busy 语义三方一致（目录锁 `timeout=0`，`FileLock` 抛 `TimeoutError` 属 `OSError`，转 `ModelCatalogError`；`deletion.py` 文案带 /reload 指引属面向 ACP 的措辞差异）→ 无需改动。
- 其它确认项：`_publish` 两分支与 `install_snapshot(..., sources=...)` 语义一致；指纹取自暂存文件字节，与安装进内存的 composed 快照对应；全仓 4 处锁点，无“先目录锁后写锁”路径，无锁内 await；`composed_items or catalog.items` 兜底只在主线测试助手手搓结果时触发，生产不可达（空目录先被拒）。
- 责任人裁决（2026-12-29 指示，事实记录）：① 批准合并并更新文档；② 合并后用户手册的全命令表没有 `/think`，本批不处理（用户手册由其他同事整理），但必须保证 `/think` 功能正常、命令可用；③ 修复 S1；④ 已关闭占用 `.venv` 的 `aixcoding-cli` 会话。

## 2026-12-29 第四轮：异构模型评审（DeepSeek V4 Pro）——合并 main_aixcoding_cli 的冲突解决

> 记录档追加，不触发重签。第三轮（独立上下文、模型未核实）留下的"是否补异构评审"由责任人 2026-12-29 裁决补做；评审对象与验证证据同第三轮（`verification.md` 同日各节）。

- 评审执行者与方式：ZCode 独立会话，模型 `deepseek/deepseek-v4-pro`（与协调者会话模型 GLM-5.4 不同源；开发子智能体的模型未单独核实）。只读：通读 requirements / design / test-plan 与前两轮评审记录、对两个父提交分别取 diff、通读 `catalog.py` 主路径数据流与 `deletion.py` / `lock.py` / `server.py` / `think_actions.py`、全仓锁点扫描、实跑 `check_r2_diff.py` / `check_r3_markers.py` / `check_docs.py --closure`、定向抽验 3 个测试文件 54/54 通过。
- 方案与实现评估：
  - 大方向表态：合并后的路径仍正确——主线的目录锁与新鲜度复核管辖的正是本批合成所写的那批文件，本批只需加入锁纪律并让指纹复核覆盖改写交互，无须自建跨进程一致性设施。
  - 关键决策逐条意见：改写补目录锁 + 快速失败｜同意（快速失败 + 用户重试是同步 / 删除 / 改写三方共享的最小公约，阻塞等待会拖住 `asyncio.to_thread` 线程池）；`_publish` 安装 composed 快照｜同意（否则下一次引擎重建会把内存里的 `chat_options` 静默退回未合成值）；暂存循环两参 / 四参分支｜同意（主线两参替身的测试是锁语义的关键锚定，不能为迁就本批改写它）；指纹复核丢弃整次发布而非识别合法改写｜独立再评估后同意放弃（丢弃的后果有界且自愈，统一规则"指纹不等即过期"的可测试性更好）；空目录检查前移到锁外｜同意（语义无变化）。
  - T1–T4 要点：T1 无漏合的一环（写侧互斥、写后复核、读侧缓存失效、跨进程生效窗口四条链路闭环）；T2 `timeout=0` 为主线定案、依据成立，未发现更优的核心做法；T3 三个文本冲突均为纯并集、无新逻辑混入，锁序矩阵闭合，两个关键测试都能指出"改坏哪一行才会红"；T4 合成钩子嵌在主线最活跃的两段，fork 内再合并大概率再冲突（见 F4）。
  - 临时项与例外：无临时绕行；两项行为知悉项是永久设计决策，恢复路径与副作用已写入就地注释与批次文档。
- 缺陷扫描：零幻觉 API（新增 import 逐一核实定义处）；无无痕吞错；`.yaml.tmp` 清理三处齐备。
- 流程合规：R2 逐文件对名通过（本批上游文件均在 design R2 表内）；R3 `upstream_changed=129 marker_checked=126 exempt=3`；R11 本批零新依赖；closure 对账 OK；design 签认 2026-12-28、R2 清单未变，不触发重签。
- 发现与处置（责任人 2026-12-29 裁决：按协调者建议处理）：
  - F1（suggestion）`app/aixcoding/acp/reasoning.py` 改写失败上抛路径与 `server.py` 的 `_request_error`：目录忙经 ACP 返回 `-32603 internal_error`，与主线删除路径（`AcpSessionError` → `-32602`）分类不对称，桌面端只能靠消息文本识别可重试状态。评审称对接说明未记录该失败模式——协调者核对后订正：`desktop-acp-reasoning.md` 已写明"写入失败返回 `internal_error`"，缺的只是没点明"目录被占用属瞬时、可重试"。处置：只在该说明补一句；错误码不改（目录忙不是参数错误，`internal_error` 语义更准确；机器可读的重试信号属契约变更，待与桌面端商定后另做）。
  - F4（suggestion）`aixcoding/docs/standards/UPGRADE-RUNBOOK.md` 的已知冲突高发区表未点名 `catalog.py`：处置——补一行。协调者按事实收窄了评审的表述：该文件是定制模块，不与上游文本冲突，风险来自 fork 内目录类批次互相合并（本次 7 处冲突全部在此）与上游改动其依赖模块。
  - F2（nit）`_apply_catalog_locked` 内 `state` 名在循环体与 `CatalogState` 间复用（第三轮 N2）：不修，纯可读性、无行为影响，沿用第三轮决定。
  - F3（nit，存量、非本次引入）`_scan_server_owned` 的 normcase 键含扩展名：盘上若有带标记的 `<id>.yml` 服务端文件（仅手改可能产生），下次同步查不到其思考状态、回落默认：留档不修，后果自愈且无损。
- 对第三轮处置的复核：S1 注释修复同意；N1（两处日志文案不同）现状正确——`apply_catalog` 的"下次同步将重试"是轮询语境、改写的"请稍后重试"是用户手动重试语境，维持不修。
- 结论：无 blocker，可交付。评审声明：本评审为独立第二 AI 评审，与开发 AI 不同源；仍可能共盲，终裁在责任人。
- 跟进项（不在本批范围）：与桌面端商定"目录忙"的机器可读重试信号（契约变更）。

## 2026-12-30 第五轮：交互优化增量评审（独立上下文只读子智能体）

> 记录档追加，不触发重签。评审对象：提交 `b583a3db` 的交互优化（有默认档时省略“默认”项并直接选中默认档；模型标签后缀空格对称）及配套批次文档增量。评审执行者为独立上下文的只读子智能体（模型由其定义决定、未单独核实，按同源对待，不计为异构模型评审）。

- 方案与实现评估：功能与测试一致，无功能 blocker；未触碰上游代码文件，R2 清单未变。发现 1 条文档治理 blocker、4 条 suggestion、2 条 nit：
  - blocker（文档治理）：`design.md` 已签认而正文被修改未重新签认，`plan.md` 又称不重签，自相矛盾 → 经核对不成立：DEVELOPMENT §4.1「签认分档」与 R10 明确决策档仅 R2 清单变更须重签，其余正文变更不重签（git 留痕）；本增量零上游改动、R2 清单未变，故 `design.md` 正文同步不需重签。模板头部“签认后修改正文需重新签认”与现行 §4.1 不一致，属规范模板待维护项，不在本批改动。
  - S1 `requirements.md` “选 `default` 时直接选中默认档”表述不准确 → 已改为“未选或状态为 `default` 时面板直接选中默认档”，并写明 `/think default` 不再是合法值。
  - S2 `/man` 文案仍写“可选关闭、默认或具体档位” → 已改写为按是否声明默认档区分，并同步 `locales/chrys.pot` 与 `zh-Hans` PO（两条已在 R2 表中的生成产物，条目数不变）。
  - S3 `plan.md` 指向的 `verification.md` 同日节缺失、交接要点与 `test-plan.md` 手工步骤仍为旧口径 → 已补本节验证记录并更新 `plan.md`、`test-plan.md`。
  - S4 缺“声明默认档时 `/think default` 被拒”的显式断言与“档位数 ≥ 2 且未声明默认档显示 ` · 思考`”用例 → 已补，25 → 26 passed。
  - N1 `model_label_suffix` docstring 旧后缀 → 已更新；N2 `design.md` “后缀最短 7 格”不准确（` · low` 为 6 格）→ 已改为 6 格起。
- 结论：无功能 blocker；全部 suggestion 与 nit 已处置。
