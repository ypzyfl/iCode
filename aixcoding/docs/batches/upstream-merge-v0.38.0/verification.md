# 验证记录：追上游 v0.38.0（upstream-merge-v0.38.0）

> 活文档：命令 + 输出摘要（R7 落盘形态），追加不删旧。环境配方：`PYTHONPATH=`（清空）、
> `PYTHONUTF8=1`、Git Bash 大写盘符路径；`.venv` Python 3.14.10 / uv 0.13.7。

## 1. 升级前基线（2026-11-30）

| 检查 | 结果 |
|---|---|
| `gen_customizations.py --strict` | **130 登记行 / 205 marker / 22 design / 24 退役 / 0 warning** |
| `check_docs.py` | OK（32 ADR / 53 design / 52 self-review） |
| `uv sync --frozen --dry-run` | 发现 `.venv` 残留 `chrys==0.28.1`，sync 后对齐 |
| `git merge-tree --write-tree HEAD main_iCode` | 树 `c2c16406`，19 文件 / 27 hunk 冲突 |

## 2. 开工裁决与签认链

| 时间 | 事项 |
|---|---|
| 2026-11-30 | 开工判定单：A 完整管线；目标 `1fe4b1cd`；目录 `upstream-merge-v0.38.0`；手册解耦沿用；merge 停冲突态 |
| 2026-11-30 | 第一轮外部评审（Deepseek-V4-Pro）：发现 1【严重】`initialization_build.py` 语义冲突 → D 组 + D1；发现 2 参照对象改 `99e1c3a6`；发现 3 smart→full 预期。三项全部采纳 |
| 2026-11-30 | 复审（同评审 AI）：通过；建议 1 最小复现先行 → 采纳；建议 2 表述 → 采纳 |
| 2026-11-30 | 责任人签认 design（裁决：①`C053` 退役 ②D1 批准 ③anchor 文字不修订） |
| 2026-11-30 | 解围栏后 `--strict` 报 `malformed id`：`SEMANTIC_ID_RE` 不接受点号 + 工具强制前缀==目录名，升级批次目录带版本点号 → 新式 id 结构性不可用（前 4 个升级批次全用 `C###`）。呈报 A/B/C → **裁决 A**：D1 改 `C181`，去 marker 后缀 |
| 2026-11-30 | 责任人重签 design（登记行 id 变更） |
| 2026-11-30 | 授权 `git merge 1fe4b1cd`（第一条 git 写操作） |

## 3. 合并（2026-11-30 21:39）

```
git merge 1fe4b1cd01b2e56f049db39d16af2ba4aad381fe
→ Automatic merge failed; fix conflicts and then commit the result.  (exit 1，预期)
MERGE_HEAD = 1fe4b1cd；merge-base = 2fd777f6（= design 预期）
UU 19 文件（与预演清单逐文件一致）；其余 ~1200 文件 auto-merge 暂存
```

## 4. 冲突处置（27 hunk + D1 + C1）——按 design A/B/C/D 四组

| 组 | 文件 | 处置 | 偏离 design 之处 | marker |
|---|---|---|---|---|
| A1 | `engine/build/construction.py` | 并存两 import；**删除**我方侧残留的 `from chrys.foundation.models.workspace import Workspace`（上游已删且文件零引用） | 无（design A1 未提及该残留行，属"接受上游删除"原则内） | 2 ✓ |
| A2 | `orchestration/session_host.py` | 保留 `GatewayQueueStatus` import，接受上游删除 `session_ids` import（上游新文件体零引用，保留即 F401） | 无 | 2 ✓ |
| A3 | `service/llm/clients.py` | `*` 后：上游 `request_role`/`request_scope`，再接我方 `on_queue_status`（变为 keyword-only；全仓调用方均关键字传参，已核实） | 无 | 5 ✓ |
| A4 | `app/cli/progress.py` | 并存两 import | 无 | 6 ✓ |
| A5 | `app/acp/server.py` | 两 hunk 并存 import | 无 | 5 ✓ |
| A6 | `widgets/chat/panel.py` | (a) import 恢复为 `QueueNoteChanged, waits_after`；**不含 `WaitingRow`**——上游 0.38.0 新文件体零引用（`_transcript_end` 的 `isinstance(entry, WaitingRow)` 已被上游移除）；(b) `_turn_waits` 采用上游新算法整体，`agent_running` 检查后重放 `queue_note` 短路分支；(c) `on_queue_note_changed` 完整重放于 `_turn_waits` 之后、`_waiting_occurrence` 之前 | **有**：design A6(a) 写"恢复 `QueueNoteChanged, WaitingRow, waits_after`——需先核对"，核对结果为否，按核对结果执行 | 2 ✓ |
| A7 | `tests/.../test_prompt_shortcut_send.py` | 与 A3 同形并存 | 无 | 1 ✓ |
| B1 | `tui/app.py` | 上游 if/else（`load_all_readonly` 分支）+ 我方 catalog 同步块移到其后；marker 注释正文 `before the registry loads` → `before the model registry loads`（锚前缀 `AIxCoding catalog: startup sync + poll wiring` 未动） | 注释正文微调（位置语义随移位更新） | 2 ✓ |
| B2 | `screens/main/commands.py` | 我方 2 无默认值字段在上游 4 带默认值字段之前 | 无 | 5 ✓ |
| B3 | `screens/main/screen.py` import | 上游块 + 我方 `queue_cancel_button` import | 无 | 8 ✓（含 B4） |
| B4 | `screens/main/screen.py` `on_unmount` | 我方登录任务取消块 + 上游 `_release_history_selection()` | 无 | — |
| B5 | `context/providers/context_management.py` | **`C053` 退役**：文件 = 上游原文（`git diff 1fe4b1cd -- <file>` 为空） | 无（按裁决） | 0 ✓ |
| B6 | `context/providers/documentation.py` | 上游原文 + `APP_DISPLAY_NAME` import + 4 处 `iCode`→`{APP_DISPLAY_NAME}` + 2 marker | 无 | 2 ✓ |
| B7/B8 | `builtins/{Code,QA}.yaml` | 上游原文 + `named "AIxCoding"` + marker | 无 | 2/2 ✓ |
| B9 | `skills/adapter.py` prompt | 上游压缩文案 + `{app}` 占位 | 无 | — |
| B10 | `skills/adapter.py` docstring | 保留我方 scan-order 句式 | 无 | — |
| B11 | `skills/adapter.py` `_prepare_skill_paths` | 采用上游新结构（`_prepare_skill_paths` 拆分 + `workdir_skills_enabled`）；我方 `.aixcoding/skills` docstring 说明不插入（上游新 docstring 较短） | 无 | 5 ✓（含 C057） |
| B12–B14 | 3 测试文件 | 上游新断言 + 品牌替换 | 无 | 1/2/8 ✓ |
| C1 | `tests/architecture/trajectory_wait_manifest.json` | 上游版本为基础跑守卫 `python -m tests.support.trajectory_wait_inventory` 重生成（6305→6459 行；3221 waits / 71 reopened 全为 `aixcoding.*`，规则与我方 HEAD 一致：63 个 aixcoding 等待点零差异） | 无 | — |
| **D1** | `tests/support/initialization_build.py` | `from typing import Any` + `on_queue_status: Any = None` + marker（**`C181`**） | 无 | 1 ✓ |
| **B11-附** | `aixcoding/tests/skills/test_aixcoding_skill_paths.py:175/214` | `project_skills_enabled=` → `workdir_skills_enabled=`（2 行；跟随上游更名；定制目录文件不占 R2；design 假设表 B11 行预见的 `TypeError` 对策） | 定制目录内的机械适配，design 未单列 | — |

**终态校验**：全仓 `^<<<<<<<`/`^>>>>>>>` 零残留；19 文件 + D1 marker 计数逐一对 design 预期列（19/19 OK）；
auto-merge 文件存活：`pyproject.toml` 8 / `AGENTS.md` 5 / `waiting_row.py` 3；触碰的 18 个 `.py` `py_compile` 通过。

## 5. 结构层门禁（merge 后、commit 前）

| 检查 | 结果 | 说明 |
|---|---|---|
| `gen_customizations --strict` | **130 行 / 205 marker / 23 design / 25 退役，0 error / 0 warning** | 精确 = design 预测终态（−1 `C053` +1 `C181`）。`C053` 退役行已移入 `branding-and-command/design.md` 退役记录小节 |
| `check_docs.py` | OK | — |
| `check_docs --closure` | 2 error：本批次缺 `verification.md`（本文件）/ `self-review.md` | 阶段 4 产出，预期态 |
| `check_import_boundaries.py` | OK（1348 文件） | — |
| `check_r2_diff` / `check_r3_markers` | **未在此时点判定** | HEAD 仍为 merge 前 `a0529a56`，`base..HEAD` 把上游 1263 文件算作我方改动（1142 error 全为上游带入）。须在 merge commit 后以 `2fd777f6` 为 base 复跑（v0.35.2 批次"R2/R3 add 后终态复跑"同序列） |
| `ruff check --no-fix`（17 触碰 .py + `aixcoding/`） | All checks passed | 注：`pyproject.toml:180` `fix = true` 为上游既有配置，`ruff check` 默认自动修复；曾误将 2 个 `.yaml` 显式传入 ruff（"2 fixed" 为误解析产物，已核实两 yaml 与上游仅差我方 2 行且 `yaml.safe_load` 正常）；此后 ruff 仅对 `.py` 调用 |
| `ruff format --check` | 18 文件 + `aixcoding/` 489 文件 already formatted | — |
| `uv sync --frozen` | OK；`icode-tui 0.38.0` editable；`lxml 6.2.0` 可导入 | 依赖钉版对齐 |

## 6. 语义层：D1 最小复现（先于全量，复审建议）

```
uv run pytest tests/app/acp/test_workspace_sessions.py tests/app/cli/test_initialization.py \
            tests/app/acp/test_initialization.py -q
→ 59 passed, 9 skipped in 173.21s
```

`99e1c3a6` 回归报告 §3.1 的典型失败点全绿；`on_queue_status` TypeError 清零。

## 7. 语义层：全量 `verify.py --smart`（2026-11-30 21:51–22:13，22 分钟）

```
Smart Test found 2702 changed path(s)
Smart Test escalated to --full: global test environment or configuration changed:
  .python-version, pyproject.toml, tests/conftest.py, uv.lock          ← 与 99e1c3a6 报告 §2.3 一致

Summary: FAILED (exit 1)
  tests         24 failed, 41536 passed, 842 skipped (1153.54s = 0:19:13)
  architecture  not run: the suite above failed
Fork verify Summary: FAILED (exit 1)
  custom    11 failed, 1105 passed, 56 skipped (28.35s)
```

**与 `99e1c3a6` 对比**：128 失败 → **35 失败**；日志中 `on_queue_status` 出现 **0 次**（D1 根因清零）。
日志：`/tmp/verify_smart_0380.log`（临时）。

### 7.1 失败归因（design 预置归因表口径）

| # | 类别 | 测试 | 数量 | 定性 | 处置 |
|---|---|---|---|---|---|
| ① | 本机环境 | 定制 `telemetry/test_binary_cd.py::test_resource_package_preserves_binary_and_build_facts` | 6 | `99e1c3a6` 报告 §6 类别②在案（Git Bash `ucrt64\bin\bash.exe` 路径推导；"Use Git Bash explicitly, avoiding the Windows WSL launcher"） | 记录在案，不改代码 |
| ② | 本机环境 | 上游 `test_install_scripts.py::test_install_ps1_*` | 8 | `99e1c3a6` 报告类别④同款（`TypeError: can only concatenate str (not "NoneType")`，失败路径 `stdout/stderr=None`）；上游 CI 绿、本机沙箱 `wsl.exe` 拦截 | 记录在案；报告 §5 第 4 条待定性项 |
| ③ | 本机环境 | 上游 `test_worker_bytecode.py` ×7 + `test_package_trust.py` ×1 | 8 | 单跑（无并发）仍 8 failed；测试文件上游区间**零提交**、被测 workflow 模块**零 `aixcoding` 引用**、走独立子进程 `.venv/Scripts/python.exe`；**上游 `1fe4b1cd` 的 `CD — v0.38.0 (all)` run #29 `success`**（含 Windows shard，GitHub API 核实）→ 本机 `.pyc`/mtime 精度类 | 记录在案，不改代码 |
| ④ | **真实合并缺口（品牌断言遗漏）** | 上游 `tests/app/cli/test_workspace_cli.py:46`（`run: icode workspace add-folder`）、`test_workspaces.py:415`（`"icode run"`）、`test_fork_session_dialog.py:128,130`（`f"icode -s {fork_id}"`）、`tests/service/workspaces/test_registry.py:192`（`newer version of iCode`） | 4 | 均为上游 0.36–0.38 **新增**的硬编码 `icode`/`iCode` 断言，与我方 `APP_COMMAND="aixcoding-cli"`/`APP_DISPLAY_NAME="AIxCoding"` 品牌定制冲突 | **R2 增补报批**（上游 `tests/`，见 §8 待裁决 1） |
| ⑤ | **真实合并缺口（上游新测试 × 既有定制）** | 上游 `tests/service/skills/test_adapter.py::test_workspace_skill_paths_follow_workspace_gates_and_keep_unspecified_list` | 4 | 上游新增测试精确断言 `_collect_skill_paths` 返回列表；`_isolate_auto_skill_dirs` 重定向了 `config_dir`/`user_agents_dir`（隔离了我方 HOME 级 `.aixcoding` 根），但 **cwd 级 `cwd/.aixcoding/skills`**（`auto_load_aixcoding_cwd_skills` 默认 True，读 `runtime.cwd`）不受 `config_dir` 重定向影响 → 列表多一项 | **R2 增补报批**（见 §8 待裁决 2）；触及 `skills-aixcoding-dirs` 批次"上游测试不因定制变红"的设计承诺 |
| ⑥ | **真实合并缺口（定制包 × 上游签名漂移）** | 定制 `llm_call_interception/test_installer.py::test_install_is_idempotent_and_preserves_factory_signature` | 2 | 上游 0.38.0 给 `_build_profile_http_client` 新增 `follow_redirects: bool = True, enable_hooks: bool = True`；我方 `installer.py::build_with_interception` 按 0.35.2 签名写死、未透传 → **生产行为缺陷**：上游 `create_client` 传入新参数时包装器 `TypeError` | 定制包内修复（不占 R2），属 `llm-call-interception` 批次登记定制点；修复形态需裁决（见 §8 待裁决 3） |
| ⑦ | 定制锚定测试随处置失效 | 定制 `branding/test_branding_runtime.py::test_c051_c052_documentation_prompt_self_reference` | 1 | 断言 `"always call the product AIxCoding when talking to the user"`（我方 0.35.2 扩写句）；实际输出 `## AIxCoding documentation\nYou run inside AIxCoding 0.38.0` 证明品牌替换正确，仅旧扩写句不存在 | 定制测试改写为锚定上游新文案中的品牌位置（见 §8 待裁决 4） |
| ⑧ | 同上 | `test_c053_context_management_instructions` | 1 | `C053` 已退役 | 随退役删除该锚定测试（见 §8 待裁决 4） |
| ⑨ | 同上 | `test_c057_c058_skill_prompt_probe_and_render_bind_app` | 1 | B9 品牌替换正确生效（渲染为 `most of the AIxCoding process\nenvironment`），但 `{app}` 插入位置使 "process environment" 被换行拆开，断言 `"most of the AIxCoding process environment"` 不匹配 | 二选一：调整 B9 插入位置使不跨行，或改测试断言（见 §8 待裁决 4） |

合计：上游 24 = ②8 + ③8 + ④4 + ⑤4；定制 11 = ①6 + ⑥2 + ⑦1 + ⑧1 + ⑨1。

## 8. 待裁决（超出已签认 design 范围，停等责任人）

1. **品牌断言遗漏 4 处（R2 增补，上游 `tests/`）**：`test_workspace_cli.py:46` / `test_workspaces.py:415` /
   `test_fork_session_dialog.py:128,130` / `test_registry.py:192`。建议：按 branding-and-command 批次
   D 节"上游测试跟改"既有口径，硬编码 `icode`→`aixcoding-cli`、`iCode`→`AIxCoding`，各加 marker，
   新登记 `C182–C185`（removal_condition 随 C050/C103）。
2. **`test_adapter.py::test_workspace_skill_paths_*` ×4（R2 增补，上游 `tests/`）**：三个选项——
   (a) 上游测试 `SkillsConfig(...)` 构造补 `auto_load_aixcoding_cwd_skills=False`（改上游测试 4 处构造，
   最小、与 `skills-aixcoding-dirs` v2 "不改上游测试"承诺相悖但已无替代）；
   (b) 改定制包 `cwd_aixcoding_skill_paths`：当 `config_dir` 被重定向（测试隔离）时跳过——语义耦合
   `config_dir` 与 cwd 根，设计上不成立；
   (c) 定制包新增 `SkillsConfig` 默认值由 platform 字段控制——过度设计。
   建议 (a)，登记 `C186`，并在 `skills-aixcoding-dirs/design.md` 补记该承诺在 0.37+ 的边界。
3. **`llm_call_interception/installer.py` 签名漂移（定制包内，不占 R2）**：`build_with_interception` 补
   `follow_redirects: bool = True, enable_hooks: bool = True` 并透传给 `current(...)`（显式签名，保留
   "签名漂移守卫"测试的有效性；不用 `**kwargs`）。建议直接修复，属已登记定制点（ADR
   `llm-call-interception--http-startup-runtime-wrapping`）的 anchor 跟随，责任人为该批次责任人。
4. **定制锚定测试 3 处（`aixcoding/tests/branding/test_branding_runtime.py`，不占 R2）**：
   `test_c051_c052` 改为断言上游新文案中的品牌位置（`## AIxCoding documentation` / `You run inside AIxCoding` /
   `in an AIxCoding checkout`）；`test_c053` 随 `C053` 退役删除；`test_c057_c058`——建议**调整 B9 的
   `{app}` 插入位置**使其不跨行（改 `skills/adapter.py` 1 行，上游文件、design R2 表 B9 行范围内），
   测试不动。

## 9. 裁决记录

- 2026-11-30 开工：A 完整管线 / 目标 `1fe4b1cd` / 目录命名 / 手册解耦沿用 / merge 停冲突态。
- 2026-11-30 design 签认：①`C053` 退役 ②D1 批准 ③anchor 文字漂移不修订源 design。
- 2026-11-30 登记口径：选项 A，D1 改旧式 `C181`。
- 2026-11-30 git 授权：`git merge 1fe4b1cd`。
- （待追加）§8 四项裁决。

## 10. §8 四项裁决处置（2026-11-30，责任人均按 AI 建议处理）

| 裁决 | 实施 | 验证 |
|---|---|---|
| 1 品牌断言遗漏 | `C182` `test_workspace_cli.py:46`；`C183` `test_workspaces.py:412–415`（argv[0] 与 `program` 同步改 `aixcoding-cli`）；`C184` `test_fork_session_dialog.py:128/130`；`C185` `test_registry.py:192`。`test_workspace_cli.py:232` argv fixture 不涉及 usage 断言，按 design D 节"任意 argv0 不机械替换"不动 | 4 文件 + `test_adapter.py` 整文件 **199 passed / 11 skipped**（`python -m pytest` 口径） |
| 2 `test_adapter.py` ×4 | `C186` 新增 helper `_isolated_skills_config(**overrides)` = `SkillsConfig(auto_load_aixcoding_cwd_skills=False, **overrides)`；**两处**精确列表断言改用（4 参数化用例 + `read_workspace_and_alias_roots_once`——后者本机 symlink 无特权 skip，**CI 上 `CI` 环境变量使 `symlink_or_skip` 直接 raise 即会运行**，若只修前者 CI 必红，本机验证盲区）。`skills-aixcoding-dirs/design.md` 追加边界补记（责任人李海潮，未动其登记表） | 同上 |
| 3 `installer.py` 签名漂移 | `build_with_interception` 补 `follow_redirects: bool = True` / `enable_hooks: bool = True` 并显式透传；**根因比裁决描述更严重**：上游 `model_list.py:450` 的 discovery 以 `enable_hooks=False` **直接调用** `_build_profile_http_client`（绕过 `create_client`），未透传时上游 0.38.0 模型列表探测在我方 fork 上必然 `TypeError` 崩溃 | `test_installer.py` 11 passed |
| 4 定制锚定测试 3 处 | `test_c051_c052` 改锚上游新文案（`Consult product docs for AIxCoding questions or work on AIxCoding itself`）+ 新增 `test_c052_…_names_the_brand_checkout`（`in an AIxCoding checkout`）；`test_c053` **改为负向锚定**而非删除（见下方偏离说明）；B9 `{app}` 换行点移至 `and` 之后（`most of the AIxCoding process environment` 同行，`adapter.py` 1 行，design R2 表 B9 范围内） | `aixcoding/tests/branding/` **26 passed / 2 skipped** |

**裁决 4 的偏离说明**：裁决为"`test_c053` 随退役删除"，AI 改为保留负向锚定
`test_c053_…_carry_no_brand_self_reference`（断言 `_INSTRUCTIONS` 既无 `iCode` 亦无 `AIxCoding`）。
理由：零成本，且是退役本身的回归守卫——上游若把产品自引用句加回来，该测试变红提示重评 `C053` 类
需求；直接删除则失去该信号。已向责任人呈报，待其确认保留或改回删除。

**§10 新增登记后的 strict**：`135 登记行 / 210 marker / 23 design / 25 退役，0 error / 0 warning`
（+5 `C182–C186`，design R2 表已增 E1–E7 行；登记表变更经责任人 2026-11-30 / 2026-12-01 重签）。

### 10.1 验证过程中的发现（留档）

- **Python 3.14 `argparse._prog_name` × pytest 入口形态**：`test_workspaces.py::…[tui]` 在
  `.venv/Scripts/pytest.exe` 入口下 prog 为 `python.exe aixcoding-cli`（`__main__.__spec__.name ==
  '__main__'` → `f'{py} {arg0}'` 分支），在 `python -m pytest` 入口下为 `aixcoding-cli`。**上游原文
  （argv0=`icode`）在 `pytest.exe` 入口下同样红**（已实测回退验证），与品牌无关，属上游测试 ×
  Python 3.14 入口形态。`verify.py` / `chrys_test` 用 `sys.executable -m pytest`（绿）；本机若以
  `pytest.exe` 直跑会红。记录在案，不改上游测试（R5）。
- **ruff `fix = true`**：`pyproject.toml:180` 为上游既有配置（HEAD 与 0.38.0 均有），`ruff check`
  默认自动修复。本轮全部以 `--no-fix` 复核；曾误将 2 个 `.yaml` 显式传入（"2 fixed" 为误解析产物，
  已核实文件完好）。

## 11. 第二轮全量与剩余门禁（2026-11-30 22:30–23:40）

### 11.1 `verify.py --smart` 第二轮（E 组修复后，22:47）

```
Summary: FAILED (exit 1)
  tests         16 failed, 41544 passed, 842 skipped (0:19:xx)
  architecture  not run: the suite above failed          ← 单跑见 §11.3
Fork verify Summary:
  custom    6 failed, 1111 passed, 56 skipped (28.22s)
```

| | 首轮 | 第二轮 | Δ |
|---|---|---|---|
| 上游失败 | 24 | **16** | −8（品牌断言 4 + `test_adapter` 4 全清） |
| 定制失败 | 11 | **6** | −5（installer 2 + 锚定测试 3 全清） |
| 通过 | 41536 + 1105 | **41544 + 1111** | +14 |

**修复闭合验证**：`comm` 首轮 vs 第二轮失败集合——恰好消失 8 个上游失败，**零新增失败**；
`on_queue_status` / `unexpected keyword` 出现 0 次。剩余 **22 个 = 首轮归因表环境类 ①②③ 原样**：

| 类别 | 测试 | 数 | 定性依据 |
|---|---|---|---|
| ① 定制环境 | `aixcoding/tests/telemetry/test_binary_cd.py::test_resource_package_preserves_binary_and_build_facts` | 6 | `99e1c3a6` 报告 §6 类别②（Git Bash `ucrt64\bin\bash.exe` 路径推导）；**`-n0` 串行复跑结果一致**（6 failed / 1111 passed），排除调度噪音 |
| ② 上游环境 | `tests/app/test_install_scripts.py::test_install_ps1_*` | 8 | `99e1c3a6` 报告类别④同款（`TypeError: can only concatenate str (not "NoneType")`，沙箱 `wsl.exe` 拦截致 `stdout/stderr=None`） |
| ③ 上游环境 | `test_worker_bytecode.py` ×7 + `test_package_trust.py` ×1 | 8 | 上游 `1fe4b1cd` CD run #29 `success`（含 Windows shard）；被测模块零 `aixcoding` 引用；独立子进程 `.pyc`/mtime 类 |

**结论：fork 交互类真实合并缺口 = 0**（首轮 10 个全部修复，无新增）。

### 11.2 i18n 管线

`uv run python scripts/i18n.py check` → exit 0（非变更门禁，pot/po 新鲜且一致，无需重走
extract→update→compile）。`.pot` 版本头 `Chrys 0.38.0`（`99e1c3a6` 报告类别⑤在本分支不存在）；
4 个借壳 key（C027）在位。

### 11.3 architecture 套件（全量红时不跑，单跑）

```
uv run pytest tests/architecture -n0 → 7 failed, 1337 passed, 3 skipped
```

7 个失败全为 `test_hygiene_test_source_rules.py::test_screen_wait_guard_rejects_a_type_only_wait`
的参数化变体：守卫（第 478 行）`f"{path}:{lineno}: …"` 在 Windows 输出反斜杠路径，测试正则
（第 1003 行）硬编码 `tests/test_bad\.py`。**上游 0.36+ 新增测试、零定制引用**；上游 `ci.yml`
的 `architecture` job **仅 `ubuntu-latest`**（所有 Windows/macOS shard `--ignore=tests/architecture`），
故该缺陷在上游 CI 永不暴露。归因：**上游测试 × 本机 Windows**，与 `99e1c3a6` 类别⑥同族，记录在案。

### 11.4 其余门禁

| 门禁 | 结果 |
|---|---|
| `ty check --error-on-warning` linux / darwin / win32 | **All checks passed** ×3 |
| `test_panel_anchor.py` | 4 passed |
| `ruff check --no-fix` / `ruff format --check`（本轮全部触碰 .py + `aixcoding/`） | 全绿 |
| `check_import_boundaries.py` | OK（1348 文件） |
| `gen_customizations --strict` | **135 / 210 / 23 / 25，0 error / 0 warning** |
| `check_docs` | OK |
| `--report` 时点快照 | `customizations-snapshot-2026-11-30.md`（184 行；SHA-256 入库 LF blob `e26e933f…`，本地 CRLF 工作副本 `2f3369aa…`——口径差异经 peer review 指出） |
| R2/R3（`check_r2_diff` / `check_r3_markers`，base `2fd777f6`） | **待 merge commit 后跑**（HEAD 仍 `a0529a56`，commit 前 `base..HEAD` 把上游 1263 文件算作我方改动，1142 error 全为误算；见 §5） |

### 11.5 淘汰检查逐组结论（runbook §5，输入 = 升级后 `--report` 全景 135 行）

| 来源 design | hit / not-hit | 依据 |
|---|---|---|
| model-queue-progress（18） | **not-hit** | 上游 0.36–0.38 所有 "queue" 提交均为 TUI 消息队列（steer/cancel 排队消息），与 gateway 侧模型并发队列语义不同；`request_role`/`request_scope` 为请求头元数据，正交 |
| model-queue-client（2） | not-hit | 同上；removal_condition 已有"网关无法感知客户端断连"在案 |
| llm-call-interception（登记于 ADR） | not-hit | 上游 `enable_hooks` 为 discovery 探测关闭 hooks 的内部开关，非"官方 wire 层回调注册机制"；**但上游 discovery 直接调用被包装的工厂**——已在 E6 透传修复（§10） |
| branding-and-command（48→47） | **hit 1：`C053` 退役** | 上游压缩 `_INSTRUCTIONS` 后无自引用句，需求在上游层面自然满足（责任人裁决退役）；**新增 5：`C182–C185`**（上游新测试硬编码品牌，属"需新增"） |
| skills-aixcoding-dirs（8） | not-hit；**需适配 1：`C186`** | 上游 isolation fixture 不覆盖 cwd 级根；边界补记已追加至该 design（李海潮） |
| agents-md-note（1）/ tui（18）/ catalog-sync（15）/ auth（3）/ diagnostics（1）/ logo-branding（6）/ guard（3）/ user-manual（4）/ auto-update（3）/ model-config-restore（6）/ ruff-test-exemptions（1）/ upstream-merge-v0.33–v0.35.2（8）及其余 | **not-hit** | 落点区间零改动或 auto-merge 通过、marker 全存活；上游未出现名似等价功能 |
| 本批次 | 新增 6：`C181`–`C186` | 均为上游 `tests/` 对既有定制点的新消费面（严格签名夹具 / 硬编码品牌 / isolation fixture） |

**定制化改变清单（终态）**：需新增 6（`C181`–`C186`）；建议删除 1（`C053`，已裁决退役）；需适配
A6 / B11 / D1 / E1–E7；手册内容 knowingly 不适配（移交独立手册批次）。

### 11.6 anchor / risk 重评（按来源 design 分组）

| 定制点 | 原 anchor | 升级后 | risk | 结论 |
|---|---|---|---|---|
| `model-queue-progress:waiting-row-visibility` | `ChatPanel._turn_waits` / `on_queue_note_changed` | 函数体被上游重写，符号名/签名/两处调用点不变；`WaitingRow` 不再被 `panel.py` 引用 | 中 | 维持；anchor 文字不修订（裁决③） |
| `C163-C166` | `_collect_skill_paths` 的 `project_skills_enabled` | 参数随上游更名 `workdir_skills_enabled`；定制包不接收该参数 | 低 | 维持 |
| `model-queue-progress:test-double` | `Builds.create_client` | 不变 | 低 | 维持 |
| `model-queue-progress:factory-passthrough` | `create_client` 签名 | 新增 keyword-only `on_queue_status`（原位置参数→`*` 后）；调用方均关键字传参 | 低 | 维持 |
| 其余 129 行 | — | 符号均存活 | — | 维持 |

### 11.7 升级决策交付物清单（runbook §5）

1. 冲突点全清单 + 逐点处理意见：§4（27 hunk + D1 + C1 + E1–E7）✓
2. 定制化改变清单：§11.5 ✓
3. 裁决记录：§9 + §10 ✓
4. runbook §6 收尾：快照 ✓ / 基线更新 ✓ / anchor 重评 ✓（§11.6）

### 11.8 runbook §6 收尾

- UPGRADE-RUNBOOK.md 头部基线：`0.35.2 / 2026-11-11` → `0.38.0 / 2026-11-30` ✓

## 12. 独立第二 AI 评审处置（2026-11-30，评审 AI = Deepseek-V4-Pro，由责任人启动）

| # | 严重度 | 位置 | 评审发现 | 核实 | 处置 | 验证 |
|---|---|---|---|---|---|---|
| 1 | **blocker** | `skills/adapter.py` `SKILLS_STATIC_PROMPT` + `test_branding_runtime.py::test_c057_c058` | B9 丢 "variables"：上游 `most environment\nvariables`（环境变量），实现写成 `most of the {app} process environment`（进程环境，语义不通）；测试断言 `"most of the AIxCoding process environment"` 为弱子串，未锁住正确文案——"放松迁就实现" | **成立**。根因两层：①B9 实施时沿用了我方 0.35.2 旧句式（旧句式本就无 "variables"），未按 design B9 目标句 `…process environment variables` 落地；②裁决 4 调整换行点时又围绕错误文案打转 | 恢复 `…and most of the {app} process\nenvironment variables.`；测试改为正则 `most of the AIxCoding process\s+environment variables\.`——锁住完整子句（含名词 "variables"），`\s+` 容忍模板源换行，不再迁就 | 渲染实证 `'most of the AIxCoding process\nenvironment variables.'`；`test_c057_c058` passed |
| 2 | **blocker** | `widgets/chat/panel.py` `apply_transcript_order` 末尾 | 删除了上游的 `self._sync_waiting_row()`，未记录理由——transcript 重排后 waiting row 不再重新评估 | **成立，AI 误删**。A6 hunk2 解冲突时，git 把该句置于冲突块之后作"共同尾部"，AI 误判它属于我方 `on_queue_note_changed` 的方法体（该方法已在前面重放），当作重复删除。实证：上游 `_sync_waiting_row()` 调用点 27 处，merge 后 26 处，恰少此一处 | 恢复 `apply_transcript_order` 末尾 `self._sync_waiting_row()`。恢复后调用点 28 处 = 上游 27 + 我方 `on_queue_note_changed` 方法体 1 | `tests/app/tui/widgets/chat/` 整目录 **1089 passed**（含上游 waiting row / transcript 重排全部行为测试）；A6 对接 + queue 全套 88 passed |
| 3 | suggestion | `test_c053` 负向锚定 | AI 偏离"删除"裁决，改为保留负向锚定；应等责任人确认 | **责任人已于 2026-11-30 明确确认**（"② 确认一处偏离——确认"），评审 AI 读取的是确认前的 verification 文本 | 无需改动；本表留痕确认事实 | — |
| 4 | nit | `C181` 与 `model-queue-progress:test-double` 同文本 marker | 跨文件同 marker，人工阅读易混淆 | 属实，但 `gen_customizations` 按 (落点, 锚) 逐文件匹配不冲突（design D1 登记口径已论证）；改文本会使两处语义相同的适配点产生无谓差异 | 不改 | — |

**第二阶段/第三阶段其余检查**（评审 AI 结论）：幻觉 API 无；静默吞错无（`adapter.py` 两处 `except` 有 `exc_info=True`）；无新增外发字段；R2/R1/R3/R11 过；临时方案三件套过。
评审指出 `C182–C186` 登记表"待重签"——责任人已于 2026-11-30 重签（design 头部确认日期 2026-11-30）。

**评审收敛判定**：2 blocker 全部修复并验证，finding 3 已由责任人确认，finding 4 为 nit 不修——按 SELF-REVIEW-HOWTO
"blocker 清零即收敛"达到收敛。修复引入的增量 diff（`adapter.py` 2 行 / `panel.py` 1 行 /
`test_branding_runtime.py` +3/−1）按 HOWTO ①④ 交同一评审 AI 复审增量（责任人启动）。

### 12.1 AI 自查：为什么两个 blocker 没被全量测试暴露

- **Blocker 1**：定制测试是弱子串断言，上游无对应测试（文案是模板）。**教训**：品牌锚定测试必须锁住
  完整语义单元（含核心名词），子串匹配会被任何"包含该子串"的错误文案骗过。
- **Blocker 2**：`apply_transcript_order` 是上游 0.38.0 新增的 completed-segments 重排路径，其末尾刷新在
  上游测试中无直接断言（1089 个测试在有无该行时均绿）。**教训**：解冲突时，git 置于冲突块之后的"共同
  尾部"行必须逐一核对归属（上游侧 vs 我方侧），不能因"看起来像已重放过的方法体"就删。本批次已对 19 个
  冲突文件做过 marker 计数核对，但 marker 计数不覆盖无 marker 的上游行——后续升级批次应增加"上游侧新增
  方法/调用点逐方法比对"的核对步骤（建议纳入 UPGRADE-RUNBOOK §3，交责任人裁决）。

### 12.2 增量复审与收尾（2026-12-01）

**增量复审**（同一评审 AI）：两个 blocker 修复正确、根因留痕彻底，**达到 HOWTO "blocker 清零即收敛"**。
评审遗留两项收尾均已处置：

1. **diff 包重新生成**：`fork/temp/2026-11-30-upstream-merge-v0.38.0-selfreview-diff.txt`（1096 行，
   含两处修复，零冲突标记）；增量包 `…-selfreview-fix-delta.txt`（120 行）。
2. **修复后第三轮全量 `verify.py --smart`**（2026-12-01 07:49–08:12，23 分钟，合并结果上）：

```
Summary: FAILED (exit 1)
  tests         16 failed, 41544 passed, 842 skipped
  architecture  not run: the suite above failed
  custom    6 failed, 1111 passed, 56 skipped
```

失败集合与第二轮**逐项完全一致**（统一排序后 `diff` 为空）：22 个 = 环境类 ①②③ 原样，**零新增、
零消失**。评审修复（`adapter.py` 2 行 / `panel.py` 1 行 / `test_branding_runtime.py` 3 行）未引入任何回归。
"smart 退出码 0" 验收标准在**本机**不可达（22 个环境类失败，归因依据见 §11.1，上游 `1fe4b1cd`
CD `success` 为环境类而非代码类的决定性证据）；fork 交互类真实缺口 = 0。最终判定交责任人。

## 13. 第 2 位独立评审处置（2026-12-01，评审 AI = CodeBuddy / Kimi-K3.1-Pro，责任人启动）

第 1 位评审（Deepseek-V4-Pro）宣布收敛后进行。结论**不通过：4 blocker + 2 suggestion**，其中两个
运行时语义缺口三轮全量与第 1 位评审均未覆盖（现有测试全绿不覆盖缺陷）。**全部实证成立，全部处置。**

| # | 严重度 | 位置 | 发现 | 实证 | 处置 | 验证 |
|---|---|---|---|---|---|---|
| 1 | **blocker** | `engine/build/construction.py:335` | 队列 publisher 绑定 `session.session_id`；上游 0.38.0 新增 `target = staged.restore_session or session`，同函数第 139/144/305/313/328 行均已改 `target.session_id`，唯我方 auto-merge 保留行未随；TUI `event_handlers.py:2414` 按 chat_session_id 过滤 → 恢复/`/sessions` 切换后排队提示静默丢弃 | 0.35.2 无 `target` 概念（当时绑定正确）；上游 0.38.0 引入后语义失效。design A1 假设表只要求"核对调用仍存在"，AI 核对了存在、未核对**绑定对象是否随上游新契约变化** | 绑定 `target.session_id`；新增接线契约测试（vacuous 自证通过） | queue 85 passed；engine/build 163 passed |
| 2 | **blocker** | `aixcoding/llm_call_interception/installer.py` | `enable_hooks=False` 仍无条件安装定制 hooks，违反上游 "Discovery disables redirects and **all hooks**" 契约（`model_list.py:450` 以 `enable_hooks=False` 直接调工厂） | 探针：`UPSTREAM enable_hooks=False -> hooks=[]`；`WRAPPED enable_hooks=False -> aixcoding hooks installed=True`（非空策略下复现；默认空策略掩盖问题，故全量不暴露） | `if not enable_hooks: return client`；新增非空策略下 `enable_hooks=False` 测试 | installer 148 passed；修复后探针 `installed=False` |
| 3 | **blocker** | design/test-plan/plan/verification（6 处） | R2/R3 基线写为旧分叉点 `2fd777f6` 且称"须 commit 后复跑"——两工具比较 `git diff <base>` 到**工作树**（commit 无关），base 应为合并后 merge-base `1fe4b1cd` | 读 `check_r2_diff.py` docstring："the upgrade runbook passes the new merge-base (the post-merge fork point, so upstream-merged content never counts as ours)"。实测 `2fd777f6`：R2 1137 / R3 1149 error；`1fe4b1cd`：**R2 OK 105/105 / R3 OK 102+3** | 6 处文档修正；plan 该项勾选 | 如左 |
| 4 | **blocker** | `self-review.md` / requirements / test-plan | "通过"缺乏证据（评审读取时第三轮结果未填入）；两个新 blocker 推翻"fork 交互缺口 = 0"；requirements/test-plan 旧 strict `130/205` | 属实 | self-review 改"未收敛"+ 追加本节；strict 数字 `135/210`；"退出码 0"口径明确为本机不可达 | — |
| 5 | suggestion | `test_adapter.py` `_isolated_skills_config` | HOME 根隔离依赖假 platform 缺 `aixcoding_dir` 字段抛 `AttributeError` 被 adapter 宽带降级吞掉，非 design 所称"platform 重定向覆盖" | `user_aixcoding_dir()` 读 `get_platform().aixcoding_dir`；上游 `_isolate_auto_skill_dirs` 假 platform 无该字段。AI 边界补记表述不准确 | helper 同时设 `auto_load_aixcoding_user_skills=False`；边界补记与 `C186` 登记（锚缩前缀、退役条件随 C161）修正 | skills 219 passed；strict 135/210/23/25 |
| 6a | suggestion | `skills/adapter.py:213` | docstring 仍写 `project_skills_enabled` | **AI 此前误判为"上游漏改"**——上游原文无此行，实为我方 `C163-C166` 扩写段 | 改 `workdir_skills_enabled` | ruff 全过 |
| 6b | suggestion | design B6 | "4 处替换、+11/−5" 与实测不符 | 实测 5 处 `APP_DISPLAY_NAME`、净差 `+6/−3` | R2 表按实测修正 | — |

**AI 自查（本轮两个误判）**：
- Blocker 2 在上一轮被我识别到但**错误地降格为"产品策略问题呈报"**——上游 docstring 已给出明确契约，
  不存在策略空间。识别到契约冲突时应以契约为准修复，而非上交。
- Blocker 3 源于**未读工具 docstring 就写流程**。工具的 `--base` 语义是设计决策，写进流程前必须读源。
- Blocker 1 与 §12.1 的教训同源（只核对"存在/计数"不核对"绑定对象"）。**系统性对策**：升级批次的
  auto-merge 语义核对须增加"定制闭包引用的上游对象（session/owner/target）在上游是否换了绑定"专项，
  建议纳入 UPGRADE-RUNBOOK §3（交责任人裁决）。

**评审其余结论**：幻觉 API 无；静默吞错无新增（但 C186 不应依赖降级，已改）；`test_queue_note_row`
非 vacuous（删 `panel.py:600` 短路即红）；品牌正则已锁 `environment variables`；R11 无新增依赖；
architecture 7 failed 复现为 Windows 路径分隔符（支持 §11.3 归因）。

**修复后定向验证**：queue 85 / llm_call_interception 148 / skills 219 / engine-build 163 passed；
`--strict` 135/210/23/25；`check_docs` OK；ruff check/format 全过。**第四轮全量**：待跑（见 §13.1）。

### 13.1 第四轮全量（Kimi 评审修复后，2026-12-01 08:28–08:50，22 分钟）

```
Summary: FAILED (exit 1)
  tests         16 failed, 41544 passed, 842 skipped
  custom    6 failed, 1113 passed, 56 skipped
```

失败集合与第三轮**逐项完全一致**（统一排序后 `diff` 为空）：22 个环境类原样，零新增零消失。
定制通过 1111 → **1113**（+2 = 本轮新增 `test_disabled_hooks_stay_empty_under_a_live_policy` 与
`test_publisher_is_bound_to_the_build_target_session`）。两个运行时 blocker 的修复在全量下无回归。
增量 diff 包：`fork/temp/2026-12-01-upstream-merge-v0.38.0-kimi-fix-delta.txt`（192 行），交
Kimi-K3.1-Pro 增量复审。

## 14. Kimi 增量复审处置（2026-12-01，评审 AI = CodeBuddy / Kimi-K3.1-Pro）

增量复审结论**不通过**：两个运行时 blocker 产品修复成立，但剩余 3 项。全部成立。

| # | 发现 | 处置 | 验证 |
|---|---|---|---|
| 1 | 队列修复的永久测试只是 `inspect.getsource` 字符串断言——只能发现"按原字符串改回去"，对等价重构误报，不符合 AGENTS.md "符号搜索不是覆盖，应测试数据实际穿过的边界" | **替换为真实行为测试** `test_restored_session_queue_events_reach_the_chat`：驱动真实 `construction.build_agent` 至 `build_agent_fn`（替身捕获实参后抛哨兵异常中断，`except BaseException` 路径零依赖），捕获真实 publisher 回调 → 推一帧 `QueueStatus` 穿过真实 `EventBus` → 真实 `BackendEventHandler.on_queue_status`（TUI 会话过滤）→ presenter 记录。非锚点依赖（approval-judge 接线、model_registry、checkpoints 等）用 `monkeypatch`/`MagicMock`/`SimpleNamespace` 填充，不 import 上游 `tests/support/`（DEVELOPMENT.md §9） | **缺陷回放**（改回 `session.session_id`）：`assert [] == [(2, 5)]` **FAILED**；**等价重构**（先赋局部变量 `queue_publisher` 再传）：**passed**（旧字符串断言会误报）。文件 27 passed |
| 2 | 验收口径自相矛盾：`requirements.md:61-64` / `test-plan.md:32` 仍硬性要求 `verify.py --smart` 退出码 0；第四轮实际 exit 1；`plan.md:7` 却写"全量通过"；`self-review` 声称已澄清但未落到文件 | `plan.md` 事实错误**已纠正**（"exit 1，不得写成通过"）。**验收标准（退出码 0）的修改属责任人裁决**（requirements 为活文档不签认，验收意图由 design 签认承载），AI 不自改——两个选项呈报见 §14.1 | — |
| 3 | 已签 design 三处 R2 明细与实现不符：construction `+2`（实测 `+6`，含绑定说明注释）/ E5 仅关 cwd `+4−2`（实测关两级 `+8−2`，marker 描述仍只提 cwd）/ E6 仅透传 `+6`（实测含 `enable_hooks=False` 跳过 `+8`） | 三行按实测修正 | `check_r2_diff --base 1fe4b1cd` OK |

**本轮门禁**：`--strict` 135/210/23/25；`check_docs` OK；R2 OK；R3 OK；ruff format 331 files；
queue 全套 85 passed；engine/build 163 passed。`check_docs --closure` 仅剩 `self-review.md` 草案态（待签认）。

### 14.1 待责任人裁决：全量验收口径

事实：`verify.py --smart` 四轮均 **exit 1**（首轮 35 失败 → 第四轮 22 失败），剩余 22 个全部为环境类
（§11.1：`test_binary_cd` ×6 Git Bash 路径 / `test_install_ps1` ×8 沙箱 `wsl.exe` / bytecode ×8 本机
`.pyc`-mtime），fork 交互类真实缺口经两位评审 6 个 blocker 修复后为 0。决定性证据：上游 `1fe4b1cd`
自身 CD run #29 `success`（含 Windows shard）。两个选项（评审 Kimi 原文）：

- **选项 A：保留退出码 0 验收标准** → 该标准**未达成**，本批次在本机不可验收，须换环境（大写盘符 cmd
  启动、非沙箱终端）复跑至 exit 0 后再签认。
- **选项 B：正式调整验收口径**（AI 建议，与 v0.35.2 批次"OS 级证据留 verification，实跑验证归 PR 双
  CI"先例一致）→ requirements / test-plan / plan / self-review 四处同步改为："本机全量允许 §11.1 已归因
  环境类失败留档；**最终验收证据 = PR 双 CI 门禁**（AIxCoding quality gate + upstream gate）全绿；
  任一非环境类失败即阻断"。

裁决前 AI 不改动 requirements / test-plan 的验收条目，不签 self-review。

**裁决（2026-12-01）**：责任人选 **选项 B**。requirements / test-plan / plan / self-review 四处已同步为
"本机允许已归因环境类失败留档；最终验收证据 = PR 双 CI 全绿；任一非环境类失败即阻断"。requirements
验收条目按裁决改写（requirements 为活文档不签认，验收意图由 design 签认承载——design.md 头部确认日期 2026-12-01）。

## 15. 提交与推送（2026-12-01，git 写操作逐条授权）

| 条 | 授权 | 命令 | 结果 |
|---|---|---|---|
| 1 | 已授权 | `git add` 19 冲突文件 + manifest | exit 0；UU 残留 0；关键修复入 index 核对通过 |
| 2 | 已授权 | `git add -A` | exit 0；index 1250 文件（240 A / 1007 M / 2 R / 1 D），零 MM/RM/未跟踪；`--cached --check` 无空白错误 |
| 3 | 已授权 | `git commit -F <message>` | **merge commit `452fa7c1`**，两父 `a0529a56` + `1fe4b1cd`；MERGE_HEAD 清除；工作树干净；message 五要素与呈报文件逐字一致 |
| 4 | 已授权 | `git push -u origin main_aixcoding_cli_with_icode_0.38.0` | exit 0；新分支已建，上游跟踪已设 |

commit message 草稿：`fork/temp/2026-12-01-upstream-merge-v0.38.0-commit-msg.txt`。
PR 创建链接（责任人网页操作，目标 `main_aixcoding_cli`）：
`https://github.com/ypzyfl/iCode/pull/new/main_aixcoding_cli_with_icode_0.38.0`。

**最终验收证据**：PR 双 CI（AIxCoding quality gate + upstream gate）全绿——选项 B 口径，见 §18。

## 16. PR CI 首跑失败与修复（2026-12-01）

**失败**：upstream gate 的 architecture job（ubuntu）`test_trajectory_wait_inventory.py::test_wait_manifest_matches_source`
→ `construction:build_agent:1: expression drifted`（1 failed / 1346 passed）。

**根因（AI 失误）**：`trajectory_wait_manifest.json` 记录等待点所在 `await` 表达式的**源码文本**。
Kimi blocker 1 修复把 `construction.py:335` 的 `on_queue_status=…(bus, session.session_id)` 改为
`target.session_id`，改变了 `await build_agent_fn(...)` 表达式文本；AI 修复后**未重跑守卫刷新 manifest**。
守卫在首轮（C1）即提示过该节点 `was unresolved on …`，此后改动 construction 时遗漏了这一步。
本地 architecture 套件此前未暴露，是因为本机只关注了 7 个 Windows 路径失败，未逐条核对 1337 个
passed 中是否含该用例（该用例本机亦红，被 7 failed 的汇总行掩盖——AI 未逐用例看）。

**修复**：`uv run python -m tests.support.trajectory_wait_inventory` → `3221 waits, 1 reopened`，
manifest diff **1 行**（`build_agent` expression 文本），规则仍 `unresolved`（默认，与刷新前一致），
63 个 aixcoding 等待点不变；再跑 `0 reopened`（幂等）。

**验证**：`test_trajectory_wait_inventory.py` 57 passed；architecture 全套 1337 passed / 7 failed
（7 个 = 上游 Windows 路径硬编码，CI ubuntu 不触发）；`--strict` 135/210/23/25；R2/R3 OK；closure OK。

**教训（纳入 UPGRADE-RUNBOOK §3 建议）**：任何改动 `await` 表达式文本的修复，提交前必须重跑
`trajectory_wait_inventory` 守卫；architecture 套件的失败须**逐用例**核对，不得只看汇总行。

## 17. 品牌化专项复盘与 E8/E9 增补（2026-12-01，责任人裁决 (a)：作为 PR #158 追加 commit）

### 17.1 复盘方法与结论

**问题**：上游 0.35.2→0.38.0 是否有新增需品牌化（iCode→AIxCoding）的点。

**上游品牌架构**：单源常量 `APP_DISPLAY_NAME` + 引用注入（0.38.0 共 169 处引用，`.pot` 中 `iCode`
msgid 为 0 即因此）。fork 只改 `branding.py`（`C050`），全部引用自动跟随。

| 类别 | 数量 | 判定 |
|---|---|---|
| 区间新增 `APP_DISPLAY_NAME` 引用 | 8（161→169）：`workspaces/registry.py` ×3 / `agents/config.py` ×3 / `rsi.py` ×2 / `workspace_paths.py` / `locks.py` / `tui/app.py` | 自动覆盖，无需处理 |
| 区间新增硬编码 `iCode` | 20 行 / 11 文件 | 逐行分类见下 |
| 上游 0.38.0 硬编码 `iCode` 总量 | 90 处 / 39 文件；非注释代码中的字符串字面量 14 处 / 11 文件 | 其中 0.35.2 既存未处理者均为合理不品牌化（`extensions.py` 扩展 API docstring / `update_check.py` 上游仓库 URL，fork 由 auto-update `C172` 接管 / `anchors.py` docstring slug 示例 / `__init__.py` `DISTRIBUTION_NAME` 按 branding design 不替换） |

**20 行逐行分类**：`documentation.py` ×3 + `Code.yaml`/`QA.yaml` 各 1 → 已品牌化（B6–B8）；
**`prompt_migration.py:101` → 唯一用户可见硬编码遗漏**；`hooks/manager.py` ×6 / `hook_runs.py` /
`schema.py` / `rsi_headless.py` / `discovery.py` 共 10 行为 docstring/注释 → 不需；
`acp/doc/frontend-api.md` ×2 / `hooks/docs/workdir-hooks.md` ×2（不随 wheel 捆绑）为开发者文档 → 不需。

### 17.2 E8/E9 增补

| # | 文件 | 改动 | 登记 | 验证 |
|---|---|---|---|---|
| E8 | `src/chrys/service/profiles/agents/prompt_migration.py:101` | `raise OSError(f"…requires a newer {APP_DISPLAY_NAME} version; …")` + `from chrys.foundation.branding import APP_DISPLAY_NAME` + marker，+3/−1 | `C187`，随 C050 | 新增 `test_c187_prompt_migration_journal_error_names_the_brand`：真实写 `{"version": 2}` journal → 调 `_read_plan` → `pytest.raises(OSError, match="…AIxCoding version")`；vacuous 自证改回 `iCode` 即红 |
| E9 | `tests/service/profiles/agents/test_builtin_prompts.py:537` | 上游 0.36–0.38 新增测试精确断言 `match="version 2 requires a newer iCode version"`，品牌替换后同步改 `AIxCoding` + marker，+1/−1 | `C188`，随 C187 | 该文件 50 passed |

**流程**：R2 先登记 design（R2 表 E8/E9、登记表 C187/C188、文件数 25→27、定制点 6→8、strict 135/210→137/212）→ 责任人重签（2026-12-01）→ 落码。

**门禁**：`--strict` **137 行 / 212 marker / 23 design / 25 退役，0 error / 0 warning**；R2/R3（base `1fe4b1cd`）OK（新文件经 design 登记进入授权池）；ruff check/format 全过；品牌测试 27 passed / 2 skipped；上游 `test_builtin_prompts.py` 50 passed。

**AI 自查**：本遗漏本应在 design 阶段的"`-G iCode` 全区间筛查"中发现——实际只做了粗筛，E1–E4 是全量测试红了才补的，本处因无品牌断言覆盖而漏到复盘。**系统性对策**（与 §12.1 / §13 教训合并，交责任人裁决是否纳入 UPGRADE-RUNBOOK §3）：升级批次增加"品牌化专项复盘"步骤——以上游 `.pot` msgid + `APP_DISPLAY_NAME` 引用为自动覆盖面，对区间新增硬编码 `iCode` 逐行分类（用户可见 / docstring / 开发文档）。

### 17.3 E8/E9 定向评审处置（2026-12-01，评审 AI 独立筛查，基线 `v0.35.2` / 上游 `1fe4b1cd`，覆盖 `.py/.ps1/.sh/.po/.pot`）

**评审结论**：E8/E9 判定正确、可签认（"区间唯一用户可见、此前未品牌化的硬编码 `iCode`"在代码层面成立；
改动方式符合规范：`APP_DISPLAY_NAME` 单源插值 + marker + import + 锚定测试 + 负向守卫）。评审独立核实
`prompt_migration.py:101` / `observability/setup.py` / `documentation.py` ×3 / `filesystem.py` / `hosted.py` /
`install.ps1`/`install.sh` / `chrys.po` 及测试断言层（`test_tui_startup` / `test_hooks_panel_flow` /
`test_lifecycle_hooks` / `test_extension_tool_hooks` / `test_discovery` / `test_run` / `test_tools` /
`test_program_status` 等）fork 均已品牌化。

评审同时指出 AI 复盘文档 3 处瑕疵，逐条实证：

| # | 评审发现 | 实证 | 处置 |
|---|---|---|---|
| 1 | "20 行 / 11 文件"清单遗漏 `setup.py` / `filesystem.py` / `hosted.py` / `serve.py` | **口径差异**：这 4 文件在 0.35.2→0.38.0 diff 中 **+0 行含 `iCode`**——为 0.35.2 既存、fork 已品牌化（C059 / C056 / C054 / C146），不属"区间新增"。AI 清单口径为区间新增，评审口径为 fork 工作树现状 | 结论不受影响；本节明确口径 |
| 2 | **`extensions.py:495` 被误归为 docstring**——实为 `raise TypeError(f"…iCode cannot stop a worker thread when the user presses Stop…")` 运行时错误消息，fork 仍为 `iCode`、无 marker | **评审正确，AI 分类错误**：严格筛选（非 docstring 代码行含 `iCode` 字面量）确认 `extensions.py` 7 处中**仅 :495 一处**为运行时消息，其余 6 处为 docstring/模块注释。AI 此前只看了前 4 条（`head -4`）即整体归类。该消息不走 i18n（`.po` 无条目），受众为 **Python 扩展开发者**（`@extension.tool` 误写为同步函数时触发），非终端用户；**0.35.2 既存，非本区间新增** | 采纳评审建议：**不并入本批次**，记入遗留项（§17.4），由责任人裁决是否另立批次 |
| 3 | 测试断言同步对账不全——E 组只登记 `C182–C186` + `C188`，实际同步的测试文件远多于此 | **属实**：区间新增含 `iCode` 行的测试文件中，8 个在 fork 中 marker=0。AI 逐个核实：5 个为 docstring/注释（`test_model_config_model_list` / `quote_popup_fixtures` / `test_manager` ×2 / `test_run_log_retention`）、`test_path_shortcuts` 为路径字面量 `/home/user/repos/openJiuwen-iCode`（路径缩写显示测试）、`test_fork_tab` 为任意 argv0 fixture `/Applications/My iCode's/icode`（design D 节"不机械替换"）、`test_clipboard_worker` 为 `distribution("iCode-TUI")`（`DISTRIBUTION_NAME`，branding design 明确不替换）、`test_builtin_prompts` 即 E9——**无新遗漏**。评审所列 `test_tui_startup` 等文件均在既有批次 / merge 冲突解中完成同步（B12–B14、C086–C088 等），不属 E 组范围 | 本节形成完整对账 |

### 17.4 遗留项（交责任人裁决）

- **`src/chrys/extensions.py:495`**：`_async_label` 的 `raise TypeError(f"{what} {label} must be an 'async def'
  function: iCode cannot stop a worker thread when the user presses Stop. …")`——**既有的（0.35.2 已有）、用户可见
  （扩展开发者）、未品牌化、无 marker** 的硬编码。非本批次区间新增，不并入 0.38.0 升级。建议随 branding
  后续批次处理（`{APP_DISPLAY_NAME}` 插值 + marker + 锚定测试，与 C059/C187 同手法）。

### 17.5 全量品牌化审计（2026-12-01，责任人间"0.28.0→0.35.2 是否也有遗漏 / 全面检查"触发）

**方法**：以 fork HEAD `f96823c1` + 工作树（含 E8/E9）为基准，**不限区间**。AST 级扫描 `src/chrys` 全部
上游 `.py`（排除 `/aixcoding/` 定制包）的字符串字面量与 f-string 字面段（排除 docstring），再覆盖非 `.py`
资源、非 `src` 文件、`APP_COMMAND` 命令形式、`DISTRIBUTION_NAME` 消费四个面。审计脚本
`fork/temp/brand_audit.py`。grep 不区分大小写的 464 行 / 174 文件为 `chrys`/`aixcoding` 子串噪音，不采。

**A. `src/chrys` 上游 Python 字符串字面量（非 docstring）：17 处**

| 类别 | 数量 | 明细 | 判定 |
|---|---|---|---|
| **运行时用户可见消息** | **1** | `extensions.py:495` `_async_label` 的 `raise TypeError(f"…iCode cannot stop a worker thread…")` | **遗漏**（0.28 时代即存在；受众为 Python 扩展开发者；§17.4 已记） |
| 属性级 docstring（PEP 224，紧跟字段声明） | 11 | `extensions.py:92/233`、`failures.py:24`、`hook_executions.py:11`、`hook_runs.py:15/72`、`retry.py:50`、`run_log.py:39`、`schema.py:186`、`background/registry.py:187`、`packs.py:283` | 不需（非运行时值） |
| `DISTRIBUTION_NAME = "iCode-TUI"` | 1 | `__init__.py:13` | **有意后置**：branding design 明确"分发身份裁决归 C5"（§104） |
| 上游仓库 URL | 3 | `update_check.py:43/51/52` | 不需（fork 由 auto-update `C172` 接管；上游 URL 不属品牌） |

**B. 非 `.py` 资源**：`acp/doc/frontend-api.md` ×11、`hooks/docs/workdir-hooks.md` ×2——均为开发者文档
（ACP 前端协议 / hooks 开发文档），后者不随 wheel 捆绑。`builtins/*.yaml` 仅 `Code.yaml`/`QA.yaml` 含身份句，已品牌化（C060/C061）。**不需。**

**C. 非 `src` 文件**（`scripts/`、`.github/`、`pyproject.toml`）：CI/workflow 注释、`build.ps1:124`
`throw "No iCode wheel found in dist"`（构建者受众；wheel 确名 `iCode-TUI`，准确）、`check_wheel.py:182` 注释。**不需**（C5 范围或非用户可见）。

**D. `APP_COMMAND` 命令形式**（`"icode <sub>"` 用户照抄的命令）：**0 处**残留——branding-and-command C4 已闭环。

**E. `DISTRIBUTION_NAME` 的用户可见消费（发布链/分发身份层，非文案层）**

| 位置 | 拼出的用户命令 |
|---|---|
| `install_flavor.py:90/92/94` | `uv tool uninstall iCode-TUI` / `pipx uninstall iCode-TUI` / `pip uninstall iCode-TUI` |
| `installer.py:585` | `'uv tool upgrade iCode-TUI' to upgrade` |
| `update_check.py:77/79/81` | `uv tool upgrade iCode-TUI` / `pipx upgrade iCode-TUI` / `pip install -U iCode-TUI` |
| `update_check.py:44` | `_PYPI_URL = pypi.org/pypi/icode-tui/json`（上游 PyPI） |
| `scripts/install.sh:21` / `install.ps1:41` | `gitcode_repo="openJiuwen/iCode"`——安装脚本默认从**上游**仓库下载；用法注释给用户照抄的 `irm https://raw.gitcode.com/openJiuwen/iCode/…` |

**判定**：这不是品牌文案遗漏，是 **C5 分发身份**未立项的既有状态——branding-and-command design 已明确
"`DISTRIBUTION_NAME`/wheel 前缀不替换，品牌裁决与包身份迁移归 C5"，并在风险节登记为"分发身份后续更名的
二次返工"。fork 当前 `iCode-TUI` wheel 名与 `openJiuwen/iCode` 下载源均为**上游身份**，与 `aixcoding-cli`
命令名/`AIxCoding` 显示名不一致。**是否立项 C5 属责任人裁决**，本批次不动。

**F. 审计结论**：品牌文案层（`APP_DISPLAY_NAME`/`APP_COMMAND`）全量仅 **1 处遗漏**（`extensions.py:495`，
扩展开发者受众）；分发身份层（`DISTRIBUTION_NAME`/下载源/PyPI）为**已知有意后置**（C5），非遗漏。

### 17.6 责任人裁决与可达性核实（2026-12-01）

**裁决**：①`extensions.py:495` 不并入 PR #158，随 branding 后续批次处理；②**C5 分发身份不立项——fork 不走
pip/PyPI 分发路线**。

**裁决 ② 的可达性核实**（AI 代码级验证，确保裁决边界留痕）：

| 消费点 | 代码路径 | fork 主路线（PyApp 离线包）下 |
|---|---|---|
| `uninstaller.py:414` → `install_flavor.uninstall_command(flavor)` | `UV`/`PIPX`/`PIP` → `"uv tool\|pipx\|pip uninstall iCode-TUI"`；**`OFFLINE`/`SOURCE` → `None`** | `detect_install_flavor()` 判 `OFFLINE`（`PYAPP` env + `_runs_unpacked_by_pyapp()`）→ **不可达** |
| `update_check.py:206` → `upgrade_command(flavor)` | 同上三态；`OFFLINE` → `None` | **不可达**；且 fork 的 `auto-update`（`C172`，`app/aixcoding/update/flow.py`）接管升级路径 |
| `update_check.py:44` `_PYPI_URL` | `UpdateCheck._fetch` 查 PyPI JSON | `OFFLINE` flavor 下 `UpdateCheck` 仍构造（`for_this_copy` 只排除 `SOURCE`），会向上游 PyPI 发一次请求——返回上游 `iCode-TUI` 版本号，**可能误报"有新版本"**。见下方边界说明 |
| `install.sh:21` / `install.ps1:41` `gitcode_repo="openJiuwen/iCode"` | 安装脚本 GitCode 源 | fork 的 install 脚本随 branding C4 改为解析 `aixcoding-cli` 资产，但**下载源仍指上游仓库**——见下方边界说明 |

**边界说明（不改变裁决，仅留痕）**：

1. `detect_install_flavor()` 兜底返回 `PIP`——若有人把 fork wheel 以非 PyApp、非 editable 方式装进某 venv
   （`pip install ./iCode-TUI-*.whl`），`aixcoding-cli uninstall` 会提示 `pip uninstall iCode-TUI`。**主路线
   不触发**；属"不走 pip 分发"前提之外的边界用法。
2. `OFFLINE` flavor 下上游 `UpdateCheck` 仍会请求 `pypi.org/pypi/icode-tui/json`：上游发新版时 fork 用户
   会同时看到上游的 PyPI 更新提示（指向 `iCode-TUI`）与我方 auto-update 的内网更新提示。**建议**：C5
   不立项的前提下，由 auto-update 批次责任人评估是否在 fork 中禁用上游 `app.update_check`
   （settings 默认值或 `for_this_copy` 加 `OFFLINE` 排除），避免双提示——**非本批次范围，交 auto-update
   批次责任人裁决**。
3. `install.sh`/`install.ps1` 的 GitHub/GitCode 源指向 `openJiuwen/iCode`：fork 内网发布若走自有 release
   源，需在发布链批次替换；**非本批次范围**。

**结论**：两项裁决按原文执行；边界说明 1–3 仅留痕，不构成本批次动作。

### 17.7 PR #158 peer review 处置与 C057/C058 退役（2026-12-01）

两位 peer reviewer（head `452fa7c1`）：阻塞项 B1 = manifest 漂移 → **已由 `f96823c1` 修复**。非阻塞项处置：

| 项 | 处置 |
|---|---|
| plan.md 过期（`C053` 退役候选 / 停等 git 授权） | 已修 |
| design R2 表 4 行行数出入（`session_host` / `adapter` / D1 / E2） | 已按实测修正，注明设计期预估 |
| 快照哈希口径（CRLF 工作副本 `2f3369aa` ≠ LF blob `e26e933f`） | 已注明两口径 |
| `prompt_migration.py:101` | E8/E9（§17.2） |
| PR 描述缺"需求完成情况 / 回滚方式"、`requirements` 复选框、证据文件未入库 | 待办：随本 commit 后更新 PR 描述 |
| **B9 与 C053 判断标准不一致**（reviewer 2） | **成立**，责任人选 (a) 退役 C057/C058，见下 |

**C057/C058 退役（责任人选 (a)）**。依据：上游 0.38.0 `SKILLS_STATIC_PROMPT` 约束段由 `most of the iCode
process environment`（0.35.2，含 `iCode`）压缩为 `most environment variables`——产品名与自引用均消失，
与 C053 退役同一前提（"上游无自引用则需求在上游层面自然满足"）。B9 原处置（重新插回 `of the {app} process`）
属品牌替换惯性，判断标准与 B5/C053 不一致。AI 自查：B9 处置时按"品牌替换"惯性执行，未重新审视前提。

**退役落码（责任人原则：退役即回退到零上游改动）**：

| 文件 | 改动 | 相对上游净差 |
|---|---|---|
| `skills/adapter.py` | 删 marker 行；`…and most of the {app} process\nenvironment variables.` → 上游原文 `…and most environment\nvariables.` | 品牌定制 **0**；剩余 +25/−1 全为 `skills-aixcoding-dirs` C161–C166（B10 docstring 句式 + `.aixcoding` 根说明），非退役范围 |
| `skills/provider.py` | 两次 `.format()` 去 `app=APP_DISPLAY_NAME`；删 `APP_DISPLAY_NAME` import 与 marker | **零** |
| `aixcoding/tests/branding/test_branding_runtime.py` | 删 `test_c057_c058_skill_prompt_probe_and_render_bind_app`；新增负向守卫 `test_c057_c058_skill_prompt_carry_no_brand_self_reference`（断言模板无 `iCode`/`AIxCoding`/`{app}`，渲染后无 `{app}` 残留）；清理孤儿 import（`re` / `SKILLS_STATIC_PROMPT` / `_create_static_instructions`） | 定制目录 |

**三退役点零上游改动核对**：C053 `context_management.py` 零净差 ✓；C057 `adapter.py` 品牌定制 0 ✓；C058 `provider.py` 零净差 ✓。

**验证**：`--strict` **135 行 / 210 marker / 23 design / 27 退役**（+8 `C181–C188` −3 退役，较升级前 130/205/22/24）；R2/R3（base `1fe4b1cd`）OK；品牌定制 27 passed / 2 skipped（守卫 vacuous 自证：改回 `{app}` 即红）；上游 `tests/service/skills/` 191 passed；`test_builtin_prompts.py` 50 passed；ruff check/format 500 files；`trajectory_wait_inventory` **0 reopened**（本轮不触及 await 表达式——§16 教训落实）。

**登记**：`branding-and-command/design.md` 登记表 −2 / 退役记录 +2（责任人重签 2026-12-01）；本批次 design B9 行追加退役引注、退役计数 1→3、strict 终态 135/210/23/27（重签 2026-12-01）。

## 18. PR #158 双 CI 终态与验收收尾（2026-12-01）

**双 CI 终态（head `d0cccb75`）**：

| 工作流 | run | 结果 | 说明 |
|---|---|---|---|
| AIxCoding Tests（quality gate） | #323（run id `46572474564`） | 首跑 **failure** → Re-run failed jobs 后 **success** | 首跑唯一失败：`Custom tests (ubuntu-latest)` 的 `aixcoding/tests/llm/test_model_queue_cancel.py::test_cancelled_task_while_queued_sends_cancel`（`assert len(cancels) == 1` 得 0；1 failed / 1128 passed / 47 skipped）；govern / Guard hooks ×3 平台 / Custom tests (windows) 全绿 |
| AIxCoding Upstream CI（upstream gate） | #235（run id `46572474654`） | **success** | 首跑即绿 |

**flaky 留档**：`test_cancelled_task_while_queued_sends_cancel` 为计时敏感型（`asyncio.sleep(0.5)` 等队列帧吸收
后 `task.cancel()`，再轮询 2s 等 shielded cancel 请求）。判定非本批次引入的依据：①`d0cccb75` 改动仅
`C187`/`C188` 品牌文案 + `C057`/`C058` 退役，不触及 llm queue；②上一提交 `f96823c1` 同测试绿；③同轮
windows job 绿；④重跑绿。首跑 job 日志经 GitHub API 拉取核对（`fork/temp/`，仅本地留档）。

**TUI 人工目视冒烟**：责任人选路径 A 实际观察（2026-12-01），结果见 §18.1——第 1–5、6a、6b 步 ✅；
第 7 步（排队场景）mock 不可触发（不发 queue 帧），**未执行**，如实记录不写成通过。过程中发现两处记录问题：①二轮 peer review 发现 1
（AI 曾将此项勾为完成但无实际观察记录，已回退后由责任人补观察）；②第 5 步"F4 保持禁用"判据过期
（model-config-restore 批次 `d07c5d43` 已改为下发隐藏只读 / 自定义可编辑），按修正判据判定。
（冒烟过程中发现 `security-prompt-guard` hook 以 exit_code=5 失败拦截全部提示词——根因为 TUI 控制台附着态下
直接 spawn `powershell.exe` 早退；修复草稿 `guard/pack/hooks.yaml` cmd.exe 包装已就位并本机验证，**不并入
PR #158**，已反馈 guard 批次同事待确认；定制目录文件，不占 R2。）

**PR 描述**：待按二轮 peer review 发现 2 修订（最终提交 `d0cccb75` 的改动：8 个新增定制点 / 3 个退役 /
strict 27 退役 / R2 106 / R3 103+3；双 CI 结果；手工冒烟结果含第 7 步未执行说明；回滚方式）——草案已呈报
责任人，本 commit 后定稿粘贴。`requirements.md` 验收复选框全部勾验（TUI 冒烟项注明第 7 步未执行）。

**R2/R3 终态复核（2026-12-01，head `d0cccb75` + 文档收尾）**：`check_r2_diff --base 1fe4b1cd` OK
（**106** 个上游净差文件，全部在授权池）；`check_r3_markers --base 1fe4b1cd` OK（**103 检查 / 3 豁免**）。
较 §17.7 记录的 105/102 各 +1：`d0cccb75` 新增 `prompt_migration.py`（C187）。

**验收结论**：选项 B 口径下，最终验收证据（PR 双 CI 全绿）已达成；本机全量 22 个环境类失败按 §11.1 留档，
不构成验收失败。手工 TUI 冒烟按路径 A 完成（§18.1：6 步 ✅，第 7 步 mock 不可触发未执行）。

### 18.1 TUI 手工冒烟——责任人路径 A（补实际观察），2026-12-01

**裁决**：责任人选路径 A，按 test-plan 7 步实际观察。结果逐条如下（观察人：责任人；TUI 自
`iCode-fork_review` 以 `uv run aixcoding-cli` 启动，mock 7777/7778）。

| 步 | test-plan 手工步骤 | 实际观察（责任人） | 判定 |
|---|---|---|---|
| 1 | `--version` → `aixcoding-cli 0.38.0` | headless 冒烟（机检） | ✅ |
| 2 | `uv run aixcoding-cli` 启动正常无崩溃 | 启动正常 | ✅ |
| 3 | F6 日志面板出现 aixcoding tab | F6 出现 aixcoding tab | ✅ |
| 4 | 顶栏徽标登录态；`/login` `/logout` 可发现 | 登录徽标显示；`/man` 索引含 `/login` `/logout` | ✅ |
| 5 | ~~F4 模型管理入口保持禁用~~ → **判据修正**（见下） | F4 **不禁用**：模型配置界面可打开；下发（服务端目录）模型**不可见、不可编辑**；自定义模型**可编辑** | ✅（按修正判据） |
| 6a | `/sessions` 描述文案 | 命令索引 `/sessions` 描述 = "浏览已保存的会话或按 ID 打开会话"（责任人目视确认；`tui.commands.description.sessions` zh-Hans 译文；英文 fallback "Browse saved sessions or open one by ID"，B14 处置生效） | ✅ |
| 6b | Workspace 侧栏页可见 | Ctrl+G 侧栏 Workspace 页签可见、面板可打开（责任人目视确认；上游新特性，本批次无定制触碰） | ✅ |
| 7 | 排队场景 waiting row 队列文案、取消按钮可用（A6） | **未执行——mock 不可触发**：`aixcoding/mock` 的 `/v1/chat/completions` 流式回复不发 queue 帧（`position` / `queueSize`），waiting row 无从出现。责任人裁决选项 ①：如实记录不写成通过。A6 风险由 `model-queue-progress` 定制测试覆盖逻辑层；两位 peer reviewer 复核 `panel.py:651` 接线（`apply_transcript_order()` 末尾同步调用 + `_turn_waits` 队列提示判断） | 未触发（mock 不支持） |

**第 5 步判据修正（记录档）**：test-plan / requirements / plan 原写"F4 模型管理入口保持禁用（catalog 定制
预期）"，该口径来自 catalog-sync 批次（`790b562e`，2026-11-02）。**model-config-restore 批次
（`d07c5d43`，2026-11-18，在本次升级基线 `a0529a56` 之前已合入）已改为"模型配置恢复官方可编辑——下发模型
隐藏只读、自建模型全量可管"**，代码落点 `models/screen.py` C174–C177（服务端目录档案：侧栏隐藏 / 默认不选 /
删除·保存拒绝）。本批次三处文档沿用旧口径未跟随更新——AI 自查：沿用上游批次冒烟清单时未核对前序批次
（11-18）对同一入口的改动。责任人实际观察（F4 可用、下发不可见不可编辑、自定义可编辑）与 `d07c5d43`
后的代码行为一致，**非回归**；判定按修正判据 ✅。

**第 6a 步说明**：`/sessions` 描述文案出现在**命令索引**（输入 `/` 后的命令列表），非会话浏览界面的搜索框
（后者为 `tui.sessions.search_placeholder`，zh-Hans "搜索全部会话…（匹配 ID、标题、目录和你的提示词）"，
系上游 0.36–0.38 新文案，本次亦随 merge 带入）。两处均为 B14 / merge 语义生效的佐证。

**小结**：7 步中 6 步 ✅（第 1–5、6a、6b），第 7 步因 mock 不支持 queue 帧**未执行**（非失败）。TUI 冒烟
验收项按此判定为通过，第 7 步状态在 requirements / PR 描述中如实标注。
