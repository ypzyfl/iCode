# 验证记录：aixcoding 技能目录自动加载（skills-aixcoding-dirs）

> 活文档。全部命令于 2026-11-09 在开发机（Windows，Python 3.14.8，本机 HOME 实存
> `~/.aixcoding/skills/hanhai-h5`）实际执行；输出摘要如实摘录。

## 代码实施后的验证矩阵

| # | 验证项 | 命令 | 结果 |
|---|---|---|---|
| 1 | 冒烟：默认配置根列表 | `uv run python -c "..._collect_skill_paths(SkillsConfig())..."`（重定向读回） | 6 根齐：`%APPDATA%\chrys\skills`、`.aixcoding\skills`、`.aixcoding\market-skills`、`.aixcoding_intellij\{skills,market-skills}`、`.agents\skills`；次序符合 v3（team 根本机容器不存在故为空，cwd 根需 runtime 正常缺省） |
| 2 | 定制套件 | `uv run pytest aixcoding/tests/skills -n0 -q -p no:cacheprovider` | **17 passed**（含机制回归 `test_platform_redirect_covers_aixcoding_dir`） |
| 3 | 污染回归（本机 HOME 实存技能） | `uv run pytest tests/service/skills/test_adapter.py tests/orchestration/workflows/test_agent_parity.py -n0 -q` | **64 passed, 1 skipped**（既有平台跳过）——机制性隔离生效 |
| 4 | 直接相关上游面 | `uv run pytest tests/service/profiles/agents tests/foundation/platform tests/service/skills -n0 -q` | **776 passed, 84 skipped** |
| 5 | 架构套件 | `uv run pytest tests/architecture -n0 -q -p no:cacheprovider` | 全绿（exit 1 为本机临时目录 safe-delete 批量确认副作用，非测试失败；两次复跑输出均无 F/FAILED） |
| 6 | ruff check | `uv run ruff check <9 个代码文件>` | 0 error（初检 SIM105 已按建议改 `contextlib.suppress`） |
| 7 | ruff format | `uv run ruff format --check <代码文件 + 5 个 md>` | 全绿（测试文件初检 6 处签名折行已 format） |
| 8 | ty 三平台 | `uv run ty check --error-on-warning --python-platform {win32,linux,darwin} src/chrys` | 三平台全绿（junction 修复后复跑 win32 仍绿） |
| 9 | 登记对账 | `uv run python aixcoding/tools/gen_customizations.py --strict` | OK — 110 行登记 / **151 marker** 全对账（本批 9 marker；初检 26 错全部为登记表格式，已修；编号历经两轮撞号重编——C143-C146 撞 upstream-merge-v0.35.1、C147-C157 撞并行合入批次，终编 C158-C171，见 PR107 评审与表 14） |
| 10 | R2 审批对账 | `uv run python aixcoding/tools/check_r2_diff.py --base HEAD` | 本批全部上游改动文件 **approved**（4 docs + platform/conftest/adapter/schema/loader）；ERROR 项全部为**批次前遗留的工作区 untracked 杂物**（`.codebuddy/pr64_*`、`pr87_*` 评审探针、`.workbuddy/`、`.zcodeignore`、`review_scope_pr69.txt`、`util/build-linux-arm64-dev.yml`、`制品/*` 离线包），非本批引入，按 R6 未动，待责任人裁决清理 |
| 11 | 文档校验 | `uv run python aixcoding/tools/check_docs.py` | OK（23 ADR / 32 design） |
| 12 | R3 marker 门（CI 复跑补验） | `uv run python aixcoding/tools/check_r3_markers.py --base $(git merge-base origin/main_iCode HEAD)` | 5 个 docs 文件改动行补 `<!-- AIxCoding skills: … -->` 各 1 处（登记 C167-C171，本批 marker 9→14），补跑 OK；首轮 govern 在 gen_customizations 撞号处提前终止，R3 未暴露——两道门须同跑 |
| 13 | 登记对账（复跑） | `uv run python aixcoding/tools/gen_customizations.py --strict` | OK — 111 行登记 / **152 marker** 全对账（含 C167-C171 docs 补登） |
| 14 | 第二轮撞号重编（CI 复跑补验） | `gen_customizations.py --strict` 于 merge(main_aixcoding_cli@9d824cb5, head) 模拟树复跑 | main_aixcoding_cli 在两轮推送间合入 logo-branding（C147-C152）/llm-keyless-sdk-auth（C153）/user-manual（C154-C157，PR#111），本批 C147-C160 全段撞号——整体后移为 **C158-C171**（占号快照 = main_aixcoding_cli@9d824cb5 最大 C157）；本批 14 号终编：挂点 C163-C166、platform C158、conftest C159-C160、schema C161、loader C162、docs C167-C171 |

## 上游 Smart Test 全量说明（环境限制，如实记录）

`scripts/chrys_test.py --smart --paths <13 文件>`：**34797 passed, 62 failed, 743 skipped**。
62 个失败经取证为**本机环境性既有失败**，与本批无关：

- 实证：`test_windows_long_search_roots_*` 失败栈为 `WinError 206 文件名或扩展名太长`——
  测试刻意构造超长目录树，而本机 pytest 临时根 `...\Temp\pytest-of-李海潮\...` 含中文用户名，
  路径预算被占用必然触顶；同类失败覆盖 NUL 文件 walk、安装脚本路径、长 activation id——
  全部位于本批未触达的模块（tools/search、app/install、workflows 存储等）。
- 本批直接触达面的对应上游套件（矩阵 #3、#4、#5）独立全绿。
- CI PR gates（英文环境 + 长路径启用）为该 62 项的权威判定环境。

## AI 评审轮次

| 轮次 | 评审方 | 结论 | 处置 |
|---|---|---|---|
| 第一轮 | 独立评审 AI（CodeBuddy 子代理，只读，very thorough） | 1 blocker + 6 minor + 14 项核对通过 | 全部处置（见 self-review.md） |
| 第二轮 | 独立复审 AI（同上，增量复审） | 修复项通过；新发现 3 小项（断言方向反、design 验证命令旧路径、行号漂移）+ configuration.md 备案判断成立 | 全部修复；复跑全绿 |
| 第三轮（v4/v5） | Kimi-K3.1-pro / CodeBuddy（独立会话，与开发 AI 不同模型） | 0 blocker + 1 minor 备案（N1 desktop 根枚举失败连累 hand-placed 列表） | N1 备案待责任人裁决（见 self-review.md） |

## v4/v5 验证矩阵（2026-11-23 复跑）

> 全部命令于 2026-11-23 在开发机（Windows，Python 3.14.8）实际执行，执行时点为
> PR#143 评审修复（A1 函数私有化 + minor 7/8 重复收敛）后的终态工作区；
> 合并 `origin/main_aixcoding_cli@b591daa2`（PR#139/#141）后数字。

| # | 验证项 | 命令 | 结果 |
|---|---|---|---|
| 1 | 定制套件（v4 七用例 + app_data_dir 机制回归 + v5 双向锚） | `uv run pytest aixcoding/tests/skills -n0 -q -p no:cacheprovider` | **27 passed**（v3 基线 17 → +7 v4 用例 +1 机制回归 +2 v5 字符集） |
| 2 | 上游直接相关面（含 `Bad_Name` 反例） | `uv run pytest tests/service/skills/test_loader.py tests/service/skills/test_adapter.py tests/foundation/platform -n0 -q -p no:cacheprovider` | **458 passed, 83 skipped**——字符集放宽后上游反例仍绿 |
| 3 | ruff check / format | `uv run ruff check <3 修改文件>`；`ruff format --check <同上>` | 0 error；格式全绿 |
| 4 | ty 三平台 | `uv run ty check --error-on-warning --python-platform {win32,linux,darwin} src/chrys` | 三平台全绿 |
| 5 | 登记对账 | `uv run python aixcoding/tools/gen_customizations.py --strict` | OK — **108 行登记 / 159 marker / 0 warning**（与 peer review 复跑一致；v4/v5 commit message 中的 115/162、116/164 为当时基线数字，merge 后漂移属正常） |
| 6 | 文档校验 | `uv run python aixcoding/tools/check_docs.py` | OK（27 ADR / 49 design / 48 self-review） |
| 7 | Peer review 独立复跑（评审方留证） | 同 #1/#2 子集 + #5 + #6 | 27 passed；115 passed, 8 skipped（test_loader+test_adapter 子集）；--strict OK；check_docs OK |
| 8 | N1 修复回归（2026-11-23 授权修复后） | `uv run pytest aixcoding/tests/skills -n0 -q -p no:cacheprovider` | **28 passed**（+N1 锚：数据根 PermissionError 不连累 hand-placed 根）；ruff/format 全绿 |
| 9 | 本机冒烟（真实桌面端存储，plan v4 待办补验） | 实机调用 `desktop_installed_skill_paths()` + `load_file_skill` | 发现 1 安装根（`development` 环境 × 1 账号）；3 个真实驼峰技能 **Prompt-Engineering-Handbook / React-Code-Standard / Vue-Migration-Guide** 全部被发现且经 `load_file_skill` 返回 `Skill`——v5「扫得到、用不了」阻塞实证解除 |
| 10 | 污染回归（本机实存技能，plan v4 待办补验） | `uv run pytest tests/service/skills/test_adapter.py tests/orchestration/workflows/test_agent_parity.py -n0 -q` | **67 passed, 1 skipped**——本机实存技能未污染上游测试 |
| 11 | CI 失败修复（PR#143 Custom tests 两平台 1 failed） | `uv run pytest aixcoding/tests/logging_coverage -n0 -q`；全量 `aixcoding/tests` | 根因：minor 8 文案改动撞 PR#141 锚定 `test_skills_team_permission_error_logged_detail`（断言「团队技能目录枚举失败」）→ `_real_subdirectory_paths` 加 `log_label` 语境参数，team 保持原文案、desktop 环境/账号目录各自语境；**logging_coverage 28 passed**。全量本机 856 passed, 23 failed——23 个失败全部为 `internal_installer` 的 `*-pwsh` 用例（`shutil.which("pwsh")` 为 None，**本机未装 PowerShell Core**，CI runner 有 pwsh 故全过），与本批无关 |

## v6 验证矩阵（2026-12-09）

| # | 验证项 | 命令 | 结果 |
|---|---|---|---|
| 1 | 技能直接相关面 | `uv run pytest tests/service/skills aixcoding/tests/skills -n0 -q -p no:cacheprovider` | 完整套件 exit 0；直接相关子集 **140 passed, 9 skipped**；新增边界子集 **9 passed, 132 deselected** |
| 2 | ruff check | `uv run ruff check <4 个修改的 Python 文件>` | 全绿 |
| 3 | ruff format | `uv run ruff format --check <4 个修改的 Python 文件>` | 全绿 |
| 4 | ty 三平台 | `uv run ty check --error-on-warning --python-platform {win32,linux,darwin} src/chrys` | 三平台全绿 |
| 5 | 定制登记对账 | `uv run python aixcoding/tools/gen_customizations.py --strict` | OK — 214 行登记 / 294 marker / 0 warning |
| 6 | 上游 Smart Test | `uv run python aixcoding/tools/verify.py --upstream-smart --paths <3 个上游文件>` | 测试层 **775 passed, 84 skipped**；architecture **8 failed, 387 passed**，失败为既有 wait-guard/manifest 漂移，与本改动无关 |
| 7 | 完整 fork verify | `uv run python aixcoding/tools/verify.py --smart --paths <4 个 Python 文件>` | 未通过：本机缺 `pwsh`、Windows 无 symlink 权限，且 verify 输出遇 GBK 编码异常；非技能测试失败 |
| 8 | 文档闭环 | `uv run python aixcoding/tools/check_docs.py --closure` | 本批文件无新增错误；当时的整体失败与本次改动无关，本 PR 分支上的复验见下方「合并前复验」 |
| 9 | 用户文档 | 更新 `aixcoding/manual/{en,zh-Hans}/guides/extensions/skills.md` | 名称要求与 v6 实现一致 |

## 合并前复验（2026-12-11，v6 评审处置后）

> 评审处置（见 self-review.md「2026-12-11 评审处置」）后的终态工作区，于 2026-12-11 在
> Windows / Python 3.14.10 上实际执行。
> 本 PR 不含用户手册改动（责任人 2026-12-11 决定）；上方 v6 矩阵第 9 行记录的是 2026-12-09
> 当时的动作。

| # | 验证项 | 命令 | 结果 |
|---|---|---|---|
| 1 | 技能直接相关面（CI 同款 marker 范围） | `uv run pytest tests/service/skills aixcoding/tests/skills -n0 -q -p no:cacheprovider -m "not integration and not gc_calibration"` | **228 passed, 10 skipped, 13 deselected**。被反选的 13 条带 `integration` 标记，其中包括上游适配层用例 `test_create_provider_loads_file_skill_with_name_directory_mismatch`；适配层的无告警断言由定制行为锚在 CI 默认范围覆盖（#2） |
| 2 | 定制名称行为锚 | `uv run pytest aixcoding/tests/skills/test_skill_name_charset.py -n0 -q -p no:cacheprovider -m "not integration and not gc_calibration"` | **12 passed**（loader 层 8；适配层 4：目录名不一致、含空格、中文名均无加载告警，无效元数据仍告警） |
| 3 | 技能直接相关面（不带过滤） | `uv run pytest tests/service/skills aixcoding/tests/skills -n0 -q -p no:cacheprovider` | **241 passed, 10 skipped** |
| 4 | 行为锚变红验证 | 临时副本把常开技能根指向含无效技能的目录，跑 #2 的适配层正向锚 | 3 条全部在 `warnings == []` 上失败并报出 `skill_load_error`，证明断言在观察告警通道 |
| 5 | ruff check / format | 仓库标准两条命令；`uv run ruff check aixcoding/`、`uv run ruff format --check aixcoding/` | 全部通过（3001 files / 553 files already formatted） |
| 6 | ty 三平台 | `uv run ty check --error-on-warning --python-platform {win32,linux,darwin} src/chrys`，定制源码目录同跑 | 六次全部通过 |
| 7 | 定制登记对账 | `uv run python aixcoding/tools/gen_customizations.py --strict` | OK — 149 行登记 / 228 marker / 0 warning |
| 8 | 文档校验 | `uv run python aixcoding/tools/check_docs.py`；`--closure` | 均通过 |
| 9 | R2 / R3 / 导入边界 | `check_r2_diff.py`、`check_r3_markers.py`（`--base` 取 `git merge-base origin/main_iCode HEAD`，与 CI 同）、`check_import_boundaries.py` | 均通过。R3 以 `main_aixcoding_cli` 为 base 单独跑会报 `test_adapter.py` 的 v6 增量无标记：该门按文件判定，CI 不使用这个 base，design R2 清单第 13 项已记录该文件不带定制 marker |
| 10 | 定制测试全集 | `uv run pytest aixcoding/tests -m "not integration and not gc_calibration"`（CI Custom tests 同款） | **1497 passed, 58 skipped, 39 failed**。39 个失败均为本机环境限制：21 条要求 PowerShell Core，12 条要求符号链接权限，6 条依赖本机不存在的 Git Bash 目录布局；全部位于 internal_installer / packaging / telemetry 三个与技能无关的目录，本 PR 未改动它们 |
| 11 | 上游 Smart Test | `uv run python scripts/chrys_test.py --smart --paths <本 PR 改动文件>` | tests 层 **781 passed, 84 skipped**（exit 0）；architecture **7 failed, 387 passed**——7 个失败均为 `test_screen_wait_guard_rejects_a_type_only_wait` 的 Windows 路径分隔符断言（期望 `tests/test_bad\.py`，实报 `tests\test_bad.py`），该测试与被测守卫均不在本 PR 改动内，属本机既有失败 |

## 合并前复验（2026-12-11，peer review 处置后，基线 eede3d6d）

> 2026-12-11 独立 peer review（Request Changes）处置后的复验，于 2026-12-11 在
> Windows / Python 3.14.10 上实际执行；基线为处置提交 eede3d6d。
> 处置内容见 self-review.md「2026-12-11 独立 peer review 处置」。上节「合并前复验（v6 评审处置后）」
> 保留为历史记录——其第 9 行关于 test_adapter.py v6 增量无 marker 的说明已被本轮建议 3 修复取代
> （新增 `test-adapter-name-freedom` marker）。

| # | 验证项 | 命令 | 结果 |
|---|---|---|---|
| 1 | 技能直接相关面（CI 同款 marker 范围） | `uv run pytest tests/service/skills aixcoding/tests/skills -n0 -q -p no:cacheprovider -m "not integration and not gc_calibration"` | **242 passed, 10 skipped, 13 deselected** |
| 2 | 技能直接相关面（不带过滤） | `uv run pytest tests/service/skills aixcoding/tests/skills -n0 -q -p no:cacheprovider` | **255 passed, 10 skipped** |
| 3 | 定制名称行为锚 | `uv run pytest aixcoding/tests/skills/test_skill_name_charset.py -n0 -q -p no:cacheprovider` | **19 passed**（新增控制字符 ×3 与非字符串标量 ×4 拒绝锚） |
| 4 | ruff check / format | `uv run ruff check <5 个改动 Python 文件>`；`uv run ruff format --check <同上>` | 全绿 |
| 5 | 定制登记对账 | `uv run python aixcoding/tools/gen_customizations.py --strict` | OK — 151 行登记 / 231 marker / 0 warning |
| 6 | 文档校验 | `uv run python aixcoding/tools/check_docs.py --closure` | OK |
| 7 | R2 / R3 / 导入边界 | `check_r2_diff.py --base main_aixcoding_cli`；`check_r3_markers.py --base main_aixcoding_cli`；`check_import_boundaries.py` | 均通过（R3：upstream_changed=4，marker_checked=4，exempt=3） |
| 8 | ty 三平台 | `uv run ty check --error-on-warning --python-platform {win32,linux,darwin} src/chrys` | 评审方复跑确认全过（本轮未本地重跑） |

> 备注（非阻塞，登记）：`isprintable()` 除控制字符外还拒绝 NBSP、零宽空格、ZWJ 等非可打印字符，
> 比错误文案「must not contain control characters」更严；NBSP 被拒时消息中的名字看似正常。此为
> 已知边界，design R12 记录⑥ 已以「`isprintable()` 为假」登记其实现口径；文案是否进一步收窄由责任人裁决。
