# AIxCoding-CLI：Linux DEB 安装包 / Linux DEB packages

适用于支持 DEB 的 Linux ARM64、x86_64 系统。安装包包含离线程序，无需在安装时下载 Python 或依赖。运行兼容性与原 Linux 离线包一致，需在目标麒麟系统验证。

## 获取与安装

- 在 Actions 手动运行 **AIxCoding Release installers**，输入已发布正式版本（如 `v0.35.4`）。
- 从成功运行的 Artifacts 下载 `release-installers-linux-<aarch64或x86_64>-v0.35.4`，解压取得对应 DEB。普通 CD test 不生成安装包，当前不上传 Release 附件。
- 内网软件商店只需上传 `.deb`；伴随 `.sha256` 用于校验，`.build.json` 用于追溯，可由发布人员保留。

双击 `.deb`，在系统软件安装器中完成安装；也可使用终端：

```bash
sudo apt install ./aixcoding-cli_0.35.4_arm64.deb
```

x86_64 使用对应的 `_amd64.deb`。`uname -m` 显示 `aarch64` 对应 ARM64，显示 `x86_64` 对应 amd64。安装后从应用菜单打开 AIxCoding-CLI，或运行：

```bash
aixcoding-cli
# 同时支持 aixcoding
```

升级时安装新版 DEB；同版本重装使用 `--reinstall`，不需要 `--force`：

```bash
sudo apt install --reinstall ./aixcoding-cli_0.35.4_arm64.deb
```

卸载使用系统包管理器：

```bash
sudo apt remove aixcoding-cli
```

用户配置和会话不会随卸载删除。不要对 DEB 安装的程序执行产品的 `install` / `uninstall` 子命令。若以前安装在 `~/.local/bin`，旧命令可能优先被找到；可用 `/usr/bin/aixcoding-cli --version` 核实系统包版本。

## 发布校验

安装包只由独立流水线对正式 Release 二次打包，不需要本机打包。`source.json` 的 `source_sha256` 是所选正式 Release 原归档的摘要；`.deb.build.json` 同时记录原二进制与 DEB 的摘要。

只下载成功运行的 Artifacts。PKG/DEB 及伴随文件逐个提交，不保证一组文件的原子性；失败时重跑工作流，不消费失败目录中的残留产物。真实内网机器仍需试装。

## English

Choose `_arm64.deb` for ARM64 (`aarch64`) or `_amd64.deb` for x86_64. Run **AIxCoding Release installers** with a published formal tag and download the matching `release-installers-linux-<architecture>-<tag>` artifact. Ordinary CD tests do not produce installers; this validation workflow does not upload Release assets. The internal store only needs the `.deb`; publishers may retain the checksum and build record separately.

Double-click the DEB to open the system installer, or run `sudo apt install ./aixcoding-cli_0.35.4_amd64.deb`. Start AIxCoding-CLI from the application menu or run `aixcoding-cli` / `aixcoding`. Install a newer DEB to upgrade; use `sudo apt install --reinstall ./aixcoding-cli_0.35.4_amd64.deb` to reinstall the same version. No `--force` is required. Remove with `sudo apt remove aixcoding-cli`; user settings and sessions are retained. Do not use the application's own `install` / `uninstall` commands for a DEB installation. An older command in `~/.local/bin` may shadow the package; check `/usr/bin/aixcoding-cli --version`.

Packages are built only by the standalone formal-Release workflow. `source.json` identifies the original Release archive and its SHA256; the DEB build record also records binary and package digests. Only consume artifacts from a successful workflow run. Validate installation and first launch on the actual managed offline system.
