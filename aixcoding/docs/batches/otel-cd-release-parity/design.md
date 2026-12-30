# 设计：OTel 埋点 CD 对齐主 CD 发布与 CI 资源能力

- 责任人：兰荣达
- 状态：已确认
- 确认日期：2026-12-29
- 确认意见： 无

## 方案概述

基线 `3a8ae85f`。当前 `.github/workflows/aixcoding-otel-business-telemetry-cd.yml` 已同步主 `cd.yml` 的 `skip_ci` 放行链、`macos-15-xlarge`/`macos-15-large` 二进制编译机及 Windows ARM64 缓存，但仍停留在 build-only（`test` 模式）且未启用 `use_large_macos: true`。本批将其补齐为与主 `cd.yml` 对等的正式发布流水线，唯一差异在于将固定版本的 OTel 埋点伴随包注入离线运行时并执行真机业务捕获 smoke。

核心改动：
1. **发布模式与发版任务**：新增 `release_mode`（`test` / `update-release` / `create-release`）、在 `resolve-source` 中复刻 `cd.yml` 的分支/平台校验与 `&check-release-destination` 目标预检、在 `build-binaries` 中优先使用解析后的正式 `RELEASE_TAG` 命名版本，新增 `release`（`permissions: contents: write`，复刻复检、旧资产备份、`--clobber` 更新、建 Tag 发布与 6 平台归档校验）及 `verify-release-gate`。
2. **共享 CI 大规格 macOS 资源**：在埋点 CD 的 `jobs.ci.with` 传入 `use_large_macos: true`（与 `cd.yml` 对齐），普通 PR 与 `aixcoding-upstream-ci.yml` 保持默认 `macos-latest`。
3. **产物完整性与默认值**：`collect-telemetry-assets` 与 `release` 均包含 `icode_tui-*.whl` 与 `BUILD_INFO.md`（追加 `Adapter release` 字段）；`adapter_release` 默认值更新为 `v1.0.0rc2`（当前 `0.41.0` 处于 RC 验收期，对应已验证通过最新宿主指纹的伴随包版本，待真机验收完成后切换正式 `1.0.0`）；同步清理未消费的 `select-targets`/`ci_platform` 死输出及永不命中的 `upstream-tag` 分支。
4. **安全权限白名单与策略更新**：在上游守卫 `tests/architecture/test_workflow_action_pins.py` 的 `_JOB_WRITE_GRANTS` 白名单中显式放行 `("aixcoding-otel-business-telemetry-cd.yml", "release", "contents")`；新增 [ADR-otel-cd-release-parity--release-and-ci-policy](../../standards/adr/otel-cd-release-parity--release-and-ci-policy.md) 取代 [ADR-cd-ci-macos-runners--resource-policy](../../standards/adr/cd-ci-macos-runners--resource-policy.md)。

## 方案对比与归属（R1、R12）

| 方案 | 代价与影响 | 结论 |
|---|---|---|
| 在 `aixcoding-otel-business-telemetry-cd.yml` 对齐 `cd.yml` 发布与 CI 能力，仅放行 1 行上游权限白名单 | 上游仅 1 文件 +2/−0；保留主 `cd.yml` 零改动作为非埋点回退入口 | 采用 |
| 直接把 OTel 埋点注入合并进主 `cd.yml` | 大幅扩大上游文件 `cd.yml` 的 R2 接触面，失去无埋点独立回退路径 | 否决 |
| 维持埋点 CD 为 build-only、人工下载 artifact 再手工上传 Release | 产物名带 `-dev-<sha>`、手工操作易漏校验与备份，无法一键发布 | 否决 |

## 上游改动清单（R2）

| 文件 | 修改位置与内容 | 行数上限与归属 |
|---|---|---|
| `tests/architecture/test_workflow_action_pins.py` | 在 `_JOB_WRITE_GRANTS` 白名单中新增 R3 标记及 `("aixcoding-otel-business-telemetry-cd.yml", "release", "contents")` | +2/−0，上游供应链守卫按精确 `(workflow, job, scope)` 白名单校验工作流写权限，无法绕过或下放定制包 |

合计上游 1 个文件，最多 +2/−0。不修改 `.github/workflows/cd.yml`、`.github/workflows/ci.yml` 或产品代码；无新增第三方依赖。

## 定制文件与改动清单

- `.github/workflows/aixcoding-otel-business-telemetry-cd.yml`：补齐 `release_mode`、`resolve-source` 解析与目标预检、`ci.with.use_large_macos: true`、`collect-telemetry-assets` 补齐 `wheel` 与 `BUILD_INFO.md`、`release`、`verify-release-gate` 及 `adapter_release` 默认值 `v1.0.0rc2`；移除死输出 `ci_platform` 与上游专属 `upstream-tag` 分支。
- `aixcoding/tests/telemetry/test_binary_cd.py`：补齐 `release_mode`、`release` / `verify-release-gate`、`BUILD_INFO.md`、`wheel`、`use_large_macos: true`、目标预检/复检对齐断言，以及 Windows Git Bash 兼容修复。
- `aixcoding/tests/tools/test_cd_release_versions.py`：更新并重命名 `test_cd_workflows_request_large_macos_for_shared_ci`，使主 CD 与埋点 CD 均启用 `use_large_macos: true`，同时保持 `aixcoding-upstream-ci.yml` 与直接 PR 不传该参数。
- 随 `0.41.0` 埋点分支带入的既有定制能力（前期已在 `feat/otel-business-telemetry-binary-cd` 与 MADR 2026-12-22/29 登记，随本 PR 合入主线）：
  - `aixcoding/tools/prepare_telemetry_release.py`（免填外部 SHA-256 的版本化伴随包校验与工具解包）
  - `aixcoding/tests/telemetry/test_release_input.py`（伴随包清单与归档校验单测）
  - `aixcoding/docs/madr/2026-11-23-otel-business-telemetry-binary-cd.md`（追加 2026-12-22、2026-12-29、2026-12-30 记录）
- 新增 [ADR-otel-cd-release-parity--release-and-ci-policy](../../standards/adr/otel-cd-release-parity--release-and-ci-policy.md)，签认后将旧 [ADR-cd-ci-macos-runners--resource-policy](../../standards/adr/cd-ci-macos-runners--resource-policy.md) 头部状态标记为被取代（保留正文与原署名）。
- `aixcoding/docs/batches/otel-cd-release-parity/` 下维护六份批次文档。

## 定制点登记预告

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
|---|---|---|---|---|---|---|
| otel-cd-release-parity:write-grant | tests/architecture/test_workflow_action_pins.py | AIxCoding otel-cd-release-parity: allow telemetry CD release | 1 | _JOB_WRITE_GRANTS | 高（安全权限白名单） | 〔机制退役〕埋点能力合入主 CD 不再保留独立发布入口 |

## 上游假设、验证与回退

依赖共享 `ci.yml` 继续接受 `build_ref` 与 `use_large_macos`，并依赖 `tests/architecture/test_workflow_action_pins.py` 继续以 `_JOB_WRITE_GRANTS` 校验任务级写权限。验证覆盖见[测试计划](test-plan.md)。

回退时可撤销本批工作流、测试与白名单 2 行改动，恢复 build-only 形态；主 `cd.yml` 全程未动，可随时独立发版回退。
