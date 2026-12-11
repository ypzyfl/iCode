# AIxCoding-CLI：macOS 离线安装包 / Offline macOS installer

## 下载与安装

在“苹果菜单 → 关于本机”确认芯片类型，选择对应 PKG：

| Mac 类型 | 安装包（以 0.35.4 为例） |
|---|---|
| Apple 芯片，M 系列 | `aixcoding-cli-macos-aarch64-v0.35.4.pkg` |
| Intel 处理器 | `aixcoding-cli-macos-x86_64-v0.35.4.pkg` |

在 Actions 手动运行 **AIxCoding Release installers**，输入已发布正式版本（如 `v0.35.4`）。从成功运行的 Artifacts 下载 `release-installers-macos-<架构>-v<版本>`，解压取得 PKG。普通 CD test 不生成安装包，本流不上传 Release 附件。内网软件商店上传 `.pkg` 即可，`.sha256` 和 `.build.json` 供发布方保留作校验和追溯。

双击 PKG，按系统安装向导操作，需要有权向系统安装软件的管理员授权。安装载荷包含 CLI 及离线运行环境，不在安装时下载 Python 或依赖。当前为**未签名测试分发包**；如果系统或单位管理策略阻止安装，请交由终端管理员确认准入。本安装包不关闭系统安全检查，内网环境本身不代表系统一定放行。

## 启动、升级和重装

安装后在“应用程序”打开 `AIxCoding-CLI`，会启动 Terminal 并运行 CLI；也可以打开终端输入：

```bash
aixcoding-cli
# 也支持 aixcoding
```

安装新版 PKG 即可升级，同版本 PKG 可再次安装完成重装，无需 `--force`；用户配置与会话不在安装载荷中，会被保留。不要对该系统安装执行产品自己的 `install` / `uninstall` 子命令。

如果以前安装到 `~/.local/bin`，旧命令可能优先被找到。核对本次系统安装版本：

```bash
/usr/local/bin/aixcoding-cli --version
type -a aixcoding-cli
```

安装的程序位于 `/usr/local/lib/aixcoding-cli/aixcoding-cli`，两个系统命令在 `/usr/local/bin`，双击入口为 `/Applications/AIxCoding-CLI.app`。选择错误架构的 PKG 会在安装检查阶段被拒绝。

若旧版 ARM 包在 M 系列 Mac 上双击时提示安装 Rosetta，可先在终端运行 `/usr/local/bin/aixcoding-cli`。重新生成的 PKG 会为启动入口声明与主程序一致的原生架构；安装同版本新包即可更新入口。目标机首次双击仍需试装确认。

## 发布人员

独立流读取指定正式 Release 的原压缩包及 SHA256SUMS.txt，两个 macOS runner 自动完成二次打包，不需本地打包或 Apple 凭据；PKG和校验/来源记录仅上传 Artifacts。主 CD、原 Release 附件均不修改。

流水线包含原生包展开检查及一次性 runner 上的首次安装、同版本重装、用低版本合成载荷进行的升级检查；CLI 冷/热启动使用独立 PyApp 目录和断网代理。此结果不代替真实内网机器的系统准入与双击启动验收。未运行 Actions 前，不能把本地单元测试视为真实 PKG 已验证可装。

安装架构检查脚本也会在 runner 上实际执行模拟 CPU 测试，覆盖错架构、Rosetta 与未知 CPU。PKG、摘要和记录逐个提交，不是整体原子输出；失败 job 不上传产物，发生输出错误时重跑该构建，不使用失败目录中的残留文件。只下载成功 job 的 Artifacts。

## English

Choose the `aarch64` PKG for Apple Silicon or `x86_64` for Intel. Run **AIxCoding Release installers** with a published formal tag and unpack its `release-installers-macos-<architecture>-<tag>` artifact. Ordinary CD tests do not produce installers, and Release assets remain unchanged. Double-click the PKG and follow Installer; system installation requires administrator authorization. Installation does not download Python or dependencies.

These packages are unsigned. macOS or organizational policies may block them; ask your endpoint administrator to confirm admission. The installer does not disable security checks. Validate installation and first launch on an actual offline managed Mac.

Open AIxCoding-CLI from Applications to launch Terminal, or run `aixcoding-cli` / `aixcoding`. Install a newer PKG to upgrade, or reinstall the same PKG without `--force`. User settings and sessions are retained. Do not use the application's own install/uninstall commands for this system package. An older `~/.local/bin` command may shadow it: check `/usr/local/bin/aixcoding-cli --version` and `type -a aixcoding-cli`.

If an older ARM package prompts for Rosetta when opened on an M-series Mac, try `/usr/local/bin/aixcoding-cli` in Terminal. Rebuilt packages declare the launcher's native architecture to match the CLI; reinstalling the same version updates the launcher. First launch still needs verification on the target Mac.

Native packaging and disposable-runner installation checks run in GitHub Actions only; no local packaging or Apple credentials are needed. The upgrade probe uses a synthetic older receipt, not a downloaded previous release. Local tests simulate the native command boundary and are not evidence of successful real Installer/Gatekeeper evaluation.

The runner also executes the actual installer architecture predicate against simulated native, translated and unknown CPUs. The PKG and its two sidecars are committed individually, not as one atomic output. Failed jobs do not upload artifacts: rerun a failed build and only consume artifacts from a successful job.
