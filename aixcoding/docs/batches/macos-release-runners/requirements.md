# 需求：macOS 发布流水线高性能资源

## 背景与目标

在 `feat/aixcoding-cli-0.38.2_mactest`（起点 `f9b3a3d0`）验证发布流水线使用 GitHub 高性能 macOS runner，降低正式发布及试打包的资源等待和构建耗时。常规 CI 继续使用公共仓库免费资源。

## 用户场景

1. 手动触发 CD 时，默认执行现有 CI，macOS ARM64 和 Intel 离线二进制各自使用高性能原生 runner。已经验证过同一提交时，可以勾选现有 `skip_ci` 跳过 CD 内的 CI 阶段。
2. PR、nightly、手动 CI 以及 CD 调用的可复用 CI 均沿用免费 runner 与既有检查。
3. 手动触发 AIxCoding Release installers，读取已有正式 Release，在高性能原生 macOS runner 上生成、试装 PKG，并上传验证制品。

## 验收标准

- [ ] A1：CD 构建矩阵默认把 `aarch64-apple-darwin` 分配给 `macos-15-xlarge`、`x86_64-apple-darwin` 分配给 `macos-15-large`，覆盖 macOS 单平台和 all；Linux、Windows 目标及制品命名保持原配置。
- [ ] A2：CD 手动输入 `skip_ci` 为布尔型，默认 false；true 时明确跳过 CI，wheel、二进制及验证/发布链路继续依赖各自成功的前置任务；默认路径 CI 失败、构建失败或取消时按原有失败边界停止。
- [ ] A3：`ci.yml`、`aixcoding-upstream-ci.yml`、`aixcoding-tests.yml` 与基线逐文件一致，免费资源与原检查范围保持一致。
- [ ] A4：Release installers 六个原生目标中，macOS ARM64/Intel 分别使用 `macos-15-xlarge`/`macos-15-large`；其余四个 runner、正式 Release 校验、离线试装和 Artifact 输出契约保持一致。
- [ ] A5：真实 Actions 验证两个 macOS 架构的实际调度和产物。CD 使用 test 模式验证默认和跳过 CI 两条路径，安装器使用已发布的正式 Release。

本批次范围限于资源配置及现有 CD 跳过 CI 能力的确认和登记。发布标签、版本、签名、依赖、测试分片与安装包格式沿用既有契约。GitHub 侧的高性能 runner 可用性及计费配置将在联调时核实。
