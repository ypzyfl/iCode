# 测试计划：主 CD 与普通 PR 的 macOS 资源隔离

| 验证对象 | 检查与预期 |
|---|---|
| 共享 CI 接口 | use_large_macos 为可选布尔值，默认 false。分别核对缺省、false、true 对应的两个 runs-on 表达式 |
| 主 CD | ci.with 显式传 true，保留 build_ref 和 skip_ci 默认关闭、显式跳过及失败阻断条件，不新增手动资源开关 |
| macOS 分片 | macos/1/tui、macos/2/tui、macos/core 均按同一规则调度，保留核心分片的依赖、sandbox 检查和汇总任务 |
| 普通 PR 与其他调用方 | 核对直接 pull_request、aixcoding-upstream-ci.yml 和 aixcoding-otel-business-telemetry-cd.yml 均未启用大规格参数 |
| 构建及安装器 | 两套矩阵维持 ARM64 xlarge 和 Intel large，Linux 与 Windows 配置无变化 |

通过 uv run 执行定向 pytest，覆盖 aixcoding/tests/tools/test_cd_release_versions.py、aixcoding/tests/packaging/test_release_installers.py、tests/architecture/test_ci_test_partitions.py 和 tests/architecture/test_workflow_action_pins.py。执行 Ruff 只读检查、格式检查、R2/R3、定制点登记及文档检查。沿用不重复全量回归的要求。

补充 CLI 发布回归：运行 `tests/app/cli/test_app.py`，覆盖平台 runner、wheel 校验顺序、发布条件和 PyPI 权限。确认 release 条件仍包含 wheel 校验所需的非空标签条件，并额外要求未取消及解析、wheel、二进制任务全部成功。

远端验收时以新提交为准，主 CD 选择 test，ref 留空，skip_ci 关闭。查看三个测试分片的 Requested labels，另核对普通 PR 分片的默认标签。选择 macos 只能缩小二进制构建范围。真实调度、排队时间和费用须以 Actions 记录为准，未运行时明确标注。
