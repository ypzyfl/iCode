# 设计：将 AIxCoding 的上游基线升级到 iCode v0.41.0

<!-- R10 要求责任人本人填写签认字段。签认后如变更 R2 清单须重签。 -->

- 责任人：张治洲
- 状态：已确认
- 确认日期：2026-12-28
- 确认意见：同意B12


> 首版签认覆盖 15 个冲突文件，第一次补签覆盖 B1、B2，第二次补签覆盖 B3 至 B6。
> 第三次增补覆盖 B7 三个测试文件及两处登记。第四次增补以 B8 修订版为准，须由升级责任人确认修订版。
> 第五次增补为 B9 至 B11，对应 PR #201 首轮自审的三项发现。原 B8 签认不覆盖本次增补。
> 第六次增补 B12 仅处理 PR #201 与主线 f93ddc2d 的合并冲突，须由升级责任人补签。

## 方案概述

在 `main_aixcoding_cli_upgrade_0.41.0` 上合并正式版，保留双亲历史。
预演输入为 `94acea8b543db8b300a0251e7660fb2be040c537` 与
`03f6e411fcf38feb717f436b73a47abad077c04c`，共同祖先为
`1fe4b1cd01b2e56f049db39d16af2ba4aad381fe`。签认后核对起点，若有新增代码先重做预演。
拟单独申请执行 `git merge --no-commit --no-ff 03f6e411fcf38feb717f436b73a47abad077c04c`。
逐处处理冲突，检查自动合并结果，完成测试后再申请提交。

## 备选方案对比

| 路径 | 影响 | 结论 |
|---|---|---|
| 合入正式版提交 | 上游 651 个提交，1,489 个文件。双方改动 75 个文件，其中 15 个需要人工合并 | 责任人已选定，版本边界可复核 |
| 合入镜像头 `7b89078e` | 多带入 32 个提交、44 个差异文件，涉及工具回滚和会话处理等 | 超出本次版本范围 |

R1 评估：已有定制依赖宿主的启动顺序、注册表锁、请求发送点、打包键及上游测试预期。
仅修改配置或启用插件无法同时维持这些契约。处理范围限于既有挂点和下表所列适配，业务规则在定制包维护。
上游引入 jiuwenbox、FastAPI、uvicorn 和开发依赖等，随正式版的 `pyproject.toml`、`uv.lock` 和构建钩子同步。
依据 DEVELOPMENT.md R11 的上游升级条款走 §8，定制侧新增依赖为零。

## 上游改动清单（R2）

下表按文件列明预演的全部 17 处冲突。行数为预计手工处理区域，包含重放的既有接线。
标记沿用各来源 design 的原文，生成物按现有豁免处理。自动合并的其他文件仅做验证，新增人工适配须先补表并重签。

| 文件 | 冲突数 | 改什么及归属 | 预估行数 | 标记注释位置 |
|---|---:|---|---:|---|
| `pyproject.toml` | 1 | wheel 的手册来源为 `aixcoding/manual`，仅此键指向 `chrys/app/tui/screens/guides/_docs`。合入上游关于 jiuwenbox 构建钩子的说明，核查单一命令入口。该键由构建器直接读取 | 8 | C154，force-include |
| `src/chrys/app/acp/server.py` | 1 | 保留事件类型 GatewayQueueStatus 的导入，随上游删除已失去调用者的 finish_close 导入。事件分派留在宿主，去重在定制包 | 3 | model-queue-progress:acp-notification |
| `src/chrys/app/acp/session_manager.py` | 1 | 校验 ID 后、读取来源及删除前拒绝服务端模型，判断委托 catalog。用户模型按上游遍历所有来源，缺来源时回退，清理陈旧内存项 | 23 | C178，delete_model_profile |
| `src/chrys/app/cli/app.py` | 1 | main 首先调用 _enable_sandbox，随后调用一次 aixcoding_startup，再按上游分派 sandbox 和原有命令。启动任务保留在 app/aixcoding/startup | 13 | C004，main |
| `src/chrys/app/tui/screens/main/commands.py` | 1 | SlashCommandActions 的必填登录和退出回调排在带默认值的 run_plugin_command 前。命令表负责绑定，业务处理由现有回调完成 | 3 | C009–C012，回调字段 |
| `src/chrys/app/tui/screens/main/ports.py` | 1 | 协议签名接收 unless_resuming，保留队列显示、清除方法。协议须与 view_adapter 匹配 | 4 | model-queue-progress:ports-protocol |
| `src/chrys/app/tui/screens/models/screen.py` | 2 | _listed_profiles 先取 include_managed=False 再按 catalog 返回的归属集合过滤。on_mount 以同一可见列表选择默认项，空列表沿用原流程。保留保存和删除时的再次校验 | 20 | C175、C176，核查 C174、C177 |
| `src/chrys/foundation/platform/__init__.py` | 1 | 在 PlatformInfo 保留上游 logical_config_dir 与既有 aixcoding_dir、app_data_dir 的默认值，核对构造及重定向。技能查找策略留在定制包 | 5 | C158，PlatformInfo |
| `src/chrys/service/llm/observer.py` | 1 | ExchangeRecorder.failed 先委托 attach_outband_failure，随后依上游 _usage is None 决定是否由循环收尾。网关解析与降级仍在定制模块 | 12 | llm-status-code-v2:outband-carrier-attach |
| `src/chrys/service/llm/wire_client.py` | 1 | stamp 先用 final_body_field 校验最终模型，再调用现有登录凭据 helper。保留只有 token 时的请求头写入、模型头编码及流失败钩子 | 21 | C021、C022，stamp |
| `src/chrys/service/profiles/models/registry.py` | 2 | 锁内合并 get、list_profiles、list_ids 的 managed 语义及 install_profiles 的重复 ID 告警。按下节扩展 install_snapshot，锁内同步替换来源映射，核对 reload_base 和 source_paths 的一致读取。目录归属及筛选由定制包负责 | 约 75 | C030、C031，RLock 与 install_snapshot |
| `src/chrys/service/tools/builtins/filesystem.py` | 1 | 同时导入 APP_DISPLAY_NAME 和 format_exception_log_summary，分别供已有工具说明与上游异常摘要调用 | 2 | C056，_ReadMaxTokens |
| `tests/architecture/trajectory_wait_manifest.json` | 1 | 用上游 inventory 工具从合并后源码再生成，以正式版规则为起点，逐条复核重开项 | 生成器决定，旧基线 +182/−4 | 既有 MARKER_EXEMPTIONS，tier-migration |
| `tests/orchestration/invoker/test_runtime_recipes.py` | 1 | 子代理断言同时排除 AIxCoding documentation 和 Memory 标题，主代理保留品牌断言。仅调整对应上游行为预期 | 2 | C094，主子代理提示词断言 |
| `tests/service/agent_middleware/test_extension_tool_hooks.py` | 1 | hook 收到带 AIxCoding 的 note，调用方结果按上游检查 Result withheld。保留日志脱敏断言 | 3 | C143，after_tool 失败断言 |
| `src/chrys/service/llm/clients.py` | 增补 B1 | 仅此工厂掌握受管绑定类型。沿现有工厂参数将网关开关传给 RequestHeaders，在受管模型的 check_target 中调用定制隔离函数 | 增量不超过 +12/−2 | factory-passthrough、plugin-request |
| `src/chrys/service/llm/wire_client.py` | 增补 B1 | RequestHeaders 接收开关，stamp 按开关决定是否读取登录凭据。请求发出前的校验与普通模型行为保持不变 | 增量不超过 +8/−3 | gateway-access、C021、C022 |
| `src/chrys/app/acp/session_manager.py` | 增补 B2 | delete_model_profile 将多来源删除委托给定制目录模块，将归属异常转换为 ACP 错误。保留模型 ID 校验与成功返回结构 | 增量不超过 +18/−26 | C178，delete_model_profile |
| `src/chrys/app/tui/screens/models/screen.py` | 增补 B2 | _do_delete 在工作线程调用同一删除入口，拒绝时提示刷新。保留只读门禁、缺文件提醒和成功后的默认项处理 | 增量不超过 +22/−30 | C177，_do_delete |
| `src/chrys/service/profiles/models/registry.py` | 增补 B3、B4 | 在目录加载与安装处接入定制来源选择，保留来源、重复告警、锁及修订号语义，修正固定宣称后读文件覆盖的告警。注册表负责发布选择结果 | 本轮不超过 +35/−18 | source-priority，加载并安装目录 |
| `src/chrys/service/profiles/reload.py` | 增补 B3、B4 | 模型扫描保留无效文件回退和版本核验，按同一规则装入重载视图。该入口独立组装上次有效来源 | 本轮不超过 +16/−6 | reload-priority，ProfileReload.scan |
| `src/chrys/app/tui/screens/models/screen.py` | 增补 B5 | _do_delete 将侧栏顺序和原生模型传给定制选择函数。区分空白编辑项和可用默认项，协调持久与进程指针，保留上游重载流程 | 相对 B2 不超过 +24/−26 | default-after-delete，_do_delete |
| `src/chrys/service/llm/chat_completions/client.py` | 增补 B6 | 沿用现有取消挂点，向跟踪器传入本次请求最终模型。这里同时持有请求参数和实际 HTTP 请求 | 本轮不超过 +8/−3 | 沿用 llm-queue 的 cancel queued request on abort |
| `tests/app/cli/test_run.py` | 增补 B7 | 同一测试内的人类可读输出与 JSON 使用同一份已确认的 AIxCoding 离线提示。保留原始错误、语言、代码和会话断言 | 本轮不超过 +6/−5 | 沿用 C089，离线错误断言 |
| `tests/app/tui/screens/test_fork_session_dialog.py` | 增补 B7 | 新增的三个分支断言使用已安装的 aixcoding-cli，逐字校验会话 ID 和沙箱开关 | 本轮不超过 +5/−3 | fork-sandbox-command，复制命令 |
| `tests/app/acp/test_chrys_in_chrys.py` | 增补 B7 | 仅将嵌套 ACP 集成测试在当前 Python 环境内查找的入口更正为 aixcoding-cli，保留查找范围和失败断言 | 本轮不超过 +3/−1 | nested-acp-command，shutil.which |
| `tests/app/cli/test_serve.py` | B8 修订版 | 保留两个测试入口及标记，提取 GBK 与字符集检查，新增定制测试辅助模块导入 | 本轮不超过 +4/−11 | 沿用 C151-C152，登记不变 |
| `src/chrys/service/profiles/models/loader.py` | 增补 B11 | 在模型 YAML 解析处提供可选观察回调，复用同一次解析的路径和映射。只传递信息，不判断服务端归属 | 本轮不超过 +24/−8 | scan-origin，模型目录解析 |
| `src/chrys/service/profiles/models/registry.py` | 增补 B11 | read_profiles 将扫描函数和目录交给定制选择模块，在同一视图中完成来源识别 | 本轮不超过 +6/−5 | 沿用 source-priority |
| `src/chrys/app/tui/screens/agents/panels/skills.py` | B12 | 3 处采用主线已签 F2 只读目录展示，保留工作及引用目录、信任门控和隐藏开关原值 | 与 f93ddc2d 一致 | 沿用 skills-config-dirs 既有标记 |
| `src/chrys/service/profiles/models/loader.py` | B12 | 1 处组合主线超时默认值和正式版非负重试校验，保留 B11 解析观察 | 相对 eecb2912 不超过 +3/−1 | 沿用 stream-stall-timeout 和 scan-origin |
| `locales/chrys.pot` | B12 | 2 处按已合并消息源提取，保留正式版新增消息和主线只读目录消息 | 由提取结果决定 | 生成目录，沿用翻译登记规则 |
| `locales/zh-Hans/LC_MESSAGES/chrys.po` | B12 | 3 处按合并结果更新中文，去除废弃复选框文案，复核占位符与模糊项 | 随消息目录 | 沿用翻译登记规则 |

## PR #201 主线同步增补 B12

将 main_aixcoding_cli 的 f93ddc2d 并入升级分支 eecb2912，共同起点 94acea8b。
主线新增 25 个提交、101 个文件。预演有 10 个重叠文件，其中 4 个文件存在 9 处文本冲突。
R1 评估：复用主线已签的目录展示与超时机制，不增加上游挂点、依赖、豁免或新配置。
升级侧技能面板变化只涉及原复选框及其提示。主线已移除复选框，目录列表接收 workspace_roots
和 workdir_skills_enabled。保留主线实现，验证引用目录与可信开关，不恢复已删除消息。
模型加载沿用 ModelProfile.http_read_timeout（630 秒），显式值照旧，http_max_retries 保留 minimum=0。
保留 B11 在同一解析视图读取来源标记的接线。

模型编辑器、代理配置、主屏配置动作、模型 schema、翻译 ID 和模型加载测试只复核自动合并结果。
定制测试适配仅涉及 `aixcoding/tests/tui/test_skills_config_wiring.py`。合并验证发现主线测试构造
RuntimeConfigCallbacks 时未提供正式版新增的必填异步回调 pick_model，导致 6 个 F2 用例在断言之前失败。
按正式版测试先例补齐 AsyncMock，保留目录列表和信任开关的原断言，不改变生产回调、上游清单或测试选择。
验证 F2、F4、超时与重试、B9 至 B11、i18n、登记和架构。若实际冲突超出本表，先复核范围。
保留现有 self-review.md 和 verification.md 的全部未提交内容，不纳入本次冲突处置。
Git 写命令另行逐条授权，保留现有提交历史。

## 2026-12-28 首轮独立自审增补 B9 至 B11

基线为已推送的 2cebc0b7，三项均已在隔离目录复现。责任人决定三项修复后复审。
本节不包括主线同步、Git 写操作或发布。签认后先增加失败回归，再实施修复。

### B9 删除前拒绝未登记的同 ID 来源

仅改 `src/chrys/service/aixcoding/models/deletion.py` 和 `aixcoding/tests/catalog/test_delete_ownership.py`。
在现有目录锁内，首次删除前用原生目录读取规则核对实际同 ID 来源与注册表记录，兼容既有无来源时的规范路径回退。
发现新别名、未登记的规范文件、目录读取错误或已知来源归属变化时整批拒绝，沿用现有刷新提示。
保留已缺失来源清理及逐文件字节复核。无关的合法模型不影响删除。不在注册表锁内读取磁盘。
验证两个独立注册表先加载 old.yml，另一端保存 mine.yaml 后分别经 ACP 和 F4 删除，拒绝时字节、
注册项与默认项不变。覆盖新增异名文件、重载后成功删除及外部编辑竞争。目录锁不保证外部写入的事务性。

### B10 过期目录结果不得覆盖新发布

仅改 `src/chrys/service/aixcoding/models/catalog.py` 和 `aixcoding/tests/catalog/test_catalog_sync.py`。
在写盘锁内记录本次服务端状态和服务端文件内容指纹，随同步结果仅在内存传递。
发布时在同一目录锁内复核当前状态、文件集合和指纹。若不一致或不可读，记录原因，放弃旧发布及 UI 回调，
不回写磁盘，不覆盖新注册表。继续重读用户来源，用户编辑不应误判为服务端变化。保留旧结果兼容路径。
验证先写 A 再写 B、先发布 B 再发布 A，覆盖同版本同 ID 内容变化、服务端文件缺失和正常用户编辑。
成本是每轮在锁内额外读取服务端文件，禁止记录配置原文或凭据。

### B11 回滚预览与实际加载使用同一份解析结果

定制实现位于 `src/chrys/service/aixcoding/models/selection.py`，测试位于
`aixcoding/tests/catalog/test_catalog_sync.py`，上游改动限本表两处。R1 评估表明当前扫描结果只有模型和指纹，
无法从指纹还原归属标记，再读现场文件会绕过 profile_file_view。选用模型解析处的可选回调，
在本次扫描局部收集有效标记路径，不保留映射、凭据或全局状态，不复制解析器，不修改通用扫描和插件代码。
保留别名排序、校验、告警、指纹和无效来源回退。验证投影内 server.yml 带标记且 server.yaml 为同 ID 用户配置，
现场缺失或与投影相反时预览、落盘重载结果一致。覆盖正常扫描、损坏文件及插件绑定回滚路径。

### 验收与回退

用原复现步骤验证三个问题，跑目录删除、同步、重载、插件绑定及相关 Smart，复核 Ruff、类型、R2、R3、
导入边界、登记 strict 和文档检查。增量交回独立评审，责任人确认处置后再签自审。
不增加依赖、测试豁免或持久化格式。回退时成组撤回 B11 的两处接线、登记和定制使用方，
B9、B10 各自独立回退。未获签认前登记为拟实施状态，新增标记尚未进入源码。

## 2026-12-28 架构验证增补 B8 修订版

test_test_modules_stay_under_line_cap 要求每个测试模块不超过 2,000 行。原分支 1,989 行，
正式版 1,982 行，自动合并后 2,007 行。R1 采用提取辅助函数方案，新增
`aixcoding/tests/branding/serve_banner.py`，原测试文件仅增加一次导入，两处调用替代原函数体，
预计降至 1,999 行。两条测试保留原名、原落点、原标记和收集方式，保持 GBK 子进程退出检查、
错误输出和字符集断言。C151-C152 继续生效，无需修改品牌设计或办理退役。
不改产品、上游行数上限、豁免和依赖。验证原 serve 测试、架构行数守卫、导入边界、定制登记 strict 和 Smart。

## 2026-12-28 阶段验证增补 B7

首轮 Smart 暴露两项 CLI 参数化断言和一项分叉会话断言。另用本机模拟服务定向检查嵌套 ACP，
发现其明确查找 `icode`，虚拟环境仅有 `aixcoding-cli.exe`。正式版新测试仍按原版入口或显示名判断。
已有品牌定制保留 AIxCoding、aixcoding-cli 和发行名 iCode-TUI，具体常量见 `foundation/branding.py`。
R1 评估为仅改三个测试内的品牌字面值。定制测试不能修正原测试的精确比较，在运行时添加别名会破坏单命令契约。
三处均不调整运行时代码、断言强度、测试选择和平台条件。两处新挂点及原 C089 随品牌定制同步回退。
独立重试这四个用例，核对 CLI 的两种语言、命令的三种开关和模拟 ACP 交互。
在原版同样失败的 Windows 沙箱用例单独报告，不在此处修改或排除。

## 2026-12-28 自查增补 B3 至 B6

继续在同一升级分支处理四项复现问题。增加两条上游路径 `reload.py` 和 `chat_completions/client.py`，
另两处为现有冲突文件中的增量。无需改动上游测试、数据格式、依赖或豁免。定制逻辑和回归测试单独维护。

- **B3 同 ID 的服务端模型优先**。目录同步发布、冷启动、重载按同一优先级选择。服务端规范来源优先于
  声明相同 ID 的本地别名，保留用户文件。使用实际扫描目录及其来源，不按进程的另一个账号目录判断。
- **B4 保持编辑结果**。同一用户 ID 的有效规范文件 `<id>.yaml` 优先于旧别名和 `.yml`。
  同级仍按既有扫描顺序后读者优先。同 ID 的用户来源全部保留供删除，保留损坏文件的上次有效值和插件集。
  在 `src/chrys/service/aixcoding/models/` 统一选择，注册表锁内不读盘。仅修改同步发布会漏掉另两条入口，
  仅修改保存会遗漏已有重复文件。禁止为消除重复而改名、删除或重写用户文件。
- **B5 F4 删除后的默认项**。先按侧栏顺序选可用用户模型，再选可用的服务端原生模型。
  没有可用原生替代项时清除被删的持久默认指针。空白表单可继续编辑，插件模型只用于会话。
  仅当进程指向被删项时重选，优先有效的持久默认项。沿用原有保存失败提示和后端刷新。
  仅修改侧栏过滤会把受管模型暴露给编辑器，选择规则放到定制目录，界面负责传入候选、写指针。
- **B6 排队取消**。跟随上游请求模型解析，包含 `extra_body.model` 覆盖。网关取消使用请求体中的实际模型值，
  保留原请求 ID、认证和仅排队时取消的约束。沿用 B1 的插件隔离。复用已构造的请求参数，
  避免反解编码后的请求头或重新解析完整请求体。
- 在 `aixcoding/tests/catalog/` 和 `aixcoding/tests/llm/` 用独立临时目录、真实注册表、界面和模拟传输验证。
  先逐项做定向回归，最后统一执行 Smart Test。回退按 B3 与 B4、B5、B6 三组分别撤销接线、定制实现及登记。

## 2026-12-28 自查增补 B1、B2

仅处理以下两项。行数相对已暂存的合并结果计算。新增人工适配的上游路径仅有 `clients.py`。
其余三处复用原冲突文件。保留原 17 处冲突的统计。无需新增依赖或修改上游测试。

### B1 插件模型与登录凭据隔离

- 以工厂已经核验的 `BoundModelProfile` 身份为准。普通模型继续逐请求读取登录 token，
  插件模型只使用其已授权的绑定凭据。保留上游对目标地址、路径、重定向、环境代理和日志的约束。
- 在 `src/chrys/service/aixcoding/llm_call_interception/` 实现受管请求隔离。发送前清除所有大小写的
  `token` 头，在 HTTPX 请求本地扩展中标明归属，防止可选凭据策略再次填入。扩展不进入请求头或正文。
  `src/chrys/service/aixcoding/llm_queue/queue_cancel.py` 识别该标记，在读取凭据、构造 tracker 之前返回。
  即使收到排队帧后流中断，也不向其他路径发起取消。普通模型的内部网关认证和取消保持原行为。
- R1 对比。只改可选拦截器会漏掉未安装策略的调用。仅按域名判断无法区分同一服务上的插件与普通模型。
  复用上游每次尝试必经的受管目标检查和公开的 HTTPX 请求扩展，可以保留现有 Chat、Responses、Anthropic
  三条协议路径，避免分别改动协议客户端。回归覆盖有无策略、同域混用、登录和退出、取消与重试。

### B2 删除前验证模型文件的当前归属

- 在 `src/chrys/service/aixcoding/models/` 集中实现校验和删除。同步写盘与删除使用同一目录对应的
  `FileLock`，有界等待，获取失败即停止。网络访问、UI 回调和注册表内存锁不占用文件锁等待时间。
  F4 和 ACP 均保留按请求 ID 拒绝服务端模型的检查。锁内再次确认目录与服务端归属。
- 先检查全部来源，缺来源时校验规范路径。只允许当前可写模型目录内、实际 ID 与目标一致、
  不带服务端标记的普通 YAML 文件。显式 ID 优先，省略时按加载器采用文件名。归属改变、目录变化、
  符号链接、无法判读或同批任一来源不符均拒绝，保留其他文件和注册表，提示刷新重试。
  使用同一份文件内容判断 ID 和标记，删除前复核文件，沿用上游 serializer 的目录防线和缺失文件语义。
  同步进程共同遵守目录锁。外部编辑器不受此锁控制，文件系统也不保证多文件删除原子性。
- R1 对比。只查请求 ID 遗漏异名来源。逐个调用 serializer 后再看结果会让前面的文件先被删除。
  共用定制入口可以在第一次删除前完成整批校验，无需改动上游 serializer 或复制两份策略。
- 定制回归放在 `aixcoding/tests/llm/` 和 `aixcoding/tests/catalog/`。用临时目录和内存传输验证，
  对非目标文件逐字节比对。其余四项自查发现不在本次增补范围内。回滚时按 B1、B2 分组撤销接线和对应实现。

## 自动合并及跨文件适配

1. **用户模型来源**。0.41.0 的 TUI 和 ACP 通过 `source_paths(id)` 删除同一 ID 的全部文件。
   当前 `_load_custom_profiles` 已取得文件名，但 `apply_catalog` 只留下对象，
   `install_snapshot` 又把 `sources` 清空。此时删除会回退到 `<id>.yaml`，原 `.yml` 或异名文件可在下次加载时重新出现。
   建议在 `src/chrys/service/aixcoding/models/catalog.py` 中给 CatalogSyncResult 追加默认空的用户来源记录，
   复用本轮目录和已读取的完整文件名。仅传递本轮保留且 ID 未与服务端冲突的用户记录，同 ID 多个来源全部保留。
   在 C031 现有方法上增加可选关键字参数，原调用继续支持无来源快照。一次换入 profiles 与 sources，revision 加一，
   保留插件 managed 集合。锁内无磁盘 I/O。删除仍由上游 serializer 校验路径和目录。
   在 `aixcoding/tests/catalog/test_catalog_sync.py` 与 `aixcoding/tests/catalog/test_read_only_gate.py`
   覆盖发布、重载、编辑、删除和同 ID 冲突，校验服务端文件与用户文件的实际内容。
2. **测试收集**。`aixcoding/tests/branding/test_branding_runtime.py` 直接导入的 `_INSTRUCTIONS`
   在上游已移除。改为调用 `context_instructions(automatic_compaction=...)` 的两种模式和
   `ReminderInstructionsProvider().contributed_instructions()`，分别断言非空、对应场景内容和品牌自称缺失。
   延续 C053 退役后的验证意图。
3. **自动合并复核**。检查 `scripts/check_wheel.py` 的命令和手册探针与新增引擎检查是否同时执行，
   核对构建脚本、CD、语言目录、插件与共享 skills、队列的三条构建路径、错误上报和网关取消。
   逐项检查现有 marker 的上下文及实际调用链，结论追加至 verification。

批次内维护六件文档。验收通过后更新 `aixcoding/docs/standards/UPGRADE-RUNBOOK.md` 的当前基线及完成日期。

## 对上游隐式行为的假设

- 上游要求沙箱决定先于创建线程。验证配置加载、日志落盘和带外观测在启用沙箱时均按权限工作，启动失败沿用上游拒绝策略。
- 插件由 `service/plugins/runtime.py` 写入 managed，服务端同步和用户模型共用原生记录。
  仅过滤 managed 会让服务端模型进入编辑页。反向只过滤服务端 ID 会让插件模型进入编辑页。
- 刷新时保留服务端的无来源快照，带来源的用户记录由磁盘扫描重新装入。对照旧有 reload 窗口恢复测试，防止重复和丢失。
- 失败事件的所有权判断已由 _owned 改为 _usage。若在判断后才绑定错误，循环持有的请求会丢失 ACP 网关错误码。

## 定制点登记预告

首版沿用既有 164 行登记、251 处标记作为比较起点，未新增及退役定制点。C030/C031 负责原有快照和并发语义，
本次在同一方法传递用户来源。插件 managed 集合只管理插件提供的模型，无法接管内部目录同步与凭据校验。
插件命令分派也未覆盖 C004 的进程启动时机。以上建议保留，最终逐点裁决记入 verification。
若需新增挂点、变动登记表或淘汰定制，先交责任人决定并按 R10 更新对应设计。

B1 增补拟新增以下两处标记，B2 沿用现有标记。目标为 166 行登记、253 处标记。以重签后的实现对账为准。

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
|---|---|---|---|---|---|---|
| upstream-merge-v0-41-0:scan-origin | src/chrys/service/profiles/models/loader.py | AIxCoding catalog: observe parsed model sources | 1 | 在当前模型解析视图内传递归属信息 | 高 | 〔上游等价〕原生扫描结果携带同一视图中的来源归属时复核 |
| upstream-merge-v0-41-0:plugin-request | src/chrys/service/llm/clients.py | AIxCoding llm_call_interception: isolate plugin requests | 1 | 受管模型 check_target，逐次调用 | 高 | 〔上游等价〕上游提供可强制隔离额外凭据和网关旁路请求的受管模型策略时复核 |
| upstream-merge-v0-41-0:gateway-access | src/chrys/service/llm/wire_client.py | AIxCoding auth: bind gateway access | 1 | RequestHeaders 的受管模型开关 | 高 | 〔随组〕随 C021 登录凭据注入逻辑一并复核 |
| upstream-merge-v0-41-0:source-priority | src/chrys/service/profiles/models/registry.py | AIxCoding catalog: select model sources | 1 | 模型目录加载时应用来源优先级 | 高 | 〔上游等价〕上游支持指定同 ID 文件优先级并保留多来源时复核 |
| upstream-merge-v0-41-0:reload-priority | src/chrys/service/profiles/reload.py | AIxCoding catalog: reload model sources | 1 | 重载候选在无效文件回退后保持相同优先级 | 高 | 〔随组〕重载与冷启动共用模型注册入口时复核 |
| upstream-merge-v0-41-0:default-after-delete | src/chrys/app/tui/screens/models/screen.py | AIxCoding catalog: choose a selectable native default | 1 | 删除后从可用原生模型选择默认项 | 中 | 〔上游等价〕上游支持隐藏可选模型与空默认项的分离策略时复核 |
| upstream-merge-v0-41-0:fork-sandbox-command | tests/app/tui/screens/test_fork_session_dialog.py | AIxCoding branding: fork sandbox command | 1 | 沙箱参数与用户可用的分叉命令 | 低 | 〔随组〕随 C184 的分叉命令品牌断言一并复核 |
| upstream-merge-v0-41-0:nested-acp-command | tests/app/acp/test_chrys_in_chrys.py | AIxCoding branding: nested ACP command | 1 | 嵌套 ACP 集成测试查找安装入口 | 低 | 〔随组〕随用户命令品牌定制一并复核 |

## 风险与回滚

优先复核跨账户文件归属、沙箱启动顺序和网关凭据。验证失败时保留日志、问题路径和复现条件，阻止进入发布。
合并前记录工作树和起点，合并中需要撤销时先核实并保护并发修改，逐条授权后中止合并。
已共享的合并提交按第一父提交生成回退提交，经同一验证流程交付。测试使用临时配置与独立模型目录。

## ADR 判定

沿用升级手册既定合并方式、原有快照机制和现有定制点，目标版本已由责任人指定。
本次适配可随升级回退，沿用现有分层及数据格式，未引入新的上游私有 API 依赖。按 §6 四项判据，建议沿用现有 ADR。
