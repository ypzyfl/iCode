# 验证记录：ACP 会话复制暴露与桌面端对接说明（acp-session-fork）

> 活文档（只追加不删旧，R7 落盘证据）。仅记录本地实际执行的命令与真实输出摘要。

## 2026-12-29 本地全套门禁验证（`.worktrees/feat-acp-session-fork` @ `feat/acp-session-fork`）

> 说明：本机 `uv` 托管环境安装为 Python 3.14.8/3.14.9，工作区 `.python-version` 为 `3.14.10`，故本地命令复用主仓库 `.venv` 解释器并通过 `PYTHONPATH=src` 指向本工作树源码；同时因 0.35.2 `.venv` 的 `pytest-asyncio` 配置差异附加 `-o asyncio_default_fixture_loop_scope=function`。

### 1. 定制 ACP 测试 + 上游能力钉死测试 + 分层架构守卫

命令：
```bash
PYTHONPATH=src /Users/dada/Projects/iCode/.venv/bin/pytest \
  -o asyncio_default_fixture_loop_scope=function \
  aixcoding/tests/acp/ tests/app/acp/test_server_capabilities.py tests/architecture/test_layering.py -q
```

结果摘要：
```text
259 passed in 6.71s
```
（包含 `aixcoding/tests/acp/test_session_fork.py` 全部 10 条用例、`aixcoding/tests/acp/` 其余定制 ACP 用例、`tests/app/acp/test_server_capabilities.py` 全部用例及 `tests/architecture/test_layering.py` 全部架构守卫用例。）

### 2. 上游 ACP 测试集回归

命令：
```bash
PYTHONPATH=src /Users/dada/Projects/iCode/.venv/bin/pytest \
  -o asyncio_default_fixture_loop_scope=function \
  tests/app/acp/ -q
```

结果摘要：
```text
3 failed, 1028 passed in 9.87s
```
3 条失败均为本机 0.35.2 `.venv` 环境差异，与本次改动无关：
- `test_chrys_in_chrys.py::test_chrys_acp_sub_agent_bridges_card_permission_question_result_and_usage_once`：`@pytest.mark.integration` 用例，查找 `.venv/bin/aixcoding-cli` 未安装。
- `test_workspace_targets.py` 2 条中文 `"未指定"` 断言：本工作树未在 0.35.2 `.venv` 中重新编译 0.41.0 `.mo` 翻译目录。

### 3. Ruff Lint 与 Format 检查

命令：
```bash
/Users/dada/Projects/iCode/.venv/bin/ruff check --no-fix \
  src/chrys/app/acp/server.py src/chrys/app/aixcoding/acp/session_fork.py aixcoding/tests/acp/test_session_fork.py
/Users/dada/Projects/iCode/.venv/bin/ruff format --check \
  src/chrys/app/acp/server.py src/chrys/app/aixcoding/acp/session_fork.py aixcoding/tests/acp/test_session_fork.py
```

结果摘要：
```text
All checks passed!
3 files already formatted
```

### 4. `ty` 三平台类型检查（linux / darwin / win32）

命令：
```bash
for p in linux darwin win32; do
  /Users/dada/Projects/iCode/.venv/bin/ty check --error-on-warning --python-platform "$p" \
    src/chrys/app/aixcoding/acp/session_fork.py src/chrys/app/acp/server.py
done
```

结果摘要：
```text
All checks passed!
All checks passed!
All checks passed!
```

### 5. 文档治理与定制点严格对账

命令：
```bash
/Users/dada/Projects/iCode/.venv/bin/python aixcoding/tools/check_docs.py
/Users/dada/Projects/iCode/.venv/bin/python aixcoding/tools/gen_customizations.py --strict
```

结果摘要：
```text
check_docs: scanned 52 ADR(s), 75 design(s), 73 self-review(s) under aixcoding/docs
check_docs: OK
gen_customizations: check OK — 231 registration row(s) / 327 marker(s) across 38 design(s), 31 retired id(s), 0 warning(s)
```

## 2026-12-29 双 AI 自审修复后复测（第 2 轮收口）

命令：
```bash
PYTHONPATH=src /Users/dada/Projects/iCode/.venv/bin/pytest \
  -o asyncio_default_fixture_loop_scope=function \
  aixcoding/tests/acp/ tests/app/acp/test_server_capabilities.py tests/architecture/test_layering.py -q
/Users/dada/Projects/iCode/.venv/bin/ruff check --no-fix \
  src/chrys/app/acp/server.py src/chrys/app/aixcoding/acp/session_fork.py aixcoding/tests/acp/test_session_fork.py
/Users/dada/Projects/iCode/.venv/bin/ruff format --check \
  src/chrys/app/acp/server.py src/chrys/app/aixcoding/acp/session_fork.py aixcoding/tests/acp/test_session_fork.py
for p in linux darwin win32; do
  /Users/dada/Projects/iCode/.venv/bin/ty check --error-on-warning --python-platform "$p" \
    src/chrys/app/aixcoding/acp/session_fork.py src/chrys/app/acp/server.py
done
/Users/dada/Projects/iCode/.venv/bin/python aixcoding/tools/check_docs.py
/Users/dada/Projects/iCode/.venv/bin/python aixcoding/tools/gen_customizations.py --strict
```

结果摘要：
```text
265 passed in 8.99s
All checks passed!
3 files already formatted
All checks passed!
All checks passed!
All checks passed!
check_docs: scanned 52 ADR(s), 75 design(s), 74 self-review(s) under aixcoding/docs
check_docs: OK
gen_customizations: check OK — 231 registration row(s) / 327 marker(s) across 38 design(s), 31 retired id(s), 0 warning(s)
```

## 2026-12-30 PR #206 Peer Review（review-6553835515）修复后复测

处置项：blocker-1（改用 `manager._mutating_session`）、blocker-2（`desktop-integration-guide.md §2.4` 补充 `_reuse_active_session` 复用限制）、F1/F6（复用 `_resolve_active_session` 与 `_resolve_session_meta` 对齐上游 12 字符短 ID 语义且零额外 workflow 列表扫描）、F2（修正 `design.md` 预约栅栏措辞）、F3（检查 `record_fork` 返回值并记 detail 日志）、F4（`test-plan.md` 措辞与测试形态对齐）。

命令与结果摘要：
```text
pytest aixcoding/tests/acp/ tests/app/acp/test_server_capabilities.py tests/architecture/test_layering.py -q
  → 265 passed in 9.63s
ruff check --no-fix & ruff format --check
  → All checks passed! / 3 files already formatted
ty check --error-on-warning (linux / darwin / win32)
  → All checks passed! (x3)
check_docs.py --closure
  → check_docs: OK
gen_customizations.py --strict
  → check OK — 231 registration row(s) / 327 marker(s) across 38 design(s), 31 retired id(s), 0 warning(s)
```
