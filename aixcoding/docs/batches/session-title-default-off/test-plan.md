# 测试方案 · 默认关闭自动会话标题

| 验收 | 用例与预期 |
| --- | --- |
| R1 | `tests/foundation/config/test_workdir_layer.py` 检查默认来源和值。 `tests/app/features/session_title/test_updater.py::test_auto_disabled_by_settings` 检查不会创建标题任务。 |
| R2 | `tests/foundation/config/test_settings_store.py::test_persist_round_trips_through_the_loader` 验证用户配置往返。设置协调器与设置对话框回归验证从关闭到开启的投影及保存。 |
| R3 | 配置层和 ACP 工作目录用例验证项目只可关闭。标题更新单测验证开启时生成标题。ACP 遥测用例显式开启后检查两条会话各自的系统请求。 |
| R4 | 检查四份中英文参考中的默认值。构建 wheel 并通过 `scripts/check_wheel.py` 检查安装。独立安装探针验证 `Source.DEFAULT` 为 `False` 和 `Source.ENV` 可显式开启。 |

补签后先重跑四条失败用例，再用 `aixcoding/tools/verify.py --smart --paths` 覆盖本变更全部路径，核对 R2、R3、定制点登记和文档闭环。
