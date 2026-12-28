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
  - 评审意见落实：模块 docstring 已说明命令守卫在逐任务容器之外、命中时以退出码 2 终止进程；设计图函数名已为 `enforce_command_guard`；提示文案使用实际命令 `aixcoding-cli`，仅指引“运行 aixcoding-cli 使用交互界面”；`test-plan.md` 覆盖矩阵引用真实用例名；`plan.md` 状态与 `requirements.md` 验收复选框已同步；ADR 已由责任人签认（2026-12-28）。
- 未修项（次要问题，责任人拍板不修）：
  - `tests/app/cli/test_app.py` 的 `test_chrys_run_dispatches_to_run_subcommand` 现断言“被拒绝”，测试名与断言相反｜不修理由：设计为控制冲突面保留原名，评审认为可以接受。
- 已知取舍（与确认范围一致，不要求修改）：
  - `chrys run --help`、`rsi eval --help` 也会被拒；顶层 `--help` 仍列出这些命令；`workflow --help` 仍显示 “run one headlessly”，`demo-workflow.py` 说明里仍有 `icode workflow run` 示例（不改上游文案）。
  - 直接 import 子命令模块调用 `main()` 不经过守卫。
  - `rsi start` 会用 mock provider 无头跑任务，`serve` 和 `acp` 也保留，这些是产品口径而非安全边界。
