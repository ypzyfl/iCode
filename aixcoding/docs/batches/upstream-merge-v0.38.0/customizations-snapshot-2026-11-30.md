# 定制点登记全景（report，实时对账视图）

> 事实源 = 代码 marker + 已签认 design.md 登记表；本视图为衍生输出（`gen_customizations.py --report`），
> 勿编辑、不落盘。升级批次可将本输出附入 verification.md 作时点快照。

## 定制点（135 行）

| id | 落点 | marker 行 | marker | 归属模块 | removal_condition | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| C001 | AGENTS.md | 6 | AIxCoding entry point to the customization standards (aixco… | aixcoding/docs/standards | 〔常驻〕随 fork 定制体系存续，仅改址/退役时提请裁决 | aixcoding/docs/batches/agents-md-note/design.md |
| C002 | pyproject.toml | 244 | AIxCoding tui: user-visible text is Chinese-only constants … | tui | 〔政策变更〕ADR-0010 政策变更（定制文案回归上游 i18n 体系） | aixcoding/docs/batches/tui/design.md |
| C003 | pyproject.toml | 251 | AIxCoding custom tests: fake creds/asserts, frozen Chinese-… | aixcoding/tests | 〔目录退役〕aixcoding/tests 目录退役；或豁免迁 pyproject per-file-ignores 目录级（既有遗留待办，届时触发上游 R2 报批） | aixcoding/docs/batches/ruff-test-exemptions/design.md |
| C004 | src/chrys/app/cli/app.py | 188 | AIxCoding customizations: startup hooks on every icode invo… | src/chrys/app/aixcoding/startup/__init__.py | 〔消费者退役〕接线消费者全部退役，或上游提供官方插件/hook 机制可承载 | aixcoding/docs/batches/auth-logging/design.md |
| C005 | src/chrys/app/tui/chrys.tcss | 191 | AIxCoding tui: account login badge (signed-in / logged-out … | tui | 〔上游等价〕上游原生提供账号登录态徽标 UI，且经对比分析确认可对接内部认证体系与交互/文案需求（名似≠等价，逐点对比后提请裁决） | aixcoding/docs/batches/tui/design.md |
| C006 | src/chrys/app/tui/screens/diff/screen.py | 1377 | AIxCoding tui: no account badge on the diff screen | tui | 〔上游等价〕随 C005 主徽标一并裁决（diff 屏无徽标特例） | aixcoding/docs/batches/tui/design.md |
| C007 | src/chrys/app/tui/screens/logs/screen.py | 72 | AIxCoding diagnostics: F6 tab for custom-layer logs (src/ch… | src/chrys/kernel/aixcoding/diagnostics | 〔上游等价〕上游日志面板原生支持第三方模块分层展示（MODULE_ORDER 类机制）且可承载定制层日志 | aixcoding/docs/batches/diagnostics/design.md |
| C008 | src/chrys/app/tui/screens/main/commands.py | 15 | AIxCoding tui: /login /logout texts | tui | 〔上游等价〕上游原生提供登录/登出命令（含 man 索引文案）且可对接内部认证 | aixcoding/docs/batches/tui/design.md |
| C009–C012 | src/chrys/app/tui/screens/main/commands.py | 587, 632, 675, 1070 | AIxCoding tui: /login /logout ×4 | tui | 〔上游等价〕同 C008（注册表孪生组，随命令定制整体裁决） | aixcoding/docs/batches/tui/design.md |
| C013 | src/chrys/app/tui/screens/main/screen.py | 634 | AIxCoding tui: silent login check | tui | 〔上游等价〕上游原生提供启动期静默登录校验机制且可对接 | aixcoding/docs/batches/tui/design.md |
| C014–C015 | src/chrys/app/tui/screens/main/screen.py | 982, 1029 | AIxCoding tui: /login /logout ×2 | tui | 〔上游等价〕同 C008 | aixcoding/docs/batches/tui/design.md |
| C016 | src/chrys/app/tui/screens/main/screen.py | 1893 | AIxCoding tui: validate any stored login credential silentl… | tui | 〔上游等价〕随 C013 一并裁决（凭据校验入口） | aixcoding/docs/batches/tui/design.md |
| C017 | src/chrys/app/tui/screens/main/screen.py | 1907 | AIxCoding tui: cancel the startup silent login check (app t… | tui | 〔上游等价〕随 C013 一并裁决（teardown 取消登记） | aixcoding/docs/batches/tui/design.md |
| C018 | src/chrys/app/tui/widgets/chrome/app_header.py | 99 | AIxCoding tui: account badge toggle | tui | 〔上游等价〕随 C005 一并裁决 | aixcoding/docs/batches/tui/design.md |
| C019 | src/chrys/app/tui/widgets/chrome/app_header.py | 122 | AIxCoding tui: account badge -- an overlay-docked sibling d… | tui | 〔上游等价〕随 C005 一并裁决（overlay sibling 结构） | aixcoding/docs/batches/tui/design.md |
| C020 | src/chrys/app/tui/widgets/chrome/app_header.py | 136 | AIxCoding tui: initial badge paint | tui | 〔上游等价〕随 C005 一并裁决（初始绘制） | aixcoding/docs/batches/tui/design.md |
| C021 | src/chrys/service/llm/wire_client.py | 119 | AIxCoding auth: send-time login ``token`` header for the LLM | auth | 〔上游等价〕上游 wire_client 原生支持从登录会话/凭据存储注入请求头，且满足内部凭据管理需求（对比确认后提请裁决） | aixcoding/docs/batches/auth/design.md |
| C022 | src/chrys/service/llm/wire_client.py | 126 | AIxCoding auth: helper path updated by ADR-0011 tier migrat… | auth | 〔上游等价〕随 C021 一并裁决（ADR-0011 路径注释行随实现迁移） | aixcoding/docs/batches/auth/design.md |
| C023 | tests/app/tui/behaviors/test_buddy_petting.py | 140 | AIxCoding tui: /login /logout stubs | tui | 〔随组〕登录 UI 定制整体淘汰获裁时一并移除（测试支撑） | aixcoding/docs/batches/tui/design.md |
| C024 | tests/app/tui/i18n/test_command_suggestions_i18n.py | 209 | AIxCoding tui: /man index expectation includes /login /logo… | tui | 〔随组〕同 C023（/man 索引期望） | aixcoding/docs/batches/tui/design.md |
| C025 | tests/app/tui/i18n/test_toast_notifications.py | 129 | AIxCoding tui: /login /logout stubs | tui | 〔随组〕同 C023 | aixcoding/docs/batches/tui/design.md |
| C026 | tests/app/tui/screens/main/test_screen_lifecycle.py | 56 | AIxCoding tui: startup check handle | tui | 〔随组〕同 C023（生命周期句柄） | aixcoding/docs/batches/tui/design.md |
| C027 | tests/foundation/i18n/_catalog_oracle_ids.py | 455 | AIxCoding tui: /login /logout keys | tui | 〔机制退役〕借壳 key 机制退役（登录文案改上游 msg() 体系承载，或登录功能下线） | aixcoding/docs/batches/tui/design.md |
| C029 | tests/support/tui_helpers.py | 1417 | AIxCoding tui: /login /logout stubs for the screen double | tui | 〔随组〕同 C023（screen double 桩） | aixcoding/docs/batches/tui/design.md |
| C030 | src/chrys/service/profiles/models/registry.py | 39 | AIxCoding catalog: background sync thread replaces the whol… | catalog | 〔上游等价〕上游自带跨线程安全且整替语义有官方通道，经对比分析确认可迁移（提请裁决） | aixcoding/docs/batches/catalog-sync/design.md |
| C031 | src/chrys/service/profiles/models/registry.py | 153 | AIxCoding catalog: install a same-version snapshot (short c… | catalog | 〔随组〕随 C030 一并裁决 | aixcoding/docs/batches/catalog-sync/design.md |
| C034 | src/chrys/app/tui/app.py | 1700 | AIxCoding catalog: startup sync + poll wiring — one blockin… | catalog | 〔上游等价〕上游提供启动期目录同步挂点，或部署形态取消本地目录同步 | aixcoding/docs/batches/catalog-sync/design.md |
| C050 | src/chrys/foundation/branding.py | 7 | AIxCoding branding: display name and user command | branding | 品牌政策变更时逐点裁决 | aixcoding/docs/batches/branding-and-command/design.md |
| C051 | src/chrys/service/context/providers/documentation.py | 21 | AIxCoding branding: LLM prompt self-reference | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C052 | src/chrys/service/context/providers/documentation.py | 51 | AIxCoding branding: prompt tail self-reference | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C054 | src/chrys/service/tools/builtins/web/hosted.py | 21 | AIxCoding branding: hosted-tools notice placeholder | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C055 | src/chrys/service/tools/builtins/web/hosted.py | 61 | AIxCoding branding: bind app for hosted-tools notice | branding | 随 C054 | aixcoding/docs/batches/branding-and-command/design.md |
| C056 | src/chrys/service/tools/builtins/filesystem.py | 61 | AIxCoding branding: read tool description | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C057 | src/chrys/service/skills/adapter.py | 51 | AIxCoding branding: skill trust notice placeholder | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C058 | src/chrys/service/skills/provider.py | 137 | AIxCoding branding: bind app for skill prompt | branding | 随 C057 | aixcoding/docs/batches/branding-and-command/design.md |
| C059 | src/chrys/foundation/observability/setup.py | 180 | AIxCoding branding: OTLP error message | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C060 | src/chrys/service/profiles/agents/builtins/Code.yaml | 6 | AIxCoding branding: built-in agent self-reference | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C061 | src/chrys/service/profiles/agents/builtins/QA.yaml | 6 | AIxCoding branding: built-in agent self-reference | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C063 | tests/app/cli/test_app.py | 476 | AIxCoding branding: sole command follows APP_COMMAND | branding | 随 C050/C103 | aixcoding/docs/batches/branding-and-command/design.md |
| C064 | tests/app/cli/test_serve.py | 1886 | AIxCoding branding: banner assertion | branding | 随 C146 | aixcoding/docs/batches/branding-and-command/design.md |
| C065-C078 | tests/app/tui/terminal/test_program_status.py | 107, 154, 240, 271, 310, 385, 634, 649, 666, 709, 792, 807, 866, 890 | AIxCoding branding: OSC app name assertions ×14 | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C079-C081 | tests/app/tui/terminal/test_program_status_lifecycle.py | 65, 150, 231 | AIxCoding branding: OSC app name assertions ×3 | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C082 | tests/app/tui/widgets/test_hook_run_list.py | 435 | AIxCoding branding: hooks empty-state text | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C083-C085 | tests/app/tui/screens/main/test_hooks_panel_flow.py | 217, 356, 754 | AIxCoding branding: hooks panel states ×3 | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C086 | tests/app/tui/i18n/test_command_suggestions_i18n.py | 190 | AIxCoding branding: man page branding | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C087 | tests/app/tui/i18n/test_modal_screens.py | 236 | AIxCoding branding: exit man page | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C088 | tests/app/cli/test_tui_startup.py | 40 | AIxCoding branding: startup message | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C089 | tests/app/cli/test_run.py | 1699 | AIxCoding branding: offline error text | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C090 | tests/orchestration/engine/build/test_lifecycle_hooks.py | 850 | AIxCoding branding: soft-restart warning | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C091-C093 | tests/service/mcp/test_progressive.py | 295, 350, 428 | AIxCoding branding: reserved tool conflict text ×3 | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C094 | tests/orchestration/invoker/test_runtime_recipes.py | 211 | AIxCoding branding: prompt documentation title | branding | 随 C051/C052 | aixcoding/docs/batches/branding-and-command/design.md |
| C095 | tests/orchestration/workflows/test_documentation.py | 51 | AIxCoding branding: prompt documentation title absent | branding | 随 C051/C052 | aixcoding/docs/batches/branding-and-command/design.md |
| C096 | tests/orchestration/invoker/test_documentation.py | 87 | AIxCoding branding: prompt documentation title absent | branding | 随 C051/C052 | aixcoding/docs/batches/branding-and-command/design.md |
| C097 | tests/app/cli/test_approvals.py | 89 | AIxCoding branding: approval usage line | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C098 | tests/app/cli/test_workflow.py | 123 | AIxCoding branding: workflow usage line | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C099 | tests/app/cli/test_profiles.py | 259 | AIxCoding branding: profiles usage line | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C100-C101 | tests/app/cli/test_hooks.py | 226, 245 | AIxCoding branding: hook validate hint text ×2 | branding | 随 C050 | aixcoding/docs/batches/branding-and-command/design.md |
| C102 | tests/orchestration/engine/build/test_agent_builder_rollback.py | 319 | AIxCoding branding: hosted warning bound args | branding | 随 C054/C055 | aixcoding/docs/batches/branding-and-command/design.md |
| C103 | pyproject.toml | 80 | AIxCoding branding: wheel command entry | branding | 命令品牌政策变更时裁决 | aixcoding/docs/batches/branding-and-command/design.md |
| C104 | scripts/check_wheel.py | 42 | AIxCoding branding: wheel command probe | branding | 随 C103 | aixcoding/docs/batches/branding-and-command/design.md |
| C105 | scripts/build.sh | 303 | AIxCoding branding: PyApp output name | branding | 随 C103 | aixcoding/docs/batches/branding-and-command/design.md |
| C106 | scripts/build.ps1 | 452 | AIxCoding branding: PyApp output name | branding | 随 C103 | aixcoding/docs/batches/branding-and-command/design.md |
| C107-C110 | .github/workflows/cd.yml | 108, 349, 466, 516 | AIxCoding branding: release command artifacts ×4 | branding | 随 C103 | aixcoding/docs/batches/branding-and-command/design.md |
| C111-C112 | scripts/install.sh | 143, 237 | AIxCoding branding: POSIX install command contract ×2 | branding | 随 C103 | aixcoding/docs/batches/branding-and-command/design.md |
| C113-C114 | scripts/install.ps1 | 104, 203 | AIxCoding branding: Windows install command contract ×2 | branding | 随 C103 | aixcoding/docs/batches/branding-and-command/design.md |
| C115 | src/chrys/app/installer.py | 39 | AIxCoding branding: legacy command process recognition | branding | 旧版迁移支持退役时裁决 | aixcoding/docs/batches/branding-and-command/design.md |
| C116 | src/chrys/app/installer.py | 549 | AIxCoding branding: legacy alias migration hook | branding | 旧版迁移支持退役时裁决 | aixcoding/docs/batches/branding-and-command/design.md |
| C117 | src/chrys/app/uninstaller.py | 142 | AIxCoding branding: legacy alias uninstall hook | branding | 旧版迁移支持退役时裁决 | aixcoding/docs/batches/branding-and-command/design.md |
| C118 | src/chrys/service/agent_middleware/control/approval.py | 66 | AIxCoding branding: approval command text | branding | 随 C103 | aixcoding/docs/batches/branding-and-command/design.md |
| C119-C124 | tests/app/test_install_scripts.py | 183, 253, 319, 649, 717, 837 | AIxCoding branding: install script contract tests ×6 | branding | 随 C111-C114 | aixcoding/docs/batches/branding-and-command/design.md |
| C125-C127 | tests/app/test_installer.py | 615, 631, 692 | AIxCoding branding: legacy alias migration tests ×3 | branding | 随 C115-C116 | aixcoding/docs/batches/branding-and-command/design.md |
| C128-C129 | tests/app/test_uninstaller.py | 166, 177 | AIxCoding branding: legacy alias uninstall tests ×2 | branding | 随 C117 | aixcoding/docs/batches/branding-and-command/design.md |
| C130 | AGENTS.md | 3 | AIxCoding branding: development entry facts | branding | 随 C103 | aixcoding/docs/batches/branding-and-command/design.md |
| C131 | AGENTS.md | 32 | AIxCoding branding: development command examples | branding | 随 C103 | aixcoding/docs/batches/branding-and-command/design.md |
| C132 | pyproject.toml | 246 | AIxCoding catalog: full-width Chinese punctuation (approved… | catalog | 〔目录退役〕该 service 定制目录退役，或中文文案回到上游 i18n 体系且豁免不再必要 | aixcoding/docs/batches/catalog-auth-gating/design.md |
| C133 | tests/service/tools/web/test_tools.py | 221 | AIxCoding branding: keenable title assertion | branding | 随 C050（品牌政策变更时逐点裁决） | aixcoding/docs/batches/upstream-merge-v0.33.0/design.md |
| C139 | tests/service/extensions/test_discovery.py | 74 | AIxCoding branding: extension skip message assertion | branding | 随 C050（品牌政策变更时逐点裁决） | aixcoding/docs/batches/upstream-merge-v0.34.0/design.md |
| C140 | src/chrys/orchestration/startup.py | 220 | AIxCoding guard: install bundled security guard hooks (src/… | src/chrys/kernel/aixcoding/guard | 〔上游机制替代〕上游自带 hook 规则包分发/安装机制，或安全护栏特性整体退役（届时按 UPGRADE-RUNBOOK §5 淘汰检查呈报裁决） | aixcoding/docs/batches/guard-hooks/design.md |
| C141 | pyproject.toml | 189 | AIxCoding guard: bundled rule pack lint profile (src/chrys/… | src/chrys/kernel/aixcoding/guard/pack | 〔上游机制替代〕payload 最低解释器提升到 3.14 且文案改为 ASCII 后摘除；或护栏整体退役时摘除 | aixcoding/docs/batches/guard-hooks/design.md |
| C142 | .gitattributes | 23 | AIxCoding guard: guardctl.cmd is invoked by cmd.exe; keep C… | guard | 〔上游重排〕`.gitattributes` 不再需要单独行尾声明（如上游统一声明 `*.cmd`） | aixcoding/docs/batches/guard-switches/design.md |
| C143 | tests/service/agent_middleware/test_extension_tool_hooks.py | 253 | AIxCoding branding: extension after_tool failure note asser… | branding | 随 C050（品牌政策变更时逐点裁决） | aixcoding/docs/batches/upstream-merge-v0.35.1/design.md |
| C144 | tests/orchestration/test_startup.py | 156 | AIxCoding branding: invalid proxy warning assertion | branding | 随 C050（品牌政策变更时逐点裁决） | aixcoding/docs/batches/upstream-merge-v0.35.1/design.md |
| C145 | src/chrys/app/tui/util/logo.py | 5 | AIxCoding branding: TUI welcome wordmark | branding | 〔品牌政策〕随 C050：品牌字形再次变更时逐点裁决 | aixcoding/docs/batches/logo-branding/design.md |
| C146 | src/chrys/app/cli/serve.py | 1139 | AIxCoding branding: GBK-safe serve banner | branding | 〔品牌政策〕随 C145 | aixcoding/docs/batches/logo-branding/design.md |
| C147-C150 | tests/app/cli/test_serve.py | 328, 1182, 1252, 1292 | AIxCoding branding: logo assertions track TUI_LOGO ×4 | branding | 〔品牌政策〕随 C145 | aixcoding/docs/batches/logo-branding/design.md |
| C151-C152 | tests/app/cli/test_serve.py | 1908, 1920 | AIxCoding branding: banner GBK assertions ×2 | branding | 〔品牌政策〕随 C146 | aixcoding/docs/batches/logo-branding/design.md |
| C153 | src/chrys/service/llm/sdk_openai.py | 22 | AIxCoding auth: tolerate a credential-free client (aixcodin… | aixcoding/docs/batches/llm-keyless-sdk-auth | 〔目录退役〕上游 SDK 移除/改写 `_validate_headers` 校验点使覆写失效，或网关与目录下发保证 profile 恒有凭证使无凭证场景不复存在 | aixcoding/docs/batches/llm-keyless-sdk-auth/design.md |
| C154 | pyproject.toml | 133 | AIxCoding manual bundle: wheel docs source key (user-manual… | manual | 〔机制替代〕上游提供手册数据源配置化能力，或手册定制淘汰回归纯上游版本 | aixcoding/docs/batches/user-manual/design.md |
| C155 | scripts/check_wheel.py | 146 | AIxCoding manual bundle: compare against the fork-owned man… | manual | 〔机制替代〕同 C154（两点同生共死） | aixcoding/docs/batches/user-manual/design.md |
| C156 | tests/foundation/test_documentation.py | 79 | AIxCoding manual bundle: source key follows the fork-owned … | manual | 〔机制替代〕同 C154（契约随捆绑源同生共死） | aixcoding/docs/batches/user-manual/design.md |
| C157 | pyproject.toml | 181 | AIxCoding manual bundle: the manual is delivered user-facin… | manual | 〔机制替代〕上游把交付文档纳入格式化治理并提供正式排除通道，或手册定制淘汰 | aixcoding/docs/batches/user-manual/design.md |
| C158 | src/chrys/foundation/platform/__init__.py | 65, 67 | AIxCoding skills: desktop-shared root, a literal home entry… ×2 | src/chrys/service/aixcoding/skill_paths | 〔上游等价〕`PlatformInfo` 原生提供等价产品目录字段 | aixcoding/docs/batches/skills-aixcoding-dirs/design.md |
| C159-C160 | tests/conftest.py | 493, 528 | AIxCoding skills: keep the desktop-shared root inside the p… ×2 | src/chrys/service/aixcoding/skill_paths | 〔上游等价〕重定向机制原生覆盖新增字段 | aixcoding/docs/batches/skills-aixcoding-dirs/design.md |
| C161 | src/chrys/service/profiles/agents/schema.py | 164 | AIxCoding skills: desktop-shared aixcoding roots (src/chrys… | src/chrys/service/aixcoding/skill_paths | 〔配置契约变更〕本 design ADR 判定决策一反转（开关撤离 profile schema） | aixcoding/docs/batches/skills-aixcoding-dirs/design.md |
| C162 | src/chrys/service/profiles/agents/loader.py | 485 | AIxCoding skills: desktop-shared aixcoding roots (src/chrys… | src/chrys/service/aixcoding/skill_paths | 随 C161 | aixcoding/docs/batches/skills-aixcoding-dirs/design.md |
| C163-C166 | src/chrys/service/skills/adapter.py | 249, 255, 258, 264 | AIxCoding skills: merge the workspace aixcoding root (src/c… ×4 | skills/src/chrys/service/aixcoding/skill_paths | 〔上游等价〕上游原生提供桌面共享技能目录的合并机制 | aixcoding/docs/batches/skills-aixcoding-dirs/design.md |
| C172 | src/chrys/app/tui/app.py | 1198 | AIxCoding update: internal release check + confirm dialog (… | aixcoding/docs/batches/auto-update | 〔目录退役〕内网 update 服务与镜像安装器退役，或该流程被产品级方案取代 | aixcoding/docs/batches/auto-update/design.md |
| C173 | pyproject.toml | 248 | AIxCoding update: Chinese full-width punctuation and locall… | update | 〔目录退役〕该 app 定制目录退役，或中文文案回到上游 i18n 体系且该目录不再有固定 argv 的 subprocess 调用 | aixcoding/docs/batches/auto-update/design.md |
| C174 | src/chrys/app/tui/screens/models/screen.py | 104 | AIxCoding catalog: server-managed notice wording — the refu… | catalog | 〔政策变更〕下发模型允许本地改删时随组退役 | aixcoding/docs/batches/model-config-restore/design.md |
| C175 | src/chrys/app/tui/screens/models/screen.py | 1082 | AIxCoding catalog: sidebar hides server-owned profiles — the | catalog | 〔政策变更〕管理列表重新纳入下发模型时退役 | aixcoding/docs/batches/model-config-restore/design.md |
| C176 | src/chrys/app/tui/screens/models/screen.py | 1064 | AIxCoding catalog: default selection skips server-owned ent… | catalog | 〔随组〕随 C175（列表不过滤时兜底自然消失） | aixcoding/docs/batches/model-config-restore/design.md |
| C177 | src/chrys/app/tui/screens/models/screen.py | 2085, 2456 | AIxCoding catalog: delete/save refuse server-owned profiles… ×2 | catalog | 〔政策变更〕随 C174；或 coexist 标记机制退役时整体重设计 | aixcoding/docs/batches/model-config-restore/design.md |
| C178 | src/chrys/app/acp/session_manager.py | 606, 624 | AIxCoding catalog: ACP write/delete refuse server-owned pro… ×2 | catalog | 〔政策变更〕同 C177 | aixcoding/docs/batches/model-config-restore/design.md |
| C179 | tests/app/acp/test_session_manager_profiles.py | 531, 548 | AIxCoding catalog: ACP refusal contract tests — write/delet… ×2 | catalog | 〔随组〕随 C178 | aixcoding/docs/batches/model-config-restore/design.md |
| C180 | tests/foundation/i18n/_profile_config_catalog_oracle_ids.py | 297 | AIxCoding catalog: server_managed oracle entry — the refusa… | catalog | 〔随组〕随 C174 | aixcoding/docs/batches/model-config-restore/design.md |
| C181 | tests/support/initialization_build.py | 50 | AIxCoding queue-progress: test double accepts the callback | queue-progress | 随 model-queue-progress:factory-passthrough（该形参退役或上游夹具改为 `**kwargs` 吞参时一并退役） | aixcoding/docs/batches/upstream-merge-v0.38.0/design.md |
| C182 | tests/app/cli/test_workspace_cli.py | 46 | AIxCoding branding: workspace usage line | branding | 随 C050/C103（品牌或命令品牌政策变更时裁决） | aixcoding/docs/batches/upstream-merge-v0.38.0/design.md |
| C183 | tests/app/cli/test_workspaces.py | 412 | AIxCoding branding: workspace usage line (argv[0] is the ar… | branding | 随 C050/C103 | aixcoding/docs/batches/upstream-merge-v0.38.0/design.md |
| C184 | tests/app/tui/screens/test_fork_session_dialog.py | 128 | AIxCoding branding: fork command uses the user command | branding | 随 C050/C103 | aixcoding/docs/batches/upstream-merge-v0.38.0/design.md |
| C185 | tests/service/workspaces/test_registry.py | 192 | AIxCoding branding: newer-version registry message | branding | 随 C050 | aixcoding/docs/batches/upstream-merge-v0.38.0/design.md |
| C186 | tests/service/skills/test_adapter.py | 334 | AIxCoding skills: the product-owned <cwd>/.aixcoding/skills… | skills | 随 C163-C166（cwd 级 aixcoding 技能根退役，或上游 isolation fixture 扩展覆盖 cwd 级根时一并退役） | aixcoding/docs/batches/upstream-merge-v0.38.0/design.md |
| model-queue-client:queue-cancel | src/chrys/service/llm/chat_completions/client.py | 256, 310 | AIxCoding llm-queue: cancel queued request on abort ×2 | llm-queue | 〔上游等价〕上游提供 wire 层请求生命周期钩子（abort/close 回调）。注：2026-11-24 责任人确认网关无法感知客户端断连，"断连出队免取消"不成立，本点无上游等价替代 | aixcoding/docs/batches/model-queue-client/design.md |
| model-queue-client:queue-frame-guard | src/chrys/service/llm/chat_completions/client.py | 235, 270 | AIxCoding llm-queue: guard gateway queue frames (src/chrys/… ×2 | src/chrys/service/aixcoding/llm_queue | 〔上游等价〕SDK 原生忽略未知具名事件且网关改以 HTTP 状态码表达排队拒绝，或网关不再对客户端下发 `queue_status` | aixcoding/docs/batches/model-queue-client/design.md |
| model-queue-progress:acp-notification | src/chrys/app/acp/server.py | 40, 109, 181, 1389, 1417 | AIxCoding queue-progress: ACP notification (the dedupe live… ×5 | dedupe in src/chrys/app/aixcoding/acp/queue_notify/queue-progress | 〔协议变更〕ACP 协议原生提供排队/背压通知 | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:build-passthrough | src/chrys/orchestration/engine/build/builder.py | 298, 553 | AIxCoding queue-progress: build passthrough ×2 | queue-progress | 随 observer-callback | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:cancel-button-screen-handler | src/chrys/app/tui/screens/main/screen.py | 35, 3435 | AIxCoding queue-progress: cancel-queue button handler (mess… ×2 | queue-progress | 〔上游等价〕上游提供通用的"放弃当前等待"入口 | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:cli-line | src/chrys/app/cli/progress.py | 33, 81, 98, 673, 748, 752 | AIxCoding queue-progress: CLI line (dedupe and the appended… ×6 | queue-progress | 〔上游等价〕CLI 提供实时状态行机制 | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:factory-passthrough | src/chrys/service/llm/clients.py | 425, 510, 525, 640, 667 | AIxCoding queue-progress: client factory passthrough ×5 | queue-progress | 随 observer-callback | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:frontend-api-doc | src/chrys/app/acp/doc/frontend-api.md | 793 | AIxCoding queue-progress: document queue_status (v1.4 D3, v… | queue-progress | 〔上游等价〕上游文档原生收录该通知契约 | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:headless-event-type | src/chrys/orchestration/session_host.py | 92, 145 | AIxCoding queue-progress: headless event type (the event cl… ×2 | queue-progress | 〔上游等价〕headless 白名单改为按事件基类放行 | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:observer-callback | src/chrys/service/llm/observer.py | 378 | AIxCoding queue-progress: observer callback | queue-progress | 〔上游等价〕上游提供通用 wire 层回调注册机制 | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:ports-protocol | src/chrys/app/tui/screens/main/ports.py | 516 | AIxCoding queue-progress: ports protocol | queue-progress | 随 tui-render | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:presenter-facade | src/chrys/app/tui/screens/main/main_screen_presenter.py | 62 | AIxCoding queue-progress: presenter facade | queue-progress | 随 tui-render | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:publish | src/chrys/orchestration/engine/build/construction.py | 19, 334 | AIxCoding queue-progress: publish queue status (factory liv… ×2 | queue-progress | 〔上游等价〕事件总线原生支持 wire 层进度事件 | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:queue-cancel-button-tests | tests/app/tui/screens/main/test_queue_cancel_button.py | 5 | AIxCoding queue-progress: queue cancel button tests (src/ch… | src/chrys/app/aixcoding/tui/queue_cancel_button | 随 waiting-row-cancel | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:queue-note-row-tests | tests/app/tui/widgets/chat/test_queue_note_row.py | 5 | AIxCoding queue-progress: queue note row tests (src/chrys/a… | src/chrys/app/aixcoding/tui/queue_cancel_button | 随 waiting-row-cancel | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:test-double | tests/app/tui/screens/test_prompt_shortcut_send.py | 231 | AIxCoding queue-progress: test double accepts the callback | queue-progress | 随 factory-passthrough | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:tui-handler | src/chrys/app/tui/screens/main/event_handlers.py | 133, 1125, 2411 | AIxCoding queue-progress: TUI handler (the event class live… ×3 | queue-progress | 随 event-type | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:tui-render | src/chrys/app/tui/screens/main/view_adapter.py | 411 | AIxCoding queue-progress: TUI render | queue-progress | 随 event-type | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:tui-subscription | src/chrys/app/tui/screens/main/subscriptions.py | 81, 178 | AIxCoding queue-progress: TUI subscription (the event class… ×2 | queue-progress | 随 event-type | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:waiting-row | src/chrys/app/tui/widgets/chat/waiting_row.py | 49 | AIxCoding queue-progress: waiting row note | queue-progress | 〔上游等价〕WaitingRow 自带文案能力 | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:waiting-row-cancel | src/chrys/app/tui/widgets/chat/waiting_row.py | 20, 84 | AIxCoding queue-progress: waiting row cancel button (floate… ×2 | queue-progress | 随 waiting-row | aixcoding/docs/batches/model-queue-progress/design.md |
| model-queue-progress:waiting-row-visibility | src/chrys/app/tui/widgets/chat/panel.py | 594, 626 | AIxCoding queue-progress: queued turn waits behind status c… ×2 | queue-progress | 〔上游等价〕上游等待行感知排队状态 | aixcoding/docs/batches/model-queue-progress/design.md |
| skills-aixcoding-dirs:conftest-app-data-dir | tests/conftest.py | 495, 530 | AIxCoding skills: keep the desktop app-data root inside the… ×2 | src/chrys/service/aixcoding/skill_paths | 随 C159-C160 | aixcoding/docs/batches/skills-aixcoding-dirs/design.md |
| skills-aixcoding-dirs:loader-name-charset | src/chrys/service/skills/loader.py | 91, 146 | AIxCoding skills: accept the desktop client's CamelCase ski… ×2 | skills-aixcoding-dirs v5 | 〔政策变更〕桌面端安装时规范化 `name`（E2）落地后提请退役；〔上游等价〕上游自身放宽规范门时以上游为准 | aixcoding/docs/batches/skills-aixcoding-dirs/design.md |

## 孤儿登记（0）

- （无。）

## 退役记录（25，id 永不复用）

- C028（tests/foundation/i18n/test_catalog_oracle.py）— aixcoding/docs/batches/upstream-merge-v0.35.1/design.md
- C032（src/chrys/foundation/config/settings.py）— aixcoding/docs/batches/environment-config/design.md
- C033（src/chrys/foundation/config/process_settings.py）— aixcoding/docs/batches/environment-config/design.md
- C035（src/chrys/app/tui/screens/main/config_actions.py）— aixcoding/docs/batches/model-config-restore/design.md
- C036（src/chrys/app/tui/screens/main/screen.py）— aixcoding/docs/batches/model-config-restore/design.md
- C037（src/chrys/app/tui/screens/main/screen.py）— aixcoding/docs/batches/model-config-restore/design.md
- C038（src/chrys/app/tui/screens/models/picker.py）— aixcoding/docs/batches/model-config-restore/design.md
- C039（src/chrys/app/tui/screens/settings/layout.py）— aixcoding/docs/batches/environment-config/design.md
- C040（src/chrys/app/tui/screens/models/screen.py）— aixcoding/docs/batches/model-config-restore/design.md
- C041（src/chrys/app/tui/screens/main/model_indicator.py）— aixcoding/docs/batches/model-config-restore/design.md
- C042（tests/foundation/i18n/_catalog_oracle_ids.py）— aixcoding/docs/batches/environment-config/design.md
- C043（tests/foundation/i18n/test_catalog_oracle.py）— aixcoding/docs/batches/environment-config/design.md
- C044（tests/app/tui/screens/test_model_picker.py）— aixcoding/docs/batches/model-config-restore/design.md
- C045（tests/app/tui/screens/test_model_picker.py）— aixcoding/docs/batches/model-config-restore/design.md
- C046（tests/app/tui/screens/test_model_indicator_wiring.py）— aixcoding/docs/batches/model-config-restore/design.md
- C047（tests/app/tui/screens/test_model_config.py）— aixcoding/docs/batches/model-config-restore/design.md
- C048（tests/app/tui/behaviors/test_chrys_footer.py）— aixcoding/docs/batches/model-config-restore/design.md
- C049（tests/app/tui/i18n/test_bindings.py）— aixcoding/docs/batches/model-config-restore/design.md
- C053（src/chrys/service/context/providers/context_management.py）— aixcoding/docs/batches/branding-and-command/design.md
- C062（src/chrys/app/cli/serve.py）— aixcoding/docs/batches/logo-branding/design.md
- C134（tests/app/tui/screens/test_models_dialog_deletion.py）— aixcoding/docs/batches/model-config-restore/design.md
- C135（tests/app/tui/screens/test_prompt_shortcut_send.py）— aixcoding/docs/batches/model-config-restore/design.md
- C136（tests/app/tui/screens/test_manual_reload.py）— aixcoding/docs/batches/model-config-restore/design.md
- C137（tests/app/tui/screens/test_manual_reload.py）— aixcoding/docs/batches/model-config-restore/design.md
- C138（tests/app/tui/screens/test_reload_profiles.py）— aixcoding/docs/batches/model-config-restore/design.md

## 标记豁免（无法加注释的格式；源：`aixcoding/tools/_common.py::MARKER_EXEMPTIONS`）

| 文件 | 改动概述 | 依据 |
| --- | --- | --- |
| `tests/architecture/trajectory_wait_manifest.json` | 生成产物：wait 节点清单随模块路径刷新（`uv run python -m tests.support.trajectory_wait_inventory`） | aixcoding/docs/batches/tier-migration/design.md |
| `locales/chrys.pot` | 生成产物：i18n extract 条目（借壳 key 随 msg 定义处生成，R2 表 7 号） | aixcoding/docs/batches/tui/design.md |
| `locales/zh-Hans/LC_MESSAGES/chrys.po` | 登记产物：po 中文条目（msgstr=fallback 复制，ADR-0010 细则 2，R2 表 8 号） | aixcoding/docs/batches/tui/design.md |
