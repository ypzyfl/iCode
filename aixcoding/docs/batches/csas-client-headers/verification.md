# 验证记录：CSAS 客户端请求头统一注入

> 活文档（不签认）。交付证据（R7）：实际执行的命令与输出摘要。每次验证追加一节，**不删旧记录**；真实性由双 AI 自审与评审抽查保障。

## 2026-12-11 摘取一致性核对

命令：

```
git diff --exit-code feat/llm-csas-client-headers llm-status-code -- src/chrys/service/aixcoding/llm_call_interception/ aixcoding/tests/llm_call_interception/test_client_headers.py
```

结果：退出码 0，无差异——分支上的请求头三文件与源分支 `llm-status-code` 最终态逐字节一致，摘取无遗漏；源分支其余改动（gateway_status、observer、TUI、队列、skills 等）未进入本分支（`git diff --stat main_aixcoding_cli feat/llm-csas-client-headers` 仅 3 文件、279 行新增）。

## 2026-12-11 测试零豁免改造与门禁（第一轮）

命令与结果（均实际执行）：

1. `uv run pytest aixcoding/tests/llm_call_interception/test_client_headers.py -p no:cacheprovider` → **19 passed**（改造后用例数 19，零 skip；原 15 项收集中 4 个 skipif 豁免全部消除）
2. `grep -c "skipif|pytest.mark.skip|xfail" aixcoding/tests/llm_call_interception/test_client_headers.py` → **0**
3. `uv run ruff check aixcoding/tests/llm_call_interception/test_client_headers.py src/chrys/service/aixcoding/llm_call_interception/client_headers.py src/chrys/service/aixcoding/llm_call_interception/hooks.py` → **All checks passed!**
4. `uv run ruff format --check`（同上测试文件） → 首轮 1 file would be reformatted，执行 `uv run ruff format` 后复检 **already formatted**，复跑测试仍 **19 passed**
5. `uv run ty check --error-on-warning --python-platform {linux,darwin,win32} src/chrys` → 三平台均 **All checks passed!**
6. `uv run python aixcoding/tools/check_docs.py` → **check_docs: OK**（37 ADR / 60 design / 59 self-review；本批草案状态在本地检查下合规，closure 待签认后复核）
7. `uv run python aixcoding/tools/gen_customizations.py --strict` → 72 个 ERROR **全部**位于并行任务遗留的未跟踪目录（`.workbuddy/`、`.codebuddy/`，其中 `popen-gw7` 等为 pytester 夹具内假 marker）；过滤后对全部被跟踪内容 **0 错误**。CI 在干净检出的树上运行，不会看到这些未跟踪目录。
8. A5 承接核验：`aixcoding/tests/llm_call_interception/test_installer.py::test_disabled_hooks_stay_empty_under_a_live_policy` 真上游工厂行为锚定存在，覆盖 `enable_hooks=False` 不挂钩子路径。

待补：`verify.py --smart`（统一入口：上游 Smart Test + 完整定制套件）运行结果；closure 检查待责任人签认 design/ADR/self-review 后复核。

## 2026-12-11 双 AI 独立评审（第 1 轮）与 F1/F2/F4 修复

独立评审 AI：GLM-5.3（ZCode 子智能体，会话隔离、全新上下文、只读约束）按 SELF-REVIEW-HOWTO 三阶段模板执行；结论 **零 blocker**，2 suggestion / 2 nit / 1 流程建议。处置：

- **F1（已修复）**：`current_channel()` 原仅抑制 `ImportError`，真实 telemetry 模块形状漂移时异常逃逸、被 `stamp_client_headers` 兜底吞掉 → 四个头全丢，与契约"仅渠道头降级"不符。修复：`suppress(Exception)` 收敛异常面（client_headers.py），新增 `test_drifted_telemetry_shape_falls_back_to_cli`（`_ShapeDrift` 假模块面）。设计取舍：漂移时直接退 `cli`、不嵌套 detect 重试（避免层级回退链的过度工程）。
- **F2（已修复）**：closed 用例参数 `("cli", True, "cli")` 无法锚定关闭分支（两条实现路径同值）→ 改 `("desktop", True, "cli")`，实现若丢失 closed 检查将返回 "desktop" 而变红。
- **F4（已修复，随 F1）**：design 契约行 / ADR 决策表 / requirements 开放问题 / design 合入顺序风险 / test-plan 矩阵同步为精确语义（三处有意分叉口径：零豁免改造 + 异常面收敛）。
- **F3（未修，责任人裁决项）**：telemetry 缺席树上每请求一次失败 import 走查，微秒级、不构成行为问题；负缓存引入进程态与测试次序耦合，收益不抵复杂度。
- **F5（升级责任人裁决）**：评审 AI 与开发 AI 同工具同模型（GLM-5.3/ZCode，异会话实例）；CreateSession 异源模型通道受信任范围限制未走通。建议责任人以异源模型抽查 F1/F2 修复，或豁免本轮独立性口径。

修复后证据：`uv run pytest aixcoding/tests/llm_call_interception/test_client_headers.py -p no:cacheprovider` → **20 passed**（新增漂移用例）；`uv run ruff check`（测试 + client_headers.py）→ All checks passed；`uv run ruff format --check` → already formatted。

## 2026-12-11 verify.py --smart 与全量失败甄别（环境噪音归属）

`uv run python aixcoding/tools/verify.py --smart`（注意：管道尾 `tail` 的退出码 0 不可信，实读 Summary 块）：上游 11863 passed / 25 failed / 374 skipped；定制套件 1506 passed / 39 failed / 58 skipped；architecture 因失败中止未跑（另行补跑，见下节）。

**上游 25 失败**（5 个用例，全部与本批 diff 无交集——本批只新增请求头盖章与测试）：

- `test_search_paths`（21 参数化）、`test_search_explicit_paths`、`test_store::test_long_activation_ids…`、`test_fork_session`：机制 = 本机 Windows 长路径支持关闭，刻意构造深目录树的夹具在 `os.mkdir` 处 `WinError 206`。对照实验：换短基址 `--basetemp=C:/ztmp/pt` 后**同样失败、同样报错**——排除"tmp 基址过长"假说，坐实为机器长路径配置缺失（CI 与其他机器不受影响）。
- `test_shell_background::test_a_command_that_went_quiet…`：负载敏感（1 秒空闲检测/50 秒上限），verify 运行与评审 AI 启动并发所致；空闲机器单独复跑 **1 passed in 1.92s**。

**定制 39 失败**（两次独立全量运行结果逐字一致：39 failed / 1507 passed / 58 skipped，确定性非竞争），按文件分布与根因（逐一实跑取证）：

| 文件 | 数 | 根因（实跑取证） |
|---|---|---|
| `internal_installer/test_install_internal_mirror_scripts.py` | 21 | 本机未安装 `pwsh`（断言 "pwsh is required for the Windows installer contract"） |
| `packaging/test_macos_pkg.py` | 12 | `os.symlink` 需 Windows 特权（`WinError 1314` 客户端没有所需的特权） |
| `telemetry/test_binary_cd.py` | 6 | Git Bash 布局与测试期望不符（期望 `D:\Git\Git\ucrt64\bin\bash.exe` 不存在） |

三组均属机器环境（工具缺失/系统特权/路径布局），与本批改动零交集；`llm_call_interception` 相关用例全绿（本批文件 20/20）。58 skipped 为其他批次的既有条件跳过，非本批新增（本批文件零 skip 标记）。

**结论**：verify.py --smart 的全部 64 个失败均为环境噪音，本批相关范围零失败。

## 2026-12-11 架构守卫套件（verify.py 中止部分补跑）与增量复审

1. `uv run pytest tests/architecture -m "not integration and not gc_calibration" -q --tb=line -rf -p no:cacheprovider` → **1336 passed / 7 failed / 3 skipped**。7 个失败全部为同一测试的 7 组参数：`test_hygiene_test_source_rules.py::test_screen_wait_guard_rejects_a_type_only_wait`——守卫的错误消息在 Windows 上用反斜杠路径分隔符（`tests\test_bad.py:5`），与断言的 POSIX 正则（`tests/test_bad\.py:\d+`）不匹配，属平台性测试问题（该套件在 CI 仅 Linux 运行，`@CI_LINUX_ONLY` 口径）；本分支未触碰 `tests/architecture/`，与本批零交集。
2. 增量复审（第 2 轮，独立评审 AI 复用第 1 轮上下文只审增量）：`pytest` 单测文件 **20 passed**、ruff 双绿、check_docs OK；**F1/F2/F4 判定闭环**（含"漂移直接退 cli、不嵌套 detect"取舍的接受论证与新测试锚定性验证）；F3/F5 同意维持未修/待裁决；新发现 NF1/NF2（test-plan 文档失真 nit：矩阵用例名与实际不符、降级清单缺漂移条目）→ 已修复（用例名改为 `test_unusable_prompt_channels_fall_back_to_cli` 实名、语义改为"非法类型直接 cli 不咨询 detect"，降级清单补漂移条目）。
3. `uv run python aixcoding/tools/check_docs.py`（NF 修复后复跑）→ **OK**。

## 2026-12-11 签认核验与提交前门禁复跑（CI govern 作业同款命令）

签认核验（实读文件头部）：`design.md`、`ADR-csas-client-headers--wire-header-contract.md`、`self-review.md` 均为「责任人：李海潮 / 状态：已确认 / 确认日期：2026-12-11 / 确认意见：无特殊意见」。

| # | 命令 | 结果 |
|---|---|---|
| 1 | `uv run python aixcoding/tools/check_docs.py --closure` | **OK**（exit 0）——本批无草案，六件齐备，ADR 引用全部指向已确认目标 |
| 2 | `uv run ruff check aixcoding/ $CUSTOM_SRC` | All checks passed |
| 3 | `uv run ruff format --check aixcoding/ $CUSTOM_SRC` | 636 files already formatted |
| 4 | `uv run ty check --error-on-warning --python-platform {linux,darwin,win32} $CUSTOM_SRC` | 三平台均 All checks passed（F1 修复后重跑） |
| 5 | `uv run python -m compileall -q $CUSTOM_SRC` | exit 0 |
| 6 | `uv run python aixcoding/tools/check_import_boundaries.py` | OK（scanned 1382 files） |
| 7 | `uv run pytest aixcoding/tests/tools/{test_check_docs,test_ci_impact,test_gen_customizations,test_parallel_batch_conflicts}.py aixcoding/tests/llm_call_interception -q -rf -p no:cacheprovider` | **323 passed**（exit 0；含本批 20 用例） |
| 8 | `uv run python aixcoding/tools/gen_customizations.py --strict` | 本地 exit 1：72 个 ERROR 全部位于未跟踪的 `.workbuddy/`、`.codebuddy/`，之外 **0** |
| 9 | `uv run python aixcoding/tools/check_r2_diff.py --base 1fe4b1cd` | 本地 exit 1：标记 757 个路径 = `.workbuddy/` 752 + `.codebuddy/` 4 + `NUL` 1，三者之外 **0**；本批路径未被提及 |
| 10 | `uv run python aixcoding/tools/check_r3_markers.py --base 1fe4b1cd` | 本地 exit 1：标记 713 个路径 = 708 + 4 + 1，三者之外 **0**；本批路径未被提及 |

`CUSTOM_SRC` = `find src/chrys -mindepth 2 -maxdepth 2 -type d -name aixcoding`（app / kernel / orchestration / service 四个 aixcoding 包），与 `.github/workflows/aixcoding-tests.yml` govern 作业一致。

第 8–10 项会扫描工作区未跟踪文件，本地红全部来自并行任务的未跟踪遗留物；CI 为干净检出，不存在这些路径。第 9–10 项的 base 取本地 `origin/main_iCode` 与 HEAD 的 merge-base（本轮未 fetch；远端镜像若已前进，CI 上的 base 会不同）。第 8–10 项的路径分布由 awk 按顶层目录分组统计——本机 grep 为 ugrep，`[/\\]` 分组写法不可用，早先两次基于它的过滤计数无效、已弃用。

未执行：真机 raw HTTP 日志验证（见 test-plan「手工验证步骤」）。

## 2026-12-11 peer review（PR #177）建议 1–3 处置与变异复验

peer review（评审 AI：GLM-5.4 / CodeBuddy，与开发、自审 AI 不同模型）结论 Approve、零 blocker，其变异测试报告 4 个存活变异体。处置全部是测试改动，产品代码与已签认文档未动。

**处置**：

- 建议 1：原 `test_unusable_prompt_channels_fall_back_to_cli` 的 detect 桩恒返回 `cli`，与末位兜底同值，"咨询了检测"与"探测失败"不可区分。拆为两条：`test_absent_or_closed_prompt_takes_the_detected_channel`（detect 桩返回 `plugin`，已关闭、缺省两组均预期 `plugin`）与 `test_off_allowlist_channel_types_fall_back_to_cli`（prompt 类型非法且 detect 会答 `plugin` 时仍回退 `cli`；detect 返回非法类型同样回退 `cli`）。
- 建议 2：映射参数行补 `("linux", "aarch64", "Linux", "arm64")`；新增 `test_platform_names_are_lowercased_before_mapping`（3 组，经 `client_headers.stdlib_platform` 缝隙驱动真实 `_platform_info()`）。评审原文只提议补 aarch64 行，但 `.lower()` 位于被参数行整体替换的 `_platform_info()` 内，参数行够不到（M17），故另立一条。
- 建议 3：新增 `test_stamp_failure_leaves_a_trace_in_the_detail_log`（处理器挂在模块自己的 logger 上，断言恰有一条 DEBUG 记录、名称 `aixcoding.detail.llm_call_interception`、带 `RuntimeError` 异常信息）。

**变异复验**。方法：仓库外的临时 pytest 插件在进程内替换 `client_headers` 的属性，仓库文件不动；命令形如 `MUTANT=M4 uv run pytest aixcoding/tests/llm_call_interception/test_client_headers.py -p mutant_plugin -n 0 -p no:cacheprovider`。

| 变异体 | 改动 | 处置前（20 用例） | 处置后（26 用例） | 被谁杀 |
|---|---|---|---|---|
| M4 | 删掉 `detect_channel()` 回退 | 20 passed（存活） | 2 failed | `test_absent_or_closed_prompt_takes_the_detected_channel`（两组） |
| M8 | 删掉 `aarch64→arm64` | 20 passed（存活） | 1 failed | `test_client_header_values_map_platform[linux-aarch64-Linux-arm64]` |
| M17 | 去掉 `.lower()` | 20 passed（存活） | 3 failed | `test_platform_names_are_lowercased_before_mapping`（三组） |
| M10 | 删掉失败日志调用 | 20 passed（存活） | 1 failed | `test_stamp_failure_leaves_a_trace_in_the_detail_log` |

处置前的"存活"是本机独立复现的结果，与 peer review 报告一致。

**过程中发现并修复的问题**：日志断言的第一版直接给 `logger.level` 赋值，整文件运行失败、单独运行通过。原因是 `logging.Logger.isEnabledFor` 按级别缓存结果（3.14.10 的 `logging/__init__.py:1782`），只有 `setLevel` 会清缓存（同文件 `:1501`）；前一条测试在继承级别下调过 `logger.debug`，已经缓存了"DEBUG 不启用"。改为 `setLevel` 并在 `finally` 恢复后，串行、`-n 4` 三次、`-n 8`、单独运行均为 26 passed；紧邻前序用例的组合（`-k "leaves_a_trace or does_not_break"`）2 passed。

**门禁**（处置后）：

1. `uv run pytest aixcoding/tests/llm_call_interception/test_client_headers.py` → **26 passed**（零 skip）
2. `uv run pytest aixcoding/tests/llm_call_interception` → **174 passed**
3. `uv run pytest aixcoding/tests/tools/{test_check_docs,test_ci_impact,test_gen_customizations,test_parallel_batch_conflicts}.py aixcoding/tests/llm_call_interception` → **329 passed**
4. `uv run ruff check aixcoding/ $CUSTOM_SRC` → All checks passed；`uv run ruff format --check aixcoding/ $CUSTOM_SRC` → 636 files already formatted
5. `uv run python aixcoding/tools/check_docs.py --closure` → OK

未重跑：ty、compileall、import 边界、定制清单对账。本轮没有改产品代码和已签认 design，沿用上一节的结果。

**未处置，需责任人**：建议 4（`plugin` / `web` 当前无生产者，allowlist 是网关契约还是预留）；F5（在 PR 留一行结论）。**评审未覆盖、仍待处理**（作者侧复核提出）：排队取消侧路请求不经工厂、不带四头，待与网关确认；"启动注册 → 工厂 → 传输层"这段生产组合经探针实测成立，但没有自动化测试钉住。
