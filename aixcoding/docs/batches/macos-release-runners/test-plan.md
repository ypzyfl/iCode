# 测试计划：macOS 发布资源迁移

| 验收项 | 方法 | 预期 |
|---|---|---|
| CD 调度 | 解析 compute-matrix 的六条记录，检查输出、平台筛选、build-binaries 的矩阵和 runs-on | 两个 macOS 标签与源提交一致，其他四个目标及六个制品名不变 |
| 独立安装器 | 运行 test_release_installers.py 中正式版、缺件及工作流契约用例 | 六个原生任务正确，缺件拒绝，package 使用 matrix.runner |
| 检查与发布 | 对比 f1225aa0 的工作流差异 | 仅两处 os 和一行标记有变化，CI、发布条件和权限不变 |

实施后通过 uv run 执行两个测试文件、Smart Test（按本批实际路径）、Ruff 检查与格式检查、gen_customizations.py --strict 和 check_docs.py。签认和评审完成后检查文档闭环。真实排队、费用和架构调度需从目标分支 Actions 运行结果核对。
