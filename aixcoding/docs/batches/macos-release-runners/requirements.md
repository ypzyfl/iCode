# 需求：迁移 macOS 发布资源配置

将 `main_aixcoding_cli_0.38.3` 的 `ad137141` 中已验证的 runner 分配迁入 `feat/cicd_update_0.41.0`，减少发布构建和安装验证等待。

## 验收标准

- CD 离线构建与独立安装器打包、试装均改用较大规格的原生 macOS runner。ARM64 从 `macos-latest` 切换到 `macos-15-xlarge`，Intel 从 `macos-15-intel` 切换到 `macos-15-large`。
- 保留六平台目标、制品名和平台筛选，Linux、Windows 调度不变。
- 保留当前分支的常规 CI、CD 前置检查、发布条件及上游 install-scripts。排除旧分支的 skip_ci、发布模式和版本变更。
