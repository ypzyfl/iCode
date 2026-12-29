# 设计：补齐 0.38.3 的 CD 发布流程

- 责任人：张治洲
- 状态：已确认
- 确认日期：2026-12-29
- 确认意见：同意方案设计，批准 R2 改动及 R13 手动跳过 CI 申请

## 迁移范围

基线 `318e0408`，来源 `ad137141`。本批扩展 [macos-release-runners](../macos-release-runners/design.md) 当时排除的发布功能，原签认仅覆盖 runner。不改旧签认字段，不合入旧分支的产品代码、版本号或无关工作流。

| 来源提交 | 在目标基线保留的效果 |
|---|---|
| 9b6c22ae、2eb06286、a2220943 | 版本分支识别、固定正式构建 SHA、发布校验，使用后续提交确定的最终入口，不恢复已移除的预发布开关 |
| e0316c1c | Windows ARM64 离线构建复用 uv 和 vcpkg 缓存 |
| 1c38842f、648449bb | 三种模式、目标预检与复检、版本和附件命名、备份和发布 |
| 6f9df1e1、7443a84e、3b6c94d8 | 手动跳过 CI，逐级核验依赖结果，测试模式诊断 |
| ad137141 | 保留现有 macOS 资源和安装器，补全同一文件中的门禁测试 |

## 方案与备选对比（R1、R12）

当前 ci.yml 已接收 build_ref，CD 已有 wheel、矩阵、二进制与发布任务。沿用这些入口，在最前面解析 ref、mode 和 tag，保持原工作流名。测试指定 ref 沿用源版的分支或提交语义，空值和正式发布固定触发 SHA。正式发布两次检查目标，按标签串行执行，只有测试允许自动取消同组旧运行。

| 方案 | 结构、挂点和升级影响 | 结论 |
|---|---|---|
| 迁移源分支最终 CD 行为 | 一个上游文件沿用原任务，目标基线保留 uv 0.13.17、Windows ARM64 短路径和 ABI wheel 命中后跳过 OpenSSL 编译的逻辑 | 采用 |
| 整份覆盖 | 一个文件 +285/−39，会降级两处 uv 并删除上述编译优化，还会复制测试模式漏写 mode 的缺陷 | 否决 |
| 只补五个提交或表单 | 缺少早期分支校验和缓存前置改动，表单与执行路径可能不一致 | 否决 |
| 另建工作流或外置发布脚本 | 新入口无法修复现有 CD 表单。调度前未检出代码，发布任务只下载制品，加载外置脚本需新增检出并确认可信来源 | 否决 |

## 上游改动清单（R2）

以下均限 `.github/workflows/cd.yml`，按相对 318e0408 的 git numstat 估算。各行包含就地 R3 标记。合计上限 +310/−43，超出须重新申请。

| 文件 | 改动 | 上限 | 归属与理由 |
| --- |---|---:|---|
| `.github/workflows/cd.yml` | 运行标题、四个输入与并发分组 | +26/−7 | Actions 在任务启动前解析，无法下放产品包 |
| `.github/workflows/cd.yml` | resolve-build 解析模式、分支、平台、SHA 和目标状态 | +92/−0 | 先于检出执行，输出供各任务使用，复用 YAML 锚实现二次检查 |
| `.github/workflows/cd.yml` | CI、wheel、矩阵的 ref、依赖条件与版本校验 | +23/−9 | 调用可复用工作流、检出和读取 wheel 的位置由 CD 控制 |
| `.github/workflows/cd.yml` | 二进制检出、版本、Windows ARM64 缓存和依赖条件 | +45/−18 | runner 环境、缓存键与制品版本只在构建任务内可用 |
| `.github/workflows/cd.yml` | 发布条件、并发、收集、备份、创建和更新 | +103/−9 | 使用发布任务限定的写权限及下载目录，不在产品运行时处理发布凭据 |
| `.github/workflows/cd.yml` | verify-release-gate | +21/−0 | 依赖结果由 Actions 提供，仅读取状态，不发布制品 |

### 关键行为和来源差异

- test 始终输出 mode=test，tag 留空。源实现只在非 test 时写 mode，导致诊断条件无法命中。诊断检查 resolve-build、build-wheel、build-binaries 的成功状态，仅读取需要的结果。
- 依据[需求](requirements.md)限制正式发布入口。更新要求目标已发布、可修改且标签匹配。创建要求标签和 Release 均不存在，含草稿检查。非预期 HTTP 状态、权限错误、版本不符或缺少任一平台包都中止发布。
- 将 ref 作为环境变量传入 shell。正式包版本取发布标签，测试包沿用源版开发版本或显式版本引用的规则。更新先下载并保存旧附件，再覆盖同名文件，最后上传 SHA256SUMS.txt。创建先将标签指向已验证的 SHA，再发布。保留上游仓库原有标签路径。
- Windows ARM64 缓存按镜像和固定 vcpkg 提交隔离，uv 缓存还包含解释器、锁文件和离线约束摘要。复用仓库已有 actions/cache 固定 SHA，不新增第三方依赖。

## R13 门禁豁免申请

仅申请手动 CD 的 skip_ci，默认 false，不改变 PR 检查、ci.yml 或分支保护。原因是同一提交已通过 CI 时重复发布仍需等待整套检查。已采用的较大规格 runner 只覆盖发布构建和安装器，无法减少复用 CI 中的重复任务。日常默认继续完整运行 CI。

仅允许操作者确认同一 SHA 已通过 CI 后显式使用，平台不自动查验历史记录。build-wheel 只在解析成功、未取消且 CI 成功或显式跳过时运行。后续任务逐级检查直接依赖，失败和取消均不得发布。输入旁标明理由及本设计路径。责任人签认时请在确认意见中明确是否批准该例外，PR 变更导览需列明。

## 文件与改动清单

- 上游仅上述 cd.yml。保持 ci.yml、独立安装器和产品代码不变。
- `aixcoding/tests/tools/test_cd_release_versions.py` 保留矩阵回归，迁入版本、附件和门禁用例，增加实际解析模式及失败路径覆盖。恢复版本测试后沿用现有文件名。
- `aixcoding/docs/batches/cd-release-modes/` 下的 requirements、design、test-plan、plan、verification、self-review 六份文档按阶段维护。决策见 [ADR-cd-release-modes--dispatch-and-publish](../../standards/adr/cd-release-modes--dispatch-and-publish.md)，涉及发布权限和后续工作模式，命中 ADR 判定①、③。

## 对上游隐式行为的假设及回退

可复用 CI 消费 build_ref，Actions 允许用显式状态条件处理跳过的依赖。构建任务沿用现有 wheel 文件名和六平台归档名。验证方法见[测试计划](test-plan.md)。

回退时仅反向撤销本批工作流、测试和登记，保留上一批 runner。代码回退不会恢复远端附件。更新中断时从备份核对并恢复旧附件和清单。创建标签后发布失败则保留标签，人工核查 SHA 和发布状态，不自动删除或移动。

## 定制点登记预告

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
|---|---|---|---|---|---|---|
| cd-release-modes:title | .github/workflows/cd.yml | AIxCoding release modes: show the selected build | 1 | run-name | 高（构建配置） | 〔机制退役〕上游提供等价分支发布机制 |
| cd-release-modes:input | .github/workflows/cd.yml | AIxCoding branch release: opt-in dispatch input | 1 | workflow_dispatch.inputs.release_mode | 高（构建配置） | 〔机制退役〕上游提供等价分支发布机制 |
| cd-release-modes:skip-input | .github/workflows/cd.yml | AIxCoding skip-ci: macOS runners | 1 | workflow_dispatch.inputs.skip_ci | 高（构建配置） | 〔机制退役〕取消可选 CI |
| cd-release-modes:concurrency | .github/workflows/cd.yml | AIxCoding release modes: allow only test runs | 1 | concurrency | 高（构建配置） | 〔机制退役〕上游提供等价分支发布机制 |
| cd-release-modes:resolve | .github/workflows/cd.yml | AIxCoding branch release: resolve and pin | 1 | resolve-build.outputs | 高（构建配置） | 〔机制退役〕上游提供等价分支发布机制 |
| cd-release-modes:destination | .github/workflows/cd.yml | AIxCoding release modes: check the destination | 1 | check-release-destination | 高（构建配置） | 〔机制退役〕上游提供等价分支发布机制 |
| cd-release-modes:ci-ref | .github/workflows/cd.yml | AIxCoding branch release: pass the resolved | 1 | ci.with.build_ref | 高（构建配置） | 〔机制退役〕上游提供等价分支发布机制 |
| cd-release-modes:skip-ci | .github/workflows/cd.yml | AIxCoding skip-ci: the ci job | 1 | ci.if | 高（构建配置） | 〔机制退役〕取消可选 CI |
| cd-release-modes:wheel | .github/workflows/cd.yml | AIxCoding branch release: use the resolved ref for the wheel | 1 | build-wheel.checkout | 高（构建配置） | 〔机制退役〕上游提供等价分支发布机制 |
| cd-release-modes:skip-wheel | .github/workflows/cd.yml | AIxCoding skip-ci: a job whose needs | 1 | build-wheel.if | 高（构建配置） | 〔机制退役〕取消可选 CI |
| cd-release-modes:wheel-tag | .github/workflows/cd.yml | AIxCoding branch release: check the wheel | 1 | release-version | 高（构建配置） | 〔机制退役〕上游提供等价分支发布机制 |
| cd-release-modes:matrix | .github/workflows/cd.yml | AIxCoding skip-ci: state the accepted upstream result; | 1 | compute-matrix.if | 高（构建配置） | 〔机制退役〕取消可选 CI |
| cd-release-modes:binaries | .github/workflows/cd.yml | AIxCoding branch release: use the resolved ref for binaries | 1 | build-binaries.checkout | 高（构建配置） | 〔机制退役〕上游提供等价分支发布机制 |
| cd-release-modes:skip-binaries | .github/workflows/cd.yml | AIxCoding skip-ci: state the accepted upstream results; | 1 | build-binaries.if | 高（构建配置） | 〔机制退役〕取消可选 CI |
| cd-release-modes:version | .github/workflows/cd.yml | AIxCoding release modes: use the resolved release tag | 1 | Determine version | 高（构建配置） | 〔机制退役〕上游提供等价分支发布机制 |
| cd-release-modes:arm-cache | .github/workflows/cd.yml | AIxCoding Windows ARM64 offline build: share | 1 | windows-arm-cache | 高（构建配置） | 〔机制退役〕Windows ARM64 缓存由上游接管 |
| cd-release-modes:publish | .github/workflows/cd.yml | AIxCoding release modes: publish only | 1 | release.steps | 高（构建配置） | 〔机制退役〕上游提供等价分支发布机制 |
| cd-release-modes:skip-release | .github/workflows/cd.yml | AIxCoding skip-ci: ci may be skipped | 1 | release.if | 高（构建配置） | 〔机制退役〕取消可选 CI |
| cd-release-modes:diagnose | .github/workflows/cd.yml | AIxCoding skip-ci: a test run has no tag | 1 | verify-release-gate | 高（构建配置） | 〔机制退役〕取消可选 CI |
