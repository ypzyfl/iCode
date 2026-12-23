# ADR-macos-release-runners--release-resource-policy：发布与 CI 的 macOS 资源分配
- 责任人：zzz 
- 状态：已确认
- 确认日期：2026-12-23
- 确认意见：同意


## 背景

公共免费 macOS runner 的资源等待可能拖延发布。日常 CI 执行频繁，要求保持现有免费资源与校验行为。CD 离线二进制及独立正式版安装器需要分别在 ARM64、Intel 原生环境完成构建或试装。

## 决策

CD 的 macOS 原生二进制构建与 AIxCoding Release installers 的两种 macOS PKG 构建/试装，默认分别使用 GitHub 托管 `macos-15-xlarge`（ARM64）与 `macos-15-large`（Intel）。包括 CD 复用阶段在内的 CI 沿用公共免费 runner。

CD 手动触发继续提供既有 boolean `skip_ci`，默认 false，操作者可在同一提交先前通过 CI 后显式跳过该阶段。后续构建、校验与发布的依赖判断维持既有契约。

## 理由

利用既有调度矩阵，两处 CD 标签替换与定制工具中的两处替换即可完成资源配置。在可复用 CI 中引入付费资源参数会扩大改动和费用覆盖范围。另建发布 workflow 或抽离 CD 整个矩阵也会增加维护成本。保留两个原生架构避免离线包依赖及安装器试装的架构不一致。

## 后果

资源策略由实际发布和安装器矩阵体现，常规 CI 的配置与资源费用模式保持原样。macOS larger runner 可能产生费用，实际可用性和性能收益以该仓库的 Actions 联调为证据。版本标签、制品格式与原有检查边界沿用既有发布设计。

实施与回退见 [macOS 发布流水线设计](../../batches/macos-release-runners/design.md)。
