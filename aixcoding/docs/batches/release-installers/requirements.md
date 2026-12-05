# 需求：正式版安装包独立验证

- DEB、未签名 PKG 和 Windows Setup 仅面向已发布的正式 vX.Y.Z。
- 独立手动流下载 Linux、macOS 和 Windows 各自的 x86_64、aarch64 离线包，核验 SHA 后在 GitHub 原生 runner 打包、试装。
- 当前只上传 Artifacts，不改 Release/Tag/PyPI；验证通过后再接主 CD。
- 撤出本会话旧接线，保留原压缩包/wheel/CI、用户数据及并行改动。
- Windows 构建使用签认的 Inno Setup 7.1.1，校验编译器签名和摘要；真实内网目标机另行验收。
