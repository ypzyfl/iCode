# 验证记录：OTel 埋点 CD 对齐主 CD 发布与 CI 资源能力

## 2026-12-30 本地定向测试与治理门禁验证

基线提交：`3a8ae85f`（分支 `main_aixcoding_cli_0.41.0`）。

### 执行命令与结果

1. **Ruff 静态检查与格式检查**：
   ```bash
   python -m ruff check --no-fix aixcoding/tests/telemetry/test_binary_cd.py aixcoding/tests/tools/test_cd_release_versions.py tests/architecture/test_workflow_action_pins.py
   python -m ruff format --check aixcoding/tests/telemetry/test_binary_cd.py aixcoding/tests/tools/test_cd_release_versions.py tests/architecture/test_workflow_action_pins.py
   ```
   结果：`All checks passed!`、`3 files already formatted`。

2. **定向 Pytest 套件**：
   ```bash
   PYTHONPATH="$PWD/src:$PWD" python -m pytest -o asyncio_default_fixture_loop_scope=function \
     aixcoding/tests/telemetry/ \
     aixcoding/tests/tools/test_cd_release_versions.py \
     tests/architecture/test_workflow_action_pins.py
   ```
   结果：**`88 passed in 2.01s`**（0 失败，覆盖埋点 CD 产物打包与 `BUILD_INFO.md`/`wheel` 收集、10 项平台选择与矩阵、`skip_ci` 显式条件、主 CD 与埋点 CD 共享 `use_large_macos: true`、以及供应链 action pin 与写权限白名单守卫）。

3. **定制点登记对账（strict）**：
   ```bash
   python aixcoding/tools/gen_customizations.py --strict
   ```
   结果：`gen_customizations: check OK — 219 registration row(s) / 312 marker(s) across 37 design(s), 31 retired id(s), 0 warning(s)`。

4. **R2 / R3 上游改动与标记门禁**：
   ```bash
   python aixcoding/tools/check_r2_diff.py --base 3a8ae85f
   python aixcoding/tools/check_r3_markers.py --base 3a8ae85f
   ```
   结果：`check_r2_diff: OK`（仅 `tests/architecture/test_workflow_action_pins.py` 1 个上游文件，+2/−0，已获签认 R2 批准）；`check_r3_markers: OK`（`upstream_changed=1 marker_checked=1`）。

5. **文档校验**：
   ```bash
   python aixcoding/tools/check_docs.py
   ```
   结果：`check_docs: OK`（待 `self-review.md` 签认后可执行 `check_docs.py --closure` 闭环校验）。

### 未覆盖项（需远端 Actions 实测）
- 真实 GitHub Actions 环境下的 `release_mode=create-release` / `update-release` 发布写权限与 `use_large_macos: true` 调度标签需在推送后通过实际 workflow 运行核验。

## 2026-12-30 第 2 轮评审意见修复后复验（基准 `91596677`）

修复 B1–B3（补全双 AI 评审记录、`design.md` 补列随分支带入的 3 个历史文件、移除未消费的 `ci_platform`/`select-targets` 并追加 MADR 记录）及 S2/S4/N1/N3 后复跑：

- `ruff format --check` & `ruff check --no-fix`：`3 files already formatted`、`All checks passed!`
- 定向 `pytest`（`aixcoding/tests/telemetry/`、`aixcoding/tests/tools/test_cd_release_versions.py`、`tests/architecture/test_workflow_action_pins.py`）：**`88 passed in 2.10s`**
- `aixcoding/tools/gen_customizations.py --strict`：**`OK`**（230 registration rows / 326 markers / 0 warnings）
- `aixcoding/tools/check_r2_diff.py --base 91596677`：**`OK`**（`upstream_changed=1`，仅已批准的 `tests/architecture/test_workflow_action_pins.py`）
- `aixcoding/tools/check_r3_markers.py --base 91596677`：**`OK`**（`upstream_changed=1 marker_checked=1`）
- `aixcoding/tools/check_docs.py --closure`：**`OK`**（52 ADR / 75 design / 74 self-review）
