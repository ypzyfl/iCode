# 验证记录：macOS 发布资源迁移

2026-12-28，目标基线 `f1225aa0`，来源 `ad137141`。

## 源分支 CD 的历史耗时

2026-12-25，`main_aixcoding_cli_0.38.3` 的 [CD #227](https://github.com/ypzyfl/iCode/actions/runs/51736296223) 在 `ad137141` 上成功。下表按 GitHub Actions 首次尝试的作业时间戳计算，启动等待为创建到开始的间隔，执行耗时为开始到结束的间隔。

| 离线构建作业 | runner | 启动等待 | 执行耗时 |
|---|---|---:|---:|
| [ARM64](https://github.com/ypzyfl/iCode/actions/runs/51736296223/job/159937330380) | `macos-15-xlarge` | 3 秒 | 1 分 50 秒 |
| [Intel](https://github.com/ypzyfl/iCode/actions/runs/51736296223/job/159937330451) | `macos-15-large` | 4 秒 | 1 分 58 秒 |

同日旧配置的 [#226 Intel 首次作业](https://github.com/ypzyfl/iCode/actions/runs/51719412020/job/159882698615) 在 `macos-15-intel` 上等待 1 分 43 秒，执行 11 分 25 秒。两次观测中 Intel 启动等待缩短 99 秒。[#226 ARM64 作业](https://github.com/ypzyfl/iCode/actions/runs/51719412020/job/159882698780) 已取消，缺少完整对照。单次对比无法排除资源负载等因素，也不能推断 0.41.0 或独立安装器的耗时。

## 迁移一致性

- 对比源提交和工作区的 `.github/workflows/cd.yml` 增量，两个 `git patch-id --stable` 均为 `d054978d1dbe91292aca521fb5f7aa6408f8b463`。上游 +3/−2，仅替换两个标签并增加标记。
- `git diff ad137141 -- aixcoding/tools/release_installers.py aixcoding/tests/packaging/test_release_installers.py` 无输出。
- 逐行比对新增的 `test_cd_uses_native_larger_macos_runners` 与源提交同名函数，正文一致。

## 定向测试与静态检查

迁移前新增的 CD 测试失败，差异仅在 macos-latest 和 macos-15-intel。迁移后执行以下命令。

```text
uv run pytest aixcoding/tests/tools/test_cd_release_versions.py aixcoding/tests/packaging/test_release_installers.py -n0 -q --tb=short
70 passed in 7.24s
uv run ruff check --no-fix aixcoding/tools/release_installers.py aixcoding/tests/packaging/test_release_installers.py aixcoding/tests/tools/test_cd_release_versions.py
All checks passed!
uv run ruff format --check aixcoding/tools/release_installers.py aixcoding/tests/packaging/test_release_installers.py aixcoding/tests/tools/test_cd_release_versions.py
3 files already formatted
uv run python aixcoding/tools/gen_customizations.py --strict
gen_customizations: check OK — 184 registration row(s) / 271 marker(s) across 33 design(s), 31 retired id(s), 0 warning(s)
uv run python aixcoding/tools/check_docs.py
check_docs: OK
```

按责任人要求，已有回归和全量验证不再重复，本次未运行 Smart Test、全量套件或目标分支的 Actions。

## 签认后的文档闭环

工作区直接执行 `uv run python aixcoding/tools/check_docs.py --closure` 时，未纳入 Git 的空目录 `aixcoding/docs/batches/cd-ci-macos-runners/` 触发六项缺件报告。将 `git ls-files --cached --others --exclude-standard -- aixcoding/docs` 列出的文件按原路径复制到临时目录，调用同一检查器的 `run_check(..., closure=True)`，结果通过（44 份 ADR、70 份设计、69 份自审）。保留本地空目录，未增加豁免。
