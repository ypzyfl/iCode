# 验证记录

2026-12-03 只读检查 pyproject.toml 与 .github/workflows/cd.yml。项目版本为 0.38.0。test 支持选择 windows，正式 create-release 要求 all，且有版本分支及目标标签检查。构建及真实安装验证待实施后记录。

2026-12-03 本地验证：

- 使用 build.ps1 以 Windows 系统的 x64 样本作为输入，核对官方编译器 SHA-256 与 Authenticode 签名后，以 ISCC 7.1.1 编译实际 setup.iss，成功。此项仅验证打包链与安装模板可编译。编译器输出 Non-commercial use only，正式商用发布应核对组织授权。
- uv run python aixcoding/tools/gen_customizations.py --strict 通过，0 warning。
- 对工作流、打包代码、安装手册和测试执行 Smart Test，tests 40 passed，architecture 200 passed、2 skipped。
- uv run pytest aixcoding/tests/tools/test_cd_release_versions.py -n0 -q 使用 Git Bash 与 MSYS2 zip 通过 6 例。测试实际执行发布汇总脚本，使用样本文件验证附件名和校验清单。
- 真实应用的双架构构建、断网桌面启动与升级验收仍待候选构建。当前 gh auth status 显示本机 GitHub CLI 尚未登录。
