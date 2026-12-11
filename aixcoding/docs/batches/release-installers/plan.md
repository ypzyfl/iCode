# 任务清单：正式版安装包独立验证

## 状态

设计与 ADR 已签认，`self-review.md` 已签认；`feat/release-installers` 基于 `origin/main_aixcoding_cli`，主 CD 零差异。已按 PR #159 Peer Review 意见完成 B1/B2/C2/C4/C6 修复，待提交更新、重写 PR 描述并完成合并后的真实 Actions 验证。

## 待办

- [x] `fix/macos-native-launcher`：双架构原生启动声明及载荷反例回归；未改流水线或 Release 二进制。
- [x] 完成本轮完整定制/Smart 验证与独立、跨模型增量评审，无剩余 blocker。
- [ ] 重新生成 PKG 后在无 Rosetta 的 M1 上双击验收。

- [x] 撤出原工作区94行旧接线；新分支仅迁入独立流所需文件，未带遥测/版本/旧方案。
- [x] 完成正式版准入、校验、解包和六平台 runner 独立验证，仅上传 Artifacts。
- [x] 完成定向测试、完整定制测试、架构检查、双 AI 自审及 `self-review.md` 签认。
- [x] 按 PR #159 Peer Review 修复 Windows Git Bash 探测（B1）、补齐 design.md 章节（B2）并清理次要文档/注释（C2/C4/C6）。
- [ ] 更新 PR #159 描述（B3）并完成复审合并；合并后以正式 Release 触发真实 Actions 与内网试装。
