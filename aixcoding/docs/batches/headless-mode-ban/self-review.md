# 自评审记录：禁止无头执行命令（headless-mode-ban）

<!--
签认规则（R10 · 记录档）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认一次后，后续追加评审记录不触发重签。
双 AI 规则：评审 AI 必须与主力开发 AI 不同（不同工具或不同模型），如实记录标识。
完整操作见 SELF-REVIEW-HOWTO.md。
-->

- 责任人：施利利
- 状态：已确认
- 确认日期：2026-12-28
- 确认意见：
- 开发 AI：DeepSeek-V4.1-Flash
- 评审 AI：GLM-5.4

## 2026-12-28 评审结论：通过

- 结论：可以合并，没有阻断性问题。本改动在 CLI 分发之前拦截 4 个无头执行入口（`run`、`workflow run`、`rsi eval`、`rsi optimize`），实现与已签认的设计一致，上游产品代码零改动。
- 方案与实现评估：
  - 改动范围：新增 `src/chrys/app/aixcoding/startup/command_guard.py`（纯字符串匹配，命中后写 stderr 并 `SystemExit(2)`）；`src/chrys/app/aixcoding/startup/__init__.py:42` 在 `_TASKS` 循环之前调用守卫（不在吞错的 `except Exception` 路径内）；`tests/app/cli/test_app.py` 的 `run` 分发用例改为断言被拒并带 marker；新增 `aixcoding/tests/headless_mode/` 两个测试文件与批次文档/ADR。
  - 入口与绕过核对：`pyproject.toml` 仅注册 `aixcoding-cli` 指向 `chrys.app.cli.app:main`，`pyapp_main` 也经过 `main()`；除设计已声明的直接 import 外无其它绕过入口；`src/` 与 `aixcoding/` 内无程序调用被禁命令（仅注释与文档示例）。
  - 评审已验证：分发口径与守卫匹配规则一致（`src/chrys/app/cli/app.py:184-244`，`_PLURAL_ALIASES` 中与被禁命令相关的只有 `workflows`）；真实入口输出中文提示并以 2 退出；`tests/app/cli/test_app.py` 与 `aixcoding/tests/headless_mode` 共 95 通过；`ruff check` / `ruff format --check`、`ty check` 三平台、`check_docs.py` / `--closure`、`gen_customizations.py --strict` 通过；`verify.py --smart`：upstream tests 419 + architecture 393 通过，custom 1956 passed / 6 failed（`test_binary_cd` 本机无 `sha256sum` 的既有环境问题）/ 49 skipped。
  - 评审意见落实：模块 docstring 已说明命令守卫在逐任务容器之外、命中时以退出码 2 终止进程；设计图函数名已为 `enforce_command_guard`；提示文案仅输出 `无头模式已禁用。`；`test-plan.md` 覆盖矩阵引用真实用例名；`plan.md` 状态与 `requirements.md` 验收复选框已同步；ADR 已由责任人签认（2026-12-28）。
- 未修项（次要问题，责任人拍板不修）：
  - `tests/app/cli/test_app.py` 的 `test_chrys_run_dispatches_to_run_subcommand` 现断言“被拒绝”，测试名与断言相反｜不修理由：设计为控制冲突面保留原名，评审认为可以接受。
- 已知取舍（与确认范围一致，不要求修改）：
  - `chrys run --help`、`rsi eval --help` 也会被拒；顶层 `--help` 仍列出这些命令；`workflow --help` 仍显示 “run one headlessly”，`demo-workflow.py` 说明里仍有 `icode workflow run` 示例（不改上游文案）。
  - 直接 import 子命令模块调用 `main()` 不经过守卫。
  - `rsi start` 会用 mock provider 无头跑任务，`serve` 和 `acp` 也保留，这些是产品口径而非安全边界。

## 2026-12-29 评审结论：通过（方案 A 与 `workflow -- run` 漏口修补）

- 评审 AI：按责任人提供的评审意见记录；开发 AI：DeepSeek-V4.1-Flash（方案 A：守卫前移、沙箱开关剥离）、GLM-5.4（`workflow -- run` 漏口修补与文档同步）。
- 结论：可以合并，没有阻断性问题。上一轮的唯一 blocker（R2 与 ADR 决策未落盘）已解决；本轮新增的 `workflow -- run` 漏口修补，实现与测试都成立。
- 本轮改动范围（取代 2026-12-28 记录中「上游产品代码零改动」「守卫位于 `aixcoding_startup()` 内」两处描述）：
  - 守卫从 `aixcoding_startup()` 拆出，在 `src/chrys/app/cli/app.py::main()` 中位于 `_enable_sandbox()` 之前单独调用（+4 行含 1 行 marker，R2 批准并登记 `headless-mode-ban:app-early-guard`）；`aixcoding_startup()` 内保留兜底调用，`_TASKS` 顺序不变。
  - 守卫匹配前剥离前置沙箱开关，口径对齐 `startup.py::parse_flags`，不导入上游、不校验取值。
  - `workflow`/`workflows` 后紧跟 `-- run` 视同 `workflow run` 拒绝，与上游 `_enable_sandbox()` 去掉该 `--` 再分发的口径一致。
- 评审核对结果：
  - 签认：`design.md` 与 ADR r3 均已签认，r2 状态为被取代，`check_docs.py --closure` 由 3 个错误清零。
  - 测试：`test_command_guard.py`、`test_entry_guard.py` 新增 `workflow -- run`、前置开关与放行边界用例；行为锚定用例断言 `_enable_sandbox` 抛 `SystemExit(78)` 时守卫仍先拒绝且沙箱未被调用。
  - 评审复跑：`aixcoding/tests/headless_mode` 95 passed、`tests/app/cli/test_app.py` 47 passed，ruff 与三平台 `ty` 通过。
  - 真实 CLI：`workflow -- run x`、`--sandbox workflows -- run x`、`--sandbox run hi`、`--sandbox-on-unavailable=refuse --sandbox run hi` 均退出码 2 并输出禁用提示；`workflow -- validate nope.py` 进入 validate，`workflow list` 正常放行，与 `verification.md` 一致。
  - 门禁：`check_docs.py`、`gen_customizations.py --strict`（186 行 / 274 marker，0 warning）、`check_r2_diff.py` 通过；零新增第三方依赖或豁免。
- 评审提出的非阻塞项及处理：
  - `plan.md`、`verification.md` 中「+3 行」「签认待落盘」「ADR r3 草案待签认」的过时表述已更正。
  - `command_guard.py` 模块说明的签认日期已更新为 r3 签认日 2026-12-29。
  - 本记录即补充的方案 A 评审记录。
- 待办（需责任人处理）：`design.md` 与 ADR r3 在签认之后又补充了 `workflow -- run` 拦截规则，需再次确认；`requirements.md` 中两处「上游产品代码零改动」与方案 A 不一致，尚未修订。
