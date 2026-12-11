# 自评审记录：aixcoding 技能目录自动加载（skills-aixcoding-dirs）

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-11-11
- 确认意见：无意见
- 开发 AI：GLM-5.3 / CodeBuddy
- 评审 AI：GLM-5.3 / CodeBuddy 子代理（独立会话，只读评审，两轮）

> 记录档：签认一次，后续追加评审记录不触发重签。
> 批次上下文：design.md v3（已签认 2026-11-09）、批次 ADR（2026-11-09 签认、2026-11-11
> 撤销——决策并入 design「ADR 判定」节）、test-plan.md、skill-directories.md、
> verification.md（命令与输出留档）。

## 2026-11-09 评审结论：通过（两轮收敛，blocker 清零）

- 轮次：2 轮（初评 1 blocker + 6 minor + 14 项核对通过 → 全部修复 → 增量复审：修复项
  通过、新发现 3 小项 + 1 备案确认 → 全部修复，门禁复跑全绿）。
- 评审范围：工作区全量变更（8 个代码文件 + 5 个上游文档 + 4 个批次文档），对照 design
  R2 清单 1-13 与登记 C158-C171（C167-C171 为 CI 复跑补登的 docs R3 marker；C147-C157 与
  并行合入批次撞号后整体后移，重编依据 main_aixcoding_cli@9d824cb5 号段快照，见 verification 表 14）；检查项：越权、R2/R3 对名、幻觉 API、吞错边界、Windows
  路径语义（symlink/junction）、测试有效性、上游测试影响面、文档与代码一致性。

### 第一轮 blocker 处置（1 条，已修复并经复审确认）

- B1 机制回归测试缺失：design/test-plan/ADR 三处共同承诺的
  「`platform.aixcoding_dir` 重定向后 helper 跟随」回归锚未交付——conftest 两行 patch
  被上游重构吞掉时 CI 不会红灯。→ 补
  `test_platform_redirect_covers_aixcoding_dir`（replace 单例 → helper 跟随、replace
  保留未指定字段、monkeypatch + 双 `cache_clear` 恢复语义干净，复审确认）。

### 第一轮 minor 处置（6 条：4 修、2 备案）

- M1 configuration.md 无可补（**备案**）：0.34 已重构信任模型段（仅描述 hooks 自身），
  design R2 #10 无落地位置——该项自然取消，上游接触面净减少；design R2 表已加实施
  备案行（`--strict` 复核通过）。此为 R2 清单收缩（减少一处上游改动），提请责任人于
  self-review 签认时追认。
- M2 junction 分叉（**修**）：Windows 目录 junction `is_symlink()` 为 False，与桌面端
  （libuv 视 junction 为 symlink）分叉 → 补 `entry.is_junction()` 跳过（3.14 pin 下
  API 可用；三平台 ty 绿）。
- M3 team 枚举错误隔离粒度（**修**）：per-entry try/except OSError，单条目损坏只跳过
  自身，兑现「单容器损坏不阻塞会话」docstring 契约。
- M4 测试落点与文档不一致（**修**）：实际落 `aixcoding/tests/skills/`（按 aixcoding/tests
  主题目录惯例，无 `service/` 层级）；design/test-plan 路径已同步（design 正文修订，
  R2 表未变，不触发重签）。
- M5 test-plan 用例名漂移（**修**）：覆盖矩阵对齐实际函数名；去重用例描述改为实际
  重叠对象（profile path × aix cwd 根）。
- M6 intellij team 根无显式断言（**修**）：`test_intellij_mirror_tree_loaded` 补
  `team-skills/ide-team` 成员断言。
- M7 design R2 #3「三处 replace」与登记表「2」不一致（**修**）：实现为两处（per-test
  fixture 复用 `_pin_config_dir`）——比预估更少；design 清单 3 措辞已同步。

### 第二轮新发现处置（3 + 1，全部已修复）

- 断言方向反转致恒真（`str(home) not in pinned`——tmp_path 在 HOME 之下必真）→ 改为
  与真实 HOME 根直接比较（首轮自写缺陷，复审捕获，如实记录）。
- design 验证命令残留旧路径 `aixcoding/tests/service/skills` → 改 `aixcoding/tests/skills`。
- design 假设 3 引用 conftest 行号漂移 → 改函数名引用。
- configuration.md 备案判断成立（复审确认 0 命中）→ design R2 #10 加备案行（见 M1）。

### 变异自证说明

- 机制回归测试的锚定层级是「字段跟随 pin」；上游侧防护由污染回归命令（verification
  矩阵 #3，本机 HOME 实存 `hanhai-h5`，64 passed）承担——两者合并构成完整防线。

### 未修项

- 无 blocker/minor 未修。两处备案（M1 configuration.md 取消、design R2 #10 备案行）
  提请责任人签认时知悉。

### 实施期自纠（如实记录）

- 定制测试首版 2 处断言缺陷（无 runtime 场景误断言 HOME 树、次序测试未 fake 上游
  `user_agents_dir`）——首跑即暴露，当场修正；
- 机制回归测试首版 `skill_paths_module` import 缺失、断言两次方向写反（tmp_path 在
  HOME 之下的路径包含关系）——均由测试失败输出直接暴露，当场修正；
- 登记表初版不符合 `gen_customizations.py` 规范（id 格式、落点列混排、except 注释
  anchor 前缀不统一）——初检 26 错，按 guard-hooks 先例格式重写后通过。

## 2026-11-23 评审结论：通过（v4/v5 独立评审，1 轮；0 blocker + 1 minor 备案）

- 评审范围：v4（2026-11-18 安装存储纳入，提交 32a89d03）+ v5（2026-11-23 规范门字符集
  放宽，提交 3cba1a05）+ main 合并（30d7e9f9）+ PR#143 评审修复后的终态工作区。
  PR diff 11 文件（3 上游代码 + 1 定制代码 + 2 定制测试 + 5 批次文档）。
- 开发 AI：GLM-5.3 / CodeBuddy（v4/v5 实现）。
- 评审 AI：**Kimi-K3.1-pro / CodeBuddy**（独立会话，只读评审；与开发 AI 不同模型，
  满足 plan「双 AI 自审（换与主力开发不同的 AI）」要求）。
- 前置说明：本 AI 同时执行了 PR#143 peer review 的修复项（A1 函数私有化、minor 7/8
  重复收敛），故该三处不作为独立评审发现计入；评审对象为修复后终态。

### 检查项结论（8 项）

- **越权 / R2 对名**：上游 platform/conftest/loader 三文件全部改动行带
  `# AIxCoding skills:` 标记，与 design R2 清单第 2/3/12 项对名一致；v5 loader 两处
  （`VALID_NAME_RE` + 错误文案）对应登记 `skills-aixcoding-dirs:loader-name-charset`。
- **幻觉 API**：`Path.is_junction()` / `DirEntry.is_junction()`（3.12+，3.14 pin 可用）、
  `dataclasses.replace`、`os.scandir` 均为真实 API，无幻觉。
- **吞错边界**：`_real_subdirectory_paths` 吞 OSError 时必有 detail 日志（不静默）；
  `user_/cwd_aixcoding_skill_paths` 外层 except 记 detail 后 re-raise（不吞），上游
  adapter 的 swallow 契约不变。
- **Windows 路径语义**：根列表统一 `resolve()`；symlink/junction 双跳过；
  `entry.is_dir(follow_symlinks=False)`；`desktop_installed_skill_paths` 的 content_root
  已排除链接故无需再 resolve——一致。
- **v4 实现保真**：全环境×全账号枚举、`data_root` 兼作 user_container（legacy 无环境层
  布局）、`active-candidates.json` 不解析（D1 安装≠启用）与 design 一致。
- **v5 实现保真**：`VALID_NAME_RE` 仅加 `A-Z`，原合法名集合是严格子集（无收窄回归）；
  错误文案同步；`MAX_NAME_LENGTH` 及其余约束不动。
- **测试有效性**：v4 七用例（8-8f：枚举+排序 / legacy 布局 / hidden+symlink 双链接 /
  缺根不抛 / 开关关闭 / intellij&lt;desktop&lt;agents 次序 / 禁用仍发现反向锚）+
  `test_platform_redirect_covers_app_data_dir` 机制回归 + v5 双向锚（CamelCase 接受 /
  `Bad_Name` 拒绝）——断言方向核实无恒真，隔离为双 monkeypatch
  （`user_aixcoding_dir` + `desktop_app_data_dir`），不依赖上游 conftest 重定向。
- **上游测试影响面**（本机复跑）：`aixcoding/tests/skills` 27 passed；
  `tests/service/skills/test_loader.py test_adapter.py tests/foundation/platform`
  458 passed, 83 skipped——上游 `Bad_Name` 反例仍绿。

### 新发现 minor（1 条，备案，处置由责任人裁决）

- **N1 desktop 存储根枚举失败连累 hand-placed 根列表**：`skill_paths.py:168`
  `data_root.is_dir()` 未包 try/except（同函数 175 行 `content_root.is_dir()` 却有
  per-entry 隔离，实现内部不一致）。Python 3.14 `Path.is_dir()` 对 permission errors
  传播 OSError，将冒泡至 `user_aixcoding_skill_paths` 外层 except——**已收集的
  skills/market-skills/team 根随异常整体丢失**（会话不阻塞、detail 有日志，但用户级
  AIxCoding 技能全部缺席）。触发条件为 `<appData>/AIxCoding` 权限拒绝，罕见。
  建议最小修复：168 行包 try/except OSError → `return []`（与本函数
  「unreadable container yields no roots」docstring 契约一致），3 行。
  **2026-11-23 责任人授权修复**：按建议方案落地（`desktop_installed_skill_paths`
  数据根 `is_dir()` 包 try/except OSError → `return []`）；新增回归锚
  `test_desktop_data_root_permission_error_keeps_hand_placed_roots`（数据根
  PermissionError 时 hand-placed 根仍在、安装根为零）；复跑
  `aixcoding/tests/skills` **28 passed**，ruff/format 全绿。

### 未修项

- 无 blocker/minor 未修。N1 已于 2026-11-23 修复并留档（见上）。

## 2026-12-09 评审结论：通过（v6 独立子代理只读复审，0 blocker + 4 minor 已修复）

- 评审范围：loader 名称校验移除、上游 loader/adapter 测试、定制名称行为锚、手册与批次文档。
- 评审 AI：CodeBuddy `code-explorer` 子代理（独立会话，只读，medium thoroughness）。
- 结论：核心实现完整，未发现无关告警测试被削弱；4 条 minor 均已处置。

### Minor 处置

- **M1 用户手册仍宣称旧名称限制（已修）**：同步更新
  `aixcoding/manual/{en,zh-Hans}/guides/extensions/skills.md`，明确名称非空白、不限字符集/长度、
  无需与目录名一致。
- **M2 保留校验覆盖不足（已修）**：补充空/纯空白名称、描述 1024 与兼容性 500 字符边界、
  inline 空名称告警回归。
- **M3 plan 仍把 v5 阻塞写成当前状态（已修）**：标记为 v5/v6 已解决的历史阻塞，并补 v6 状态。
- **M4 需求/测试计划文档遗漏（已修）**：requirements 补全测试与手册文件，test-plan 头部更新到 v6。

### 验证与未修项

- 直接相关套件通过；ruff、format、ty 三平台、定制登记对账通过。
- architecture wait-manifest 漂移仍未处理，与本改动无关，见 verification.md v6 矩阵。
- 无本改动 blocker/minor 未修。

## 2026-12-11 评审处置：通过（v6 增量评审，0 blocker，3 项已处置）

- 评审范围：v6 增量——取消技能名称检查及其对应的加载告警。
- 评审 AI：开发与评审出自同一 GLM 会话（ZCode），不是独立模型；评审用两个无共享上下文的
  只读子代理分别追查技能名的运行时消费方与 UI 渲染，结论逐条对源码复核。
- 结论：实现方向正确，文件技能任意非空可打印字符串名称可加载且不再因名称产生 `skill_load_error`；
  含标记语法的名称（`[/red]`、`[@click=app.quit]go` 等）在 TUI 与 headless 各渲染点均按字面渲染
  （该「按字面渲染」结论仅覆盖 markup 语法；控制字符/孤立代理项由 2026-12-11 独立 peer review
  收紧，见下节）。

### 处置清单

| # | 发现 | 处置 |
|---|---|---|
| 1 | 「inline 与文件技能行为一致、同时生效」与实现不符：inline 技能经 profile YAML 加载时先过 profile loader 的 `_SKILL_NAME_RE`，不合规时整份 profile 加载失败，v6 未改变它 | 更正 design 头部 v6 说明、R12 记录⑥、备选表 E4 与 test-plan，明确 v6 的对象是由 frontmatter 加载的文件技能；删除直构 `SkillsConfig` 路径的 inline 下划线用例（它与上游 `test_load_inline_skill_rejects_non_spec_name` 对同一名称给出相反期望，易误导） |
| 2 | 适配层验收用例带 `integration` 标记，CI 与 Smart Test 的默认范围均不执行 | 定制行为锚补 `test_provider_loads_skill_without_a_load_warning`（参数化 3 例）与 `test_provider_still_warns_for_invalid_skill_metadata`，随 Custom tests 执行；design 验证命令与 test-plan 同步标注 |
| 3 | verification v6 矩阵第 8 行与本文件「验证与未修项」的一句写成了对既有记录的改写，并带有与技能名称检测无关的批次描述 | 两处只保留与本批有关的内容；复验记录重写为 verification.md「合并前复验」；本节以追加方式记录 |

责任人决定（2026-12-11）：用户手册两页（`aixcoding/manual/{en,zh-Hans}/guides/extensions/skills.md`）
中 `name` 要求的更新移出本 PR，两页恢复为基线内容；2026-12-09 评审 M1 的手册更新不随本 PR 交付。

### 验证与未修项

- 见 verification.md「合并前复验（2026-12-11）」。
- 无本改动 blocker / minor 未修。

## 2026-12-11 独立 peer review 处置：Request Changes（已按裁决落地）

- 评审对象：v6 增量（评审基线 f45b4356），v6 增量的首道独立评审；上游接触面 3 文件逐行过目，
  R2/R3/closure/登记对账实跑全 OK，验证证据抽查复现（228 passed / 10 skipped / 13 deselected）。
- 裁决（责任人 2026-12-11）：B1 走 (a) 补边界声明；B2 并入并收紧校验。开发与评审同源盲区已由
  本道独立评审补上（上节 2026-12-11 结论行的「按字面渲染」未覆盖控制字符）。

### Blocker 处置

- **B1 `/名` 调用路径未覆盖（选 a：补边界声明）**：`input_refs.py:13` 与
  `app/tui/widgets/chrome/commands.py:19` 的正则 `^[/\uff0f]([A-Za-z][A-Za-z0-9_-]*)` 为上游既有
  实现，v6 未改动。含空格/中文/`/`/前导连字符的名称可加载但无法以 `/名` 唤起且静默无提醒。
  处置：design 假设 12 补边界声明、requirements 约束节同步；不改代码（v6 验收条件 11 只承诺
  「可加载」，未承诺「可 `/名` 调用」；如需支持另立批次扩 R2）。
- **B2 控制字符与 bool 放行（并入修复）**：`name: true`→`'True'`、`"a\x1b[31mred"`、
  `"a\x00b"` 原样进 `Skill.name`；`provider.py` 的 `RuntimeSkillDetails.name` 未过
  `surrogate_safe_text`。处置：`validate_skill_metadata` 拒绝非可打印名称（`isprintable()`），
  `load_file_skill` 拒绝非字符串标量名称，`provider.py` 补 `surrogate_safe_text`；补回归用例。
  已核无路径注入（全仓无 name 拼路径），安全边界不变。

### 建议处置

1. self-review 渲染结论措辞收窄至 markup 语法（见上节 2026-12-11 结论行）。
2. 用户文档 `docs/{en,zh-Hans}/guides/extensions/skills.md:137` 名称规则未同步——不在本批，
   记 PR 描述跟进批次（`aixcoding/manual/` 两页已由责任人 2026-12-11 决定移出本 PR）。
3. `test_adapter.py` v6 改动补 1 行 AIxCoding marker——已补并登记
   `skills-aixcoding-dirs:test-adapter-name-freedom`（不再借 C186 文件级判定）。
4. 合并前同步主干（落后 main_aixcoding_cli 6 提交，无冲突）——留待合并前执行。

### 验证

- `gen_customizations.py --strict`：151 rows / 231 markers / 0 warning 通过。
- `pytest aixcoding/tests/skills -n0`：19 passed（含新增 control/non-string 拒绝锚）。
- `pytest tests/service/skills/test_loader.py -n0 -k "control_character_name or non_string_name"`：
  7 passed。
- 无本改动 blocker / minor 未修；design 因 R2 清单新增第 14 项、登记表计数变更，需责任人重签。
