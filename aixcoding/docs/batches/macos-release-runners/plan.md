# 任务清单：macOS 发布资源迁移

## 状态

设计和 ADR 已签认，迁移与定向验证完成。目标基线 f1225aa0，来源 ad137141。

## 待办

- [x] 核对源提交和目标工作流，检查三个共有文件的补丁适用性。
- [x] 起草需求、设计、ADR 和测试计划。
- [x] 责任人签认设计与 ADR，确认测试范围。
- [x] 迁移两个矩阵和两组测试，检查改动边界。
- [x] 运行本地验证并记录 verification.md。
- [x] 完成独立评审、处置问题和 self-review.md 签认。

## 挂起与备忘

已核对 0.38.3 的 CD #227 作业记录，详见[验证记录](verification.md)。本地迁移未触发目标分支的发布工作流。

回退前先核对 Intel runner 可用性。[GitHub 官方公告](https://github.com/actions/runner-images/issues/13045)列出的 `macos-15-intel` 支持期到 2027 年 8 月。届时应重新评估 Intel 构建和试装环境，避免直接恢复已下线的标签。

评审提出将仅覆盖 CD 矩阵的 `test_cd_release_versions.py` 更名为 `test_cd_macos_runners.py`。现路径与已签设计及源提交一致，改名前需同步确认设计中的文件清单。双 AI 身份限制已披露，评审人知悉。签认署名差异待责任人本人核对。
