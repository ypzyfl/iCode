# 任务清单：CSAS 客户端请求头统一注入

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

签认完成：design.md、ADR、self-review.md 均由责任人签认（2026-12-11，确认意见：无特殊意见），`check_docs.py --closure` 通过；git 提交与推送经责任人明确授权（2026-12-11）。下一步归责任人：提 PR（目标 `main_aixcoding_cli`）并走 peer review。

## 待办

- [x] 从 `llm-status-code` 分支摘取请求头三文件（`client_headers.py`、`hooks.py` +2、`test_client_headers.py`），逐字节核对与源分支一致
- [x] 摘取自包含化（CLI 基座无 telemetry 可用；telemetry 探针对父包缺失鲁棒）
- [x] 起草 requirements / design / test-plan / plan / verification / self-review 六件 + `ADR-csas-client-headers--wire-header-contract`
- [x] 测试零豁免改造：4 个 telemetry `skipif` 改为 import 缝隙 stub 注入
- [x] 双 AI 自审 2 轮：第 1 轮零 blocker（F1 异常面/F2 锚定/F4 措辞已修复）；第 2 轮增量闭环（NF1/NF2 文档失真已修复）；F3/F5 记入 self-review 未修项
- [x] 门禁验证：单测文件 20 passed 零 skip；verify.py --smart 与架构套件的全部失败已逐一甄别为环境噪音（pwsh 缺失/symlink 特权/Git Bash 布局/长路径关闭/负载敏感/Windows 路径分隔符守卫），本批相关范围零失败；ruff、ty 三平台、`check_docs` 通过；`gen_customizations --strict` 对被跟踪内容零错误（72 错全在并行任务未跟踪目录）
- [x] 责任人签认 design.md 与 ADR（2026-12-11，确认意见：无特殊意见）
- [x] 责任人签认 self-review.md（2026-12-11，确认意见：无特殊意见）
- [x] git 提交与推送授权（2026-12-11，责任人明确指令"提交并推送到远程"）
- [ ] 责任人提 PR 并走 peer review（`PEER-REVIEW-HOWTO.md`；PR 描述按 DEVELOPMENT.md §7）
- [ ] 真机验证：`CHRYS_DEBUG_LLM_RAW_HTTP_LOG=1` 起一次 CLI 对话，确认四个 `X-CSAS-*` 头实际发出（见 test-plan「手工验证步骤」）

## 挂起与备忘

- **F3（未修项，已随 self-review 签认）**：telemetry 缺席树上每请求一次失败 import 走查，微秒级；负缓存不值复杂度。责任人签认时无特殊意见，维持未修。
- **F5（已随 self-review 签认）**：双 AI 自审的评审 AI 与开发 AI 同工具同模型（GLM-5.3/ZCode 异会话）。责任人签认时无特殊意见、未要求异源复核，按本轮"异会话独立评审"口径记录；peer review 阶段如需异源复核由责任人安排。
- 工作区存在其他并行任务的未跟踪文件（`.codebuddy/`、`.workbuddy/`、`aixcoding/docs/batches/llm-status-code-adaptation/*.md`、`aixcoding/docs/pr/`、`NUL`）——本批不触碰、不提交；提交时只显式 stage 本批路径。注意 `gen_customizations --strict`、`check_r2_diff.py`、`check_r3_markers.py` 会扫描工作区未跟踪文件，在本机运行会因这些遗留物报错（见 verification.md 提交前门禁一节）。
- telemetry context 模块在另一分支：合入后 `current_channel()` 按契约自动接通真实渠道，届时在 verification.md 追加真机记录并核对真实模块面。
- `llm-status-code` 主线与本分支的合入顺序见 design「风险与最坏情况」（两处有意分叉，以本分支为准合流）。
