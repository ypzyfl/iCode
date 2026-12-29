# 设计：主 CD 的 macOS 测试使用高性能资源

- 责任人：张治洲
- 状态：已确认
- 确认日期：2026-12-29
- 确认意见：同意第二次 R2 补充申请，批准同步修改 CLI 发布测试的两处断言

## 方案概述

基线 `daafaab7`。主 CD 的 `jobs.ci` 调用共享 `ci.yml`，与后续发布构建使用不同的调度配置。当前 `test_macos` 的两个 TUI 分片和 `test_macos_core` 的 core 分片均固定请求 `macos-latest`。此前迁移的二进制矩阵不会改变这些分片。

在 `workflow_call.inputs` 声明可选布尔值 `use_large_macos`，默认 false。仅主 CD 的 `jobs.ci.with` 传入字面量 true。两个测试任务的 runs-on 同用以下表达式。

```yaml
runs-on: ${{ inputs.use_large_macos == true && 'macos-15-xlarge' || 'macos-latest' }}
```

直接 PR 触发时该输入缺省，桥接 PR 和埋点 CD 调用时也不传入，均走默认值。拒绝通过外部字符串自由指定 runner。保留核心分片的 build 依赖、取消处理、并发数、分区、sandbox 报告和汇总门禁。Linux、Windows、二进制矩阵和安装器不变。

主 CD 的 `skip_ci` 仍默认 false。显式跳过时不调用共享 CI，继续遵守[原有 R13 例外](../cd-release-modes/design.md)，仅在操作者确认相同 SHA 已通过 CI 后使用。没有新增或扩大门禁豁免。

## 方案对比与归属（R1、R12）

| 方案 | 代价与影响 | 结论 |
|---|---|---|
| 共享工作流增加默认关闭的布尔输入 | 两个工作流和一处架构测试，最多 +14/−2，两个固定标签可核查 | 采用，主 CD 显式选择 |
| 根据 build_ref 是否为空推断 | 埋点 CD 同样传入 build_ref，会改变其资源费用 | 否决 |
| 将共享测试统一切到大规格 | 普通 PR 也会使用大规格资源 | 否决 |
| 复制 CI 或增加独立测试流程 | 重复维护分片、依赖和门禁，无法复用现有检查 | 否决 |

## 上游改动清单（R2）

| 文件 | 修改位置与内容 | 行数上限与归属 |
|---|---|---|
| `.github/workflows/ci.yml` | workflow_call.inputs 新增 use_large_macos 的描述、布尔类型、默认值和 R3 标记 | +5/−0，调用接口须在工作流声明 |
| `.github/workflows/ci.yml` | test_macos 的 runs-on 改为按布尔参数选标签并加标记 | +2/−1，两个 TUI 分片在检出前分配 runner |
| `.github/workflows/ci.yml` | test_macos_core 的 runs-on 采用相同表达式并加标记 | +2/−1，独立 core 任务需要单独调度 |
| `.github/workflows/cd.yml` | 在 jobs.ci.with 传入 use_large_macos 为 true 并加标记 | +2/−0，只有主 CD 调用方知道此次调度意图 |
| `tests/architecture/test_ci_test_partitions.py` | 在 test_platform_shards_cover_every_test_module_once 的 runner 赋值后增加 R3 标记、macOS 条件及完整调度表达式的期望值 | +3/−0，期望值须在读取工作流的原架构断言处更新 |
| `tests/app/cli/test_app.py` | test_released_wheels_are_installed_and_run_as_pypi_users_get_them，macOS 严格匹配完整的动态调度表达式，Windows 仍严格匹配 windows-latest | +5/−1，含 R3 标记，保留原位的跨平台 wheel 安装检查 |
| `tests/app/cli/test_app.py` | test_releases_upload_the_checked_wheel_to_pypi_without_a_stored_secret，分别严格核对 wheel 标签检查及 release 完整条件，包括未取消、非空标签和三个直接依赖成功 | +8/−1，含 R3 标记，保留原位的发布顺序、标签一致性和 PyPI 权限检查 |

合计上游 4 个文件，最多 +27/−4。工作流字段先于产品代码执行，不能移入定制 Python 包。无新增依赖。

第一次补充签认覆盖架构测试。保留逐任务严格相等断言、Linux 和 Windows 期望值及分片完整性检查。第二次补充签认覆盖在 `2d99f71f` 复现的两条 CLI 断言。它们直接读取工作流，无法通过定制目录测试替换。本次补充仅调整测试，不修改 CI、CD 或产品代码，不增加跳过或豁免。

## 定制文件与改动清单

- 在 `aixcoding/tests/tools/test_cd_release_versions.py` 增加调用方、默认回退、两个任务及跳过条件的回归检查。复用现有安装器用例。
- `aixcoding/docs/batches/cd-ci-macos-runners/` 按阶段维护 requirements、design、test-plan、plan、verification、self-review 六份文档。
- 新增 [ADR-cd-ci-macos-runners--resource-policy](../../standards/adr/cd-ci-macos-runners--resource-policy.md)。资源费用边界与备选方案命中 ADR 判定①、③。新决策签认后仅更新旧资源 ADR 的取代状态，保留旧决策正文及原署名。

## 定制点登记预告

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
|---|---|---|---|---|---|---|
| cd-ci-macos-runners:input | .github/workflows/ci.yml | AIxCoding CD macOS: declare | 1 | workflow_call.inputs.use_large_macos | 高（调用接口） | 〔机制退役〕取消主 CD 独立资源策略 |
| cd-ci-macos-runners:tui | .github/workflows/ci.yml | AIxCoding CD macOS: select TUI | 1 | test_macos.runs-on | 高（测试资源） | 〔随点迁移〕随 input |
| cd-ci-macos-runners:core | .github/workflows/ci.yml | AIxCoding CD macOS: select core | 1 | test_macos_core.runs-on | 高（测试资源） | 〔随点迁移〕随 input |
| cd-ci-macos-runners:caller | .github/workflows/cd.yml | AIxCoding CD macOS: request | 1 | ci.with.use_large_macos | 高（付费资源） | 〔随点迁移〕随 input |
| cd-ci-macos-runners:partition-test | tests/architecture/test_ci_test_partitions.py | AIxCoding CD macOS: verify the shared runner policy. | 1 | test_platform_shards_cover_every_test_module_once | 高（架构测试） | 〔随点迁移〕随 input |
| cd-ci-macos-runners:wheel-runner | tests/app/cli/test_app.py | AIxCoding CD macOS: verify the wheel runner policy | 1 | test_released_wheels_are_installed_and_run_as_pypi_users_get_them | 高（安装测试） | 〔随点迁移〕随 input |
| cd-ci-macos-runners:release-gate | tests/app/cli/test_app.py | AIxCoding CD release: publishing also requires | 1 | test_releases_upload_the_checked_wheel_to_pypi_without_a_stored_secret | 高（发布条件） | 〔机制退役〕分支发布校验退役 |

## 上游假设、验证与回退

依赖共享 CI 保留两个 macOS 测试任务，直接 PR 未提供调用参数时应落到默认标签。任务拆分或出现新调用方时重新审查资源选择。详见[测试计划](test-plan.md)。

主 CD 每次运行 CI 最多新增三个大规格 macOS 测试分片的资源开销。仓库配额不足仍可能排队。回退时先撤销主 CD 传参即可恢复默认调度，随后可一并清理输入、两处表达式及登记。独立安装器、发布矩阵和 skip_ci 不参与回退。
