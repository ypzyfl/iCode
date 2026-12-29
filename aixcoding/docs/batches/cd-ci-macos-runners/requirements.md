# 需求：主 CD 的 macOS 测试使用高性能资源

在 `feat/cicd_update_0.41.0` 上区分主 CD 和普通 PR 对共享 CI 的资源需求。主 CD 执行 CI 时，两个 macOS TUI 分片和一个 core 分片都使用较大规格的 ARM64 runner。普通 PR 不承担这项额外费用。

## 验收标准

| 入口 | 预期行为 |
|---|---|
| 主 CD，skip_ci 默认关闭 | 三个 macOS 测试分片均请求 macos-15-xlarge，其他平台和检查内容不变 |
| 主 CD，显式勾选 skip_ci | 跳过整个复用 CI，保留解析、wheel、矩阵、二进制与发布检查 |
| 普通 PR，含直接触发和 AIxCoding 桥接 | 三个 macOS 测试分片均请求 macos-latest，不增加跳过开关 |
| 独立埋点 CD 调用共享 CI | 沿用 macos-latest，不纳入本次主 CD 调整 |
| 主 CD 构建和 Release Install 打包、试装 | ARM64 保持 macos-15-xlarge，Intel 保持 macos-15-large |

资源选择与主 CD 的发布模式、构建平台筛选相互独立。只改变 runner 调度，不承诺固定排队时长，不增加手动表单字段。
