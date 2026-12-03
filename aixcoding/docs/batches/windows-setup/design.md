# 设计：从源码发布 Windows 双架构 Setup

- 责任人：zzz
- 状态：已确认
- 确认日期：2026-12-03
- 确认意见：同意

**新增第三方依赖审批（R11）**

- 审批人：zzz
- 审批日期：2026-12-03

## 方案概述

每个架构生成一个新的 Setup EXE。以 x86_64 为例，用户双击 setup.exe 进入安装流程，安装完成后通过开始菜单或命令行运行 aixcoding-cli.exe。构建时，安装器编译器将安装逻辑和该架构的应用程序一起封装进 Setup。复用已有应用构建结果可以避免重复编译；用户安装时只需 Setup 一个文件。

在 fork 的 Windows 构建矩阵中复用现有产物命名步骤输出的版本和已通过冒烟检查的 PyApp EXE。保留原始 EXE 的上传步骤，独立上传 Setup 到 windows-setup 前缀的 artifact。发布汇总按本次标签与两个确切架构名取件，在生成 SHA256SUMS.txt 前检查两个文件存在。候选用 test + windows 运行，此模式没有 release tag 输出，沿用当前构建的 PROJECT_VERSION 生成 v 前缀版本。正式创建沿用 create-release + all。

定制实现放在 aixcoding/release/windows-setup/，两架构共用安装模板。打包前验证载荷 PE Machine（AMD64 0x8664、ARM64 0xAA64）与目标一致。只读消费载荷，使 ZIP 包仍可由既有步骤单独生成。设置当前用户权限；启动时核对宿主架构。安装器临时展开载荷，调用 install 并等待，允许用户响应关闭运行中实例的提示。子进程结束后核对持久入口与载荷摘要、产品版本和用户 PATH 条目，检测同名命令冲突。成功后在当前用户 Programs 已知文件夹创建或更新 aixcoding-cli.lnk，绑定持久入口，工作目录为用户主目录。对已有同名外部快捷方式报告冲突。失败指出未完成步骤，允许重新执行。普通卸载沿用产品现有机制；清理新增菜单项需要纳入卸载验证，若引入额外上游接点需补充设计并重新签认。

## 备选方案对比

改造离线 ZIP 内部会改变原包内容。独立 Windows 安装包可直接复用两种架构的构建结果，用户按扩展名选择便携包或安装包。另起一套编译应用的发布流水线则需维护第二套 Python、依赖及版本解析。

## 上游改动清单（R2）

| 文件 | 改动 | 估算 | 接线位置 |
|---|---|---|---|
| .github/workflows/cd.yml | 调用定制打包脚本、独立上传，再按标签汇总两个附件 | 约 25 行 | Windows 二进制上传附近及 Collect release assets |

安装逻辑及校验脚本放定制目录。基线中测试模式可单选系统，接线应保留 Linux/macOS 单平台候选构建和上游发布模式。

## 第三方依赖申请（R11）

申请 Inno Setup 7.1.1 作为构建机编译器。官方固定发行件 innosetup-7.1.1-x64.exe 用于 x64 构建主机；ARM64 runner 若不支持该编译器，使用 x64 打包主机消费原生 ARM64 artifact，原生安装验证仍在 ARM64 上运行。实施时将经官方签名核实的下载件 SHA-256 固定进定制脚本。许可证按 Inno Setup 随附许可及组织商用授权核对。仅构建阶段使用，不进入 Python 依赖树或 uv.lock。现有 PyApp、Python 标准库与 ZIP 归档步骤提供应用载荷，图形安装向导需要额外构建工具。参考 [官方版本与验证说明](https://jrsoftware.org/inno-setup/downloads)。

## 对上游隐式行为的假设

install 接受打包 EXE 调用，复制到当前用户 chrys/bin，并尝试注册命令；部分 PATH 更新失败只报告警告。验收须检查安装后的真实命令解析。Release 收集器只会从现有二进制 artifact 中归档顶层产品 EXE，新 Setup 需要显式收集。

## 定制点登记预告

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
|---|---|---|---|---|---|---|
| windows-setup:build | .github/workflows/cd.yml | AIxCoding Windows Setup build | 1 | build-binaries | 中 | 上游原生交付同架构 Setup 时复核 |
| windows-setup:collect | .github/workflows/cd.yml | AIxCoding Windows Setup collection | 1 | release | 中 | 上游发布汇总支持独立安装包时复核 |

## 风险与回滚

架构错配、PATH 写入警告、菜单指向临时路径都可能产生表面成功。候选验证从最终 Setup 安装并删除临时文件后运行，留存真实命令路径、架构和快捷方式目标。回滚可移除上述两处接线并回到仅发布原附件的流程。历史 v0.35.4 不走现有 update-release，该模式会覆盖附件。

## ADR 判定

保留离线包且另发双架构 Setup 是长期发布契约；按[ADR-windows-setup--release-assets](../../standards/adr/windows-setup--release-assets.md) 记录选择。
