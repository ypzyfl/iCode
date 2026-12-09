# 自评审记录：网关 8 位状态码（`S00…`）与失败文案展示适配（v2 批次）

<!--
签认规则（R10 · 记录档）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
本文件由 AI 补充评审证据；责任人已于 2026-12-09 签认，技术 blocker 已清零，剩余 minor 见正文。
-->

- 责任人：李海潮
- 状态：已确认
- 确认日期：2026-12-09
- 确认意见：无特殊意见
- 开发 AI：llm-status-code-v2 原实施会话（现有提交未记录模型标识）；Blocker 修复与文档补充为 CodeBuddy 主会话
- 评审 AI：CodeBuddy `code-explorer` 子代理（独立只读会话，两轮：初评 + blocker 修复复审）

## 2026-12-09 评审结论：技术 blocker 清零，已签认

- 轮次：2 轮（初评发现 2 blocker + 4 minor → 修复 → 独立增量复审无 blocker）。
- 方案与实现评估：主链路与两项 blocker 修复均符合 design/requirements；旧字段兼容、未知码退化与日志要求已有行为锚定。剩余 minor 为测试覆盖与文档收敛问题，不阻断本次技术修复。
- blocker 处置：2 项均已修复并复验，证据见 `verification.md`「Blocker 修复复验」。

### Blocker 处置

1. **`S00QQ008` 丢失旧码 `INVALID_REQUEST`（已修复）**
   - 修复：`codes.py` 的 `S00QQ008` 行补回 `legacy="INVALID_REQUEST"`；共享旧码的反向映射改为首行胜出，`INVALID_REQUEST → S00QA001` 保持不变。
   - 验证：正向码表、反向映射、ACP `providerCode=INVALID_REQUEST` / `errorCode=S00QQ008` 均有断言；相关定制套件 **148 passed**。

2. **未知 `S00…` 带外路径留痕不完整（已修复）**
   - 修复：`verdict_for` 对未知 S00 码保留 `unified_code`、清空 legacy `err_code`；`is_gateway_code` / `unified_code_of` 接受任意 S00 家族；流内与带外挂载均记录“网关未知状态码”；带外 observer 也能识别未知契约 A 码。
   - 验证：流内、带外挂载、observer、ACP 仅输出 `errorCode` 不输出 `providerCode` 均有断言；相关定制套件 **148 passed**。

### 复审补充修复

- 初评 minor「带外 observer 把已知 S00 码误记为 legacy errCode」已修复：`outband.py` 改用 `is_legacy_code` 区分旧码与 8 位码，并补日志断言。
- 复审提到的「未知 S00 码放在旧 `code` 字符串槽」按 design §B 不属于兼容范围：该槽只接受网关旧名，`error_code` / `err_code` 已覆盖未知 S00 码，无需扩大。

### Minor（剩余，待责任人裁决）

1. **码表不是 design 描述的单一事实来源**：`codes.py` 同时维护 `_GATEWAY_FAILURES` 与独立的 `_V1_VERDICTS`，存在后续漂移风险；需按 design 收敛或在 design 中明确接受双表。
2. **测试覆盖缺口**：码表参数化仅覆盖 13/30 条；缺 `ExchangeRecorder.failed` 端到端锚点；缺 TUI“display 已含 raw → 只一行”正向用例；展示测试未分别用中英 renderer 验证；未知码缺 `translate/attach → failure_facts → failure_fields` 全链路断言。
3. **测试计划漂移**：`test-plan.md` 仍把 `llm_code` 写成支持字段，与 design/实现结论相反；`tui/test_error_card_dedupe.py` 实际不存在。
4. **设计文案笔误**：`design.md` 的 `S00UN` 后缀示例写 408，reference/test-plan/实现均为 `S00UN504 → 408`。

### 验证摘要

- 目标文件测试：**39 passed**。
- 相关定制套件：**148 passed**。
- 上游回归测试：**224 passed**。
- Ruff / Format：通过。
- Ty：win32 / linux / darwin 三平台通过。
- `gen_customizations.py --strict`：通过。
- 完整 `verify.py --smart`：仍受本机既有环境限制失败，详见 `verification.md`。

### 未修项

- 无未修 blocker。
- 上述 4 个 minor 未在本轮处理，需责任人裁决修/不修。
- 责任人已于 2026-12-09 完成签认，`check_docs.py --closure` 已通过。

## 2026-12-09 请求头增补评审：通过（0 blocker）

- 范围：`llm_call_interception/client_headers.py`、`hooks.py` request hook、`test_client_headers.py`。
- 实现：在 policy 处理后的最终请求上统一写入四个 CSAS 头；版本取 `chrys.__version__`，不使用桌面/IDE 版本；OS/架构按契约映射；失败不破坏模型调用。
- 初评 blocker：
  1. 盖章过早，policy 可覆盖或删除 → 已改为 policy 后盖章，并补替换/重复头测试。
  2. plugin/web 渠道无生产来源 → 渠道映射支持四值，closed/invalid 回退 CLI；增量复审确认当前无 plugin/web 生产路径，不构成 blocker。
- 验证：拦截套件 **164 passed**，网关状态回归 **61 passed**，Ruff / Format / Ty 三平台通过。
- 未修项：无新增 blocker；未来接入 plugin/web 客户端时补渠道来源链路测试。
