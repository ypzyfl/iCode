# 验证记录：CD 发布模式迁移

2026-12-29，本地 Windows 工作区，目标基线 `318e0408`，来源 `ad137141`。

## 迁移前后

迁移前运行 `uv run pytest aixcoding/tests/tools/test_cd_release_versions.py::test_dispatch_and_build_sources -n0 -q --tb=short`，1 项失败。旧 ref 为 main，缺少 release_mode 和 skip_ci。迁移后相同断言在定向套件中通过。

| cd.yml 区域 | 相对基线的新增与删除 |
|---|---:|
| 表单、标题与并发 | +25/−6 |
| resolve-build | +85/−0 |
| CI、wheel 与矩阵 | +19/−8 |
| 二进制与缓存 | +42/−12 |
| 发布、备份及附件 | +89/−5 |
| 测试模式诊断 | +17/−0 |

上游仅 `.github/workflows/cd.yml`，合计 +277/−31。相对 0.38.3 保留 uv 0.13.17 和 Windows ARM64 的 ABI wheel 判断。test 输出 mode，CI 跳过须显式选择，诊断只读取依赖结果。ref 经环境变量传入版本脚本，备份前验证附件数量。

## 定向验证

```text
uv run pytest aixcoding/tests/tools/test_cd_release_versions.py tests/architecture/test_python_pin.py tests/architecture/test_workflow_action_pins.py -n0 -q --tb=short
60 passed in 9.91s
uv run ruff check --no-fix aixcoding/tests/tools/test_cd_release_versions.py
All checks passed!
uv run ruff format --check aixcoding/tests/tools/test_cd_release_versions.py
1 file already formatted
uv run python aixcoding/tools/check_r2_diff.py --base 318e0408
check_r2_diff: OK
uv run python aixcoding/tools/check_r3_markers.py --base 318e0408
check_r3_markers: OK
uv run python aixcoding/tools/gen_customizations.py --strict
gen_customizations: check OK — 203 registration row(s) / 290 marker(s) across 34 design(s), 31 retired id(s), 0 warning(s)
uv run python aixcoding/tools/check_docs.py
check_docs: OK
```

## 覆盖边界

29 项 CD 用例和 31 项架构用例。实际执行本地 Bash 解析、版本、归档、校验及诊断脚本。Windows 上 Git Bash 缺少 zip 时使用 Python zipfile 生成测试归档。目标查询与写操作使用模拟命令，任务依赖及权限按工作流定义检查。未运行全量回归、远端 Actions 或真实发布。GitHub 的实际调度、缓存命中、授权及写入结果尚未实测。
