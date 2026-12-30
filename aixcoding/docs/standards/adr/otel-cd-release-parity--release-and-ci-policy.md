# ADR-otel-cd-release-parity--release-and-ci-policy：埋点 CD 共享主 CD 发布与 macOS CI 资源策略

- 责任人：兰荣达
- 状态：已确认
- 确认日期：2026-12-29
- 确认意见： 无

## 背景

本决策签认后取代 [ADR-cd-ci-macos-runners--resource-policy](cd-ci-macos-runners--resource-policy.md)。旧决策基于埋点 CD 仅做内部试验构建的前提，规定埋点 CD 不传 `use_large_macos` 且无发布写权限。当前 `0.41.0` 起埋点 CD 的定位已明确为「在主 CD 打包流程中嵌入 OTel 埋点伴随包并支持直接发版」，需与主 CD 在发布模式与前置 CI 资源调度上保持对等。

## 决策

- 主 CD（`cd.yml`）与埋点 CD（`aixcoding-otel-business-telemetry-cd.yml`）在调用共享 `ci.yml` 时均显式传入 `use_large_macos: true`，三个 macOS 测试分片均使用 `macos-15-xlarge`。
- 直接 PR 与 `aixcoding-upstream-ci.yml` 继续不传该参数，沿用默认 `macos-latest`，避免普通 PR 承担额外资源开销。
- 埋点 CD 具备与主 CD 对等的 `release_mode`（`test` / `update-release` / `create-release`）及 `vX.Y.Z` 版本分支发版规则；其 `release` 任务按最小权限原则仅声明 `contents: write`，并在 `tests/architecture/test_workflow_action_pins.py` 的 `_JOB_WRITE_GRANTS` 白名单中显式登记。
- 两个 CD 的二进制构建矩阵均保持 ARM64 `macos-15-xlarge` 与 Intel `macos-15-large`；主 `cd.yml` 保持不变以保留非埋点独立回退能力。

## 理由与后果

保持独立工作流并对齐发布与资源策略，既满足以带埋点二进制直接发布正式版本的需求，又避免侵入主 `cd.yml` 扩大上游冲突面。代价是埋点 CD 跑全量 CI 时与主 CD 承担同等的大规格 macOS runner 开销，且在权限白名单中新增 1 项受控的 `release:contents` 写权限（受分支正则、6 平台完整性校验、旧资产备份及显式 `release_mode` 保护）。变更与回退见[设计](../../batches/otel-cd-release-parity/design.md)。
