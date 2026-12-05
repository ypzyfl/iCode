# 任务清单：正式版安装包独立验证

## 状态

设计与ADR已签认，实现与独立评审完成；feat/release-installers 基于 origin/main_aixcoding_cli。主CD无差异，原工作区94行旧接线已撤出。提交/推送以Git记录为准，人工评审签认与真实Actions尚待完成。

## 待办

- [x] 撤出原工作区94行旧接线；新分支仅迁入独立流所需文件，未带遥测/版本/旧方案。
- [x] 完成正式版准入、校验、解包和四runner独立验证，仅上传Artifacts。
- [x] 清理旧说明、完成135项定向/1260项定制/200项架构检查及独立review。
- [ ] 责任人签认self-review.md；随后安排真实Actions与内网试装。
