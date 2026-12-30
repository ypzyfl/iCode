# 安装和使用技能

技能是一组可复用的操作说明，可以附带参考资料和脚本，用于扩展智能体处理特定任务的能力。本指南介绍如何为“内置”类型的智能体安装技能、确认技能已加载，以及使用技能。

## 1. 技能安装位置

根据技能的使用范围和共享需求，选择合适的安装位置：

| 位置                                   | 适合情况                                         | AIxCoding-CLI 中的加载方式        |
| ------------------------------------ | -------------------------------------------- | --------------------------- |
| AIxCoding-CLI 用户技能目录                 | 希望 AIxCoding-CLI 中所有“内置”类型的智能体都能使用           | 始终自动加载                      |
| Agent Skills 共享目录                    | 希望在 AIxCoding-CLI 与其他支持 Agent Skills 的工具之间共享 | 默认自动加载，可针对智能体关闭             |
| `<working-directory>/.agents/skills` | 只希望在当前工作目录中使用                                | 勾选“加载工作目录技能”后才加载，也可针对智能体关闭  |
| 工作区文件夹中的 `.agents/skills`            | 供该工作区的会话使用                                   | 受“加载工作目录技能”和智能体的工作文件夹技能开关控制 |
| 自定义目录                                | 希望从指定位置加载                                    | 需要在相应智能体配置中手动添加             |

其中，`<working-directory>` 表示当前工作目录。工作目录中有未加载的技能时，AIxCoding-CLI 会弹出提示。切换工作目录或工作区后，AIxCoding-CLI 会重新加载新工作目录中的技能。

技能目录在不同平台上的路径如下：

| 目录                            | macOS 和 Linux                                                                                                                                                       | Windows                                                                                                                         |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| AIxCoding 默认用户级技能目录           | `~/.chrys/skills`                                                                                                                                                   | `%APPDATA%\chrys\skills`                                                                                                        |
| AIxCoding-CLI 用户技能目录          | `~/.aixcoding/skills`                                                                                                                                               | `%USERPROFILE%\.aixcoding\skills`                                                                                               |
| AIxCoding 市场技能                | `~/.aixcoding/market-skills`                                                                                                                                        | `%USERPROFILE%\.aixcoding\market-skills`                                                                                        |
| AIxCoding 团队技能                | `~/.aixcoding/team-skills/<team>`                                                                                                                                   | `%USERPROFILE%\.aixcoding\team-skills\<team>`                                                                                   |
| IDE 技能                        | `~/.aixcoding_intellij/{skills,market-skills,team-skills/<team>}`                                                                                                   | `%USERPROFILE%\.aixcoding_intellij\{skills,market-skills,team-skills\<team>}`                                                   |
| 桌面端安装存储技能                     | mac:  `~/Library/Application Support/AIxCoding/users/<key>/private/skills/system`<br>linux:  `${XDG_CONFIG_HOME:-~/.config}/AIxCoding/users/<key>/private/skills/system` | `%APPDATA%\AIxCoding\users\<key>\private\skills\system`<br>`%APPDATA%\AIxCoding\<env>\users\<key>\private\skills\system`        |
| Agent Skills 共享目录             | `~/.agents/skills`                                                                                                                                                  | `%USERPROFILE%\.agents\skills`                                                                                                  |
| AIxCoding 工作区Skills目录         | `<cwd>/.aixcoding/skills`                                                                                                                                           | `<cwd>\.aixcoding\skills`                                                                                                       |
| AIxCoding 工作区 agents Skills目录 | `<cwd>/.agents/skills`                                                                                                                                              | `<cwd>\.agents\skills`                                                                                                          |
| 已登记工作区参考文件夹的 agents 目录        | `<folder>/.agents/skills`                                                                                                                                           | `<folder>\.agents\skills`                                                                                                       |


对于默认安装位置，将技能目录复制或移动到对应位置即可。使用自定义目录时，无需移动技能，只需在相应智能体的配置中添加技能所在目录。

AIxCoding-CLI 会在已配置的技能目录及其最多两层子目录中查找 `SKILL.md` 文件。找到 `SKILL.md` 后，将所在目录识别为一个技能目录，不再继续查找其中嵌套的技能。

## 2. 安装并启用技能

AIxCoding-CLI 用户技能目录始终自动加载。Agent Skills 共享目录默认也会自动加载；当前工作目录中的技能目录在勾选“加载工作目录技能”后加载。若曾在智能体配置中关闭对应来源，需要重新启用。使用自定义目录时，需要将目录添加到相应智能体的配置中。

如需直接在智能体 YAML 中定义不带文件的内嵌技能，请参阅[智能体配置文件](../../reference/agent-profile.md#智能体配置文件参考)。

如需检查或调整智能体的技能配置，请按以下步骤操作：

1. 在输入栏中输入 `/agents skills`，打开当前智能体的“技能”标签页。如需配置其他智能体，在左侧列表中选择。
2. 根据技能所在位置，确认对应的技能来源已启用：

   * “从用户文件夹加载技能（如果存在）”对应 Agent Skills 共享目录；
   * “从工作目录和参考文件夹加载技能（如果存在）”对应 `<working-directory>/.agents/skills` 及工作区参考文件夹中的 `.agents/skills`，仅在“设置 → 安全管控 → 工作目录信任”中勾选了“加载工作目录技能”时生效。

3. 如果技能位于其他目录，点击“+ 添加”，填写技能所在目录：

   * 使用相对于工作目录的路径时，勾选“相对路径”。
   * 使用绝对路径时，取消勾选“相对路径”。

4. 如果技能包含脚本，确认脚本扩展名已列入“允许的脚本扩展名”。默认启用 `.py`、`.sh` 和 `.ps1`；其他可选扩展名包括 `.ts`、`.js` 和 `.rb`。运行脚本所需的解释器必须已经安装。在 Windows 上，`.sh` 脚本需要 Windows 版的 `bash`，例如 Git for Windows 安装的 `bash`；AIxCoding-CLI 不会使用 WSL 的 `bash`。
5. 如需调整技能脚本的最长运行时间，在“脚本执行超时（秒）”中填写正整数。
6. 点击“保存”。

> **注意**：技能脚本会作为本地进程运行，不受安全沙箱隔离。安装第三方技能前，请检查 `SKILL.md`、脚本及其他相关文件，仅安装来自可信来源的技能。AIxCoding-CLI 通过 `run_skill_script` 工具运行技能脚本；该工具是否需要确认，取决于智能体审批规则和当前审批模式。

技能脚本向标准输出或标准错误输出超过 32 MiB 时，AIxCoding-CLI 只保留这部分输出的开头和结尾，中间部分不会保存，结果中会告诉智能体有多少内容没有保留。

## 3. 确认技能已加载

智能体及其普通子智能体一起加载时，如果使用相同的技能目录和扫描选项，AIxCoding-CLI 会在本次加载中只扫描一次这些文件。每个智能体仍保留自己的技能配置和脚本设置。加载窗口会显示正在加载技能的子智能体。加载期间修改的文件会在后续刷新时生效。

保存智能体配置并返回会话后，AIxCoding-CLI 会重新加载技能。如果直接在磁盘上添加技能目录或修改其中的文件，AIxCoding-CLI 不会实时监控这些变化。下一次发送消息或执行 `/reload` 时，AIxCoding-CLI 会先重新扫描当前智能体已启用的技能目录，再处理该消息。

可通过以下任一方式确认技能已加载：

* 在输入栏中输入 `/` 后，继续输入技能名称（例如 `/release-`）。自动补全列表会随输入内容筛选匹配项；技能名称出现在“已加载技能”分组中，即表示已加载。
* 输入 `/runtime`，或点击输入栏上方状态栏右端显示的技能数量，打开“运行时详情”窗口，然后在“技能”标签页中查看技能名称和来源。

如果技能未出现，请依次检查：

* 使用 Agent Skills 共享目录或工作目录技能目录时，是否已启用对应选项（工作目录技能目录还需勾选“加载工作目录技能”）；使用自定义目录时，是否已将其添加到当前智能体。
* 技能目录是否位于所选位置或其最多两层子目录中。
* 技能是否符合[创建技能的基本规范](#创建技能的基本规范)。

## 4. 使用技能

技能通常无需手动调用。当任务与某个技能的描述匹配时，智能体会自动加载该技能的完整说明，并按照其中的指引执行任务。例如：

```text
根据当前仓库从上一个版本以来的变更起草发布说明。
```

也可以在消息开头使用 `/skill-name` 显式调用已加载的技能。例如：

```text
/release-notes 根据当前仓库从上一个版本以来的变更起草发布说明。
```

如果技能名称与 AIxCoding-CLI 的内置斜杠命令相同，则无法使用 `/skill-name` 显式调用该技能。此时，可以在消息中直接指定技能名称，例如：

```text
使用 release-notes 技能，根据当前仓库从上一个版本以来的变更起草发布说明。
```

当前会话首次加载该技能时，会显示 `load_skill` 工具调用卡片，其中包含 `release-notes` 技能名称；随后智能体会按照技能说明完成任务。

## 5. 同名技能的优先级

从前文列出的技能安装位置加载的技能都属于目录技能，每个技能都包含 `SKILL.md`。AIxCoding-CLI 还支持直接在智能体配置文件中定义内嵌技能，这类技能不需要技能目录或 `SKILL.md`。

如果发现多个同名技能，AIxCoding-CLI 只会加载优先级最高的一个。优先级从高到低依次为：

1. 智能体“技能”标签页中手动添加的目录，越靠上优先级越高（新添加的目录位于列表顶部）；
2. AIxCoding 默认用户级技能目录
3. AIxCoding 工作区Skills目录
4. AIxCoding-CLI 用户技能目录
5. AIxCoding 市场技能
6. AIxCoding 团队技能
7. IDE 技能（用户、市场、团队三组目录，顺序同上）
8. 桌面端安装存储技能
9. Agent Skills 共享目录
10. AIxCoding 工作区 agents Skills目录（勾选“加载工作目录技能”后参与）
11. 已登记工作区参考文件夹的 agents 目录（按工作区中的文件夹顺序，同样受“加载工作目录技能”控制）
12. 智能体配置文件中的内嵌技能，按其定义顺序。目录技能优先于同名的内嵌技能。

AIxCoding 工作区Skills目录（`<cwd>/.aixcoding/skills`）是 AIxCoding 自己的目录，默认自动加载；AIxCoding 工作区 agents Skills目录（`<cwd>/.agents/skills`）是 Agent Skills 的通用目录，勾选“加载工作目录技能”后才加载。

如果同一个安装位置或自定义目录中存在多个同名技能，其发现顺序不确定。为确保加载指定版本，请仅保留其中一个。

## 6. 附录

### 创建技能的基本规范

每个技能使用独立目录，并在目录根层提供一个 `SKILL.md`。以下示例是一个可加载的最小技能：

```markdown
---
name: release-notes
description: 根据提交记录起草面向用户的发布说明
---

# 起草发布说明

1. 读取上一个版本以来的提交记录。
2. 按新增、修复和兼容性变化分类。
3. 只写用户可观察到的变化。
```

#### 编写 `SKILL.md`

`SKILL.md` 建议使用 UTF-8。AIxCoding-CLI 也会自动检测 GBK/GB18030 等常见旧编码，以及带 BOM 的 UTF-16/UTF-32。文件开头是由 `---` 包围的 YAML 配置区，也称为 frontmatter；之后是提供给智能体的操作说明。frontmatter 应写成有效的 YAML 键值对象；若不是有效的 YAML，AIxCoding-CLI 会尝试逐行读取并记录警告。AIxCoding-CLI 按以下规则校验文件内容：

| 内容 | 加载要求 |
| --- | --- |
| frontmatter | 必须存在，且顶层内容应为 YAML 键值对象，不能使用锚点（`&`）或别名（`*`）；长度不超过 16384 个字符，嵌套不超过 64 层 |
| `name` | 必填；必须与技能目录名完全一致；长度为 1～64 个字符；只能包含小写字母、数字和连字符（`-`）。不能包含大写字母、下划线（`_`）等其他字符，也不能以连字符开头或结尾，不能包含连续连字符 |
| `description` | 必填；须为文本，长度不超过 1024 个字符。建议同时说明技能用途和适用场景，帮助智能体判断何时加载 |
| `compatibility` | 可选；须为文本，长度不超过 500 个字符 |
| `license`、`allowed-tools` | 可选；AIxCoding-CLI 读取其文本，但不额外校验其内容 |
| `metadata` | 可选；必须是值为纯文本或数字的 YAML 对象，否则 AIxCoding-CLI 不会保留该字段 |
| 正文 | AIxCoding-CLI 不额外限制长度或结构 |

为了确保技能能够稳定加载，请使用有效的 YAML 编写 frontmatter。文件无法按检测到的编码解码，缺少 frontmatter、`name` 或 `description`，或者字段值未通过上述校验时，AIxCoding-CLI 不会加载该技能。可选字段写成列表或对象时会被忽略。

几个可选字段分别用于：

* `compatibility`：说明技能依赖的运行环境，例如适用的产品、所需的系统软件包或网络访问条件。
* `license`：声明技能采用的许可证，可以填写许可证名称或技能目录中许可证文件的名称。
* `allowed-tools`：按照 Agent Skills 规范声明可预先批准运行的工具。该字段仍处于实验阶段；AIxCoding-CLI 当前只读取并保留字段值，不会据此自动授予工具权限。

AIxCoding-CLI 的技能目录和 `SKILL.md` 格式遵循 Agent Skills 通用规范。上述字段的详细写法和技能的完整规范详见 Agent Skills 通用规范。

#### 添加脚本和资源

技能可以按需附带脚本、参考资料和其他文本资源。

例如：

```text
release-notes/
├── SKILL.md
├── scripts/
│   └── collect.py
├── references/
│   └── style-guide.md
└── assets/
    └── template.html
```

AIxCoding-CLI 只会将以下扩展名的文本文件识别为技能资源：`.md`、`.txt`、`.rst`、`.html`、`.htm`、`.xml`、`.svg`、`.json`、`.jsonl`、`.yaml`、`.yml`、`.toml`、`.csv`、`.tsv`、`.ini`、`.cfg`、`.css`。

文本资源与 `SKILL.md` 使用相同的自动编码检测，建议使用 UTF-8。此外：

* 脚本扩展名必须列入智能体配置的“允许的脚本扩展名”。
* AIxCoding-CLI 会读取技能目录根层及其下两级子目录中的文件。例如，`guide.md`、`references/guide.md` 和 `references/api/guide.md` 会被发现，`references/api/v1/guide.md` 则会被忽略。
* AIxCoding-CLI 会跳过技能目录内部通过符号链接或 Windows 目录联接访问的文件和目录。这两类链接都指向磁盘中的其他位置；如需使用其中的内容，请将实际文件放入技能目录。

不符合扩展名、目录层级或链接规则的文件不会出现在技能的资源或脚本清单中；资源不存在、无法访问或无法解码时，会在读取时失败。这些情况不影响符合要求的 `SKILL.md` 加载。

---
