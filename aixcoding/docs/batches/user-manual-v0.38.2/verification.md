# 验证记录：0.38.2 手册更新（user-manual-v0.38.2）

> 活文档：只记录**真实执行过的命令与真实输出**（R7）；没跑过的不写。

## 2026-12-18 内容验证（docs/user-manual-v0.38.2 分支实施期间）

### 链接与锚点

```
python scripts/check_links.py <改动文件>
结论: PASS（内锚失效 0、第三方外链 0）
```

桌面定稿锚点（md2html 渲染 HTML 的真实 id 集合校验）：

```
HTML id 总数: 458+ | md 锚引用: 256 | 失效: 0
```

### 残留断言（grep，全树）

```
git grep "0.38.1" -- aixcoding/manual/          → 0 处（build-info 已改 0.38.2）
grep "aixcoding-cli-windows" aixcoding/manual/  → 0 处（旧包名清零；python-extensions 的代码示例除外，非安装包名）
grep "homepage/#" aixcoding/manual/             → 0 处（下载页旧址清零）
grep "22.189.54.139" aixcoding/manual/          → 0 处
```

### 桌面定稿

```
目录: 20261210\0.38.2更新后\
封面: 版本 v0.38.2 | 修订历史行: 2026-12-10 | 0.38.1 残留: 0
管线: md2html → Edge --headless=new 打印 → add_bookmarks（50 条，内置自校验通过）
audit_manual.py --pdf <0.38.2更新后\AIxCoding-CLI用户手册.md>
=== 审计通过：内容与基准逐章一致，锚点/外链/品牌/目录全绿 ===
```

## 2026-12-18 批次落地（main_aixcoding_cli_0.38.2 分支）

### 手册内容落地方式

4 文件内容对齐（`getting-started.md` zh/en、`build-info.md` zh/en）——`settings.md` 两分支已同态（发布分支已改 `session.title.auto=false`），无需落地。

### 门禁（check_docs --closure / gen_customizations --strict）

```
uv run python aixcoding/tools/check_docs.py --closure
  ERROR .../user-manual-v0.38.2/self-review.md: draft decision/review document is forbidden by closure
check_docs: FAILED with 2 error(s)
```
2 个错误均为本批次 design.md / self-review.md 状态=草案（R10 签认留白，AI 不得代填）——与 user-manual-v0.38.0 批次先例一致，责任人签认后转绿。

```
uv run python aixcoding/tools/gen_customizations.py --strict
  ERROR .github/workflows/cd.yml:248/598/719: marker `AIxCoding skip-ci: ...` has no registration row in any signed-off design.md — code before design (R2/R10)
```
3 个错误来自同事 skip_ci 批次（6f9df1e1/7443a84e/3b6c94d8）对 `.github/workflows/cd.yml` 的改动——**既有问题，非本批次引入**（本批次未触碰 cd.yml），已提请转告该批次负责人补 design 登记。

### 提交记录（main_aixcoding_cli_0.38.2 分支）

```
fc46c386 docs(user-manual): 0.38.2 手册更新——安装章按实际发布修正（AIxCoding 包名/下载页新址）、启动章话术简化、构建信息示例同步（zh/en）
5cc1c31f docs(aixcoding): 新建 user-manual-v0.38.2 批次六件套——事后补录（dev-batch 阶段 A）
```

落地方式：4 文件内容对齐（getting-started zh/en、build-info zh/en，checkout 自 docs/user-manual-v0.38.2）；settings.md 两分支已同态（session.title.auto=false），无需落地。

### 推送前自检（verify.py --smart --paths aixcoding/manual）

```
Smart Test found 1 changed path(s): aixcoding/manual [changed]
upstream  passed  exit 0; Smart Test found no applicable pytest tests for these non-runtime changes.
custom    failed  exit 1; OSError: [WinError 448] 无法遍历该路径，因为它包含不受信任的装入点。:
          'C://Users//zhaokuo//AppData//Local//Temp//pytest-of-zhaokuo//pytest-current'
Fork verify Summary: FAILED (exit 1)
```
定性：**custom 失败属本机环境差异，非本批次引入**——pytest 临时目录（pytest-of-zhaokuo）的装入点被 Windows 拒绝遍历（WinError 448），与 0.38.0 批次"verify --smart 本机为红"先例同类；upstream 段通过且判定非运行时变更无适用测试；本批次为纯文档内容，实际内容门禁（check_links/锚点/audit_manual）全绿。
