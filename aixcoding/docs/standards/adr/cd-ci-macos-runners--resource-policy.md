# ADR-cd-ci-macos-runners--resource-policy：按调用入口分配 macOS 资源

- 责任人：张治洲
- 状态：被取代（被 ADR-otel-cd-release-parity--release-and-ci-policy 取代）
- 确认日期：2026-12-29
- 确认意见：无特殊意见

## 背景

本决策签认后取代 [ADR-macos-release-runners--release-resource-policy](macos-release-runners--release-resource-policy.md)。旧决策仅覆盖二进制构建和独立安装器，主 CD 复用的前置 CI 仍在等待默认 macOS 资源。当前需求把主 CD 的 macOS 测试也纳入大规格资源范围，普通 PR 保持原配置。

## 决策

- 主 CD 实际运行 CI 时，两个 TUI 分片和一个 core 分片都使用 macos-15-xlarge。主 CD 通过共享工作流的可选布尔参数显式启用。
- 直接 PR、PR 桥接及其他未启用该参数的调用方使用 macos-latest。埋点 CD 不传该参数。
- CD 构建及独立 Release Install 的 ARM64 任务使用 macos-15-xlarge，Intel 任务使用 macos-15-large。
- skip_ci 仍然默认关闭。主 CD 可按[已签认的发布设计](../../batches/cd-release-modes/design.md)跳过复用 CI，普通 PR 不增加跳过入口。

## 理由与后果

共享 CI 本身无法仅凭 build_ref 区分主 CD 与埋点 CD。显式启用将新增资源开销限于主 CD，避免将普通 PR 一并切换。工作流只允许两个预设标签，调用方不能提供任意 runner 名称。

主 CD 的测试成本可能增加，资源不足时仍可能排队。跳过 CI 不应作为规避队列的默认方式。实际费用与调度结果需另行观察。变更和回退见[设计](../../batches/cd-ci-macos-runners/design.md)。
