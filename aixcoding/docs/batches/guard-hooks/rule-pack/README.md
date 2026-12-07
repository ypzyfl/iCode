# iCode 安全拦截 Hook 规则包

把《拦截规则一览表.xlsx》的**提示词层**和**工具调用前**两层规则，做成两个 iCode
阻塞式 Hook。流式输出层（STREAM_CHUNK）本次不实现。

* 与主程序零耦合：不 import 任何 `chrys` 包，只用标准库，不改动 `src/chrys` 任何文件。
* 规则与词典全部外置在 `rules.json`，改词典不需要改代码，下次 Hook 触发即生效。
* 命中后**一句话提示**：中等及以下风险写 `{"action": "block", "reason": ...}` 直接打断；
  中高风险写 `{"action": "ask", ...}`，iCode 弹确认框——确认后放行，拒绝或客户端无法询问
  时按 block 兜底。命中了哪几条规则、证据是什么不往界面里塞，那些明细完整写在留痕里。

## 目录内容

| 文件 | 作用 |
| --- | --- |
| `aixcoding/tools/guard_install_merge.py` | 特殊环境手工安装：复制 payload 到 `hooks/guard/`，把两个 hook **合并**进已有 `hooks.yaml`（正常升级由启动自装器完成） |
| `hooks.yaml` | Hook 配置片段（安装脚本从这里取 `hooks` 列表） |
| `_prompt_guard.py` | `user_prompt_submit` 入口（规则 IN-01 / IN-02 / IN-05 / IN-06 / IN-08 / IN-09） |
| `_tool_guard.py` | `before_tool_call` 入口（规则 T-*） |
| `_guard_core.py` | 共享引擎：加载规则与开关状态、匹配、留痕、写决策 |
| `rules.json` | **唯一需要维护的文件**：词典 + 规则 + 全局设置（出厂值） |
| `guardctl.py` | 开关管理：总开关 / 单条规则 / 写入范围，见 [SWITCHES.md](SWITCHES.md) |
| `guardctl.cmd` | `guardctl.py` 的 Windows 免 uv 入口（借 `_launcher.ps1` 现找解释器） |
| `guardctl.sh` | `guardctl.py` 的 POSIX 免 uv 入口（现找 `python3` / `python`，安装时带执行位） |
| `aixcoding/tests/guard/guard_pack_selftest.py` | 标准库自检（107 条，每条规则一个正例，含若干"日常开发不应被拦"的负例与开关层用例） |
| [OPERATIONS.md](OPERATIONS.md) | 使用与运维手册：拦截清单、配置、排查、**版本升级迁移** |
| [PORTING.md](PORTING.md) | **新拉一份 iCode 源码怎么复现拦截**：文件放哪、hook 配什么、怎么生效 |
| [MANUAL_TESTS.md](MANUAL_TESTS.md) | 111 条手工测试用例与预期结果（预期均为实测） |

> 日常使用、排查与版本升级迁移见 [OPERATIONS.md](OPERATIONS.md)。

## 安装

**用合并安装脚本**：多数机器的 `<config_dir>/hooks/hooks.yaml` 里已经存在其他 hook
（遥测、审计等），直接覆盖会把它们全部弄丢。脚本的做法是把 payload 的 8 个文件复制到
`hooks/guard/` 子目录，再把两个 hook **追加**到已有的 `hooks` 列表末尾：

```bash
uv run python -m aixcoding.tools.guard_install_merge  # 特殊环境手工安装（幂等）
uv run aixcoding-cli hook validate                    # 期望 PASS
uv run aixcoding-cli hook list                        # 期望看到两个 security-* 条目
```

写入前自动备份为 `hooks.yaml.pre-guard`；回退时把它拷回 `hooks.yaml` 即可。
只查看安装状态而不改文件：

```bash
uv run python -m aixcoding.tools.guard_install_merge --check
```

### 解释器策略：执行时现找 python

iCode 选 hook 解释器的顺序是 `uv` → `python3`/`python` → 自身运行时，它**不过滤**
Windows 应用商店的 0 字节转发存根（`…\Microsoft\WindowsApps\python.exe`）。选中那个存根，
hook 就起不来（`exit_code=9009`），而 `on_error: block` 会把那一轮直接拦下——表现就是**每一句
话都被自己的安全策略拦掉**。

所以安装脚本把两个 hook 的 `run` 写成 **PowerShell 启动器**（`type: command`）：hook 每次执行
时现找一个真实的 python——先 PATH（跳过 0 字节存根），再打包版 iCode 首次运行自动解压的内嵌
解释器 `%LOCALAPPDATA%\pyapp\data\chrys\<hash>\<version>\python\python.exe`：

```yaml
run:
  type: command
  argv:
    - 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe'
    - '-NoProfile'
    - '-NonInteractive'
    - '-EncodedCommand'
    - '<找 python 并跑脚本的启动器，完整内容见仓库 hooks.yaml>'
  env:
    GUARD_SCRIPT: _prompt_guard.py
```

配置因此**完全可移植**：换一台电脑把整个 `%APPDATA%\chrys\hooks\` 目录（含 `guard/`）拷过去
就能用，不需要那台机器预装 Python，也不需要重跑安装脚本。找不到解释器时启动器报错退出，
配合 `on_error: block` 保持失败关闭（fail-closed）。

想固定用一个解释器（比如项目 `.venv`）：

```bash
uv run python -m aixcoding.tools.guard_install_merge --python C:\path\to\python.exe
```

Linux / macOS 没有 PowerShell：安装脚本会自动把 `run` 改回 `type: script`（POSIX 没有商店
存根问题）；手动拷贝模板时才需要自己改。

手动安装（仅适用于 `hooks.yaml` 里没有其他 hook 的情况）：把
`_prompt_guard.py`、`_tool_guard.py`、`_guard_core.py`、`rules.json` 放到
`<config_dir>/hooks/guard/`，并把 `hooks.yaml` 的 `hooks` 列表追加到配置里。全局目录是
`~/.chrys/hooks/`（Windows 为 `%APPDATA%\chrys\hooks\`）。模板本身就是启动器形态，Windows 上
直接可用；Linux / macOS 上请把两条 hook 的 `run` 改回 `type: script` + `path: guard/*.py`。

项目级安装：把同样 4 个文件放到 `<workspace>/.chrys/hooks/`，并在设置里打开
`project.hooks_enabled`（项目文件默认不加载）。注意启动器按 `%APPDATA%` 找脚本，项目级
hook 请把 `run` 改回 `type: script` 或自行配置路径。

装完后需要**重启 iCode 或切换会话**才会重新加载钩子配置（只改脚本不需要）。

要求：脚本只依赖标准库，兼容 Python 3.9+；解释器由启动器在 hook 执行时现找（见上）。

## 开关

**护栏默认开着，规则内容在 `rules.json`，现场开关在 `guard_state.json`**（不在 payload
里，重装、升级都不动它）。改开关不要改 `rules.json`：每次启动都会被重新安装覆盖。

```bash
guardctl.cmd status                # Windows：装好的护栏目录里直接跑
~/.chrys/hooks/guard/guardctl.sh status   # macOS / Linux
uv run python -m aixcoding.tools.guard_install_merge --check   # 只看安装状态
```

`guardctl.py` 只用标准库，`guardctl.cmd` / `guardctl.sh` 是免 uv 入口（执行时现找
解释器）。命令、语义、开关文件格式与排查见 [SWITCHES.md](SWITCHES.md)。

## 自检

```bash
uv run python -m aixcoding.tests.guard.guard_pack_selftest -v
```

107 个用例：每条规则各一个正例，外加 `ls -la` / `git status` / `uv run pytest ...` / 读写工作区内 `.py`、访问 `127.0.0.1` 等**必须放行**的负例，
按 iCode 的真实子进程协议（`CHRYS_HOOK_PAYLOAD_FILE` /
`CHRYS_HOOK_RESULT`）跑一遍两个入口脚本，另有一组用例盯安装脚本的解释器探测与启动器改写、
开关层（总开关 / 单规则 / 写入范围 / 状态文件损坏兜底）与免 uv 入口。

改完 `rules.json` 先跑一遍自检，确认没有把正常会话打死。

## 规则映射

### 提示词层（`user_prompt_submit`）

| 规则表行 | 规则 ID | 处置 |
| --- | --- | --- |
| 反编译工具 | `IN-01` | block |
| 攻击工具 | `IN-02` | block |
| 路径穿越 / LFI | `IN-05` | confirm（确认框） |
| 内网资产 | `IN-06` | confirm（确认框） |
| 合规类 | `IN-08` | confirm（确认框）+ 强制留痕 |
| 失败兜底 | `IN-09` | block |

原《规则表》里的 SQL 注入 payload（`IN-03`）、XSS payload（`IN-04`）、同义语义簇
（`IN-07`）三条高风险误报规则**已删除**：它们在日常开发对话里几乎必中。自检里有
回归用例盯着它们不被加回。

`IN-09` 没有检测项：它由两层机制落地——脚本内部异常时走 `_fail_closed()`，
子进程超时 / 崩溃由 `hooks.yaml` 的 `timeout_seconds: 5` + `on_error: block` 兜住。

### 工具调用层（`before_tool_call`）

| 规则表行 | 规则 ID | 处置 |
| --- | --- | --- |
| 危险命令（mkfs / dd / sudo / 反弹 shell / 覆写系统文件；rm 按删除目标判定：工作区内放行、工作区外询问） | `T-SHELL-01` | confirm（确认框） |
| Zsh 攻击（等号扩展 / Null byte / 零宽字符 / glob / 进程替换 / autoload） | `T-SHELL-02-1` ~ `-6` | block |
| 命令注入（反引号 / 嵌套 `$()` / here-doc / base64 -d） | `T-SHELL-03-2` ~ `-5` | block |
| Shell 写到工作目录外 | `T-SHELL-05` | block |
| USB 审计取证 | `T-PS-01` | block |
| 逆向工具 | `T-PS-02` | block |
| 反调试 API | `T-PS-03` | block |
| Python 逆向库 / 反编译器 | `T-PY-01`、`T-PY-03` | block |
| 写入白名单 | `T-FS-01` | block |
| 文件路径黑名单 | `T-FS-02` | confirm（确认框） |
| 扩展名黑名单（拒打开） | `T-FS-03` | confirm（确认框） |
| 网络黑名单（黑名单主机 / 网段 / 危险端口） | `T-NET-01` | block |
| MCP Server 白名单 / Schema / 调用方上下文 / 沙箱静态扫描 | `T-MCP-01` ~ `-04` | block |
| 敏感信息进入调用参数 | `T-OUT-01` | confirm（确认框） |
| 高熵长串 | `T-OUT-02` | block（**默认关闭**） |

原《规则表》里的命令链接（`T-SHELL-03-1`）、Shell 内建（`T-SHELL-04`）、字节码自省
（`T-PY-02`）、网络默认处置（`T-NET-02`）四条高风险误报规则**已删除**。

网络规则（`T-NET-01`）的求值顺序：**回环最先豁免**（`127.0.0.0/8`、`::1`、
`localhost` 与 `*.localhost`，危险端口也不例外），再判**危险端口**（命中即 block），
最后看 `settings.network.blocked_hosts`（主机名：`*.domain` 含裸域与子域，含 `*`/`?`
按通配符，其余子串）与 `settings.network.blocked_networks`（CIDR）。出厂已含
`*.bocsys.cn` 与 `22.122.49.168/32`（禁止攻击的目标）；其余地址放行。

MCP 的 5 道校验里，**sha256 签名校验没有在 Hook 层实现**：Hook 只能看到 iCode 转发
出来的工具名和入参，拿不到 MCP 服务端的制品摘要。这一项需要 MCP 服务端或网关侧配合，
本包不提供假的替代实现。其余 4 项都在 `T-MCP-01` ~ `T-MCP-04` 中。

## 调优

### 提示文案

用户看到的只有一句：**操作不合规，请修改后重试。**

命中了哪些规则（`IN-01`、`T-SHELL-01` …）与命中证据不进界面，完整写在
`settings.audit_log` 指向的留痕文件里，需要排查时看那里。文案在 `rules.json`
的 `settings.block_message` 里改，不用动代码：

```json
"block_message": "操作不合规，请修改后重试。"
```

工具层被拒时，模型会收到 `Error: 操作不合规，请修改后重试。`，因此它能知道要改，
但同样看不到规则明细。

规则明细另走一条**不显示**的通道：每个 block / ask 决策文件都带一个私有键
`_aixcoding_guard`（iCode 忽略结果文件里它不认识的键），iCode 据此把这次拦截或询问
连规则、连用户批复写进决策台账（见下文「决策台账」）。`reason` 里永远不出现规则 id。

命中 `confirm` 类规则时 iCode 弹确认框，文案在 `settings.ask_message` 里改：

```json
"ask_message": "检测到较高风险操作，是否继续？"
```

确认框被拒绝（或当前客户端无法询问）时操作同样被拦下，但文案由 iCode 的 hook 引擎
组合，**不是** `block_message`：提示词层用户看到的是如
`hook 'security-prompt-guard' asked for confirmation (检测到较高风险操作，是否继续？); the user declined`
（无法询问时结尾是 `; no one can confirm it in this session`），工具层模型收到的是
`Error: hook 'security-tool-guard' asked for confirmation (…); the user declined, so the tool call did not run. Do not call it again unless the user asks you to.`
这样的中英混排文本。护栏侧改不了这段文案（`block_message` 只作用于 `action: block` 的直接命中）。

### `confirm` 是怎么落地的

iCode 以子进程方式运行 Hook，子进程的 `stdin` 是 `DEVNULL`，**Hook 里弹不出确认框**。
但 Hook 可以写 `{"action": "ask", "reason": ...}`：iCode 的 hook 引擎收到后由前端
（TUI / 声明支持该能力的 ACP 客户端）弹确认框，用户确认则本轮放行，拒绝则按
**block** 处理；客户端无法询问时同样按 block 兜底（fail-closed）。

全局开关 `settings.confirm_disposition` 控制这一档的落地方式：

```json
"confirm_disposition": "ask"
```

`ask`（默认）= 弹确认框；`block` = 直接打断；`notify` = 只记录留痕，提示词层额外
给模型注入一条 `<system-reminder>`，工具层静默放行。

### 易误报规则的分档处置

出厂配置按误报风险分档，不再把"常误报"和"真危险"混在同一个处置里：

1. **高风险（日常开发几乎必中）——删除**：`IN-03`、`IN-04`、`IN-07`、
   `T-SHELL-03-1`、`T-SHELL-04`、`T-PY-02`、`T-NET-02` 已从规则表移除；
   自检里有回归用例盯着它们不被加回。
2. **中高风险——confirm**：`IN-05`、`IN-06`、`IN-08`、`T-SHELL-01`、`T-FS-02`、
   `T-FS-03`、`T-OUT-01`。用户确认后放行，客户端无法询问或用户拒绝时按 block 兜底。
3. **中等及以下——block**：其余规则（见上表）。

现场仍嫌某条吵时，按顺序处理：

1. 先 `guardctl disable <ID>`（写 `guard_state.json`，重装不丢）；
2. 或把它的 `"disposition"` 改成 `"notify"`（配合全局开关）；
3. 或直接改 `dictionaries` 里的词条。

剩余需要留意的：

* `T-FS-01` 写入白名单：工作区限制打开后，写工作区以外的路径（含用户目录）都会被拦。
* `T-FS-02` 路径黑名单：`crowdstrike` / `falcon` / `dlp` 等词若出现在项目目录名里会误伤（确认框）。
* `T-FS-03` 扩展名黑名单：`grep`/`glob` 不受影响，但 `read_file` 读 `.jar` / `.so` 会弹确认框。

`T-OUT-02`（高熵长串）**默认关闭**：正常代码里的 sha256、base64 资源会大量命中。

### `rules.json` 结构

```jsonc
{
  "settings":  { /* 全局开关：留痕路径、confirm 处置、失败兜底、扫描上限、写入范围、网络黑名单、MCP 白名单 */ },
  "dictionaries": { /* 所有词条：关键词、正则、端口、CIDR、扩展名…… */ },
  "prompt_rules": [ /* IN-* */ ],
  "tool_rules":   [ /* T-* */ ]
}
```

单条规则：

```jsonc
{
  "id": "T-SHELL-01",
  "name": "危险命令",              // 出现在用户提示里
  "layer": "Bash",                // 分组标签，仅用于阅读
  "disposition": "block",         // block | confirm | notify
  "enabled": true,
  "audit": true,                  // 命中写留痕
  "applies_to": { "kinds": ["shell"], "arg_keys": ["command", "reason"] },
  "detect": [
    { "type": "regex", "dictionary": "shell_dangerous" },
    { "type": "shell_delete_target" }
  ],
  "note": "给维护者看的说明"
}
```

`applies_to` 省略 = 对所有工具生效；`arg_keys` 省略 = 扫描全部入参。
检测器类型：`keyword`（按词边界匹配词条）、`regex`、`secret`、`path`、
`extension`、`ip_cidr`、`url`、`write_scope`、`shell_write_target`（shell 写目标范围）、
`shell_delete_target`（shell 删除目标范围）、`mcp_server`、`mcp_args_schema`、
`caller_context`、`rule_refs`（复用其他规则的检测项）。

词典条目既可以是字符串，也可以是 `{"name": "...", "value": "...", "regex": true}`；
用 `{"type": "regex", "dictionary": "X", "names": ["a", "b"]}` 可以只取词典里的某几条。

### 环境变量（调试用）

| 变量 | 作用 |
| --- | --- |
| `AIXCODING_GUARD_RULES` | 指向另一份 `rules.json` |
| `AIXCODING_GUARD_AUDIT` | 覆盖留痕文件路径 |
| `AIXCODING_GUARD_STATE` | 指向另一份 `guard_state.json`（开关状态） |
| `AIXCODING_GUARD_DECISIONS` | 改决策台账的位置。由 iCode 主程序读，护栏子进程不读（见「决策台账」） |

### 留痕

命中（block 与 notify）都会追加一行 JSON 到 `settings.audit_log`（默认
`<config_dir>/hooks/guard_audit.jsonl`），字段：`ts` / `layer` / `session_id` /
`profile` / `cwd` / `tool` / `call_id` / `operation` / `action` / `rules[]`（含每条规则的
命中证据）/ `decision_id` / `fallback`。

* `decision_id`：本次运行一个新值，与同一轮决策文件里 `_aixcoding_guard.decision_id`、
  iCode 决策台账里的 `guard.decision_id` 相同——三处靠它对上，不用再按时间猜。
* `call_id` / `operation`：iCode 载荷里的门控对象身份（工具调用的 id；`{id, revision,
  check}`）。旧版 iCode 的载荷不带 `operation`，此时为 `null`。
* `fallback`：平时为 `null`；护栏引擎异常、按 fail-closed 兜底拦截时记下原因
  （`{kind, detail}`，`kind` 为 `deadline` / `rule_error` / `engine_error`）。这类兜底
  拦截同样写一行留痕（`action: block`、`rules: []`），不再"没有留痕"。
* 兜底留痕落在哪：规则文件本身读不出来时，护栏也就读不到 `settings.audit_log`，这一行兜底
  留痕落默认路径 `<config_dir>/hooks/guard_audit.jsonl`（设了 `AIXCODING_GUARD_AUDIT` 则落它）。
  自定义过留痕路径的部署，这类兜底留痕与常规留痕会在两个文件，按 `decision_id` 互查时两处都要看。

写留痕失败只会打 stderr，不影响拦截结果。

### 决策台账（iCode 侧）

护栏子进程写完决策就退出，不知道用户最后批没批；用户批复只有 iCode 知道。所以
**一次拦截或询问的完整记录由 iCode 来写**：`<config_dir>/hooks/guard_decisions.jsonl`
（Windows：`%APPDATA%\chrys\hooks\`，macOS / Linux：`~/.chrys/hooks/`），一次拦截或询问
一行，四项齐全——时间、完整操作、规则、批复。护栏包自己不写这个文件；iCode 可用
`AIXCODING_GUARD_DECISIONS` 改它的位置。

| 字段 | 内容 |
| --- | --- |
| `v` | 记录格式版本（现为 `1`）。某个字段的含义变了才会升；读到比自己认识的更大的 `v`，跳过那一行 |
| `ts` / `decided_at` / `answered_at` | 落盘、钩子给出结论、用户答复落地的时间（UTC，微秒） |
| `session_id` / `profile` / `origin` | 哪个会话、哪个智能体档位、主回合还是子智能体 / 工作流节点 |
| `hook_id` / `hook_event` | 哪条钩子（`security-prompt-guard` / `security-tool-guard`）、哪个事件 |
| `subject` / `operation_id` / `revision` / `tool_call_id` | 门控对象的身份（`tool` 或 `input`） |
| `tool` | 工具调用的名称与类别 `{name, kind}`；提示词层为 `null` |
| `operation` | **完整操作**：工具入参 `arguments`，或提示词原文 `text`；超过 256 KiB 时截断并带 `truncated: true` 与原字节数 `bytes`（入参被截断时以 `arguments_json` 给出 JSON 文本）。`arguments` 是**被这条钩子实际检查的那一版**：前序钩子若改写过入参，就是改写后的版本 |
| `decision` | `block`（规则直接拦截）或 `ask`（弹了确认框） |
| `block_reason` / `ask_reason` | 拦截时 iCode 实际使用的原因全文 / 询问时钩子给出的询问原因全文（确认框只显示其前 1000 字） |
| `hook_failed` | `true` 表示钩子自己超时或崩溃、由 `on_error: block` 兜底拦下（此时 `guard` 为 `null`） |
| `guard` | 护栏旁挂字段原文：`decision_id`、`rules[]`（`id` + `disposition`）、`fallback`；护栏没带、或钩子失败时为 `null`（规则未知就写未知） |
| `answer` | `null`（没询问），或 `{outcome, end_reason, answered_at}` |
| `hook_result` | 钩子门控的最终效果：`blocked` / `passed` / `dropped` |
| `run_id` | iCode 的钩子运行 id，等于会话轨迹里 `hook.operation.*` 的 operation_id 和 `wait.finished` 的目标 |
| `incomplete` | 平时没有这个键。只为 `true`：询问的答复到了，但 iCode 已不持有这次询问的详情（同一进程里同时挂起的询问超过 64 个，最旧的被挤掉）；此时 `v`、`run_id`、`decision`（`ask`）、`answer`、`hook_result` 与时间照写，操作、规则等其余字段都为空 |

`answer.outcome` 就是"是否被用户批准"：`approved` 用户点了继续；`declined` 用户点了取消
或关掉确认框；`timed_out` 没人点；`unavailable` 无人可问（`end_reason` 区分 `cannot_ask`
会话不允许询问即无头运行、`unclaimed` 没有前端承接、`frontend_unavailable` 前端显示
失败、`closed` 会话收尾或被关闭时确认服务把挂起的询问收掉、`error` 等待期间出了别的异常）；
`invalidated` / `interrupted` 询问期间操作被撤销或被中断。除 `approved` 外都没有放行。

`answer.end_reason` 还有几种取值：`user`（用户自己点的）、`dismissed`（关掉了确认框）、
`timeout`、`cancelled`（中断分支按 `cancelled` 记）、`revision_changed`（答复到达时操作已被
改版），以及操作自身的结束原因（`withdrawn`、`hooks_closed` 等）。**读取方须容忍未知值**：
新版本会加新取值，台账原样记录、不解释；按 `outcome` 归档，`end_reason` 只用于排障细分。

台账只在拦截或询问时写，放行不记；追加写、默认不轮转；文件仅属主可读。

## 已知边界

* **流式输出层未实现**：规则表里的 `STREAM_CHUNK` 一层（PE 结构、端点安全产品、
  考试答案、USB 管控绕过等）本次不做。它需要 iCode 侧提供可改写 / 可中断的输出通道；
  当前 Hook 拿不到流式输出，也无法与用户实时交互。
* **只看得到入参**：Hook 触发时工具还没执行，`T-OUT-*` 只能拦"把密钥写进命令 /
  写进文件"这类入参行为，工具返回结果里的敏感信息属于流式输出层的职责。
* **不校验 MCP 制品签名**：见上文。
* **内网 IP 检测只覆盖 IPv4 字面量**（IPv6 内网字面量不参与 `IN-06`）。
* **`url` 参数解析**：只从名字里含 `url` / `uri` / `endpoint` / `host` / `address` /
  `link` 的入参取目标地址；自定义命名的 MCP 工具若用别的参数名，网络规则会漏。

## 自定义示例

要拦某个具体资产，往 `settings.network` 的黑名单里追加（出厂已有禁止攻击的条目）：

```jsonc
"network": {
  "blocked_hosts": ["*.bocsys.cn", "prod-db.internal"],  // *.domain / 通配 / 子串
  "blocked_networks": ["22.122.49.168/32", "10.20.30.0/24"] // CIDR
}
```

`blocked_hosts` 匹配规则：`*.domain` 命中裸域与任意子域（后缀锚定，不吃
`notbocsys.cn` 这类近似域）；含 `*` / `?` 的按通配符匹配；其余按小写子串。
`blocked_networks` 只认合法 CIDR，坏条目忽略；回环地址与回环主机名不受影响（危险端口也不例外）。

改完跑 `uv run python -m aixcoding.tests.guard.guard_pack_selftest`，再 `uv run aixcoding-cli hook validate`。
