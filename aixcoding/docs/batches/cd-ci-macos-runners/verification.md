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

## CLI 发布用例补充复现

在 2d99f71f 上执行以下定向命令，未重跑全量套件。

```text
uv run pytest tests/app/cli/test_app.py::test_released_wheels_are_installed_and_run_as_pypi_users_get_them tests/app/cli/test_app.py::test_releases_upload_the_checked_wheel_to_pypi_without_a_stored_secret -n0 -q --tb=short
2 failed in 0.79s
```

第 622 行期望固定 macOS 标签，第 656 行要求 wheel 版本检查条件与整个发布任务条件完全相同。原定向套件未包含这个文件。

## 第二次补签后复测

将整个 CLI 测试文件纳入原定向套件。两个失败用例均通过，未重复运行全量测试。

```text
uv run pytest tests/app/cli/test_app.py aixcoding/tests/tools/test_cd_release_versions.py aixcoding/tests/packaging/test_release_installers.py tests/architecture/test_ci_test_partitions.py tests/architecture/test_workflow_action_pins.py -n0 -q --tb=short
187 passed in 25.51s
uv run ruff check --no-fix tests/app/cli/test_app.py
All checks passed!
uv run ruff format --check tests/app/cli/test_app.py
1 file already formatted
uv run python aixcoding/tools/check_r2_diff.py --base 2d99f71f
check_r2_diff: OK
uv run python aixcoding/tools/check_r3_markers.py --base 2d99f71f
check_r3_markers: OK
uv run python aixcoding/tools/gen_customizations.py --strict
gen_customizations: check OK — 210 registration row(s) / 297 marker(s) across 35 design(s), 31 retired id(s), 0 warning(s)
```
