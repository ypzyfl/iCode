# 自评审记录：OTel 埋点 CD 对齐主 CD 发布与 CI 资源能力

- 责任人：兰荣达
- 状态：已确认
- 确认日期：2026-12-30
- 确认意见： 无
- 开发 AI：Antigravity（Gemini Neon）
- 评审 AI：待独立异构评审补充或由责任人确认

## 2026-12-30 自检摘要

- **T1 方向**：`.github/workflows/aixcoding-otel-business-telemetry-cd.yml` 已补齐与 `cd.yml` 对等的 `release_mode`（`test`/`update-release`/`create-release`）、目标预检/复检、旧资产备份、6 平台归档校验、`verify-release-gate`、`ci.with.use_large_macos: true`、`icode_tui-*.whl` + `BUILD_INFO.md` 产物及默认 `adapter_release=v1.0.0rc2`，同时保留 10 项平台选择、防互杀并发与真机埋点 smoke。
- **T2 权衡**：保持主 `cd.yml` 零改动作为非埋点回退入口；上游改动严格收口至 `tests/architecture/test_workflow_action_pins.py`（+2/−0，仅白名单放行 `release:contents`），符合已签认 `design.md` 与 `ADR-otel-cd-release-parity--release-and-ci-policy`。
- **T3 实现**：所有 `skip_ci` 下游任务（`build-wheel`、`compute-matrix`、`build-binaries`、`collect-telemetry-assets`、`release`、`verify-release-gate`）均显式声明 `!cancelled()`；`collect-telemetry-assets` 与 `release` 均包含 `wheel`、`telemetry-provenance.json`、`BUILD_INFO.md` 与 `SHA256SUMS.txt`；第三方 Action 全部维持 40 位 SHA 锁定。
- **T4 风险**：`release_mode=create-release` / `update-release` 与 `cd.yml` 共享 `vX.Y.Z` 标签规则，正式发版前需确认当前版本分支拟以带埋点包发布；远端调度与写权限需在推送后通过实际 Actions 运行验证。

本地验证全部通过（Ruff、88 项定向 pytest、`gen_customizations.py --strict`、`check_r2_diff.py`、`check_r3_markers.py`、`check_docs.py`），详见[验证记录](verification.md)。无阻断项。
