# 验证记录：主 CD 的 macOS 测试资源

2026-12-29，基线 daafaab7。工作流变更前，新用例因未声明 use_large_macos 失败。变更后该用例通过。

```text
uv run pytest aixcoding/tests/tools/test_cd_release_versions.py aixcoding/tests/packaging/test_release_installers.py tests/architecture/test_ci_test_partitions.py tests/architecture/test_workflow_action_pins.py -n0 -q --tb=short
FAILED tests/architecture/test_ci_test_partitions.py::test_platform_shards_cover_every_test_module_once[macos]
1 failed, 139 passed in 16.70s
```

失败位置为 tests/architecture/test_ci_test_partitions.py 第 38 行。原测试期望 macos-latest 字面量，实际为按 use_large_macos 选择两个固定标签的表达式。

## 补充签认后复测

责任人批准 R2 补充申请后，仅更新 macOS 的 runner 期望值，保留逐任务严格相等断言和分片完整性检查。复跑上述相同命令，结果为 `140 passed in 15.75s`。

```text
uv run ruff check --no-fix tests/architecture/test_ci_test_partitions.py aixcoding/tests/tools/test_cd_release_versions.py
All checks passed!
uv run ruff format --check tests/architecture/test_ci_test_partitions.py aixcoding/tests/tools/test_cd_release_versions.py
2 files already formatted
uv run python aixcoding/tools/check_r2_diff.py --base daafaab7
check_r2_diff: OK
uv run python aixcoding/tools/check_r3_markers.py --base daafaab7
check_r3_markers: OK
uv run python aixcoding/tools/gen_customizations.py --strict
gen_customizations: check OK — 208 registration row(s) / 295 marker(s) across 35 design(s), 31 retired id(s), 0 warning(s)
```

本地验证覆盖工作流输入、调用方、调度表达式、跳过 CI 的依赖条件、测试分区及安装器矩阵。未触发远端 Actions，尚未实测 runner 调度、排队时间或费用。
