# 验证记录 · 默认关闭自动会话标题

## 2026-12-11 首次实现验证

在锁定的 Python 3.14.10 下运行以下命令。路径是首轮验证时的改动范围。

```sh
uv run --locked python aixcoding/tools/verify.py --smart --paths \
  src/chrys/foundation/config/settings.py \
  tests/foundation/config/test_workdir_layer.py \
  tests/foundation/config/test_settings_store.py \
  docs/en/reference/settings.md docs/zh-Hans/reference/settings.md \
  aixcoding/manual/en/reference/settings.md aixcoding/manual/zh-Hans/reference/settings.md \
  aixcoding/docs/batches/session-title-default-off/design.md
```

- 上游 Smart Test 为 42,259 通过、140 跳过、3 失败。架构套件因常规套件失败未运行。定制套件为 1,562 通过、55 跳过、1 失败。四条失败见 design.md。四条用例在未修改的 `HEAD` 源码上均通过，遥测用例在改动版本使用 `CHRYS_SESSION_TITLE_AUTO=1` 也通过。
- 标题与配置定向回归共 123 项通过。Ruff 检查和格式检查、Linux/macOS/Windows 类型检查、R2、R3 和定制点严格登记检查通过。
- wheel 构建和 `scripts/check_wheel.py` 安装检查通过。独立安装探针确认默认 `False`，环境变量可显式开启。
- 首轮普通文档检查通过。闭环检查报告本批次缺五份配套文档。此轮已补齐文件，补签和独立评审仍待完成。

## 2026-12-11 R2 补签后回归

使用固定解释器 Python 3.14.10。通过 `uv run --locked --no-sync pytest -n0 --tb=short` 定向复跑 design.md 中新增的四条测试，全部通过。遥测试例显式写入隔离用户配置，并提供进程配置快照以走正常的用户文件读取路径。

使用 `uv run --locked python aixcoding/tools/verify.py --smart --paths` 传入本批次的 17 个实际改动路径。汇总退出码为 0。

| 套件 | 通过 | 跳过 | 备注 |
| --- | ---: | ---: | --- |
| 上游 Smart Test | 42,262 | 140 | 两条警告，无失败 |
| 架构 | 1,348 | 0 | 无失败 |
| 定制 | 1,563 | 55 | 无失败 |

Ruff 检查、格式检查、R2、R3 和定制点严格检查通过。重新运行 `scripts/check_wheel.py` 及独立安装配置探针，确认默认关闭、显式开启仍有效。普通文档检查通过。闭环检查只剩自评审记录待独立评审及签认。

## 2026-12-11 R3 标记补齐与复审

- 对比标记补齐前后的测试文件，新增四行注释，Python 抽象语法树完全一致。`uv run --locked --no-sync pytest -n0 --tb=short tests/foundation/config/test_workdir_layer.py` 为 40 项通过。
- Ruff 检查和格式检查、R2、R3、定制点严格登记、普通文档检查和 `git diff --check HEAD` 全部通过。严格登记为 220 条登记、299 处标记、0 条警告。
- 独立增量复审关闭 R3 问题。闭环检查只剩 `self-review.md` 等待签认。本地基线仍为 `0755f8b4`，暂存区为空。

## 2026-12-11 最新基线交付检查

本地更新至远端基线 `b74bad05`。两份定制手册保留远端新版内容及自动标题默认值 `false`。

- `uv run --locked --no-sync pytest -n0 --tb=short` 重跑配置层两份测试、ACP 会话配置、TUI 设置协调器与设置对话框，以及标题更新器，共 203 项通过。
- `uv run --locked --no-sync python aixcoding/tools/verify.py --custom-full` 为 1,695 项通过、57 项跳过。
- `uv build --wheel` 和 `scripts/check_wheel.py` 通过。新 wheel 的中英文内置手册与 CLI 安装均通过检查。
- 文档闭环、R2、R3、定制点严格登记及差异检查通过。完整 Smart Test 统计见上一轮验证记录。
