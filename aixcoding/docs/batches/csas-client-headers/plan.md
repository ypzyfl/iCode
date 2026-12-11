# 任务清单：CSAS 客户端请求头统一注入

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

PR #177 已提出（`feat/llm-csas-client-headers` → `main_aixcoding_cli`），head `f9b1a0fa` 上 CI 全绿；peer review（评审 AI：GLM-5.4 / CodeBuddy）结论 Approve、零 blocker。评审建议 1–3 已处置（纯测试改动，工作树待提交）；建议 4 与 F5 待责任人。

## 待办

- [x] 从 `llm-status-code` 分支摘取请求头三文件（`client_headers.py`、`hooks.py` +2、`test_client_headers.py`），逐字节核对与源分支一致
- [x] 摘取自包含化（CLI 基座无 telemetry 可用；telemetry 探针对父包缺失鲁棒）
- [x] 起草 requirements / design / test-plan / plan / verification / self-review 六件 + `ADR-csas-client-headers--wire-header-contract`
- [x] 测试零豁免改造：4 个 telemetry `skipif` 改为 import 缝隙 stub 注入
- [x] 双 AI 自审 2 轮：第 1 轮零 blocker（F1 异常面/F2 锚定/F4 措辞已修复）；第 2 轮增量闭环（NF1/NF2 文档失真已修复）；F3/F5 记入 self-review 未修项
- [x] 门禁验证：verify.py --smart 与架构套件的全部失败已逐一甄别为环境噪音，本批相关范围零失败；ruff、ty 三平台、`check_docs` 通过
- [x] 责任人签认 design.md 与 ADR（2026-12-11，确认意见：无特殊意见）
- [x] 责任人签认 self-review.md（2026-12-11，确认意见：无特殊意见）
- [x] 提交 `f9b1a0fa` 并推送；提 PR #177（head 上 CI 全绿）
- [x] peer review：Approve，零 blocker（4 条建议、1 条待裁决）
- [x] 处置评审建议 1/2/3：测试 20 → 26 用例，4 个存活变异体全部被杀（见 verification.md「peer review 建议 1–3 处置」节）
- [ ] 提交并推送本轮测试改动与活文档（等责任人授权）
- [ ] 责任人在 PR 回应：建议 4（allowlist 的 `plugin` / `web` 是网关契约还是预留）、F5 一行结论
- [ ] 真机验证：`CHRYS_DEBUG_LLM_RAW_HTTP_LOG=1` 起一次 CLI 对话，确认四个 `X-CSAS-*` 头实际发出（见 test-plan「手工验证步骤」）

## 挂起与备忘

- **评审建议 4（待责任人）**：telemetry 分支的产品代码只构造 `desktop` 与 `cli` 两种渠道，`plugin` / `web` 当前无生产者。若属契约预留，ADR 后果节注明一句（属不改变结论的背景补充，不需重签）。
- **F5（评审人要求在 PR 留一行结论）**：双 AI 自审的评审 AI 与开发 AI 同工具同模型（GLM-5.3/ZCode 异会话），责任人签认时无特殊意见；本轮 peer review 换用了不同模型的 AI。责任人二选一：接受本轮 peer review 作为独立性补位，或确认已人工完成三阶段检查。
- **评审未覆盖、仍待处理**（作者侧复核提出）：
  - 排队取消侧路请求（`service/aixcoding/llm_queue/queue_cancel.py`）直连同一网关的取消端点，不经工厂，不带四个头。是否需要待与网关确认；无论答案如何，requirements 非目标应补一句。
  - "启动注册 → 工厂 → 传输层"这段生产组合经探针实测成立（四头到达传输层），但没有自动化测试钉住。
  - 四个头的名称与取值在仓库内除本批文档外没有来源，ADR 未标注外部依据。
- **F3（未修项，已随 self-review 签认）**：telemetry 缺席树上每请求一次失败 import 走查，本机实测约 19–24 µs；负缓存不值复杂度。维持未修。
- 工作区存在其他并行任务的未跟踪文件（`.codebuddy/`、`.workbuddy/`、`aixcoding/docs/batches/llm-status-code-adaptation/*.md`、`aixcoding/docs/pr/`、`NUL`）——本批不触碰、不提交；提交时只显式 stage 本批路径。注意 `gen_customizations --strict`、`check_r2_diff.py`、`check_r3_markers.py` 会扫描工作区未跟踪文件，在本机运行会因这些遗留物报错（见 verification.md 提交前门禁一节）。
- telemetry context 模块在另一分支：合入后 `current_channel()` 按契约自动接通真实渠道，届时在 verification.md 追加真机记录并核对真实模块面。peer review 已预先比对 `origin/fix/desktop-telemetry-0.38.0` 的 `telemetry/context.py`，`desktop_prompt`、`DesktopPrompt.closed`、`Channel.type`、`detect_channel()` 四处与本批 stub 假设一致。
- `llm-status-code` 主线与本分支的合入顺序见 design「风险与最坏情况」（两处有意分叉，以本分支为准合流）。
