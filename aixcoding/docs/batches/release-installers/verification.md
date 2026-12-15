# 验证记录：正式 Release 安装包独立验证

## 2026-12-11 macOS 原生启动回归

基于 `main_aixcoding_cli` 的 `6451ab5b`，在 `fix/macos-native-launcher` 修复脚本 App 的原生架构声明。通过 `uv run --no-project --python /Volumes/外接SSD/Projects/iCode/.venv/bin/python` 复用已有环境，`PYTHONPATH` 显式指向当前树；未安装新依赖。

修改前 macOS 测试 33 passed；新增回归后 14 failed/29 passed，缺失声明与未拒绝无效声明均复现。修复后 `pytest aixcoding/tests/packaging -n0 -q` 为 156 passed。

`python aixcoding/tools/verify.py --smart --paths` 显式列出本次八个改动文件：首次运行因沙箱禁止绑定 loopback 端口而失败；同一命令在允许本地端口的环境重跑，Summary PASSED，custom 1571 passed/49 skipped，上游 Smart 无适用测试，非上游完整套件通过。Ruff check/format（两个 Python 文件）、`check_docs.py --closure`、`gen_customizations.py --strict`（148 登记/227 marker、0 warning）和 R2/R3 差异检查通过；后两项确认上游改动为零，R2 有既存文档解析警告。

记录文件：`/tmp/aixcoding-native-launcher-red.log`、`/tmp/aixcoding-native-launcher-smart-unsandboxed.log`。无本地真实打包、安装、GitHub Actions 或 M1 GUI 验收；原生启动声明修复不能当作目标机已验证。

两个独立子会话复核无 blocker，第二轮请求 `gpt-6.1-sol`；首轮另行实测 macOS 测试 43 passed、文档闭环 OK。未采纳的非阻塞夹具增强及目标机待验收项见 self-review.md。

## 2026-12-04 范围切换

责任人明确修改为 release-only，并先独立流水线验证、以后再接主 CD。此前 MAC/DEB 测试结果属于旧接线方案，不能充当本阶段独立工作流通过的证据。

新设计未签认前，本轮只起草具体范围与记录，未新增独立 workflow、未撤出94行旧接线、未触发 GitHub 或生成真实安装包。旧接线是未提交代码，不是线上已生效的发布规则。

可复用的工具验证：macOS/DEB 工具及旧接线121项定向通过；完整定制1253通过/55跳过，上游 Smart38/架构200通过。S603唯一豁免已获明确批准并添加注释，当前四个相关 Python 文件 ruff check 全通过。新流程需实施后重新验证，不外推为已完成。


## 2026-12-04 新特性分支

基于远端 main_aixcoding_cli 的 a0529a56，分支 feat/release-installers。只迁入独立流所需文件，未迁入旧两批方案、主CD、版本和遥测变更。

实际通过uv复用现有Python3.14.8依赖环境，PYTHONPATH显式指向新工作区src：

- `pytest aixcoding/tests/packaging -n0 -q`：131 passed，另补异常JSON四项后再次验证。
- `aixcoding/tools/verify.py --smart --paths`（本次workflow、三工具、三测试、两指南、本批五文档与ADR）：完整定制1256 passed/47 skipped；Smart架构200 passed，Summary PASSED。不是上游完整套件通过。
- `ruff check --no-fix`、`ruff format --check`（三工具与packaging测试）：通过。
- 真实GitHub v0.35.4 Release JSON只读预检：四种归档均解析成功。未生成真实安装包。
- 独立评审修复：版本检查先复现9 failed/5 passed，再精确比较裸版本，拒绝rc/dev/额外文本；无对象JSON统一错误；移除plan.json和过时指南。reviewer已确认无剩余blocker。

人工self-review签认及真实Actions/目标机验证仍待完成；用户已授权提交推送，不自动合并或触发工作流。本机不执行实际pkgbuild/installer/dpkg或生产二进制。


最终复验：packaging目录135 passed（4.49s）；修复后完整定制1260 passed/47 skipped（15.61s），Summary PASSED。新分支登记审计通过（131登记/206marker、0 warning）；lint/format通过；主CD/产品源码/版本/锁文件相对基线零差异。独立reviewer复核最终指南与来源链后确认可提交推送，无剩余blocker。

普通文档检查通过；合并闭环仍需责任人本人签认self-review.md。本轮未执行真实打包或安装，不自动触发Actions。

## Windows Setup 迁移验证（2026-12-04）

- `uv run pytest aixcoding/tests/packaging/test_release_installers.py -n0 -q` 通过 65 项，含六平台矩阵、两个 Windows ZIP 的摘要与来源记录、EXE 提取及工作流步骤顺序。
- 打包目录共 130 项通过，12 项 macOS 打包测试在当前 Windows 主机因创建符号链接权限不足失败（WinError 1314）。
- 两个 Python 文件通过 Ruff 检查及格式核验，三个 PowerShell 脚本通过语法解析。定制登记严格检查通过（131 条登记、206 个标记、零警告）。
- 实际双架构 Setup 编译、试装及重装待 GitHub Actions 原生 runner 验证。

## 2026-12-04 同步后 CI 修复

已快进到远端 f6a2d2d1，保留责任人本人填写的签认。远端已修正路径比较；本地只补 Windows 测试中的 POSIX 权限模拟，覆盖 chmod、复制与符号链接能力，生产权限检查不变。增加 0644 反例；模拟 Windows 权限丢失和无元数据复制先失败后通过。独立增量复核无 blocker。

最新验证：packaging 142 passed；完整定制 1267 passed/47 skipped；文档闭环、Ruff 检查和格式检查通过。实际 Windows CI 需提交推送后确认；尚未运行真实安装包流水线。

## 2026-12-07 PR #159 Peer Review 修复验证

针对 PR #159 Peer Review 的 B1/B2/C2/C4/C6 修复：
- B1 差异说明：此前 `test_release_installers.py` 的 `_shell()` 硬编码 `parents[1] / "bin/bash.exe"`，在标准 `Git\cmd\git.exe` 布局的 CI runner 上 142 项全绿，但在 `Git\ucrt64\bin\git.exe` 等非标准布局的 Windows 主机上会导致 36 项 `test_actual_*` 真实 shell 测试因 `WinError 2` 失败（106 passed + 36 failed = 142）。现改为 `_find_windows_bash()` 逐级探测 `bin/bash.exe` / `usr/bin/bash.exe` 并在排除 WSL `System32\bash.exe` 后回退 `shutil.which("bash")`，同时新增 4 项 Windows Git 布局单元测试覆盖 `Git\cmd`、`Git\ucrt64`（`bin`/`usr/bin`）、自定义 PATH 与 WSL shim 排除场景。
- 本机（macOS）在独立 worktree（基线 `a0529a56`，HEAD `04c529b2`）实际执行：
  - `PYTHONPATH=src pytest aixcoding/tests/packaging -n0 -q`：`146 passed in 3.44s`（原 142 + 新增 4 项布局测试）。
  - `ruff check --no-fix` & `ruff format --check`（3 个修改测试文件）：`All checks passed! 3 files already formatted`。
  - `python aixcoding/tools/check_docs.py --closure`：`OK`（33 ADR / 54 design / 53 self-review）。
  - `python aixcoding/tools/gen_customizations.py --strict`：`OK`（131 registration / 206 marker / 0 warning）。
  - `python aixcoding/tools/check_r2_diff.py --base a0529a56`：`OK`（changed=20, upstream_changed=1）。
  - `python aixcoding/tools/check_r3_markers.py --base a0529a56`：`OK`（upstream_changed=1, marker_checked=1）。
- 未在本机执行：真实 Windows 宿主运行与 GitHub Actions `windows-latest` / `windows-11-arm` 实跑（推送后由 PR CI 与合并后手动触发 `v0.35.4` 验证）。
