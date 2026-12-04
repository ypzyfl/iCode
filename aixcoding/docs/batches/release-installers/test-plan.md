# 测试计划：正式版安装包独立验证

| 检查 | 预期 |
|---|---|
| 版本准入 | 只接受已发布正式 vX.Y.Z，拒绝草稿/预发布/dev/test及错配 |
| 文件与解包 | 六份资产按正式标签和架构匹配，核验 SHA；Windows ZIP 须含唯一根普通文件 aixcoding-cli.exe |
| 流水线 | 独立流只读、手动、六个原生 runner，仅上传 Artifacts |
| Windows Setup | x64、ARM64 各自在原生 runner 试装及重装，核对版本、PATH、快捷方式和命令启动 |
| 包与安装 | Actions验证DEB/PKG结构、安装/重装、普通用户冷暖启动；复用Mac升级及架构检查 |
| 回归与边界 | 原压缩包/wheel及两个工具测试通过；本地仅静态/模拟，内网GUI/准入/真断网另验收 |

执行定向、verify.py --smart（明确路径）、lint/format、文档/R2/R3及登记检查，如实记录失败和未执行项。
