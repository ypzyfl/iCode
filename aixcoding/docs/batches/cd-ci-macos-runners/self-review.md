# 自评审记录：主 CD 的 macOS 测试资源

- 责任人：张治洲
- 状态：已确认
- 确认日期：2026-12-29
- 确认意见：同意
- 开发 AI：Codex / GPT-6
- 评审 AI：Codex 独立评审会话，调度模型 gpt-6.2-sol

## 2026-12-29 初审与增量复审

- T1 方向。主 CD 执行 CI 时，两个 TUI 分片和 core 分片均请求 macos-15-xlarge。显式跳过 CI 时不启动这三个分片。
- T2 权衡。共享 CI 使用默认关闭的布尔参数。直接 PR、PR 桥接和埋点 CD 均未启用它，继续请求 macos-latest，避免通过 build_ref 误判调用来源。
- T3 实现。独立 Release Install 按工具生成的矩阵调度，Intel 使用 macos-15-large，ARM64 使用 macos-15-xlarge。上游专属 install-scripts 的 macos-latest 不影响此工作流。
- T4 风险。主 CD 每次完整 CI 会使用三个较大规格的 macOS 测试分片。费用和实际等待时间需在新运行中核对。

首轮静态评审未发现阻断项。随后定向测试发现原架构断言要求固定标签。责任人补签后更新 macOS 期望值，第二轮独立复审确认两个任务的表达式与架构期望一致，Linux、Windows 和全部分片覆盖断言保持不变。三个上游文件合计 +14/−2，符合 R2 上限，R3 标记与登记一致。未新增依赖或豁免。

阻断项已解决，无待修代码问题。开发端复测结果见[验证记录](verification.md)。
