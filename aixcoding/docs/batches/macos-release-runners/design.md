# 设计：迁移 macOS 发布资源配置

- 责任人：张治洲
- 状态：已确认
- 确认日期：2026-12-28
- 确认意见：同意方案设计

## 方案概述

目标基线为 `feat/cicd_update_0.41.0` 的 `f1225aa0`。从 `ad137141` 取 CD 矩阵、安装器计划和安装器测试三个文件的增量。源提交第四个文件在目标基线缺失，仅提取其中的 CD 矩阵测试及必要导入。原设计 `15a57c1f` 基于另一分支，其 skip_ci 前提不成立，故本批只登记一个新定制点。

## 目标基线与备选方案（R1、R12）

目标 CD 的 compute-matrix 仍内嵌六平台 JSON，build-binaries 直接读取 matrix.os。独立安装器通过 plan_release 生成 matrix.runner。两个入口均保留原有结构。

| 方案 | 挂点与升级影响 | 结论 |
|---|---|---|
| 原地替换两个矩阵的标签 | 上游 1 文件 +3/−2，定制工具两行替换 | 推荐，原生架构和调度路径不变 |
| 将 CD 矩阵外置到定制脚本 | 上游需改造矩阵生成和脚本加载，增加检出步骤 | 否决，扩大耦合 |
| 修改可复用 CI | 额外触及 ci.yml，日常检查也会使用付费资源 | 否决，超出发布范围 |

## 上游改动清单（R2）

| 文件 | 内容 | 行数与归属 |
|---|---|---|
| `.github/workflows/cd.yml` | aarch64-apple-darwin 的 macos-latest → macos-15-xlarge | +1/−1，调度字段由工作流解析，无法移入产品包 |
| `.github/workflows/cd.yml` | x86_64-apple-darwin 的 macos-15-intel → macos-15-large | +1/−1，同一内嵌矩阵的调度字段 |
| `.github/workflows/cd.yml` | 在 all_targets 上方沿用源提交的 AIxCoding 标记，指向本设计 | +1，R3 标记须紧邻矩阵 |

合计上游 1 文件 +3/−2。保持 ci、build-wheel、发布任务和工作流输入原样，不新增依赖或门禁豁免。

## 定制文件与改动清单

- `aixcoding/tools/release_installers.py` 更新 plan_release 的两个 macOS 标签。
- `aixcoding/tests/packaging/test_release_installers.py` 同步六平台断言。
- 新增 `aixcoding/tests/tools/test_cd_release_versions.py`，移植 test_cd_uses_native_larger_macos_runners。旧版发布模式、resolve-build 和 skip_ci 断言不适用。
- `aixcoding/docs/batches/macos-release-runners/` 下的 requirements、design、plan、test-plan、verification、self-review 六份 Markdown 文档按阶段维护。

## 对上游隐式行为的假设

compute-matrix 的输出继续传递到 build-binaries 的 strategy.matrix，runs-on 消费 matrix.os。独立安装器 package 继续使用 plan_release 输出的 runner。通过[测试计划](test-plan.md)核对两个入口和目标架构。

## 定制点登记预告

| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
|---|---|---|---|---|---|---|
| macos-release-runners:cd-native-macos | .github/workflows/cd.yml | AIxCoding macOS release runners: use native larger runners | 1 | compute-matrix.all_targets、build-binaries.runs-on | 中（资源与架构） | 〔机制退役〕恢复公共 macOS 资源或发布矩阵退役 |

## 风险与回退

付费资源可能受仓库权限或额度限制，导致排队或调度失败。回退时将两个矩阵及测试恢复到 ARM64 的 macos-latest 和 Intel 的 macos-15-intel，同步移除标记并登记退役。

## ADR 判定

备选方案和后续发布费用范围命中①、③。见 [ADR-macos-release-runners--release-resource-policy](../../standards/adr/macos-release-runners--release-resource-policy.md)。
