# 需求：OTel 埋点 CD 对齐主 CD 发布与 CI 资源能力

将 `main_aixcoding_cli_0.41.0`（基线 `3a8ae85f`）的 `.github/workflows/aixcoding-otel-business-telemetry-cd.yml` 与主 `.github/workflows/cd.yml` 的最新打包发布能力完整对齐，使其在嵌入 OTel 埋点伴随包并完成真机 smoke 的基础上，具备与主 CD 对等的发布与大规格 macOS CI 调度能力。

## 验收标准

| 能力项 | 预期行为 |
|---|---|
| 发布模式与版本推导 | 支持 `release_mode`（`test` / `update-release` / `create-release`）；在 `ypzyfl/iCode` 版本分支 `main_aixcoding_cli_X.Y.Z(_final)` 且 `platform=all` 时推导正式标签 `vX.Y.Z`，测试模式沿用 `vX.Y.Z-dev-<sha>`。 |
| 发布门禁与防错 | 保留与 `cd.yml` 等价的前置/后置目标检查、6 平台包完整性断言、`update-release` 旧资产备份（`previous-release-*`）与 `--clobber` 覆盖更新、`create-release` 建 Tag 与发布，以及 `test` 模式 `verify-release-gate`。 |
| 共享 CI macOS 资源 | 埋点 CD 调用 `ci.yml` 时传入 `use_large_macos: true`（与主 CD 一致）；直接 PR 与 `aixcoding-upstream-ci.yml` 保持 `macos-latest` 不变。 |
| 汇总产物完整度 | `collect-telemetry-assets` 与 `release` 均包含 `icode_tui-*.whl`、`BUILD_INFO.md`（记录版本、提交 SHA、伴随包标签与 Run 链接）、`telemetry-provenance.json` 与 `SHA256SUMS.txt`。 |
| 默认伴随包版本与埋点优势保留 | `adapter_release` 默认值更新为 `v1.0.0rc2`；保留 10 项单包粒度 `platform` 选择、按平台与模式隔离且不互杀的 `concurrency`、`skip_ci` 显式放行链、离线注入与 `smoke_embedded_binary.py` 真机验收。 |

不修改主 `cd.yml` 与 `ci.yml`，保留非埋点主 CD 作为独立回退入口；不引入上游专属的 `publish-pypi` 与 `install-scripts`。
