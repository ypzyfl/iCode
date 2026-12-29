# 测试计划：macOS 发布资源迁移

| 验收项 | 方法 | 预期 |
|---|---|---|
| CD 调度 | 解析 compute-matrix 的六条记录，检查输出、平台筛选、build-binaries 的矩阵和 runs-on | ARM64 使用 `macos-15-xlarge`，Intel 使用 `macos-15-large`，其他四个目标及六个制品名不变 |
| 独立安装器 | 运行 test_release_installers.py 中正式版、缺件及工作流契约用例 | 六个任务中两个 macOS 任务使用与 CD 相同的较大规格标签，缺件拒绝，package 使用 matrix.runner |
| 检查与发布 | 对比 f1225aa0 的工作流差异 | 仅两处 os 和一行标记有变化，CI、发布条件和权限不变 |

本次通过 uv run 执行两个定向测试文件、Ruff 检查与格式检查、gen_customizations.py --strict 和 check_docs.py。签认和评审完成后检查文档闭环。按责任人要求不重复已有回归和全量验证，本次未运行 Smart Test 或全量套件。

源分支 CD 的历史耗时见[验证记录](verification.md)。目标分支的等待时间、费用和实际调度仍需单独核对。
