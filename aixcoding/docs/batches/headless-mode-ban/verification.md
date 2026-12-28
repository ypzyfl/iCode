# 验证记录：禁止无头执行命令（headless-mode-ban）

> 活文档（不签认）。交付证据（R7）：实际执行的命令与输出摘要；真实性由双 AI 自审与评审抽查保障。

## 2026-12-28 门禁与自动化测试

命令：

```
uv run ruff check src/chrys/app/aixcoding/startup/command_guard.py aixcoding/tests/headless_mode/test_command_guard.py
uv run ruff format --check src/chrys/app/aixcoding/startup/command_guard.py aixcoding/tests/headless_mode/test_command_guard.py
```

结果：`All checks passed!` / `2 files already formatted`（exit 0）。

命令：

```
uv run pytest tests/app/cli/test_app.py aixcoding/tests/headless_mode -q -p no:cacheprovider
```

结果：`95 passed in 11.61s`。

命令：

```
uv run python aixcoding/tools/check_docs.py
uv run python aixcoding/tools/check_docs.py --closure
uv run python aixcoding/tools/gen_customizations.py --strict
```

结果：`check_docs: scanned 44 ADR(s), 69 design(s), 68 self-review(s) under aixcoding/docs` / `check_docs: OK`；closure `check_docs: OK`；`gen_customizations: check OK — 176 registration row(s) / 263 marker(s) across 32 design(s), 31 retired id(s), 0 warning(s)`。

命令：

```
uv run ty check --error-on-warning --python-platform linux src/chrys
uv run ty check --error-on-warning --python-platform darwin src/chrys
uv run ty check --error-on-warning --python-platform win32 src/chrys
```

结果：三平台均 `All checks passed!`（exit 0）。

## 2026-12-28 手工与子进程验收

在项目根目录用 `.venv/bin/aixcoding-cli` 逐条执行。

A 组（禁用命令）：

```
run hello
workflow run no-such-workflow-xyz
workflows run no-such-workflow-xyz
rsi eval
rsi optimize
```

结果：5 条全部 `exit=2`，stderr 首行 `无头模式已禁用：不支持通过命令行无头执行（<命令名>）。请运行 aixcoding-cli 使用交互界面。`

B 组（保留命令）：

```
workflow list --json
workflow
workflow validate src/chrys/service/workflows/builtins/demo-workflow.py
rsi start --help
rsi list --json
rsi dataset validate --help
agent list
--help
--version
```

结果：全部 `exit=0`；依次输出 workflow 列表 JSON（demo-workflow）、表格、`PASS demo-workflow (file) · 23 nodes · 27 edges`、rsi start 帮助、`[]`、dataset validate 帮助、agent 表（Code 等）、顶层 usage、`0.38.0`；仅既有设置键 warning。

C 组（ACP 与 serve）：

```
.venv/bin/aixcoding-cli serve --help
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":1,"clientCapabilities":{},"clientInfo":{"name":"test","version":"0"}}}' | perl -e 'alarm 15; exec @ARGV' .venv/bin/aixcoding-cli acp --agent Code --approval manual
```

结果：`serve --help` `exit=0`（usage 正常）；ACP 无 TTY 管道握手输出 `PASS ACP initialize`（initialize 响应含 `protocolVersion` 与 `agentCapabilities`）。未执行项：`serve` 浏览器端到端（需人工交互）；无终端 TUI 已确认不改造，未作观察。
