# 自评审记录：OTel 埋点 CD 对齐主 CD 发布与 CI 资源能力

- 责任人：兰荣达
- 状态：已确认
- 确认日期：2026-12-30
- 确认意见： 无
- 开发 AI：Antigravity（Gemini Neon）
- 评审 AI：CodeBuddy / GLM-5.4（PR #207 独立异构评审 #6554029667）

## 2026-12-30 自检摘要

- **T1 方向**：`.github/workflows/aixcoding-otel-business-telemetry-cd.yml` 已补齐与 `cd.yml` 对等的 `release_mode`（`test`/`update-release`/`create-release`）、目标预检/复检、旧资产备份、6 平台归档校验、`verify-release-gate`、`ci.with.use_large_macos: true`、`icode_tui-*.whl` + `BUILD_INFO.md` 产物及默认 `adapter_release=v1.0.0rc2`，同时保留 10 项平台选择、防互杀并发与真机埋点 smoke。
- **T2 权衡**：保持主 `cd.yml` 零改动作为非埋点回退入口；上游改动严格收口至 `tests/architecture/test_workflow_action_pins.py`（+2/−0，仅白名单放行 `release:contents`），符合已签认 `design.md` 与 `ADR-otel-cd-release-parity--release-and-ci-policy`。
- **T3 实现**：所有 `skip_ci` 下游任务（`build-wheel`、`compute-matrix`、`build-binaries`、`collect-telemetry-assets`、`release`、`verify-release-gate`）均显式声明 `!cancelled()`；`collect-telemetry-assets` 与 `release` 均包含 `wheel`、`telemetry-provenance.json`、`BUILD_INFO.md` 与 `SHA256SUMS.txt`；第三方 Action 全部维持 40 位 SHA 锁定。
- **T4 风险**：`release_mode=create-release` / `update-release` 与 `cd.yml` 共享 `vX.Y.Z` 标签规则，正式发版前需确认当前版本分支拟以带埋点包发布；远端调度与写权限需在推送后通过实际 Actions 运行验证。

本地验证全部通过（Ruff、88 项定向 pytest、`gen_customizations.py --strict`、`check_r2_diff.py`、`check_r3_markers.py`、`check_docs.py`），详见[验证记录](verification.md)。无阻断项。

## 2026-12-30 第 2 轮：独立异构评审（GLM-5.4，Review #6554029667）与处置

独立评审 AI（CodeBuddy / GLM-5.4）对 PR #207 给出了 3 个 Blocker（B1–B3）及 S1–S4 / N1–N3 建议，经责任人确认后逐条处置如下：

### Blocker 处置（全部清零）
- **B1（双 AI 自审记录不完整）**：已在本文件补齐异构评审 AI 标识、轮次、逐条意见与处置记录（按 `DEVELOPMENT.md` §4.1，记录档追加评审记录不触发重签）。
- **B2（design 清单漏列随分支带入的 3 个历史定制文件）**：已在 `design.md`「定制文件与改动清单」补列 `prepare_telemetry_release.py`、`test_release_input.py` 与 `madr/2026-11-23-otel-business-telemetry-binary-cd.md` 并注明来源（R2 清单未变，无需重签）。
- **B3（`ci_platform` / `select-targets` 死输出及与 MADR 不一致）**：已删除 `resolve-source` 中的 `select-targets` 步骤与 `ci_platform` 输出，精简 `test_binary_cd.py` 对应断言（保留 `compute-matrix` 10 项全量校验），并在 MADR 末尾 append-only 追加 2026-12-30 修正记录。

### 采纳并修复的建议项
- **S2（Windows Git Bash 下 `_bash_executable()` 路径查找失败）**：改为优先使用非 System32 的 `shutil.which("bash")`，再沿 `git` 路径向上查找 `bin/bash.exe`，统一复用于所有用例。
- **S4（两份 CD 发布目标校验脚本防漂移）**：在 `test_binary_cd.py` 新增断言，强制核对 `Check release destination` 与 `Recheck release destination` 与 `cd.yml` 一致。
- **N1（永不命中的 `upstream-tag` 与 `softprops/action-gh-release`）**：已从 `otel cd` 移除并在单测中锁定不再引入。
- **N3（测试名名不副实）**：已将 `test_only_main_cd_requests_large_macos_for_shared_ci` 重命名为 `test_cd_workflows_request_large_macos_for_shared_ci`。

### 明确不修改 / 后续跟进项
- **S1（`adapter_release` 默认 `v1.0.0rc2`）**：已在 `design.md` 补充依据——`0.41.0` 当前处于 RC 验收期，对应最新已验证伴随包，待正式验收后切换 `1.0.0`。
- **S3（远端演练 `create-release`）**：列为 PR 合并后的运维跟进项，不阻塞本 PR 合入。
- **N2（test 模式 `BUILD_INFO.md` 写 `Version: dev`）**：压缩包文件名已含完整 `v0.41.0-dev-<sha>`，保持测试模式收集脚本简洁不做额外解析。
