# 验证记录：0.38.2 手册更新（user-manual-v0.38.2）

> 活文档：只记录**真实执行过的命令与真实输出**（R7）；没跑过的不写。两轮独立评审（ZCode/GLM-5.4）的复跑证据见桌面《user-manual-v0.38.2-独立评审报告.md》附录 A，本文件与评审报告结论一致（S5/S8 已按评审意见修正为逐字/可复现口径）。

## 2026-12-18 内容验证（docs/user-manual-v0.38.2 分支实施期间）

### 链接与锚点

```
python scripts/check_links.py <改动文件>
结论: PASS（内锚失效 0、第三方外链 0）
```

桌面定稿锚点（md2html 渲染 HTML 的真实 id 集合校验，自写 slug 校验器弃用）：

```
HTML id 总数: 458+ | md 锚引用: 256 | 失效: 0
```

### 残留断言（可复现命令）

```
$ git grep -n -I -E "aixcoding-cli-(windows|linux|macos)|-offline\.(tar\.gz|zip)|install\.sh|install\.ps1|AIXCODING_CHANNEL|homepage/#|x86_64|aarch64|setup\.exe" -- aixcoding/manual/
（空，0 处——评审 A6 逐字复跑一致）

$ git grep -n -I -o -E "0\.38\.[0-9]+" -- aixcoding/manual/
仅 en/zh-Hans 的 guides/daily-use/build-info.md 各 5 处，均为 0.38.2
```

### 桌面定稿

```
目录: 20261210\0.38.2更新后\
封面: 版本 v0.38.2 | 修订历史行: 0.38.2 | 0.38.1 残留: 0
管线: md2html → Edge --headless=new 打印 → add_bookmarks（50 条，内置自校验通过）
audit_manual.py --pdf <0.38.2更新后\AIxCoding-CLI用户手册.md>
=== 审计通过：内容与基准逐章一致，锚点/外链/品牌/目录全绿 ===
```

## 2026-12-21 批次落地与门禁（main_aixcoding_cli_0.38.2 分支）

### 提交记录

```
fc46c386 docs(user-manual): 0.38.2 手册更新——安装章按实际发布修正（AIxCoding 包名/下载页新址）、启动章话术简化、构建信息示例同步（zh/en）
5cc1c31f docs(aixcoding): 新建 user-manual-v0.38.2 批次六件套——事后补录（dev-batch 阶段 A）
59fc35df docs(aixcoding): user-manual-v0.38.2 verification/plan 回填真实门禁与自检结果（阶段 B）
c88c3565 docs(aixcoding): user-manual-v0.38.2 design 删第三方依赖申请节（无新依赖按模板删除本节）；含责任人签认（R10 本人编辑）
d9cf0085 docs(user-manual): 启动章切换目录改 /chdir、验证安装段按平台列点（安装位置/删 PATH 提示）、chrys 命令提法清零（zh/en）——签认后增量（评审 R2-1 要求登记，本文件 S8 已更正归属）
e9766633 docs(user-manual): 独立评审修复——Windows 步骤/卸载/启动说明按安装器实际重写（B1/B2/B3）、build-info 三处（S1-S3）、faq 命令绝对路径（R2-4）、升级遮蔽提示（R2-2）、批次文档回填（S5-S8/P1）
```

落地方式：6 文件（`getting-started.md` zh/en、`build-info.md` zh/en、`faq.md` zh/en——faq 为签认后增量，评审 S4/B3 处置）；`settings.md` 两分支已同态（发布分支已改 `session.title.auto=false`），无需落地。

### 文档闭环门禁（closure）

```
$ uv run python aixcoding/tools/check_docs.py --closure
check_docs: scanned 42 ADR(s), 69 design(s), 68 self-review(s) under aixcoding/docs
check_docs: OK
```

签认前曾报 2 个草案错误（design/self-review 状态=草案），责任人 2026-12-21 签认后转绿（评审 A2 逐字一致；S8 的"签认后未回填"已随本文件更新更正）。

### 定制清单门禁（strict）——实测 7 个 error，全部既有问题（S5 已更正为逐字口径）

```
$ uv run python aixcoding/tools/gen_customizations.py --strict
gen_customizations: check FAILED — 7 error(s), 0 warning(s):
  ERROR .github/workflows/cd.yml:33:  marker `AIxCoding skip-ci: macOS runners on the Free plan can queue for over a` has no registration row in any signed-off design.md
  ERROR .github/workflows/cd.yml:146: marker `AIxCoding skip-ci: the ci job is skipped on request; build-wheel below` ...
  ERROR .github/workflows/cd.yml:157: marker `AIxCoding skip-ci: a job whose needs are all skipped is skipped itself, so` ...
  ERROR .github/workflows/cd.yml:206: marker `AIxCoding skip-ci: state the accepted upstream result; the implicit` ...
  ERROR .github/workflows/cd.yml:248: marker `AIxCoding skip-ci: state the accepted upstream results; the implicit` ...
  ERROR .github/workflows/cd.yml:598: marker `AIxCoding skip-ci: ci may be skipped upstream, so this job states which` ...
  ERROR .github/workflows/cd.yml:719: marker `AIxCoding skip-ci: a test run has no tag, so `release` is always skipped` ...
```

归属独立核实（评审 A3：`git blame` 逐行）：33 行来自 6f9df1e1，146/157 来自 7443a84e，206/248/598/719 来自 3b6c94d8——全部为同事 Zhoubin 的 skip_ci 批次（code before design），**不在本批次 diff**（`git diff --stat origin/main_aixcoding_cli_0.38.2..HEAD -- .github/ pyproject.toml uv.lock` 为空）。早期记录"3 个"为转录不实（S5），已更正。已提请转告该批次负责人补 design 登记。

### 定制套件（verify --smart / 全量，S8 补充实况）

```
$ uv run pytest aixcoding/tests -m "not integration and not gc_calibration" -q -p no:cacheprovider --basetemp=<独立临时目录>
21 failed, 1963 passed, 74 skipped （评审 A7；基线提交上同样失败）
```

失败文件（telemetry/tools/internal_installer）均不读手册内容；原因为本机环境（缺 Git Bash ucrt64 bash、install.ps1 返回码）与既有不稳定用例，与本批次无关。`verify.py --smart` 的 custom 段 WinError 448 为 pytest 临时目录装入点被 Windows 拒绝遍历（本机环境），upstream 段 passed 且非运行时变更无适用测试。

### 内容门禁（评审复跑与本轮复跑均一致）

```
audit_manual.py --pdf <0.38.2更新后\AIxCoding-CLI用户手册.md>
=== 审计通过：内容与基准逐章一致，锚点/外链/品牌/目录全绿 ===
check_links.py（6 个改动文件 + 桌面定稿）结论: PASS
tests/foundation/test_documentation.py  11 passed
```

## 2026-12-21 评审修复轮（B1/B2/B3/S1-S3/R2-2/R2-4 + 第四轮 R3-1/R3-2 处置后，真实输出）

```
$ python scripts/check_links.py aixcoding/manual/zh-Hans/guides/daily-use/build-info.md aixcoding/manual/en/guides/daily-use/build-info.md
结论: PASS

$ uv run python aixcoding/tools/check_docs.py --closure
check_docs: scanned 42 ADR(s), 69 design(s), 68 self-review(s) under aixcoding/docs
check_docs: OK

桌面定稿锚点（HTML id 集合校验）：锚失效 0
en build-info macOS 行：shasum -a 256（R3-1）| zh build-info 说明句：<平台>/<版本号>（R3-2）

$ audit_manual.py --pdf <0.38.2更新后\AIxCoding-CLI用户手册.md>
=== 审计通过：内容与基准逐章一致，锚点/外链/品牌/目录全绿 ===
```

（桌面 md/pdf 已按 R3-1/R3-2 重出：12:53 版之上的增量。残留断言与 2026-12-18 节同口径，复跑 0 处。）
