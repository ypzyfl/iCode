# 验证记录：流式看门狗默认超时 300 秒提升为 600 秒（stream-stall-timeout）

> 活文档（不签认）。交付证据（R7）：实际执行的命令与输出摘要。每次验证追加一节，**不删旧记录**；真实性由双 AI 自审与评审抽查保障。

## 2026-12-23 文档阶段校验

命令：

```
uv run python aixcoding/tools/check_docs.py
```

结果：`check_docs: scanned 41 ADR(s), 66 design(s), 65 self-review(s) under aixcoding/docs` / `check_docs: OK`（exit 0）。

尚未进入实现阶段，代码验证记录待签认后追加。

## 2026-12-23 签认复核

命令：

```
uv run python aixcoding/tools/check_docs.py
```

结果：`check_docs: scanned 41 ADR(s), 66 design(s), 65 self-review(s) under aixcoding/docs` / `check_docs: OK`（exit 0）。
`design.md` 与 `standards/adr/stream-stall-timeout--legacy-300-to-600.md` 头部已由责任人签认（已确认，2026-12-23）。

## 2026-12-23 实现与定制测试

命令：

```
uv run pytest aixcoding/tests/stream_stall -m "not integration and not gc_calibration" -q
```

结果：`25 passed`（`test_effective_timeout.py` 20 条、`test_upstream_anchors.py` 4 条、`test_wiring_fallback.py` 1 条）。

命令：

```
uv run ruff check <4 个上游接线文件 + stream_stall.py + aixcoding/tests/stream_stall>
uv run ruff format --check <同上>
```

结果：`All checks passed!` / `8 files already formatted`。

命令：

```
uv run ty check --error-on-warning --python-platform win32 src/chrys
uv run ty check --error-on-warning --python-platform linux src/chrys
uv run ty check --error-on-warning --python-platform darwin src/chrys
```

结果：三平台均 `All checks passed!`（首轮 3 条 `float | None` 诊断，通过在 `stream_stall.py` 加 `@overload` 修正，未改上游类型）。

命令：

```
uv run pytest tests/architecture/test_layering.py -q
```

结果：`223 passed`（新模块落 kernel 档、上游向下 import 合法）。

命令：

```
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：本批次 4 个 marker 与 4 行登记对账一致（无本批次相关 error）。命令整体 exit 1，
剩余 53 条 error 全部来自工作区未跟踪目录 `.workbuddy/pt-merged/` 下的历史测试夹具副本（非本批次产物，未改动）。

## 2026-12-23 统一验证入口（Smart Test + 定制套件）

命令：

```
uv run python aixcoding/tools/verify.py --smart --paths src/chrys/kernel/aixcoding/stream_stall.py src/chrys/service/llm/clients.py src/chrys/orchestration/engine/build/builder.py src/chrys/orchestration/sub_agents/tools.py src/chrys/orchestration/workflows/agent_node_build.py aixcoding/tests/stream_stall/test_effective_timeout.py aixcoding/tests/stream_stall/test_upstream_anchors.py aixcoding/tests/stream_stall/test_wiring_fallback.py
```

结果：`Summary: FAILED (exit 1)`

- upstream：`2 failed, 8162 passed, 148 skipped`（0:24:29）。失败两条均与环境相关、与本改动无关：
  - `tests/orchestration/workflows/test_package_trust.py::test_previews_and_runs_keep_bytecode_only_in_the_private_cache_of_the_config_dir`
    —— 本沙箱环境下 worker 未写出 `.pyc`（`PYTHONDONTWRITEBYTECODE=1` 由运行环境注入，取消该变量后仍复现，属环境限制）；
  - `tests/app/tui/screens/main/test_btw.py::test_side_question_hook_confirmation_and_cancellation[close]`
    —— 单独复跑通过（3 passed），全量并发下偶发。
- custom：`49 failed, 1831 passed, 58 skipped`。49 条全部为环境相关既有失败：`packaging/test_macos_pkg.py`（需 macOS 打包工具）、
  `internal_installer/test_install_internal_mirror_scripts.py`（需 pwsh）、`telemetry/test_binary_cd.py`（需原生二进制构建产物）；
  本批次 `aixcoding/tests/stream_stall/` 25 条全部通过。
- 因 upstream 失败，architecture 未由该入口运行，已单独运行 `test_layering.py`（见上节，223 passed）。

## 2026-12-23 自审修复轮（第 2 轮验证）

命令：

```
uv run pytest aixcoding/tests/stream_stall -m "not integration and not gc_calibration" -q
```

结果：`27 passed`（较第 1 轮新增 env 覆盖经 `create_client`、非流式忽略 `timeout` 两条行为锚定测试，
降级测试补充 detail 日志断言；并删除 1 条与 `test_client_read_timeout_is_600_for_default_profile` 完全重复的用例）。

命令：

```
uv run ruff check <4 个上游接线文件 + stream_stall.py + aixcoding/tests/stream_stall>
uv run ruff format --check <同上>
uv run ty check --error-on-warning --python-platform {win32,linux,darwin} src/chrys
uv run pytest tests/architecture/test_layering.py -q
uv run python aixcoding/tools/gen_customizations.py --strict
uv run python aixcoding/tools/check_docs.py
```

结果：ruff `All checks passed!`；format `8 files already formatted`；ty 三平台 `All checks passed!`；
`test_layering` `223 passed`；`gen_customizations` 本批次 4 个 marker 与 4 行登记仍一致（剩余 error 仍为
`.workbuddy/pt-merged` 工作区噪音）；`check_docs: OK`；`check_docs --closure` 仅 1 条预期 error
（`self-review.md` 处于草案待签认）。

命令：

```
uv run python aixcoding/tools/verify.py --smart --paths src/chrys/kernel/aixcoding/stream_stall.py src/chrys/service/llm/clients.py src/chrys/orchestration/engine/build/builder.py src/chrys/orchestration/sub_agents/tools.py src/chrys/orchestration/workflows/agent_node_build.py aixcoding/tests/stream_stall/test_effective_timeout.py aixcoding/tests/stream_stall/test_upstream_anchors.py aixcoding/tests/stream_stall/test_wiring_fallback.py
```

结果：`Summary: FAILED (exit 1)`

- upstream：`1 failed, 8163 passed, 148 skipped`（0:23:45）。唯一失败
  `tests/orchestration/workflows/test_package_trust.py::test_previews_and_runs_keep_bytecode_only_in_the_private_cache_of_the_config_dir`
  在干净 HEAD 副本上同样复现（`git archive HEAD` 解压到临时目录、`PYTHONPATH` 指向其 `src` 实跑，exit 1），
  证明是环境既有问题，与本批改动无关。
- custom：`49 failed, 1834 passed, 58 skipped`。49 条仍全部为环境相关既有失败（macOS 打包工具 / 内网安装脚本 / 原生二进制产物）；
  本批次 `aixcoding/tests/stream_stall/` 全部通过。
- upstream 失败导致该入口未运行 architecture 套件，已单独运行 `test_layering.py`（223 passed，见上）。
