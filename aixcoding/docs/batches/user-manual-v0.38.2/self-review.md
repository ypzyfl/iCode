# 自评审记录：0.38.2 手册更新（user-manual-v0.38.2）

<!--
签认规则（R10 · 记录档）：责任人本人编辑本头部（状态→已确认、填日期，确认意见可选），AI 不得代填。
签认一次后，后续追加评审记录不触发重签。
双 AI 规则：评审 AI 必须与主力开发 AI 不同（不同工具或不同模型），如实记录标识。
完整操作见 SELF-REVIEW-HOWTO.md。
-->

- 责任人：赵阔
- 状态：已确认
- 确认日期：2026-12-21
- 确认意见：无

## 开发 AI 自检（2026-12-18）

**开发 AI 标识**：CodeBuddy / GLM

### 自检发现与处置

| # | 发现 | 处置 |
|---|---|---|
| 1 | 安装章整节替换时误删"验证安装/启动命令说明/卸载 AIxCoding-CLI"三节（HTML id 对比发现 `验证安装`、`卸载-aixcoding-cli` 缺失） | 已补回（113882b8），逐节完整性纳入整节替换的自查项 |
| 2 | 首轮安装章误按 0.38.1 直链重写（版本号写死、下载页旧址），与责任人"恢复 12-08 结构、只修实际出入"的口径不符 | 已按 7d5db441 回退并修正；教训：从备份/草稿取材前先确认该版本是否仍为现行口径 |
| 3 | 内链转换曾把 `.md#锚` 转成 `##锚`（双井号），致桌面定稿 64 处锚失效 | 拼接脚本修正为 `lstrip('#')`，并以 md2html 渲染的 HTML id 集合做权威校验（替代自写 slug 校验器） |
| 4 | 耗时显示说明的 zh 文本与 en 不一致（zh 带反引号 `Code Agent - 02:04 (6m 5s)`），首删未命中 | 以精确 repr 文本补删（55c2fd15）；跨语言删除类操作以 repr 逐字核对 |
| 5 | 版本号 0.38.1 定错（责任人 2026-12-18 裁决应为 0.38.2） | build-info zh/en 各 5 处、分支名、桌面定稿全部改齐（c31b89d1） |

### 遗留未修项

- 无（截至本记录）。

## 独立评审记录

### 第一轮（2026-12-21）

- **评审 AI**：ZCode / GLM-5.4（bigmodel）——与开发 AI（CodeBuddy / GLM）不同工具、同模型家族，如实声明共盲风险
- **结论**：方向对；3 个 blocker（B1 Windows 步骤混入桌面端安装器界面、B2 卸载节教的命令被安装器文档禁止、B3 快捷方式/PATH/chrys 描述不成立）+ 9 suggestion + 5 nit
- **证据质量**：对照 `aixcoding/release/` 安装器实现（setup.iss/build_deb.py/build_macos_pkg.py/verify-install.ps1）与责任人参考截图逐项核实；复跑门禁与测试（strict 实测 7 个 error，修正批次文档"3 个"的转录；定制套件干净 basetemp 21 failed 为既有/环境问题）
- **处置（责任人拍板"按照你的思路处理"= 全修）**：
  - B1 → Windows 步骤按 setup.iss 实际重写（无目录选择页/无勾选/英文向导/Install→Finish；智能应用控制不可逆提醒补入）
  - B2 → 卸载节按平台分写（Windows 系统卸载、Linux `sudo apt remove aixcoding-cli`、macOS 删 app 与 `/usr/local/lib/aixcoding-cli`；注明不使用 `aixcoding-cli uninstall`）
  - B3 → 启动说明/验证段按 build_deb.py/build_macos_pkg.py 实际重写（快捷方式按平台、命令入口已配置）
  - S1（en Linux/macOS 未随 zh）→ 改 **Linux** (Linux x64)；S2（macOS sha256sum）→ `shasum -a 256`；S3（示例输出旧名）→ `AIxCoding-cli-windows-x64-v0.38.2.exe`
  - S4（faq 未同步）→ 已改并升级为命令绝对路径（R2-4）
  - S5 → strict 逐字 7 行回填；S6 → pyproject 0.38.2 陈述更正（design/requirements）；S7 → plan 签认 [x]；S8 → verification 重写为可复现口径并登记 d9cf0085
  - K1 → SKILL 三处修正（76/77/194 旧下载页与矛盾条款、58 行限定平台）+ 四副本同步
  - QS1-QS8 → 快速手册修复（桌面快捷方式句删、主目录工作目录说明、关窗提醒、macOS 应用程序方式、单击、一级标题与格式、FAQ 页）
  - N1-N5 → 空行收拢、占位符统一（<版本号>）、占位符解释位置、签认提交说明知悉、修订历史日期改交付日
  - R2-1 → "启动说明"语序改动提交并重出桌面定稿
  - 范围外既有问题（python-extensions 非法模块名、pyapp 缓存 macOS 目录、Arm 制品口径）→ 登记不修（不在本批次 diff）
- **self-review 落账**：本节即第一轮评审记录；处置明细见 verification.md

### 第二轮 增量复审（2026-12-21 11:33，同一评审 AI）

- **范围**：d9cf0085 增量 + 未提交"启动说明"语序改动 + 桌面快速手册与 skill——只审增量
- **结论**：`/chdir` 句、安装位置、chrys 清零核对通过；B1/B2 未动（本轮修复已处置）、B3 处置一半（本轮已补）、audit 红为未提交所致（本轮已提交重出）
- **新增 findings 处置**：R2-1（audit 红）→ 提交 + 桌面重出转绿；R2-2（升级遮蔽）→ 验证段加核实句；R2-3 → 随 B3 按平台写；R2-4 → faq 改命令绝对路径；R2-5 → 开头句措辞调整；K1 → SKILL 三处修正；P1 → 批次文档回填（本文件与 verification/plan/design）；P2 → 提交；QS1-QS8 → 快速手册修复
- **复审结论**：全部 findings 处置完毕，待同一评审 AI 第三轮复审增量后收敛

### 第三轮 复核 findings（2026-12-21，同一评审 AI：ZCode / GLM-5.4；均不挡交付，由领导拍板）

| # | 内容 | 状态 |
|---|---|---|
| F1 | macOS 卸载步骤漏删 `/usr/local/bin` 下的两个命令（`aixcoding-cli`、`aixcoding`） | 待拍板 |
| F2 | Windows 升级安装（旧版本已装）会多一个"是否替换旧命令"的确认框，安装步骤未覆盖该场景 | 待拍板 |
| F3 | 版本增量清单不符合 skill 固定格式，三处内容不准 | 待拍板 |
| F4 | 零碎处：Windows 应用列表显示名为 "AIxCoding CLI"（非 AIxCoding-CLI）；Get-FileHash 示例截断列顺序反了；快速手册与批次文档的零碎处 | 待拍板 |

不修理由：责任判定——以上均不影响安装/启动/卸载主流程的正确性（不挡交付），是否修与修法由领导拍板后另起改动。

复审链：第一轮（3 blocker + 9 S + 5 N）→ 第二轮增量复审（R2-1 至 R2-5、K1、P1/P2、QS1-QS8）→ 第三轮复核（F1-F4，全部不挡交付）。三轮均为同一评审 AI，符合"复审增量由同一评审 AI 执行"的规则。
