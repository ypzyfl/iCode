# 设计：macOS 发布流水线高性能资源

- 责任人：zzz 
- 状态：已确认
- 确认日期：2026-12-23
- 确认意见：同意

<!-- R10：责任人本人填写签认字段并提交。 -->

## 方案概述

基线为 `feat/aixcoding-cli-0.38.2_mactest` 的 `f9b3a3d0`。发布构建、独立安装器采用 GitHub 托管的 macOS larger runners，常规 CI（含 CD 复用的 CI）保留公共免费资源。按架构选用原生 runner，避免 x86_64 离线依赖和 PKG 在 ARM64 上交叉构建或试装。

| 调度入口 | ARM64 | Intel x86_64 |
|---|---|---|
| CD 的 build-binaries | `macos-15-xlarge` | `macos-15-large` |
| CI 的 test_macos、wheel_install 等 | `macos-latest` | 当前无独立 Intel macOS CI job |
| Release installers 的 package | `macos-15-xlarge` | `macos-15-large` |

[GitHub larger runners 规格](https://docs.github.com/en/actions/reference/runners/larger-runners)（2026-12-23 核对）：XLarge 为 ARM64 M2、5 CPU 核/14 GB，Large 为 Intel、12 CPU 核/30 GB。实际可调度性取决于仓库所属账户计划、runner 访问及支出配置。

CD 的 `compute-matrix` 已包含原生六平台 JSON；直接更新两项 `os`，由 `build-binaries.runs-on` 消费。原仓上游专属 `install-scripts` job 受 `github.repository == 'openJiuwen-ai/iCode'` 限制，维持原配置。

独立安装器 workflow 的 `resolve` job 调用定制工具 `plan_release()` 产生六平台矩阵，`package.runs-on` 已消费 `matrix.runner`。只替换工具中的两个标签，复用现有六平台测试。

CD 已存在 `skip_ci`（boolean，默认 false），`ci` job 根据此输入跳过。现有 `build-wheel` 条件接受成功或显式跳过的 CI，要求 resolve-build 成功且运行未取消；后续矩阵、二进制与发布 job 检查自己的前置任务成果。保留该链路，正式发布和 test 模式均使用同样的构建门限。输入描述要求仅在同一提交此前通过 CI 后使用；GitHub Actions 当前没有自动查验该历史结果，使用者负责确认。本批签认同时补登记该分支已存在的七处 skip-ci marker（见下表）。

## 备选方案对比

| 方案 | 优点 | 代价及升级冲突面 | 结论 |
|---|---|---|---|
| A：CD 与独立安装器在现有矩阵内指定高性能 macOS，CI 继续免费 | 资源用途明确，原生双架构，复用既有跳过 CI 输入 | 上游 1 文件 2 行替换 + 1 行 marker，低耦合；持续产生高性能资源费用 | 推荐 |
| B：为可复用 CI 增加 runner 输入，由 CD 调用时选择高性能资源 | CD 内 CI 也可减少 macOS 等待 | 需修改上游 `ci.yml` 输入和多个 macOS 调度点，扩大付费范围及升级冲突面；与 CI 全部使用免费资源的口径有差异 | 否决 |
| C：通过定制脚本抽离 CD 全量矩阵或复制 CD workflow | 可集中管理 runner 策略 | 新增外部脚本接线或重复完整发布逻辑，增加调度、升级与回归成本；仅两项标签变化，收益不足 | 否决 |

## 上游改动清单（R2）

| 文件 | 修改内容 | 预估行数与归属 |
|---|---|---|
| `.github/workflows/cd.yml` | `compute-matrix` 的 ARM64 macOS 项由 `macos-latest` 改为 `macos-15-xlarge` | +1/−1；GitHub 调度矩阵字段，保留在既有矩阵中 |
| `.github/workflows/cd.yml` | 同一矩阵 Intel macOS 项由 `macos-15-intel` 改为 `macos-15-large` | +1/−1；同上 |
| `.github/workflows/cd.yml` | 两行标签上方共用 marker `# AIxCoding macOS release runners: use native larger runners (aixcoding/docs/batches/macos-release-runners/design.md)` | +1；R3 就地归属注释 |

合计上游 1 文件，预计 +3/−2。矩阵原地两处替换是最小接线，定制安装器的 runner 分配由既有定制模块维护（R1）。skip_ci 相关代码沿用基线，历史定制点纳入本次签认登记；本次 R2 不授权修改 CI、发布条件或其他上游内容。

## 定制文件与验证范围

| 文件 | 变更 |
|---|---|
| `aixcoding/tools/release_installers.py` | 两个 macOS runner 标签替换 |
| `aixcoding/tests/packaging/test_release_installers.py` | 更新六平台矩阵既有断言 |
| `aixcoding/tests/tools/test_cd_release_versions.py` | 增加 CD 矩阵资源、原生目标与既有 skip_ci 输入及依赖边界回归 |
| `aixcoding/docs/batches/macos-release-runners/` | 本批次六件文档 |
| `aixcoding/docs/standards/adr/macos-release-runners--release-resource-policy.md` | 资源使用决策 |

现有动作、依赖版本与豁免清单沿用原配置；skip_ci 已由发布分支的 `6f9df1e1`、`7443a84e`、`3b6c94d8` 实现，本次无新增门禁豁免。对该既有显式跳过入口的使用条件由本设计确认。

## 对上游隐式行为的假设

1. CD 的 `compute-matrix` 输出包含各原生目标的 `os`，`build-binaries.runs-on` 使用 `matrix.os`；此契约变化时，矩阵回归和真实 Actions 调度需重新核对。
2. GitHub Actions 允许条件表达式用 `!cancelled()` 和直接 needs 的 result 接受显式跳过的 CI，并阻断失败前置任务；通过 CD test 模式的 `verify-release-gate` 验证成功链路。
3. `aixcoding-release-installers.yml` 的 `package` 消费 `plan_release()` 返回的 JSON `include` 矩阵与 `runner` 字段。该输出契约变化时，六平台测试与 workflow 契约核查应失效。
4. 高性能标签所对应架构保持与原生构建目标一致。实际资源欠配、标签不可用或组织配额不足时，Actions 可能排队或失败，需查明账户配置。

## 定制点登记预告

前七行 skip-ci 为基线已有 marker 的补登记。其责任、历史来源及行为验收归入本批；未修改其原始代码。最后一行是本次新增 marker。

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
|---|---|---|---|---|---|---|
| macos-release-runners:skip-ci-input | .github/workflows/cd.yml | AIxCoding skip-ci: macOS runners on the Free plan can queue for over a | 1 | workflow_dispatch.inputs.skip_ci | 高（发布检查开关） | 〔机制退役〕取消 CD 的可选 CI |
| macos-release-runners:skip-ci-job | .github/workflows/cd.yml | AIxCoding skip-ci: the ci job is skipped on request; build-wheel below | 1 | ci.if | 高（检查跳过） | 〔随点迁移〕随 skip-ci-input |
| macos-release-runners:skip-ci-wheel | .github/workflows/cd.yml | AIxCoding skip-ci: a job whose needs are all skipped is skipped itself, so | 1 | build-wheel.if | 高（前置检查） | 〔随点迁移〕随 skip-ci-input |
| macos-release-runners:skip-ci-matrix | .github/workflows/cd.yml | AIxCoding skip-ci: state the accepted upstream result; the implicit | 1 | compute-matrix.if | 高（构建准入） | 〔随点迁移〕随 skip-ci-input |
| macos-release-runners:skip-ci-binaries | .github/workflows/cd.yml | AIxCoding skip-ci: state the accepted upstream results; the implicit | 1 | build-binaries.if | 高（构建准入） | 〔随点迁移〕随 skip-ci-input |
| macos-release-runners:skip-ci-release | .github/workflows/cd.yml | AIxCoding skip-ci: ci may be skipped upstream, so this job states which | 1 | release.if | 高（正式发布准入） | 〔随点迁移〕随 skip-ci-input |
| macos-release-runners:skip-ci-verify-gate | .github/workflows/cd.yml | AIxCoding skip-ci: a test run has no tag, so | 1 | verify-release-gate | 高（门禁诊断） | 〔随点迁移〕随 skip-ci-input |
| macos-release-runners:cd-native-macos | .github/workflows/cd.yml | AIxCoding macOS release runners: use native larger runners | 1 | compute-matrix.all_targets、build-binaries.runs-on | 中（资源与架构） | 〔机制退役〕恢复公共免费 macOS 或发布矩阵退役 |

## 风险与回退

- CI 全程免费，CD 和安装器 macOS 构建的 larger runner 可能产生费用；实际时长与排队收益通过 Actions 观察。
- skip_ci 继续由手动触发者确认同一 SHA 的既有验证结果；后续必需的 wheel/二进制成功条件与发布门限保留。
- 本分支验收仅覆盖该分支的 workflow 版本。主线的安装器配置需随变更合入相应分支后才在默认主线入口生效；主线现有 CD 尚无本分支 skip_ci 实现，后续移植须按目标基线另核对。
- 如需恢复免费发布资源，定向反向替换 CD 和安装器矩阵的两个 macOS 标签及对应测试，撤销新增 marker 并按登记规范记录退役；已有 skip_ci 及其登记保留。

## ADR 判定

① 有资源配置切换的备选方案；② 两个矩阵标签可低成本回退；③ 免费 CI 与高性能发布资源的分配会约束未来发布工作模式；④ 使用 GitHub 公开 runner 和 workflow 调度契约。①、③ 命中，见 [ADR-macos-release-runners--release-resource-policy](../../standards/adr/macos-release-runners--release-resource-policy.md)。
