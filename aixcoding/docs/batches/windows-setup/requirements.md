# Windows 安装程序需求

每次 AIxCoding 正式发布继续提供现有各平台离线包、wheel、构建信息和校验清单，同时追加两个可独立下载的 Windows 安装程序。用户只需下载与电脑架构匹配的 Setup，双击后按界面提示完成该版本 AIxCoding 的离线安装。首批范围为后续发布，历史附件补发须单独指定标签。

| 编号 | 验收条件 |
|---|---|
| W1 | 附件名为 `aixcoding-cli-windows-{arch}-{tag}-setup.exe`，arch 分别取 x86_64、aarch64，tag 保留 v。新版本校验清单覆盖两个安装程序。 |
| W2 | 在对应架构的普通用户环境断网双击安装。持久入口为 `%LOCALAPPDATA%\chrys\bin\aixcoding-cli.exe`。 |
| W3 | 从新打开的 CMD 和 PowerShell 在项目目录输入 aixcoding-cli，可启动交互界面并保留调用目录。 |
| W4 | 当前用户开始菜单只有一个 aixcoding-cli 入口。删除下载文件与本次解包目录，重新登录后两种入口都可用。 |
| W5 | 重装可重复执行，升级保留配置和会话。命令冲突、安装被取消或菜单创建失败时，安装界面反馈具体原因。 |
