# 需求：补齐 0.38.3 的 CD 发布流程

在 `feat/cicd_update_0.41.0` 上恢复 `main_aixcoding_cli_0.38.3` 的完整手动 CD 体验。上一批只迁移 macOS runner，本批新增对发布模式、版本和 CI 开关的支持，保留上一批的资源配置。

## 验收标准

| 表单输入 | 默认值 | 可观察行为 |
|---|---|---|
| ref | 空 | 默认构建所选分支触发时的提交。测试可指定分支或提交，不再默认构建 main |
| release_mode | test | 提供 test、update-release、create-release，运行标题显示模式 |
| platform | all | 提供 all、windows、macos、linux。正式发布只允许 all |
| skip_ci | false | 默认运行 CI。勾选后标题显示 skip-ci，跳过复用 CI，仍须通过后续构建与发布检查 |

- 在功能分支选择 test 可生成 Actions Artifacts，不能创建标签或写 Release。测试模式实际执行发布条件诊断。
- 在 ypzyfl/iCode 的 `main_aixcoding_cli_X.Y.Z` 或带 `_final` 后缀的版本分支，允许以触发 SHA 创建 vX.Y.Z 或更新同名已发布且可修改的 Release 附件。拒绝不同 ref、非版本分支、单平台正式发布及目标冲突。
- wheel、二进制与六个平台附件版本一致，提供构建信息和校验清单。更新前备份旧附件，不移动既有标签。
- 保持 0.41.0 的工具版本、Windows ARM64 构建优化、macOS 较大规格资源，以及上游标签发布、PyPI 和独立安装器的适用范围。
