# ADR-headless-mode-ban--startup-command-gate-r4：沙箱前接线改为通用预检钩子

- 责任人：施利利
- 状态：已确认
- 确认日期：2026-12-29
- 确认意见：同意（含 ruff 格式化补充的空行）

> 本文为决策时点快照；现行规则以 `DEVELOPMENT.md`（R1/R2/R4/R9/R10/R13）与 `DIRECTORY.md` §3 为准。
>
> 本文取代 `ADR-headless-mode-ban--startup-command-gate-r3`（2026-12-29 签认）。**变更点**：
>
> 1. `src/chrys/app/cli/app.py::main()` 里位于 `_enable_sandbox()` 之前的接线由按功能命名的「无头命令守卫」改为通用预检钩子 `aixcoding_preflight(sys.argv[1:])`：它按序调用定制包内的 `_PREFLIGHT_HANDLERS`，无头命令守卫注册为当前唯一处理器；
> 2. 上游 marker 与定制点登记 ID 改为通用语义：`AIxCoding customizations: generic pre-sandbox startup hook`、`headless-mode-ban:pre-sandbox-preflight`；
> 3. 后续新增「必须在沙箱启动前生效」的检查，只需向 `_PREFLIGHT_HANDLERS` 追加处理器，不再改上游文件、不再为每个策略单独签 R2。
>
> 未变更：拒绝行为（固定短句 `无头模式已禁用。`、退出码 2）、禁用命令集合与匹配规则（含 `workflow -- run`、前置沙箱开关剥离）、`aixcoding_startup()` 内的兜底守卫与 `_TASKS` 顺序、`tests/app/cli/test_app.py` 与 `scripts/check_wheel.py` 的既有适配、不修改上游 parser/帮助文案、不新增 Ruff 豁免。

## 背景

r3 把命令守卫前移到 `_enable_sandbox()` 之前，解决了沙箱初始化失败抢在守卫之前退出（`SystemExit(78)`）与开关前置漏拦的问题。但该接线在 `app.py` 中以本批次功能命名（marker `AIxCoding headless-mode-ban: ...`，登记 ID `headless-mode-ban:app-early-guard`），存在两个问题：

- 上游文件知道了具体业务概念「无头模式」，下一个要在沙箱前生效的策略得再改一次 `app.py`、再走一次 R2 签认，冲突面随策略数线性增长；
- 与 C004 `aixcoding_startup()` 的聚合入口设计不一致。C004 的设计初衷就是「启动任务追加到定制包，不触碰上游」，沙箱前的检查理应照同样的方式组织。

## 决策

- 在定制包 `src/chrys/app/aixcoding/startup/__init__.py` 新增通用预检入口：

  ```python
  _PREFLIGHT_HANDLERS: tuple[Callable[[Sequence[str]], None], ...] = (enforce_command_guard,)


  def aixcoding_preflight(argv: Sequence[str]) -> None:
      for handler in _PREFLIGHT_HANDLERS:
          handler(argv)
  ```

- `src/chrys/app/cli/app.py::main()` 在 `argv = _enable_sandbox(sys.argv[1:])` 之前导入并调用 `aixcoding_preflight(sys.argv[1:])`（+4 行含 1 行 marker，仍为 R2 的唯一上游产品接线）；marker 与登记 ID 改为通用语义。
- 处理器约定：接收 `sys.argv[1:]`；必须是纯检查——不启动线程、不写文件、不修改环境变量（沙箱仍需 confine 一个干净的进程）；拒绝时抛出 `SystemExit`；意外异常不吞，直接向上传播，避免静默放行。
- `aixcoding_startup()` 内保留 `enforce_command_guard(sys.argv[1:])` 兜底；`_TASKS` 顺序不变；`command_guard.py` 的匹配规则不变。
- 新增定制测试 `aixcoding/tests/headless_mode/test_preflight_hook.py`：处理器按序执行、传入同一 `argv`、`SystemExit` 终止后续处理器、意外异常不吞、`main()` 中预检先于 `_enable_sandbox()` 调用。

## 理由

- **为什么通用钩子而不是继续按功能命名**：上游接触面由「每策略一处」变为「恒定一处」；上游代码只表达「启动前预检」这一通用概念，不承载业务口径。
- **为什么不能只留一个钩子点**：沙箱要求 confine 在线程产生之前，而 `_TASKS`（环境变量注入、日志文件 sink、网关观察者）必须留在 `_enable_sandbox()` 之后（Linux 上 `thread_count() > 1` 直接失败，`freeze_process_env()` 之后不能改进程环境）。因此保留两个通用缝口：沙箱前的 `aixcoding_preflight`（纯检查）与沙箱后的 C004 `aixcoding_startup`（任务）。
- **为什么不把 `_enable_sandbox()` 挪进定制钩子编排**：那等于把上游沙箱的启动位置交给 fork 控制，上游升级冲突面与语义依赖都更大。

## 后果

- 被禁命令行为与 r3 一致：沙箱启动、参数解析、启动任务之前拒绝，stderr `无头模式已禁用。`，退出码 2。
- `app.py` 的上游接线不再出现 `headless-mode-ban` 字样；定制点 ID 为 `headless-mode-ban:pre-sandbox-preflight`。
- 未来沙箱前策略的处理器只加在定制包内；但处理器若引入线程/文件/环境副作用，会破坏沙箱不变量，须在评审与测试中把关。
- 旧 ADR `ADR-headless-mode-ban--startup-command-gate-r3` 自本文签认起被取代，其正文保持签认时的原样。
