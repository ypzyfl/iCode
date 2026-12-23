# 任务清单：流式看门狗默认超时 300 秒提升为 600 秒（stream-stall-timeout）

> 活文档（AI 维护，不签认）。续接入口：当前状态、下一步、挂起事项。AI 每次接手先读本文（DEVELOPMENT.md §4 第 1 步）。

## 状态

**双 AI 自审已收敛，待责任人签认 self-review.md**（2026-12-23）：第 1 轮 3 个 blocker（B1 side call 非流式
read 超时波及面与文档冲突、B2 接线 `except Exception` 静默吞错、B3 test-plan 覆盖矩阵失真）已按拍板修复；
第 2 轮增量复审通过（另删 1 条与 `test_client_read_timeout_is_600_for_default_profile` 完全重复的用例）。
上游改动 4 文件 `+45/−5`，定制测试 27 passed，`verify.py --smart` 第二轮 upstream 8163 passed（唯一失败在干净
HEAD 副本上同样复现，属环境既有问题）。下一步：责任人签认 self-review.md、本地提交。

## 待办

- [x] 阅读开发规范与目录规范，确认管线要求
- [x] 代码调研：确认 profile 超时到 4 个消费点（httpx read、主/子/工作流看门狗两层）的映射链路
- [x] 起草 requirements.md / design.md / test-plan.md / plan.md / ADR 草案
- [x] 责任人签认 design.md 与 ADR（2026-12-23，签认 = R2 批准落盘）
- [x] 实现定制模块 `src/chrys/kernel/aixcoding/stream_stall.py`
- [x] 上游 4 处接线（clients.py / builder.py / tools.py / agent_node_build.py）+ 标记注释
- [x] 定制测试 `aixcoding/tests/stream_stall/`（初版 25 passed）
- [x] 运行 ruff / format / ty 三平台 / `test_layering` / `verify.py --smart --paths` / `gen_customizations.py --strict` / `check_docs.py`
- [x] 补 verification.md 验证记录
- [x] 双 AI 自审第 1 轮（评审 AI：WorkBuddy Kimi-K3.2-Flash；开发 AI：WorkBuddy DeepSeek-V4.1-Flash）
- [x] 按拍板修复 B1/B2/B3/S2：4 处 except 补 detail 日志；requirements/design/test-plan/ADR 同步；
      新增 3 条测试（只改 read、env 覆盖经 create_client、非流式忽略 timeout 事实锁定）与降级日志断言（28 passed）
- [x] 增量复审（同一评审 AI，只审增量 diff）：通过，见 self-review.md
- [ ] 责任人签认 self-review.md（签认后 `check_docs.py --closure` 的草案项消除）
- [ ] 本地提交（git 写操作逐条授权）

## 挂起与备忘

- 初版讨论（方案 C-2）只改 3 处看门狗；调研发现 httpx `read` 超时同取 `http_read_timeout`
  （`clients.py:496`），只抬看门狗会在 300 秒先抛 `ReadTimeout`，故 design 增第 4 处接线
  （`clients.py`），已在 design 备选对比中记录。
- 自审 B1 拍板①：`httpx.Timeout.read` 为 client 级共享参数，`get_final_response(stream=False)`
  忽略 `timeout` 参数（`one_shot.py:82-83`），非流式请求/非流式 side call 的 read 超时随主路径
  一并 300→600，已作为已知波及面写入 requirements/design/ADR 并以测试锁定；收窄实现被否决。
- `check_docs.py --closure` 在 self-review.md 签认前会报 1 条草案 error（预期，签认后消除）。
- 待签认期间不要动上游文件；`check_docs.py` 在 ADR 签认前对草稿状态属预期。
