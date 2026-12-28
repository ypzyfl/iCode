# 验证记录：升级至 iCode v0.41.0

## 2026-12-24 基线与版本

以下证据采自代码合并前。批次文档写入前，工作树、暂存区和未跟踪文件检查均干净。

```powershell
git status --porcelain=v2 --branch --untracked-files=all
git reflog show main_aixcoding_cli_upgrade_0.41.0 --date=iso
git ls-remote origin refs/heads/main_aixcoding_cli refs/heads/main_iCode refs/heads/main_aixcoding_cli_upgrade_0.41.0
git ls-remote https://github.com/openJiuwen-ai/iCode.git refs/heads/main refs/tags/v0.38.0 'refs/tags/v0.41.0*' 'refs/tags/0.41.0*'
git merge-base HEAD 03f6e411
git rev-list --left-right --count 03f6e411...origin/main_iCode
git diff --shortstat 1fe4b1cd 03f6e411
```

- 本地升级分支于 09:27:34 +0800 从同名远端跟踪分支创建。首次远端查询时，升级分支和定制主线均为 `94acea8b`。
  本地定制主线当时落后 123 个提交。当前产品版本 0.38.0。
- 正式版标签指向 `03f6e411fcf38feb717f436b73a47abad077c04c`，提交说明为 `!405 merge release/0.41.0 into main`。
  上游与本分支的共同祖先为 `1fe4b1cd`。上游区间 651 个提交，1,489 个文件，+244,056/−23,244。
- 远端镜像 `7b89078e` 已含正式版，左右差 0/32。上游 main 当时为 `a5ba82ea`。
  中断后重查 GitHub 遇到连接重置及 443 超时，以上远端信息取首次成功查询。后续分析使用本地已有提交对象。

## 2026-12-24 文档与定制登记基线

```powershell
uv run --no-sync python aixcoding/tools/check_docs.py --closure
uv run --no-sync python aixcoding/tools/gen_customizations.py --strict
uv run --no-sync python aixcoding/tools/gen_customizations.py --report
```

- strict 通过，164 行登记、251 个 marker、29 份参与登记的 design、27 个退役 ID、0 warning。已读取 report。
- 工作树闭环检查报 12 项缺件。`aixcoding/docs/batches/macos-executor/` 和
  `aixcoding/docs/batches/macos-real-build/` 各为空目录，HEAD 无相应跟踪文件。
  用 `git archive --format=zip -o $zip HEAD aixcoding/docs` 导出至临时目录并解压，
  通过 `uv run python` 调用同一 `aixcoding.tools.check_docs.run_check(文档快照路径, closure=True)` 复核通过。
  统计为 40 ADR、65 design、64 self-review。新批次草案产生后的签认和闭环另行核验。
- MADR 低频审计共两项，11 月和 12 月各一项。模型 reasoning 映射为单一字段调整。
  OTel 二进制 CD 条目还包含跨仓交付契约和多次修订，建议责任人复核是否升格为 ADR。无同主题堆积，待裁决。

## 2026-12-24 定制测试基线

```powershell
uv run --frozen pytest aixcoding/tests -n0 -q -m 'not integration and not gc_calibration'
```

Windows、Python 3.14.10，退出 1，1,826 passed、58 skipped、29 failed，179.73 秒。
失败分布为自动更新脚本 1 项、macOS 打包 22 项、遥测归档 6 项。

```powershell
$env:PYTHONUTF8='1'
$env:Path='C:\Program Files\Git\usr\bin;' + $env:Path
uv run --frozen pytest aixcoding/tests/auto_update/test_runner.py::test_posix_wrapper_scripts_are_valid_shell aixcoding/tests/packaging/test_macos_pkg.py aixcoding/tests/telemetry/test_binary_cd.py -n0 -q --tb=line
```

复测 50 项，退出 1，28 passed、22 failed，2.97 秒。补充 sh 和 UTF-8 后，原先的 7 项缺命令与编码失败通过。
余下 22 项均来自 `test_macos_pkg.py`，创建符号链接时触发 WinError 1314。原生打包行为仍待在具备权限的环境验证。

## 2026-12-24 合并预演与静态检查

```powershell
git -c core.quotepath=off merge-tree --write-tree --messages HEAD 03f6e411fcf38feb717f436b73a47abad077c04c
git diff --name-only 1fe4b1cd HEAD
git diff --name-only 1fe4b1cd 03f6e411
```

预演使用临时 GIT_OBJECT_DIRECTORY，原仓库对象作为只读备选。退出 1，交集 75 个路径。
15 个文件发生 17 处内容冲突，模型管理页面和注册表各 2 处，其他各 1 处。逐项处置建议见 design 的 R2 表。
另 60 个文件自动合并。预演树仍含冲突双方文本，标记文本初筛无法替代最终严格对账。

- 手册路径核查通过。两端 BUNDLED_DOCS_PATH 与 BUNDLED_DOCS_PREFIX 均指向包内 app/tui/screens/guides/_docs，冲突在 wheel 来源键。
- 用 `uv run python` 解析定制产品与测试中指向变更模块的直接 from 导入，扫描 64 个模块、276 个导入名。
  查到 `aixcoding/tests/branding/test_branding_runtime.py:24` 引用了上游已删除的 `_INSTRUCTIONS`。
  已核对 0.41.0 的公开渲染接口。该扫描只覆盖静态直接导入。
- 静态对照模型快照和上游删除代码，发现原始来源丢失风险。合并后需验证 `.yml`、异名文件和同 ID 多来源的删除结果。
  设计与测试方案已列出验证路径。当前阶段尚无合并后运行结果。

## 2026-12-24 设计草案校验

```powershell
uv run python aixcoding/tools/check_docs.py
uv run python aixcoding/tools/gen_customizations.py --strict
```

普通文档校验通过，扫描 40 ADR、66 design、65 self-review。严格对账通过，164 行、251 个 marker、
29 份登记来源、27 个退役 ID、0 warning。用仓库的 parse_table_section 解析 R2 表，与隔离对象目录中的
merge-tree 冲突路径及每个文件的冲突块数逐项比较，六件齐全，15 个路径及 17 处冲突全部相符。
设计和自评审状态均为草案，交付前须另跑闭环检查。

## 2026-12-24 本地合并与冲突处置

张治洲签认 design.md 后，按单独授权在 `main_aixcoding_cli_upgrade_0.41.0` 执行
`git merge --no-commit --no-ff 03f6e411fcf38feb717f436b73a47abad077c04c`。
HEAD 仍为 `94acea8b`，MERGE_HEAD 等于上述正式版提交。Git 自动合并的内容已进入索引。
按后续指令处理工作区文本，尚未执行 git add。以下记录对应暂存前检查点。

| 路径或符号（完整路径见 design 的 R2 表） | 实际处置 |
|---|---|
| pyproject.toml | 保留定制手册来源和上游 jiuwenbox 构建说明，核验安装包内两组资源 |
| acp/server.py、session_manager.py | 保留 GatewayQueueStatus，移除失效导入。先拒绝删除服务端模型，再按上游遍历用户来源 |
| cli/app.py、main/commands.py、main/ports.py | 先启用沙箱，再执行定制启动。登录回调在带默认值的插件回调前，保留 unless_resuming 和队列显示、清除接口 |
| models/screen.py、registry.py（各 2 处） | F4 排除插件及服务端条目，默认项取可见列表。锁内读取、发布和重载，保留重复 ID 告警，快照支持多来源 |
| platform/__init__.py | 同时保留 logical_config_dir 和两项定制路径 |
| observer.py、wire_client.py | 在判断 _usage 前绑定网关失败信息。校验最终请求模型后读取登录凭据，保留队列及流失败回调 |
| filesystem.py | 同时保留品牌常量和上游异常摘要导入 |
| trajectory_wait_manifest.json | 以正式版为起点重生成。3,603 项中重开 1 项 chrys.orchestration.engine.build.construction:build_agent:4，调用增加队列回调，原规则 unresolved 仍适用。第二次重开 0 项 |
| test_runtime_recipes.py、test_extension_tool_hooks.py | 子代理排除品牌说明及 Memory 标题。分别验证 hook 的品牌提示和调用方收到的 Result withheld |

- 对照 AUTO_MERGE 逐文件计数共 17 处。工作区 15 个路径的冲突标记数为 0，
  `git ls-files -u` 仍有 45 条索引记录，须暂存后再确认清零。
- 对 60 个自动合并路径比较 `git diff --unified=0 1fe4b1cd HEAD` 与
  `git diff --unified=0 MERGE_HEAD` 中的定制增删行，忽略文件头与位置，60 对均一致。
  此项仅核对文本。构建脚本和 CD 沿用 aixcoding-cli，技能适配器保留定制路径、共享目录和插件入口。
  主会话按 target.session_id 绑定回调，经 builder 传给 create_client。按 model-queue-progress 的既定范围，
  子代理与工作流节点仍未注入队列显示回调。
- `git diff --check` 通过。相对 HEAD 的整批检查报 50 处行尾空白、1 处文件尾空行，
  均在 third_party/jiuwenbox 的 6 个文件中。`git diff --quiet MERGE_HEAD -- third_party/jiuwenbox`
  返回 0，保持上游原文。15 个冲突路径相对两端、7 个定制路径相对 HEAD 的空白检查通过。

## 2026-12-24 工作区验证

- `uv sync --frozen`、`uv lock --check` 和版本检查通过，命令报告 0.41.0。
  `uv build` 生成源码包与 wheel。用 `uv run --no-sync python scripts/check_wheel.py dist/icode_tui-0.41.0-py3-none-any.whl`
  安装到临时环境，唯一命令 aixcoding-cli 的版本、14 个帮助页面、65 个手册文件、53 个引擎文件、
  中文目录、ripgrep 和引擎策略探针通过。
- Ruff check --no-fix 及 format --check 通过（3,330 个文件），ty check --error-on-warning
  覆盖 src/chrys 的 win32、linux、darwin，均通过。scripts/i18n.py check 通过。
- 上游定向 9 个文件，366 通过、8 跳过。定制定向 10 个文件首次 377 通过、14 失败。
  更新 F4、ACP、会话恢复测试替身后 391 通过。新增目录回归覆盖同 ID 的异名 .yml 和 .yaml，
  经真实 ACP 编辑、删除及重载后用户记录消失，服务端文件未变，插件仍可选。
- 首次合并后定制串行复测 1,832 通过、58 跳过、24 失败。除基线 22 项外，
  评分弹窗替身缺少 reserve_slash_names，原始日志旧断言要求明文 token。
  补齐替身，并检查脱敏前的请求头、实际发送的头和落盘日志。两种凭据均不得写入日志明文。
  这两个定制测试文件复测 26 通过，未改上游脱敏实现。
- 保持基线复测的 UTF-8 与 Git Bash PATH，执行
  `uv run --frozen pytest aixcoding/tests -n0 -q --tb=line -m 'not integration and not gc_calibration'`，
  退出 1，1,834 通过、58 跳过、22 失败，173.03 秒。失败全部为 test_macos_pkg.py 的
  WinError 1314，与升级前在本机复测的符号链接权限问题相同。
- 以正式版 03f6e411 为比较基准，R2 检查 119 个上游路径、批准池 150 个，R3 检查 116 个、
  豁免 3 个，均通过。导入边界检查覆盖 1,503 个文件。严格登记与基线一致，164 行、251 处标记、
  29 份登记来源、27 个退役 ID、0 警告。建议维持既有登记，尚待完整语义核查与责任人裁决。
- check_docs.py 普通检查通过，扫描 40 ADR、66 design、65 self-review。--closure 返回 1，
  本批次 self-review.md 仍为草案，另有基线两个空目录的 12 项缺件，共 13 项。
- 待完成项包括暂存后复核、verify.py --full、手工冒烟、独立评审与文档闭环。
  合并提交后须按实际 merge-base 重跑 R2/R3 并核验双亲。尚未更新升级完成基线。

## 2026-12-28 暂存后复核与两项阻塞问题

合并仍在进行。定制起点为 94acea8b，MERGE_HEAD 为 03f6e411，AUTO_MERGE 为 43fd1788。
`git diff --cached --name-only AUTO_MERGE` 为 22 个文件。原冲突清单 15 个文件、17 处与第一版设计相符，
其余 7 个为模型目录实现和 6 个定制测试。另 60 个双方修改且自动合并的文件，逐个比对定制增删行一致。
`git ls-files -u` 为空，`git diff --cached --check AUTO_MERGE` 通过。先前 plan 中的 15 个未合并路径已过时。

责任人选择本轮处理 B1、B2。设计头部已由责任人更新为已确认、同意补签。本次增量以当前索引为基准，
不包含另四项存量问题。以下测试使用独立临时目录、虚拟凭据与进程内 HTTP 传输，不访问真实模型网关。

- B1 新建 `aixcoding/tests/llm/test_managed_model_gateway.py`。修复前 9 失败、2 通过。
  Chat、Responses、Anthropic 在有无拦截策略时均捕获额外 token，另有登录凭据读取和额外取消请求。
  修复后与队列取消、HTTP 拦截、登录凭据接线测试一起执行，278 通过。
- B2 新建 `aixcoding/tests/catalog/test_delete_ownership.py`。修复前 14 失败、2 通过。
  用同一 ID 的两个来源模拟接管，两个入口均先删除了有效用户文件，又删除了服务端文件。
  初版修复后目录测试 145 通过。追加大小写和非普通文件用例后，Windows 复现无显式 ID 的
  `Mine.yaml` 被 `mine` 误删。核对目录实际大小写后，删除专项 18 通过。
- 补充复核使用独立 Python 进程争用真实目录文件锁，子进程拒绝删除并保留原记录。
  挂载 Textual 的模型管理页，先打开删除确认框，再让目录同步接管异名来源后确认，
  观察到含 `/reload` 的错误提示。三个文件字节和目标注册项均保留。
- 上游 14 个定向路径涵盖模型注册、ACP、F4、重载、插件绑定和客户端。沙箱内 709 通过、6 跳过后，
  因 Windows 专属权限和硬链接限制累计 5 项失败而停。使用正常临时目录复跑同一组，942 通过、14 跳过，退出 0。

定向验证命令使用 PowerShell，环境同基线的 UTF-8 和 Git Bash PATH。

```powershell
uv run --no-sync --no-cache python -B -m pytest aixcoding/tests/llm/test_managed_model_gateway.py aixcoding/tests/llm/test_model_queue_cancel.py aixcoding/tests/llm_call_interception aixcoding/tests/auth/test_llm_token_wiring.py -n0 -q --tb=line -m 'not integration and not gc_calibration'
uv run --no-sync --no-cache python -B -m pytest aixcoding/tests/catalog/test_delete_ownership.py -n0 -q --tb=line -m 'not integration and not gc_calibration'
uv run python -B -m pytest tests/service/profiles/models tests/app/acp/test_session_manager_profiles.py tests/app/acp/test_session_manager_delete_model_profile.py tests/app/tui/screens/test_models_dialog_deletion.py tests/app/tui/screens/test_model_config_model_list.py tests/app/tui/screens/test_model_config.py tests/app/tui/screens/test_reload_profiles.py tests/app/tui/screens/test_model_picker.py tests/service/llm/test_wire_client.py tests/service/llm/test_raw_http_log.py tests/service/llm/test_openai_client_stacks.py tests/service/llm/test_headers.py tests/service/llm/test_clients_factory.py tests/service/plugins/test_bindings.py -n0 -q --tb=line -m 'not integration and not gc_calibration' --timeout=240 -o faulthandler_timeout=225
```

## 2026-12-28 增补 B1 至 B7 复核

本次只处理工作区。第二次补签意见为同意 B3 至 B6，第三次补签意见为同意 B3 至 B7。
各项增量均与原先暂存的合并结果分开。责任人的签认字段保留原文。以下为定向测试结果。

| 项目 | 复现与修复后验证 |
|---|---|
| B1、B2 | 将 7 个已暂存的运行时模块读取至独立临时目录，在同一解释器核实导入位置。首批 35 项在暂存版本上 29 失败、6 通过，在修复版本上 35 通过。包括重试、策略重填凭据、目录切换和删除完成后延迟发布 |
| B3、B4 | 首轮 14 项，修复前 11 失败、3 通过。多次发布、冷启动、真实 ProfileReload 和 ACP 编辑均检查有效模型，修复后 14 通过。追加的旧版 .yml、大小写和延时发布 5 项在初版选择规则下均失败。再增补双标记、无用户记录切换账号和刚新建模型场景 |
| B5 | 真实 Textual 模态页的 8 种组合中，原先 6 项失败、2 项通过，修复后 8 项均通过。检查持久值、进程指针、空白编辑项、服务端文件和插件 |
| B6 | 对照请求体、模型头、取消报文与请求尝试 ID。修复前仅未覆盖默认值的 1 项通过，另 3 项失败。上游 build_request 已通过 set_request_model 合并 extra_body，直接传递 request["model"] 后 4 项均通过 |
| B7 | 阶段 Smart 中 CLI 两项与分叉会话一项不匹配。另定向执行嵌套 ACP，旧的 shutil.which("icode") 返回空。改用唯一安装的用户命令，在仓库外临时目录运行 4 项全部通过。若把临时目录放进项目，写文件会在工作区内自动获准，无法验证对外写入的审批事件 |

来源优先级为同 ID 且带标记的服务端来源、用户规范文件、同级别其他来源。两种扩展名均带标记时优先当前
`<id>.yaml`。标记探针只读取冲突项并对照原始扫描指纹，安装不重读文件。无效文件复用上次有效记录，
来源消失才移除。保存在轮询扫描和发布之间完成时，工作线程在同目录锁内重新核对用户文件，保留编辑结果。
无用户文件的同步也携带目录，跨目录时放弃旧快照。外部程序仍可能在校验后改写文件，文件锁仅协调参与方。

定向复测使用下列命令，第一组 255 通过，第二组 4 通过。第二组单独包含本机模拟服务的 ACP 集成用例。

```powershell
uv run --no-sync --no-cache python -B -m pytest aixcoding/tests/catalog/test_catalog_sync.py aixcoding/tests/catalog/test_delete_ownership.py aixcoding/tests/catalog/test_read_only_gate.py aixcoding/tests/llm/test_managed_model_gateway.py aixcoding/tests/llm/test_model_queue_cancel.py aixcoding/tests/llm/test_model_queue_progress.py tests/service/profiles/models/test_registry_duplicate_ids.py tests/service/profiles/test_reload.py::test_last_valid_model_is_kept_by_source_even_for_duplicate_ids -n0 -q --tb=line -m 'not integration and not gc_calibration' --timeout=240 -o faulthandler_timeout=225 --show-capture=no
uv run python -m pytest tests/app/cli/test_run.py::test_classified_headless_error_says_what_went_wrong_with_the_raw_detail tests/app/tui/screens/test_fork_session_dialog.py::test_copy_command_carries_the_process_switch_and_only_public_options tests/app/acp/test_chrys_in_chrys.py::test_chrys_acp_sub_agent_bridges_card_permission_question_result_and_usage_once -n0 -q --tb=short --timeout=180 -m "not gc_calibration"
```

### 阶段 Smart 与正式版对照

调整执行顺序前已经启动的一轮只含 B1、B2 当时的变更。定制套件 1,863 通过、58 跳过、22 失败；
补齐 35 项后定制串行复核 1,869 通过、58 跳过、22 失败。失败均位于 test_macos_pkg.py。
上游 Smart 选中 957 个目标，普通测试 29,263 通过、470 跳过、32 失败，另 20 个子测试通过、1 个警告，
退出 1 后架构套件未执行。此处不把选中数计作通过数。

从 MERGE_HEAD 通过 git archive 导出独立源码，逐进程检查 chrys 来源，再对两份代码运行失败的 32 项。
正式版 29 失败、3 通过，B7 修复前的本工作区 32 失败。三项差异均为上表的品牌预期。
对其余项另用较短的临时路径重试，工作流字节码缓存和分叉文档存储两项通过，剩余 27 项分布如下。

- `tests/foundation/sandbox/test_execution_lifetime.py` 共 24 项。夹具使用 confine.is_within，
  Windows 上该进程隔离后端的平台判断为 unsupported，目录包含比较依赖正斜杠。
- `tests/foundation/sandbox/test_process_boundaries.py` 共 2 项。用例传入 ./bin/server，
  configured_program_paths 使用 os.sep 判断是否为路径。
- `tests/foundation/sandbox/test_rollback_entry_points.py` 共 1 项。扫描结果为 Windows 路径分隔符，
  断言使用 POSIX 分隔符。本地仍运行 CI_LINUX_ONLY 保护的扫描。

没有为这些失败设置跳过、放宽断言或改动上游沙箱。另有本机未授予创建符号链接权限的问题。

### 静态检查和打包

- `uv lock --check --offline --no-cache` 解析 117 个包。Ruff check --no-fix、format --check 通过，
  检查 src、tests、项目脚本和 3 个本次增量定制测试，共 3,329 个格式检查文件。
  ty check --error-on-warning 的 win32、linux、darwin 均通过。i18n check 通过。
  trajectory_wait_inventory 内存重建的 3,603 项与文件一致，重开 0 项。
- 对照 MERGE_HEAD，R2 触及 121 个上游路径、批准池 152 个，原有表格中非文件行仍有忽略告警。R3 核查 118 个路径、豁免 3 个，均通过。
  导入边界 1,507 个文件通过。定制登记 strict 为 171 行、258 处标记、30 份来源设计、27 个退役 ID、0 个警告。
  本轮新增 7 行，未退役、未增加豁免。普通文档检查通过，闭环仍为既有两个空目录缺 12 件和本批次自评审草案。
- 使用 `uv build --wheel --offline` 构建独立验证包，设置 UV_OFFLINE 后运行 `uv run python scripts/check_wheel.py dist/verify-v0410-1egykk/icode_tui-0.41.0-py3-none-any.whl`。
  对比本次 12 个运行时文件与 wheel 内对应文件的换行归一化内容，一致。独立安装仅提供 aixcoding-cli，
  版本 0.41.0，14 个帮助页面、65 个手册文件、53 个沙箱引擎文件、中文资源、策略和 ripgrep 均通过。

### 2026-12-28 远端复核与合入预演

git ls-remote 超时后，使用 gh api 查询分支、标签、发行记录和 compare。未更新本地引用。

- 正式版 v0.41.0 发布于 2026-12-21 01:43:06 UTC，非草稿、非预发布。
  标签与 MERGE_HEAD 均为 `03f6e411fcf38feb717f436b73a47abad077c04c`。
  main_iCode 远端和本地跟踪引用均为 `7b89078e`，包含正式版，另有 32 个提交未引入。
- main_aixcoding_cli_upgrade_0.41.0 本地与远端均为 `94acea8b`，与本地 origin/main_aixcoding_cli 快照相同。
  实际目标 main_aixcoding_cli 已到 `f93ddc2d`，相对起点多 25 个提交，涉及 101 个文件。
  本次测试对象仍是原起点加本地合并和补丁，不含这 25 个提交。
- 10 个重叠路径分别校验远端 blob SHA，归一化换行，以 94acea8b 为共同基线、
  远端主线和当前工作区为两侧，在临时目录用 git merge-file --stdout --diff3 预演。
  以下 9 处为预测结果，不是当前索引冲突。未执行第二次分支合并。

| 预计需手工处理的文件 | 处数 | 后续合入建议 |
| --- | ---: | --- |
| src/chrys/app/tui/screens/agents/panels/skills.py | 3 | 保留主线 F2 目录只读交互，同时核对新版引用目录与信任开关。 |
| locales/chrys.pot | 2 | F2 文案确定后重新提取。 |
| locales/zh-Hans/LC_MESSAGES/chrys.po | 3 | 更新翻译，检查模糊项并重新验证。 |
| src/chrys/service/profiles/models/loader.py | 1 | 保留主线从 ModelProfile 读取 630 秒默认超时和新版 http_max_retries 非负校验。 |

其余 6 个文件文本合并和内存语法检查通过，尚未验证组合行为。包括 F4 的 models/screen.py、
agents/config.py、main/config_actions.py、模型 schema.py、_profile_config_catalog_oracle_ids.py 和模型 test_loader.py。

### 定制登记复核

以登记行、去重文件、标记位置分别统计。对照正式版的升级区间，按本次有无人工处理拆分。

| 范围 | 登记行 | 文件 | 标记位置 |
| --- | ---: | ---: | ---: |
| 未涉及升级变动 | 52 | 44 | 79 |
| 自动合并且未再手改 | 76 | 54 | 120 |
| 人工处理含 B1 至 B7 | 43 | 20 | 59 |
| 合计 | 171 | 118 | 258 |

本次建议保留现有锚点，未新增退役裁决。登记数量对账与下列核心语义抽查分开记录。

- 登录、退出、诊断和审计仍依赖定制会话。上游 serve 的 /auth/logout 不承担 TUI 退出，
  新版插件命令也不能覆盖启动前的登录流程。
- 模型目录仍需服务端来源标识、并发快照和凭据隔离。上游 source_paths 提供多来源记录，
  include_managed 仅区分插件，不能判断同步归属。保留请求头校验、队列进度、取消和统一错误处理。
- 引用目录功能与定制技能目录并存。保留定制目录发现、审批记录和守卫接线。
- 品牌、单一命令入口、内置手册、更新和安装包仍按定制发行要求保留。验证包只覆盖本分支已有内容。

### 2026-12-28 全量验证发现与 B8 修订

- B1 至 B7 统一 Smart 传入 40 个路径，因 pyproject.toml 自动扩大为非集成全量。
  定制 1,902 通过、58 跳过、22 失败。常规 51,014 通过、2,230 跳过、261 失败、2 个警告、
  20 个子测试通过，退出 1，架构未随脚本执行。未排除失败项。
- 该次和 B8 增量运行的 PYTEST_ADDOPTS 误用 Windows 反斜杠，解析后临时目录落在 C 盘根目录。
  这两个临时目录经路径及内容核查后已清理，最终复跑改用 pytest 默认目录。
  取出首次 261 项失败对应的 79 个测试函数，在系统临时目录分别运行正式版和本地候选版。
  两边均为 250 通过、11 跳过、27 失败，失败节点完全一致。包括 1 个符号链接、22 个搜索路径、
  1 个工作流存储、2 个进程设置和 1 个工作流字节码缓存用例。该轮对照串行执行，不能单独证明并行失败原因。
- 单独补跑架构套件，1,399 通过、3 跳过、1 未选、1 失败。test_serve.py 原分支 1,989 行、
  正式版 1,982 行、自动合并后 2,007 行，超过 2,000 行上限。
- 已核实升级设计确认意见“同意 B8 修订版”，日期栏为 2026-12-27。仅提取两段检查到
  `aixcoding/tests/branding/serve_banner.py`，上游测试 +3/−11，降至 1,999 行。
  两个测试入口、标记及原行为断言保留。logo-branding/design.md 与索引无差异。
- 原 serve 和架构行数测试合计 160 通过。完整架构复测 1,400 通过、3 跳过、1 未选、退出 0。
  增量 Smart 上游常规 158 通过、架构 72 通过，定制仍有 22 项打包权限失败，综合退出 1。
  B8 两个文件 Ruff 检查及格式通过。导入边界 1,508 文件通过。R2、R3、文档普通检查通过。
  strict 仍为 171 行、258 处标记、27 个退役 ID、0 警告。

### 2026-12-28 最终合并验证（B1 至 B8）

通过 `uv run python -B aixcoding/tools/verify.py --smart --paths` 传入 42 个路径，
包括相对 AUTO_MERGE 的 31 个已跟踪差异和 11 个新文件。使用 pytest 默认临时目录，
PYTEST_ADDOPTS 为 `-q --tb=line -n6 --timeout=300 -o faulthandler_timeout=275`。
因 pyproject.toml 自动扩大到全量常规测试，排除 integration 和 gc_calibration。

| 套件 | 通过 | 失败 | 跳过 | 结论 |
| --- | ---: | ---: | ---: | --- |
| 定制 | 1,902 | 22 | 58 | 全部失败位于 aixcoding/tests/packaging/test_macos_pkg.py，WinError 1314。 |
| 常规 | 51,008 | 268 | 2,229 | 另有 20 个子测试通过，2 个 OpenTelemetry 弃用警告。 |
| 完整架构，单独执行 | 1,400 | 0 | 3 | 另 1 项未选。常规失败后 Smart 本身未执行架构。 |

综合退出 1。按全部 268 个失败节点定位到测试函数，保留参数化展开，用相同的 6 个进程、
worksteal 和默认临时目录对照 MERGE_HEAD 的临时归档和当前工作区。核对两次加载的 chrys 来源。
两边各 258 通过、18 跳过、29 失败，失败节点集合完全一致，均包含于全量失败清单。

| 模块或目录 | 全量失败 | 两边单独复测均失败 |
| --- | ---: | ---: |
| foundation/test_guard.py（符号链接） | 1 | 1 |
| service/mutations 下 git_calibrator、git_head、git_observation_failures、shell_backup_safety | 204 | 0 |
| service/rsi/test_workdir_seed.py | 11 | 0 |
| service/tools 下 search_explicit_paths、search_ignored_roots、search_paths | 41 | 22 |
| foundation/config/test_process_settings.py | 2 | 2 |
| service/workflows/test_store.py | 1 | 1 |
| service/state/test_fork_session.py | 1 | 1 |
| orchestration/engine/test_rollback_spec_alignment.py | 1 | 0 |
| orchestration/workflows 下 worker_bytecode、package_trust | 6 | 2 |

239 项在分组复测中未重现，其中 215 项为全量中临时测试仓库的 Git 子进程失败。
其余包括搜索、回滚和工作流缓存。尚未证明触发条件，不能视为已修复或全部归因于上游。
本机 LongPathsEnabled 为 0，长路径与符号链接相关失败建议在相应支持环境复核。未改系统配置。
未完成交互式手工冒烟、双 AI 评审与签认，未经授权未同步更新后的主线。

最终核对 HEAD 为 94acea8b，MERGE_HEAD 为 03f6e411。未合并条目为 0，
索引相对 AUTO_MERGE 仍为 22 个路径，索引条目摘要与授权暂存后相同。
另有 15 个未暂存已跟踪文件和 11 个未跟踪文件，工作区及相对 AUTO_MERGE 的暂存增量 diff --check 通过。

### 2026-12-28 失败原因复核

以下为分组诊断，不改写前述全量结果。诊断使用临时目录和只读观察插件，没有修改测试选择规则、产品、Git 配置或系统设置。

| 全量常规失败 | 数量 | 对照结果 |
| --- | ---: | --- |
| Git 子进程及显式搜索 | 234 | 215 项 Git 和 19 项搜索的节点集合在正式版与候选版均精确复现。独立进程复测该组无失败。 |
| 临时目录长度敏感 | 7 | 5 项 worker_bytecode、1 项 package_trust、1 项 fork_session 在短路径下通过。 |
| 短路径仍失败 | 26 | 正式版和候选版完全相同。1 项符号链接、22 项长路径搜索、2 项进程配置、1 项工作流存储。 |
| 回滚超时 | 1 | 未稳定复现，保留并发或负载相关风险，尚不能断定触发原因。 |

#### Git 与搜索

1. 上两次全量中，这 234 项分别集中在 gw3 和 gw5。完整收集后只运行 9 个样本均通过。
   按最后一个工作进程的起始位置重放 804 项，768 通过、35 跳过、1 失败。
   首个失败 Git 子进程退出 128，报告 `missing config value GIT_CONFIG_VALUE_0`。
2. 将前置条件缩小到 `tests/service/mcp/test_stdio_transport.py::TestInheritedStdioEnvironment::test_mirrors_parent_uppercase_no_proxy_to_lowercase`。
   该用例使用 `patch.dict(os.environ, ..., clear=True)`。运行前 Python 映射和新子进程均可见
   GIT_CONFIG_VALUE_0、GIT_CONFIG_VALUE_5 两个空值。运行后映射仍保留两者，新子进程已丢失两者。
   该用例本身通过，随后 Git 无法解析继承的编号配置。没有记录任何配置内容。
3. 使用同一前置用例和相关测试函数串行验证，正式版和候选版分别 234 失败、10 通过、7 跳过。
   两组失败节点逐一对照均与全量对应的 234 项一致。候选版另开新进程单测下游函数，243 通过、7 跳过。
   后续若要修改上游测试，应评估使用局部环境副本并保留原进程隔离语义，先按 R2 确认范围。

#### 临时目录与回滚

- 相同 5 项工作流字节码和 1 项回滚测试在两版均表现一致。临时基路径长 74 字符时 5 失败、1 通过，
  长 49 字符时 6 通过。更短路径复测其余 34 个失败对应函数，两版各 26 失败、18 通过、11 跳过。
  结合前次默认目录的对照，短路径下另有 package_trust、fork_session 两项恢复。
- `test_rollback_recreated_directory_survives_checkpoint_reload[sub]` 全量等待上限 15 秒，
  实际 66.025 秒后断言失败。两版长短路径下均通过，候选版再独立执行 4 次均通过。
  未调整超时、跳过条件或断言。手工冒烟、双 AI 评审和签认仍待完成。

### PR #201 同行评审补充（eecb2912）

按前述模块表和后续诊断交叉核对，首次分组未复现的 239 项可逐组对齐。

| 首次分组未复现 | 数量 | 后续证据 |
| --- | ---: | --- |
| Git 与搜索 | 204 + 11 + (41 − 22) = 234 | 两版串行加入 MCP 环境清理前置用例后，失败节点与全量精确一致。Windows 子进程丢失空值配置，Git 退出 128。 |
| 工作流字节码与包信任 | 6 − 2 = 4 | 该组 6 项均有路径长度敏感证据，详见“临时目录与回滚”。另 2 项已计入首次复测失败的 29 项。 |
| 回滚 | 1 | 独立重试通过，原全量超时原因仍未知。 |

首次复测的 29 项中，另有上述 2 项和 fork_session 共 3 项在短路径恢复，余 26 项两版均失败。
因此 268 项按后续诊断分为 234 + 7 + 26 + 1。此处汇总已有实验，未在同步后的代码上重跑，
也未豁免任何失败。原文各阶段待办按当时状态保留，评审进度见 self-review.md 末节。

#### B11 标记识别与调用方

静态核对 selection.py 的 identify_server_sources，成功加载、标记为布尔真且文件主名与模型 ID
经 normcase 比较一致的来源，即使没有同 ID 竞争者也会被识别。单来源时没有其他候选可被替换。
catalog.py 的 _is_server_synced 和 _server_owned_names 仍直接调用 _probe_server_marker
检查磁盘归属，后者还需区分探测失败。保留该函数，回滚预览继续使用加载器解析的视图。

## 2026-12-28 · PR #201 第二轮同行评审后复测

本节更新前文按当时状态记录的待办。复测开始时工作区干净，HEAD 为
`2d650bfbe40bad733cbbad85c5e7d16524dffd7b`。合入方向为
`main_aixcoding_cli_upgrade_0.41.0` → `main_aixcoding_cli`，第二父提交
`f93ddc2d` 与目标分支头一致。以下本地复测使用 Windows 系统临时目录。
各组独立统计，未重跑全量或把定向测试计作 Smart Test。

### B12 合并后复测

| 检查范围 | 实测结果 |
| --- | --- |
| F2 目录、引用目录信任、配置回调，F4 模型编辑，超时和重试，B9 至 B11 目录归属、快照发布和回滚视图，翻译 ID | 440 通过，23.04 秒。含补齐 pick_model 后的 F2 接线测试。下列命令为整组统计 |
| tests/architecture | 1,400 通过，3 跳过，92.39 秒，退出码 0 |
| i18n | pytest 结束后单独执行 scripts/i18n.py check，退出码 0。另核对 POT 与中文 PO 各 3,209 个有效消息，模糊项 0 |
| gen_customizations.py --strict | 32 份设计，183 条登记，270 个标记，31 个退役 ID，0 警告 |
| R2、R3 相对正式版 03f6e411 | 127 个上游路径均获登记。R2 提示历史表格含非路径单元格，已忽略，退出码 0。R3 检查 124 个路径，另 3 个登记豁免，通过 |
| 导入边界 | 扫描 1,514 个文件，通过 |

复测命令在仓库根目录执行。前两条 pytest 使用独立进程，翻译检查与 pytest 分开执行。

```powershell
uv run --no-sync --no-cache python -B -m pytest -n4 -q --tb=short -m 'not integration and not gc_calibration' `
  aixcoding/tests/skills/test_skill_root_entries.py `
  aixcoding/tests/tui/test_skills_config_wiring.py `
  aixcoding/tests/tui/test_skills_config_panel.py `
  aixcoding/tests/stream_stall/test_default_timeout.py `
  aixcoding/tests/catalog/test_delete_ownership.py `
  aixcoding/tests/catalog/test_catalog_sync.py `
  tests/service/profiles/models/test_loader.py `
  tests/app/tui/screens/test_model_config.py `
  tests/app/tui/screens/test_skills_config.py `
  tests/app/tui/screens/test_skills_panel_relative.py `
  tests/foundation/i18n/test_catalog_oracle.py `
  tests/app/tui/screens/main/test_config_actions.py
uv run --no-sync --no-cache python -B -m pytest -n4 -q --tb=short -m 'not integration and not gc_calibration' tests/architecture
uv run --no-sync --no-cache python -B scripts/i18n.py check
uv run --no-sync --no-cache python -B aixcoding/tools/gen_customizations.py --strict
uv run --no-sync --no-cache python -B aixcoding/tools/check_r2_diff.py --base 03f6e411
uv run --no-sync --no-cache python -B aixcoding/tools/check_r3_markers.py --base 03f6e411
uv run --no-sync --no-cache python -B aixcoding/tools/check_import_boundaries.py
```

### 交互验证边界

以下均为隔离配置下的自动化操作。使用临时模型、虚拟凭据和本机回环 HTTP 端点，
未使用真实账号，未代替 test-plan.md 的人工验收。

| 项目 | 已观察到的行为 | 仍需人工核对 |
| --- | --- | --- |
| 登录及入口 | Textual Pilot 看到 AIxCoding v0.41.0 标题、未登录徽标。/login 打开登录框，/plugins 打开提示，未登录时 /logout 返回主屏 | 测试账号实际授权、退出及重新启动后的登录状态 |
| 模型 | 插件、带服务端标记的模型及用户模型在加载和刷新后共同显示。F4 仅列出其中的用户模型。新建、编辑、删除后在同进程重新启动应用，核实保存和删除结果 | 实际账号下的模型切换、刷新和独立进程重启 |
| 日志、手册和沙箱 | F6 有 aixcoding 页签，F8 显示定制指南。Windows 的 sandbox status 报告进程沙箱不受支持。使用 --sandbox --sandbox-on-unavailable=refuse 启动时退出码 1，提示 no sandbox backend for win32 | 人工核对界面及支持进程沙箱的平台上成功启用的状态 |
| 排队和取消 | Pilot 提交消息后显示排队约 2 人，点击“取消排队”，屏幕显示“用户已取消排队”。端点只收到一次与原 ID 匹配的取消请求。等待行隐藏，再次提问收到 OK。另一次请求用于生成会话标题 | 人工操作测试网关，观察名次变化、取消及恢复 |

### 远端 CI 和失败复核

核对的是上述 HEAD 对应的 GitHub Actions 运行，未触发重跑。

- [定制检查](https://github.com/ypzyfl/iCode/actions/runs/52247785898)中治理检查、Ubuntu 和 Windows 定制测试及 Guard hooks 通过。
  macOS Guard hooks 未获得执行器，任务取消，[质量门禁](https://github.com/ypzyfl/iCode/actions/runs/52247785898/job/161578970799)失败。
- [上游检查](https://github.com/ypzyfl/iCode/actions/runs/52247785841)中架构与静态检查、构建、Windows 三个分片及汇总、Linux 主界面分片通过。
  macOS 三个分片未获得执行器，本轮暂不复跑。[Linux 核心分片](https://github.com/ypzyfl/iCode/actions/runs/52247785841/job/161572113556)
  43,998 通过、234 跳过、2 失败。[上游门禁](https://github.com/ypzyfl/iCode/actions/runs/52247785841/job/161583839255)失败。

| Linux 失败节点 | 日志证据 |
| --- | --- |
| `tests/app/tui/screens/test_manual_reload.py::test_panel_finalize_failure_stops_only_this_reload[flushing-writes]` | 第 837 行，注入面板失败后再次重载，5.018 秒内未观察到 SettingsReloaded，限时 5 秒 |
| `tests/service/analytics/test_workflows.py::test_workflow_node_with_manual_approval_and_blocking_before_tool_hook[1-False]` | 第 666 行，preparation 缺少生命周期终止事件，MISSING_TERMINAL，实际 UNRESOLVED，预期 EXACT |

在 Windows 串行复测两个函数的全部 8 个参数组合和历史回滚超时节点，9 项通过，5.42 秒。

```powershell
uv run --no-sync --no-cache pytest -n0 -q --tb=short `
  'tests/app/tui/screens/test_manual_reload.py::test_panel_finalize_failure_stops_only_this_reload' `
  'tests/service/analytics/test_workflows.py::test_workflow_node_with_manual_approval_and_blocking_before_tool_hook' `
  'tests/orchestration/engine/test_rollback_spec_alignment.py::test_rollback_recreated_directory_survives_checkpoint_reload[sub]'
```

这两份测试和 src/chrys/service/analytics 相对正式版无差异。Windows 通过不能证明 Linux 失败已解决。
历史回滚超时本次仍未复现，原触发条件未知。未放宽断言、调整超时或新增跳过条件。

### 文档检查范围

追加复测与自审记录后，默认 check_docs.py 通过。工作区直接执行 --closure 报 12 项缺失，
分别来自本地空目录 aixcoding/docs/batches/macos-executor 和 aixcoding/docs/batches/macos-real-build。
两处均无 Git 跟踪文件，未删除目录。按 git ls-files 返回的 495 个 aixcoding/docs 文件路径，
将当前工作区内容（含本轮两份追加记录）复制到临时目录，运行同一检查器的
run_check(docs_root, closure=True)，结果通过，覆盖 43 份 ADR、69 份设计、68 份自审记录。
