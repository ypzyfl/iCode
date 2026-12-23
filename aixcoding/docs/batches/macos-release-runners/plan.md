# 任务清单：macOS 发布流水线高性能资源

## 状态

责任人已签认设计与 ADR，实施完成，定向回归（77 项）、补跑架构检查（200 项）、Ruff 和登记检查通过。Smart 全量定制子套件及上游 tests 有失败，已记录范围和基线发布条件证据。独立评审代码层面无 blocker，真实 Actions 验收尚待进行。实现基线：`feat/aixcoding-cli-0.38.2_mactest` @ `f9b3a3d0`。

## 待办

- [x] 核对三个流水线、现有 skip_ci、安装器矩阵来源和官方 runner 标签。
- [x] 完成需求、设计及 ADR 草案。
- [x] 责任人审核并签认 design.md 与 ADR。
- [x] 实施两处 CD 矩阵替换、R3 marker、定制工具及回归测试。
- [x] 执行本地验证、定制点登记核对（Smart 非零及补跑结果见 verification.md）。
- [ ] 双 AI 评审、修复及责任人签认 self-review.md。
- [ ] 真实 Actions 联调，记录实际高性能资源调度与两种 CD 路径结果。
- [ ] 交付 PR 变更导览。

## 挂起与备忘

- 已有 skip_ci 的七个 marker 通过本次签认补登记，strict 已通过。
- 当前 gh CLI 凭据无效，仓库高性能 runner 权限、实际配额及联调仍待核实。
- 主分支与本发布测试分支的 CD 有差异，实际合并目标由责任人指定。
