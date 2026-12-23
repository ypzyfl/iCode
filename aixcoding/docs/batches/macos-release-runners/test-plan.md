# 测试方案：macOS 发布流水线高性能资源

## 覆盖矩阵

| 验收标准 | 验证入口与预期 |
|---|---|
| A1 | `aixcoding/tests/tools/test_cd_release_versions.py`：读取实际 CD workflow 中的原生目标 JSON、平台过滤命令及 runs-on 契约，断言六个目标、两个高性能 macOS 标签及其架构；已有版本/制品回归继续通过 |
| A2 | 同一测试文件：读取实际 CD workflow 的 skip_ci 类型/默认值、CI job 的条件、wheel 与下游门禁条件，核对失败、取消及跳过分支；真实 Actions test 模式分别以 false/true 验证 CI 与 verify-release-gate 的结果 |
| A3 | `git diff --exit-code f9b3a3d0 -- .github/workflows/ci.yml .github/workflows/aixcoding-upstream-ci.yml .github/workflows/aixcoding-tests.yml`；核对基线 public runner 标签 |
| A4 | `aixcoding/tests/packaging/test_release_installers.py` 的既有六矩阵、准入、解包及 workflow 契约测试；实际调用 `plan_release()` 并断言 runner 字段 |
| A5 | GitHub Actions：读取实际 macOS runner 标签、架构、构建/安装 job 结果与 Artifact；CD 使用 test 模式，安装器使用已发布正式 Release |

## 本地验证

- `uv run pytest aixcoding/tests/tools/test_cd_release_versions.py aixcoding/tests/packaging/test_release_installers.py -n0`
- `uv run python aixcoding/tools/verify.py --smart --paths .github/workflows/cd.yml aixcoding/tools/release_installers.py aixcoding/tests/tools/test_cd_release_versions.py aixcoding/tests/packaging/test_release_installers.py`
- `uv run ruff check --no-fix aixcoding/tools/release_installers.py aixcoding/tests/tools/test_cd_release_versions.py aixcoding/tests/packaging/test_release_installers.py` 与对应 `ruff format --check`。
- `uv run python aixcoding/tools/check_docs.py`、`uv run python aixcoding/tools/gen_customizations.py --strict`、`git diff --check`；提交前运行文档闭环检查。

## Actions 联调

在包含已签设计与实现的分支上手动触发 CD，选 test/macos，分别令 skip_ci 为 false、true（仅于同一 SHA 已通过 CI 时）。确认两次构建中 macOS runner 架构与目标一致，第二次 CI job 为 skipped，wheel、build-binaries、verify-release-gate 为 success。确认 test 模式不写发布附件。

再手动触发 AIxCoding Release installers，选指定已发布正式 tag，检查 macOS x86_64/aarch64 在两个高性能原生 runner 上完成 PKG 构建、试装及 Artifact 上传。其余四平台使用原 runner。

资源不可用时记录排队、错误或配额情况；验证真实 runner 需有仓库 Actions 权限、可用的计费资源和正式 Release。静态验证不能证明资源已实际分配。
