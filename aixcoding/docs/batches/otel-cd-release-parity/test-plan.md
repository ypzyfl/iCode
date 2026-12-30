# 测试计划：OTel 埋点 CD 发布与 CI 资源对齐

| 验证对象 | 检查与预期 |
|---|---|
| `workflow_dispatch` 输入与并发 | 核对 `release_mode`（`test`/`update-release`/`create-release`）、10 项 `platform`、`adapter_release` 默认 `v1.0.0rc2`、`skip_ci` 默认 `false` 及防互杀 `concurrency`。 |
| `resolve-source` 与 `release` / `verify-release-gate` | 核对分支校验、目标预检/复检、旧资产备份、`BUILD_INFO.md` + `icode_tui-*.whl` 收集、6 平台归档断言及全部下游任务显式 `!cancelled()` 条件。 |
| 共享 CI macOS 资源策略 | 核对 `cd.yml` 与 `aixcoding-otel-business-telemetry-cd.yml` 均传 `use_large_macos: true`，而 `aixcoding-upstream-ci.yml` 与直接 PR 均保持默认 `macos-latest`。 |
| 供应链与治理门禁 | 运行 `tests/architecture/test_workflow_action_pins.py`、`aixcoding/tools/gen_customizations.py --strict`、`check_r2_diff.py`、`check_r3_markers.py`、`check_docs.py --closure` 与 Ruff 校验。 |

定向测试命令覆盖 `aixcoding/tests/telemetry/`、`aixcoding/tests/tools/test_cd_release_versions.py` 与 `tests/architecture/test_workflow_action_pins.py`。
