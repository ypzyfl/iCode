# 设计 · 自动生成会话标题默认关闭

<!-- 由责任人本人填写签认字段，AI 不代填。 -->

- 责任人：兰荣达
- 状态：已确认
- 确认日期： 2026-12-11
- 确认意见：无

## 方案与范围

目标分支为 `main_aixcoding_cli_0.38.0`，起草基线为 `0755f8b4`。默认开启时，TUI 和 ACP 每个成功回合都可能发起额外的标题模型请求，即使旧标题仍然适用。将 `Settings.session_title_auto` 的内置默认值改为 `False`。使用默认配置的用户无需操作，成功回合完成后会直接跳过标题请求。

保留 TUI「会话 → 自动生成会话标题」开关、用户配置 `session.title.auto: true` 和启动环境变量 `CHRYS_SESSION_TITLE_AUTO=1` 的既有行为。升级后，已有显式设置继续生效，已有标题继续显示。使用该代码构建的二进制和 wheel 共享这一默认值。

发布启动器也可以注入关闭用的环境变量，但环境变量优先于用户设置，且需要覆盖各发布入口。内置字段已有默认值和优先级处理，直接更新字段可用一处运行时代码改动覆盖所有入口。业务逻辑继续由现有标题调度器负责。

## 上游改动清单（R2）

| 文件 | 改什么与归属 | 预估行数（新增 / 删除） | 标记注释位置 |
| --- | --- | --- | --- |
| `src/chrys/foundation/config/settings.py` | 默认值改为 `False`。该值属于现有上游配置声明。 | +2 / −1 | 默认值前 |
| `tests/foundation/config/test_workdir_layer.py` | 同步四处默认值断言。工作目录关闭测试改用用户显式开启作为基线，并断言来源为工作目录。原测试继续覆盖仓库尝试开启时被拒绝。断言属于现有上游配置层测试。保留已有标记，为四处既有默认值断言各补一行 R3 标记。 | 最多 +13 / −7（本次仅 +4 / −0） | 工作目录标题测试的默认值说明处，以及登记表所列四个用例各自的默认值断言前 |
| `tests/foundation/config/test_settings_store.py` | 在现有持久化往返用例中验证保存 `true` 后重新加载为开启，来源为用户设置。断言属于现有上游设置写入测试。 | +4 / −3 | 该用例的写入断言前 |
| `tests/app/acp/test_session_manager_config.py` | 工作目录隔离用例在用户文件中显式开启。验证静默工作目录仍关闭，普通工作目录沿用用户开启值，管理器基础配置仍为默认关闭。断言属于现有 ACP 配置隔离测试。 | 最多 +9 / −2 | 隔离用例的用户配置前 |
| `tests/app/tui/screens/settings/test_coordinator.py` | 设置投影用例从默认关闭切到开启，验证重载前投影值和重载后的实际值。断言属于现有 TUI 设置协调测试。 | +6 / −5 | 投影用例的初始断言前 |
| `tests/app/tui/screens/settings/test_dialog.py` | 标题复选框用例从默认关闭切到开启，断言持久化 `true`，继续验证实时设置不走该队列。断言属于现有 TUI 设置对话框测试。 | +4 / −3 | 标题复选框赋值前 |
| `docs/en/reference/settings.md` | 将配置参考表中的默认值改为 `false`。该行属于上游英文设置参考。 | +2 / −1 | 会话设置表旁 |
| `docs/zh-Hans/reference/settings.md` | 将配置参考表中的默认值改为 `false`。该行属于上游简中设置参考。 | +2 / −1 | 会话设置表旁 |

同步修改定制手册的 `aixcoding/manual/en/reference/settings.md` 和 `aixcoding/manual/zh-Hans/reference/settings.md`，每份更新一个条目。

定制测试补充一处，预计最多 +5 / −2。`aixcoding/tests/telemetry/test_acp_metadata.py::test_two_real_acp_sessions_report_their_own_model_and_selected_agent` 在隔离的用户配置中显式持久化 `session.title.auto: true`，再创建 ACP 会话。移除只传给管理器基础设置、无法覆盖会话重载的标题临时值。保持双会话遥测断言。

## 上游行为假设与回归验收

- 无显式配置时，`load_settings()` 从字段默认值读取 `False`，来源为 `Source.DEFAULT`。标题调度器在创建后台任务前检查这一字段。复用现有关闭场景的测试确认模型调用次数为零，复用已开启场景确认标题仍能生成。
- 设置面板保存的 `true` 能从用户配置重新载入，来源为 `Source.USER`。工作目录可以把已开启的标题关闭，不能把关闭的标题开启。
- 首轮回归定位四条依赖旧默认值的用例。ACP 配置按会话工作目录重新加载，TUI 复选框只有值改变才写入。测试分别通过真实用户配置或由关闭切换到开启来验证原有行为。
- 运行限定改动路径的 Smart Test 及定制登记严格检查。构建 wheel 并检查安装后读取到的默认值。现有发布流程用 wheel 构建二进制，发布验收时在干净配置目录运行产物，确认标题开关默认关闭。
- 回滚时撤回字段默认值及配套测试和文档。变更不写入或迁移用户配置，也不重写会话数据。

## 定制点登记预告

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
| --- | --- | --- | --- | --- | --- | --- |
| session-title-default-off:setting | src/chrys/foundation/config/settings.py | AIxCoding session titles: default to off | 1 | Settings.session_title_auto | 上游默认值或加载路径变化 | 〔上游等价〕上游已默认关闭且保留用户开启能力 |
| session-title-default-off:workdir-test | tests/foundation/config/test_workdir_layer.py | AIxCoding session titles: test the workdir override of an explicit opt-in | 1 | test_a_workdir_may_disable_the_auto_title_but_not_enable_it | 工作目录配置规则变化 | 〔随组〕默认关闭定制退役时复核 |
| session-title-default-off:workdir-dormant-test | tests/foundation/config/test_workdir_layer.py | AIxCoding session titles: assert the default with dormant workdir settings | 1 | test_workdir_settings_stay_dormant_until_the_gate_is_enabled | 工作目录信任开关语义变化 | 〔随组〕随默认关闭定制复核 |
| session-title-default-off:workdir-gate-test | tests/foundation/config/test_workdir_layer.py | AIxCoding session titles: assert the default when the project gate is inactive | 1 | test_the_gate_counts_only_from_the_user_document | 工作目录信任来源变化 | 〔随组〕随默认关闭定制复核 |
| session-title-default-off:workdir-blank-test | tests/foundation/config/test_workdir_layer.py | AIxCoding session titles: assert the default for a blank workdir value | 1 | test_null_and_blank_workdir_values_are_absences_not_values | 空配置值的解析规则变化 | 〔随组〕随默认关闭定制复核 |
| session-title-default-off:workdir-hermetic-test | tests/foundation/config/test_workdir_layer.py | AIxCoding session titles: assert the default under hermetic loading | 1 | test_a_hermetic_load_ignores_the_workdir | 隔离加载语义变化 | 〔随组〕随默认关闭定制复核 |
| session-title-default-off:settings-test | tests/foundation/config/test_settings_store.py | AIxCoding session titles: verify user opt-in round trips | 1 | test_persist_round_trips_through_the_loader | 用户配置写入路径变化 | 〔随组〕默认关闭定制退役时复核 |
| session-title-default-off:acp-config-test | tests/app/acp/test_session_manager_config.py | AIxCoding session titles: scope workdir overrides to each ACP session | 1 | test_session_loaded_settings_derives_each_sessions_own_workdir_root | ACP 会话配置来源变化 | 〔随组〕随默认值核对 |
| session-title-default-off:tui-coordinator-test | tests/app/tui/screens/settings/test_coordinator.py | AIxCoding session titles: project an explicit opt-in until reload | 1 | test_written_values_project_until_the_live_settings_catch_up | 设置协调器重载行为变化 | 〔随组〕随默认值核对 |
| session-title-default-off:tui-dialog-test | tests/app/tui/screens/settings/test_dialog.py | AIxCoding session titles: persist enabling the checkbox | 1 | test_bool_row_persists_reload_keys_and_live_applies_live_keys | 设置复选框保存行为变化 | 〔随组〕随默认值核对 |
| session-title-default-off:reference-en | docs/en/reference/settings.md | AIxCoding session titles: document the default in English | 1 | session.title.auto | 默认值文档漂移 | 〔随组〕随默认值核对 |
| session-title-default-off:reference-zh | docs/zh-Hans/reference/settings.md | AIxCoding session titles: document the default in Chinese | 1 | session.title.auto | 默认值文档漂移 | 〔随组〕随默认值核对 |

## 流程

原方案及四处测试适配已于 2026-12-11 签认。本次补签仅新增四行 R3 标记及其登记，测试断言和运行逻辑沿用已签方案。责任人重新签认后才添加标记。更新远端基线、暂存和提交分别等待授权。
