# 任务清单：OTel 埋点 CD 发布与 CI 资源对齐

## 状态

`design.md` 与新 ADR 已由责任人签认。工作流补全、上游 R2 白名单放行、旧 ADR 取代状态、定向契约测试及本地全套验证均已完成（88 passed，R2/R3/定制点登记/Ruff 全部通过），等待责任人签认 `self-review.md` 并授权提交推送。当前分支 `main_aixcoding_cli_0.41.0`，基线 `3a8ae85f`。

## 待办

- [x] 对比 `cd.yml` 与 `aixcoding-otel-business-telemetry-cd.yml` 差异并确认全补范围。
- [x] 起草 `requirements.md`、`design.md`、`test-plan.md` 与新 ADR 草案。
- [x] 责任人签认 `design.md` 与新 ADR（落盘 R2 审批与旧 ADR 取代状态）。
- [x] 实施工作流补全、上游白名单放行与定向契约测试。
- [x] 运行定向 pytest、Ruff、R2/R3、定制点登记与文档校验，记录 `verification.md`。
- [x] 责任人签认 `self-review.md` 并通过 `check_docs.py --closure`。
- [ ] 按逐条授权提交并推送到 `origin/main_aixcoding_cli_0.41.0`。
