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

## 2026-12-24 评审修复轮

同行评审（Request Changes，快照 4d72d001）的 B1/B2 修复与文档波次。改动内容（验证输出见下）：

- **B1**（环境变量空串/空白语义订正）：`stream_stall.py` 仅 `raw is None` 静默，空串/纯空白改走
  非法路径，写 `aixcoding.detail.stream_stall` 级别 5 日志，措辞
  `Ignoring invalid %s=%r; applying the normal mapping rule`，docstring 补语义；
  `test_effective_timeout.py` 空白用例改为断言记日志 + 按正常规则回退，新增「空白 + 显式 120 保留」
  「未设置 → 静默」两条，非法值用例补 `levelno == 5` 断言；`test-plan.md` 引用同步改名
  （`test_blank_env_is_invalid_and_logged_to_detail`）；`requirements.md` 验收口径核对一致，未改。
- **B2**（真实构建入口回归测试）：新增 4 文件 12 测试（`_entry_harness.py` 共享 harness，pytest 不
  收集；`test_main_agent_wiring.py`、`test_sub_agent_wiring.py`、`test_workflow_node_wiring.py` 各
  4 条）。三条生产路径的捕获边界：主 Agent 为真实 `AgentBuildResult.bindings` 的
  `_stream_attempt_timeout`、`_attempts._stream_timeout()`、`_build_wire_retry_policy().stall_timeout_seconds`；
  子 Agent 为 `SubAgentTools._prepare` 传 `_make_tool` 的实参间谍 + 真实 invoke 中捕获
  `KernelSubAgentPolicy.__init__` 与 `WireRecipe.__init__` 实参；工作流为真实 `KernelNodeParts` 的
  `run_kwargs["client_kwargs"]["wire_retry_policy"].stall_timeout_seconds` 与
  `backend._attempts._stream_timeout()`。测试自身零调用 `effective_stall_timeout`。
- **文档波次**：S2 回滚口径三处（design 备选表方案 D 优点格与风险节回滚条、requirements 用户场景 3、
  ADR 理由·环境变量覆盖——该覆盖优先于所有非空 profile 值、仅对新建对象生效、需重新构建或重启
  进程后生效）；design 行数口径对齐 R2 表（约 11–12 行）、方案概述补 B1 环境变量非法值规则、
  风险节补真实构建入口回归描述、文末追加修订记录；self-review.md 型号记录订正（评审 AI
  Kimi-K3.2-Flash、开发 AI DeepSeek-V4.1-Flash）并追加 D1 留痕（责任人李海潮 2026-12-24 确认）。

命令：

```
uv run pytest aixcoding/tests/stream_stall -q
```

结果：`42 passed in 6.98s`（单元、行为锚定与 12 条真实构建入口回归全部通过）。

命令：

```
uv run ruff check src/chrys/kernel/aixcoding/stream_stall.py aixcoding/tests/stream_stall/test_effective_timeout.py aixcoding/tests/stream_stall/_entry_harness.py aixcoding/tests/stream_stall/test_main_agent_wiring.py aixcoding/tests/stream_stall/test_sub_agent_wiring.py aixcoding/tests/stream_stall/test_workflow_node_wiring.py
uv run ruff format --check <同上>
```

结果：均通过（B1/B2 改动的 6 个 py 文件，无告警）。

命令：

```
uv run ty check --error-on-warning --python-platform {win32,linux,darwin} src/chrys
```

结果：三平台均 `All checks passed!`。

命令：

```
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：`check OK`（168 登记 / 255 marker / 0 warning）。

命令：

```
uv run python aixcoding/tools/check_docs.py
uv run python aixcoding/tools/check_docs.py --closure
```

结果：均 `check_docs: OK`（41 ADR / 66 design / 65 self-review）。

变异验证（Base = `94acea8b`，仓库外副本，`PYTHONPATH` 指向副本源码，逐处独立变异接线块为回退形态）：

- `builder.py` → 相对 Base 失败 3 例（main_agent default / env / module_missing）；
- `sub_agents/tools.py` → 失败 2 例（sub_agent default / env）；
- `agent_node_build.py` → 失败 3 例（workflow default / env / module_missing）；
- 各次变异下既有测试全绿，无连带误报。
- 已知弱点（如实记录）：子 Agent「导入失败」子用例在同进程被主 Agent 守卫写入的同名 detail 记录
  满足，变异下不红；该路径的回归由 sub_agent default + env 两用例独立发现。

命令：

```
uv run python scripts/chrys_test.py --smart --paths src/chrys/kernel/aixcoding/stream_stall.py aixcoding/tests/stream_stall/test_effective_timeout.py aixcoding/tests/stream_stall/_entry_harness.py aixcoding/tests/stream_stall/test_main_agent_wiring.py aixcoding/tests/stream_stall/test_sub_agent_wiring.py aixcoding/tests/stream_stall/test_workflow_node_wiring.py
```

结果：`1 failed / 6561 passed / 131 skipped`（19m25s）。唯一失败
`tests/orchestration/workflows/test_package_trust.py::test_previews_and_runs_keep_bytecode_only_in_the_private_cache_of_the_config_dir`
（断言 `rglob('helpers.*.pyc')` 为空）——与上一轮记录、评审第 8 节「干净 HEAD 副本同样复现」为同一
环境既有问题（Windows 字节码缓存），与本批改动无关。因该失败 architecture 子套件未随入口运行，
已单独补跑 `test_layering.py`（见下）。

命令：

```
uv run pytest tests/architecture/test_layering.py -q
```

结果：`223 passed in 24.81s`（本 Worker 于 2026-12-24 实跑补录）。

## 2026-12-24 方案简化（默认值单一来源）

责任人拍板撤回旧「消费端 4 处映射 + 定制模块」方案；本方案改动：`schema.py` 默认 600；
`loader.py`/`screen.py` 引用 `ModelProfile.http_read_timeout`；`test_loader.py` 断言同步 600.0；
删除 `src/chrys/kernel/aixcoding/stream_stall.py` 与旧 `aixcoding/tests/stream_stall/`（6 个用例文件 +
harness）；4 处上游接线（clients.py / builder.py / tools.py / agent_node_build.py）还原为上游原文；
新增 `aixcoding/tests/stream_stall/test_default_timeout.py`（8 条行为锚定）。

命令：

```
uv run ruff check src/chrys/service/profiles/models/schema.py src/chrys/service/profiles/models/loader.py src/chrys/app/tui/screens/models/screen.py tests/service/profiles/models/test_loader.py aixcoding/tests/stream_stall
uv run ruff format --check <同上>
```

结果：`All checks passed!` / `5 files already formatted`。

命令：

```
uv run ty check --error-on-warning --python-platform win32 src/chrys
uv run ty check --error-on-warning --python-platform linux src/chrys
uv run ty check --error-on-warning --python-platform darwin src/chrys
```

结果：三平台均 `All checks passed!`。

命令：

```
uv run pytest aixcoding/tests/stream_stall -q
```

结果：`8 passed in 7.51s`。

命令：

```
uv run pytest tests/service/profiles tests/app/tui/screens/test_model_config.py aixcoding/tests/stream_stall -q
```

结果：`734 passed, 4 skipped in 30.41s`。

命令：

```
uv run pytest tests/architecture/test_layering.py -q
```

结果：`223 passed in 43.50s`。

命令：

```
uv run pytest tests/orchestration/invoker/test_wire_retry_policy_adapter.py tests/service/llm/test_default_http_client_parity.py -q
```

结果：`26 passed in 13.13s`（排查消费端既有用例是否受默认值变化影响；两文件按 profile 字段取值或显式传
300，不受影响）。

命令：

```
uv run python aixcoding/tools/check_docs.py
```

结果：`check_docs: scanned 42 ADR(s), 66 design(s), 65 self-review(s) under aixcoding/docs` /
`check_docs: OK`（exit 0）。

命令：

```
uv run python aixcoding/tools/check_docs.py --closure
```

结果：`check_docs: FAILED with 6 error(s)`（exit 1）——全部为 `design.md` 与新 ADR
`standards/adr/stream-stall-timeout--schema-default-600.md` 处于草案（待责任人重签），以及文档中对该
ADR 的引用命中草案；**预期在责任人签认两文档后消除**。

命令：

```
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：`check FAILED — 5 error(s), 0 warning(s)`——均为 `design.md` 签认为草案导致登记表被忽略、4 条
marker 暂无登记（R2/R10 的代码先于已签设计拦截）；**预期在责任人签认后重跑通过**。

命令：

```
uv run python aixcoding/tools/check_r3_markers.py --base bc8748e0
```

结果：本批 4 个上游改动文件均有 marker（未出现在违规列表）；工具报出的其余违规来自工作区未跟踪杂物
（`$null`、`NUL`、`.workbuddy/memory/...`、`SKILL名称校验与来源优先级梳理.md`、`ci_tmp.json`、
`mock_gateway.py`），非本批产物。

命令（后台运行 24m24s）：

```
uv run python aixcoding/tools/verify.py --smart --paths src/chrys/service/profiles/models/schema.py src/chrys/service/profiles/models/loader.py src/chrys/app/tui/screens/models/screen.py tests/service/profiles/models/test_loader.py aixcoding/tests/stream_stall/test_default_timeout.py src/chrys/kernel/aixcoding/stream_stall.py aixcoding/tests/stream_stall/test_effective_timeout.py aixcoding/tests/stream_stall/test_main_agent_wiring.py aixcoding/tests/stream_stall/test_sub_agent_wiring.py aixcoding/tests/stream_stall/test_upstream_anchors.py aixcoding/tests/stream_stall/test_wiring_fallback.py aixcoding/tests/stream_stall/test_workflow_node_wiring.py aixcoding/tests/stream_stall/_entry_harness.py
```

结果：`Summary: FAILED (exit 1)` / `Fork verify Summary: FAILED (exit 1)`。

- custom：`49 failed, 1814 passed, 58 skipped, 3 warnings`（87.40s）——49 条全部为环境既有失败
  （`packaging/test_macos_pkg.py`、`internal_installer/test_install_internal_mirror_scripts.py`、
  `telemetry/test_binary_cd.py`，与 2026-12-23 节及历史批次记录同源：macOS 打包/内网安装脚本/原生
  二进制产物）；本批 `aixcoding/tests/stream_stall` 8 条通过。
- upstream：`tests no result line (exit 1)`、`architecture not run: the suite above failed`。xdist 运行至
  100% 后在套件收尾被环境文件删除守卫打断：
  `[safe-delete][SAFE_DELETE_BULK_GUARD_ERROR] failed to read directory: ...\pytest-of-lhc12\garbage-...\test_workspace_symlink_cannot_0\workspace\link`
  （同 `llm-status-code-adaptation/verification.md` 记录的沙箱环境限制，非本批回归），故未打印
  upstream 结果行与失败明细；改以两轮定向回归取证：`tests/service/profiles` +
  `tests/app/tui/screens/test_model_config.py` + `aixcoding/tests/stream_stall` → 734 passed, 4 skipped
  （见上），`test_layering` → 223 passed（见上）。

## 2026-12-25 默认值 600 → 630 数值调整

按责任人指示把默认读超时由 600 秒调为 630 秒（略高于服务端网关 600 秒，使服务端超时错误先送达）。
改动：`schema.py` 默认 630.0（marker 文本同步 `raised to 630s`）；`test_loader.py` 断言 630.0；
`aixcoding/tests/stream_stall/test_default_timeout.py` 断言 630.0（默认值用例改名
`test_model_profile_default_read_timeout_is_630`）；`loader.py`/`screen.py` 仍引用 schema 默认值，无需改动。
文档同步：requirements / design / test-plan / plan / self-review，ADR 改名为
`standards/adr/stream-stall-timeout--schema-default-630.md`（旧 ADR 状态行指向同步）。

命令：

```
uv run pytest aixcoding/tests/stream_stall tests/service/profiles tests/app/tui/screens/test_model_config.py -q
```

结果：`734 passed, 4 skipped in 22.12s`。

命令：

```
uv run ruff check src/chrys/service/profiles/models/schema.py src/chrys/service/profiles/models/loader.py src/chrys/app/tui/screens/models/screen.py tests/service/profiles/models/test_loader.py aixcoding/tests/stream_stall
uv run ruff format --check <同上>
```

结果：`All checks passed!` / `5 files already formatted`。

命令：

```
uv run ty check --error-on-warning --python-platform win32 src/chrys
uv run ty check --error-on-warning --python-platform linux src/chrys
uv run ty check --error-on-warning --python-platform darwin src/chrys
```

结果：三平台均 `All checks passed!`。

命令：

```
uv run python aixcoding/tools/check_docs.py
```

结果：`check_docs: OK`（exit 0）。

命令：

```
uv run python aixcoding/tools/check_docs.py --closure
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：`--closure` 报 6 个 error、`gen_customizations --strict` 报 5 个 error，全部为 `design.md` 与新 ADR
`standards/adr/stream-stall-timeout--schema-default-630.md` 处于草案（待责任人重新签认）及其引用命中
草案、marker 暂无已签登记；**预期在责任人签认两文档后消除**，届时重跑并补录结果。

签认后复跑（2026-12-25，责任人签认 `design.md` 与 ADR 后）：

```
uv run python aixcoding/tools/check_docs.py
uv run python aixcoding/tools/check_docs.py --closure
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：`check_docs: OK`；`--closure` → `check_docs: OK`（exit 0）；`gen_customizations` →
`check OK — 168 registration row(s) / 255 marker(s) across 30 design(s), 31 retired id(s), 0 warning(s)`。


第三轮同行评审（Request Changes，快照 41bcb1c0）S2 文档更正后复跑（2026-12-25，纯文档改动，未改代码与测试）：

```
uv run python aixcoding/tools/check_docs.py --closure
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：`check_docs: OK`（扫描 42 ADR / 66 design / 65 self-review，exit 0）；gen_customizations →
`check OK — 168 registration row(s) / 255 marker(s) across 30 design(s), 31 retired id(s), 0 warning(s)`。
设计/ADR 仅修正波及面对比与签认说明，R2 清单未变；S1 按责任人裁决不修，未改上游文件；B1 待独立 AI 自审后补录。

第三轮同行评审 F3 修复后复跑（2026-12-25，纯文档：requirements/requirements 开放问题三种情况表述、self-review F3 处置、plan 勾选）：

```
uv run python aixcoding/tools/check_docs.py --closure
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：`check_docs: OK`（42 ADR / 66 design / 65 self-review，exit 0）；gen_customizations →
`check OK — 168 registration row(s) / 255 marker(s) across 30 design(s), 31 retired id(s), 0 warning(s)`。
未改代码与测试，R2 清单不变。

第三轮同行评审文档复核（2026-12-25，纯文档：design.md 波及面对比与 ADR 630 已知波及面「4 处看门狗」订正为 4 处接线
= clients.py 的 read + 3 个看门狗构造点，design 修订记录追加；未改代码、测试与 R2 清单）：

```
uv run python aixcoding/tools/check_docs.py --closure
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：`check_docs: OK`（42 ADR / 66 design / 65 self-review，exit 0）；gen_customizations →
`check OK — 168 registration row(s) / 255 marker(s) across 30 design(s), 31 retired id(s), 0 warning(s)`。
