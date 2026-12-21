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

（本节余下条目为阶段 B 收尾时按真实输出回填：门禁、自检、提交记录。）
