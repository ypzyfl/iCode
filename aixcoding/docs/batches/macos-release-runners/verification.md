# 验证记录：macOS 发布流水线高性能资源

> 活文档，按执行时间追加验证证据。

## 2026-12-23 设计前基线核查

- `git status --short --branch`：位于 `feat/aixcoding-cli-0.38.2_mactest`，与跟踪分支一致，工作区干净。
- `git log -1 --oneline`：`f9b3a3d0 Merge branch 'main_aixcoding_cli' into main_aixcoding_cli_0.38.2`。
- 阅读 `.github/workflows/cd.yml`：已有 boolean skip_ci（默认 false）、显式依赖结果判断及 test 模式 verify-release-gate。CD 的 macOS 原矩阵为 macos-latest、macos-15-intel。
- 阅读 `.github/workflows/ci.yml`、`aixcoding-upstream-ci.yml`、`aixcoding-tests.yml`：在用 macOS runner 为公共免费标签。
- 阅读 `.github/workflows/aixcoding-release-installers.yml` 与 `aixcoding/tools/release_installers.py`：workflow 消费动态六平台矩阵，工具当前 macOS 标签为 macos-latest、macos-15-intel。
- GitHub 官方 [larger runners 文档](https://docs.github.com/en/actions/reference/runners/larger-runners)：macos-15-xlarge 为 ARM64，macos-15-large 为 Intel。
- `gh auth status`：报告默认凭据无效，未取得当前仓库的高性能 runner 可用性证据。
- `uv run python aixcoding/tools/gen_customizations.py --strict`（设计前基线）：退出 1，7 error、0 warning，均为 `cd.yml` 第 33、146、157、206、248、598、719 行既有 skip-ci marker 未在任何已签设计登记。本批设计列出这七个点供责任人确认。
- `uv run python aixcoding/tools/check_docs.py`（新增文档草案后）：退出 0，扫描 43 ADR、70 design、69 self-review，`check_docs: OK`。

当前处于设计阶段，实现测试及真实 Actions 尚未执行。

## 2026-12-23 实施与定向测试

责任人已在 design.md、ADR 写入签认字段。实际 R2 为 `.github/workflows/cd.yml` +3/−2：两行 macOS 资源替换、一个 R3 marker。安装器动态矩阵两行替换；两份定制测试更新 CD 矩阵、skip_ci 门禁契约及六平台安装器矩阵。

- `git diff --exit-code f9b3a3d0 -- .github/workflows/ci.yml .github/workflows/aixcoding-upstream-ci.yml .github/workflows/aixcoding-tests.yml .github/workflows/aixcoding-release-installers.yml`：退出 0，四个 YAML 逐文件一致。
- `uv run python aixcoding/tools/gen_customizations.py --strict`：退出 0，246 registration rows / 333 markers、34 designs、27 retired ids、0 warning；本批新增 marker 及七个已有 skip-ci marker 均已登记。
- `uv run ruff check --no-fix aixcoding/tools/release_installers.py aixcoding/tests/tools/test_cd_release_versions.py aixcoding/tests/packaging/test_release_installers.py`：All checks passed。相同三文件 `uv run ruff format --check`：3 files already formatted。

首次定向测试：71 passed、6 failed，Windows CreateProcess 优先解析系统 WSL bash shim，缺少 /bin/bash。既有 CD 脚本测试 helper 改为显式解析 PATH 中的 bash 路径，使用本机 Git Bash 后重跑：73 passed、4 failed；四个失败均为既有发布归档脚本缺少 zip 命令（exit 127）。新矩阵/门禁、安装器全部通过。

从 [MSYS2 官方 zip 包](https://packages.msys2.org/packages/zip?variant=x86_64) 临时提取既有发布归档测试所需的 `zip.exe`，核对 SHA256 `874e20bf625fbe577949444faf30ab9a725dbd4886ec9bff26459152da7f831c`，`zip -v` 成功。仅在测试进程 PATH 使用临时目录和现有 Git Bash，项目依赖不变。重跑命令（PATH、PYTHONIOENCODING 为本机验证环境变量）：

```powershell
uv run pytest aixcoding/tests/tools/test_cd_release_versions.py aixcoding/tests/packaging/test_release_installers.py -n0 -q --tb=short
```

结果：退出 0，**77 passed in 43.83s**。

首次 `uv run python aixcoding/tools/verify.py --smart --paths .github/workflows/cd.yml aixcoding/tools/release_installers.py aixcoding/tests/tools/test_cd_release_versions.py aixcoding/tests/packaging/test_release_installers.py` 在定制测试阶段出现若干环境错误（其中包含 Windows symlink），汇报时遇到 GBK UnicodeEncodeError，退出 1，没有生成 Summary；已用补齐的临时 zip、UTF-8 输出环境重新执行。

第二次定制全量子套件结果：53 failed、1956 passed、74 skipped（113.95s）。失败分布：内部安装器 27 项（包含 PATH 中无 pwsh、无效版本退出码断言）、macOS PKG 工具测试 22 项（Windows 符号链接权限 WinError 1314）、telemetry 4 项（模型请求超时、恢复重放断言）。本批两份直接回归测试未出现失败。

发现本机附带 PowerShell 7 后，在测试进程 PATH 添加其目录，单独复跑 `uv run pytest aixcoding/tests/internal_installer/test_install_internal_mirror_scripts.py -n4 -q --tb=short`：退出 1，48 passed、62 skipped、4 failed。四项均为无效版本参数下原有 Windows 安装脚本的返回码断言（默认 Windows PowerShell 和 PowerShell 7 各两项）。此文件及其被测安装脚本未在本批变更。Windows 权限与其他业务测试未作越范围修改。

第二次 fork verify 最终 Summary：FAILED (exit 1)；custom 53 failed / 1956 passed / 74 skipped；upstream 的 tests 1 failed / 39 passed，architecture 因前一套件失败而未执行。完整输出保存于本机临时日志 `icode-macos-release-runners-verify.log`。

上游失败为 `tests/app/cli/test_app.py::test_releases_upload_the_checked_wheel_to_pypi_without_a_stored_secret`，断言 wheel 的标签检查条件与正式 release job 条件字符串完全相同。以 `git show f9b3a3d0:.github/workflows/cd.yml` 检查基线，wheel 条件原为 `needs.resolve-build.outputs.tag != ''`，release 条件原为包含取消/依赖成功检查的表达式，两者在基线已不同。本批 diff 不改变这两处条件或上游测试，故将该存量不一致记录为既有失败，未扩大 R2 范围。

补跑 Smart Test 选出的三份架构测试：

```powershell
uv run pytest tests/architecture/test_chrys_test.py tests/architecture/test_python_pin.py tests/architecture/test_workflow_action_pins.py -n0 -m 'not integration and not gc_calibration' -q --tb=short
```

结果：退出 0，**200 passed, 2 skipped in 58.16s**。

再次检查 `uv run python aixcoding/tools/check_docs.py`：check_docs: OK。 `git diff --check`：退出 0。真实 Actions 调度、完整门禁通过及 self-review 签认仍待完成。
