# ADR-macos-release-runners--release-resource-policy：macOS 发布资源分配

- 责任人：张治洲
- 状态：被取代（被 ADR-cd-ci-macos-runners--resource-policy 取代）
- 确认日期：2026-12-28
- 确认意见：同意方案设计

## 背景

0.38.3 已验证发布与安装验证的双架构资源配置。0.41.0 的 CD 仍使用内嵌矩阵，且没有旧分支的可选 CI 开关。

## 决策

仅 CD 的 macOS 二进制构建和独立安装器的 macOS 打包、试装使用较大规格的原生 runner。ARM64 选 macos-15-xlarge，Intel 选 macos-15-large。常规 CI 和 CD 前置检查保持当前分支的配置。

## 理由

两个矩阵已有独立调度入口。改动共享 CI 会扩大费用范围，外置 CD 矩阵则需要增加脚本加载步骤。两者均无助于缩小本次上游改动范围。

## 后果

发布任务可能产生额外费用，实际可调度性取决于仓库的资源权限与额度。保留原生构建与试装，避免跨架构依赖差异。实施与回退见[设计](../../batches/macos-release-runners/design.md)。
