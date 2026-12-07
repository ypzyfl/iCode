# 自动更新：手动测试与排障手册

> 2026-11-19 整理自实际联调记录。设计文档见同目录 `design.md`；本文面向**动手测试**，
> 覆盖触发方法、接口清单、状态文件、手动复现命令与已知问题。

> ## ⚠ 2026-12-03 修订二十一导览（先读，下文多处已被取代）
>
> 更新流程已按 design 修订二十一整体改造：**单一安装路径**——manifest 的
> `artifact.url` 现在是安装包**直链**，客户端自己下载到
> `~/.chrys/updates/<版本>/`，下载完成后弹**就绪弹窗**（仅"退出并安装"一个
> 按钮），确认后 wrapper 从**本地包**安装（解压 → 包内 `aixcoding-cli install`）
> → 新终端窗口重启。旧「wrapper 下载镜像 install.sh/ps1」通道**已退役**
> （§3.2/§3.3 与 §4 中相关步骤作废；镜像根/`_PINNED_MIRROR_ORIGIN`/修订二十
> 的 pin 问题一并消失——`artifact.url` 来自应答检查的同一服务端，天然 per-
> environment）。其余取代点：
>
> - **每次启动都真实检查**（24h 间隔闸删除）；`checked_at` 仅观测；
>   ~~skip-today 与失败计数门不变~~（修订 32 已把这两道失败闸整体退役）；
> - **每次检查两条可见日志**（修订 32）：`更新检查请求：GET …` /
>   `更新检查响应：HTTP …`；
> - ~~manifest 可带 `artifact.sha256`~~（修订二十四已退役：真实后端不下发
>   摘要，客户端不校验、mock 也不再伪造该字段）；下载失败仍通知 + **不计
>   失败 tally**，下次启动重试；
> - 同版本已下载且校验通过的包直接复用（秒进就绪弹窗）；
> - 本地调试逃生门：`AIXCODING_UPDATE_FAKE_INSTALL=1` 时 wrapper 跳过解包/
>   安装，写 `~/.chrys/update-fake-install-ok` 后照常重启——开发机 `~/.local/bin`
>   不会被假包覆盖，其余链路全真；
> - mock 新增：`GET /mock-attachments/<name>` 返回确定性假包（tar.gz/zip，
>   含 `aixcoding-cli` 桩），manifest 自动携带该假包真实 sha256；
>   `/debug/config` 新增 `artifact_sha256` 旋钮（故意下发错摘要可演练校验
>   失败路径），`download_url` 可指到 404 演练下载失败。
>
> 本地全链路（修订二十一实施轮实跑通过）：mock 起服 → 启动 TUI
> （`AIXCODING_UPDATE_FORCE=1` + `AIXCODING_ENVIRONMENT=local`）→ 弹更新框 →
> 立即更新 → 下载通知 → 就绪弹窗 → 退出并安装 →（逃生门开着则只写标记）
> 新窗口重启。后端联调确认点：`artifact.url` 是否直链安装包。摘要字段已
> 按责任人裁决退役（真实接口不下发；见 design 修订二十四——更新包无内容
> 完整性校验、链路为明文 HTTP，残余风险责任人明示接受，后续后端补摘要
> 需另起修订恢复）。

## 1. 版本号的两个来源（先分清，测降版本才不会困惑）

| 来源 | 用途 | 位置 |
|---|---|---|
| `PYAPP_PROJECT_VERSION`（编译期常量） | `chrys --version` / `aixcoding-cli --version` 的显示 | 打包时写入 PyApp 二进制（`scripts/build.sh:152`），运行时不可变 |
| `importlib.metadata.version("iCode-TUI")` | **升级检查的 `currentVersion`** | 安装目录内 dist-info 的 `METADATA` `Version:` 行 |

真实安装布局（PyApp，`PYAPP_PROJECT_NAME=chrys`）：

| 平台 | 项目目录 | dist-info 位置（offline/pip flavor，FULL_ISOLATION） |
|---|---|---|
| Linux | `~/.local/share/chrys` | `<distribution_id>/<version>/python/lib/python3.14/site-packages/icode_tui-<ver>.dist-info/METADATA` |
| macOS | `~/Library/Application Support/chrys` | 同上 |
| Windows | `%LOCALAPPDATA%\chrys` | 同上 |

- 安装目录里**没有 `.venv`**；只有 uv flavor 会建虚拟环境，名字是 `venv`（不带点）。
- 非 offline flavor（pip/uv）项目目录名是 `icode-tui`（按 wheel 元数据归一化，
  `src/chrys/app/installer.py:169-172`）。
- `~/.local/bin/aixcoding-cli` 是 `chrys` 二进制的别名（installer.py:36-37）。
- **降版本测更新**：只改 `METADATA` 的 `Version:` 行，不要动版本目录名（目录名参与
  `chrys install` 的旧版本清理排序）。

## 2. 触发链路与五道门

流程接线：主屏 push 后启动（`app/tui/app.py:1094`）→ `app/aixcoding/update/flow.py::_flow`。

门（`flow.py:101-117`），命中任意一条即静默跳过，**不发请求**：

1. pytest（`PYTEST_CURRENT_TEST`）
2. `CI` 环境变量非空且不是 `0/false/no`
3. textual web driver
4. **SOURCE flavor**（仓库 checkout，editable 安装）—— `AIXCODING_UPDATE_FORCE=1` 只豁免这一条
5. 设置 `update_check` 关闭

通过门之后没有失败闸（修订 32：`update-failures` / `update-skip-today` 已退役，
残留文件不读不删、完全惰性）。唯一的持久状态是 `~/.chrys/aixcoding-update.json`：

- `checked_at` 仅观测（每次启动都真实检查，不再有任何 24h 间隔闸）
- `skipped_version` 在弹框前比对：等于当前候选 → 不弹；服务器下发更新版本 → 恢复提示

环境与地址（`service/aixcoding/update/client.py:74-78`）：

| environment | 检查 base | mirror root（检查地址的 origin，去掉 `/csas`） |
|---|---|---|
| prod（默认） | `http://82.187.34.98/csas` | `http://82.187.34.98/aixcoding/file/aixcoding` |
| dev | `http://81.89.182.150/csas` | ⚠ 当前实际为 **prod 的 mirror**（见下） |
| local | `http://127.0.0.1:7778` | ⚠ 当前实际为 **prod 的 mirror**（见下） |

**⚠ pin 注记（2026-11-19，design 修订二十）**：mirror root 当前**临时写死为生产
origin**（`commands.py::_PINNED_MIRROR_ORIGIN`），不分环境——上表 dev/local 行的
mirror 地址是 D4 派生的**预期值**，仅在 dev 镜像发布、恢复推导后才生效。在此之前：

- dev/local 客户端的**检查**走各自环境的网关，**安装一律下载生产镜像**（跨环境
  混装，责任人已确认可接受）；
- `[update].base_url` 覆盖只迁移检查端点，**不迁移 mirror**；
- 上述 mirror pin 只影响已退役的安装脚本通道；现行安装下载地址来自检查应答的
  `artifact.url`，不经过 mirror pin（修订 21 起）。

恢复 D4 推导后本表自然恢复正确。

## 3. 接口清单（全部 GET，无鉴权头）

### 3.1 版本检查（弹窗来源）

```
GET {base}/api/v2/releases/check?clientType=cli&platform=<win32|darwin|linux>&architecture=<x64|arm64>&currentVersion=<SemVer>
```

- 200：manifest（`version` / `artifact.url` / `forceUpgrade`）→ 弹窗
- 204：已是最新 / 平台无包 / 灰度未命中 → 静默
- 400：参数缺失或非法（严格模式）
- 版本比较**完全在服务端**；客户端 `_should_ask` 只做 `latest != __version__` 字符串判断

**`artifact.url` 是下载地址**（修订 21 起）：flow 下载该 URL 指向的包到
`<config_dir>/updates/<version>/`，wrapper 从本地包解包并运行包内 `aixcoding-cli install`。

### 3.2 〔已作废〕安装脚本下载

> 旧通道 `GET {mirror_root}/install.sh` / `install.ps1` 已于修订 21 退役，
> 不再有 wrapper 下载脚本的步骤。安装失败只回显错误、不重启（修订 32 起也不再
> 写 `~/.chrys/update-failures`）；现行实现见 §3.4 / design §3.4。

### 3.3 〔已作废〕安装脚本内部再取的镜像文件

> 旧通道的 `channels/cli/{prod|test}.txt` 渠道指针与"先试 .tar.gz 再试 .zip"
> 探测已随脚本一同退役。现行包格式契约：Windows = `.zip`，POSIX = tar.gz
> （design 修订二十八）；Windows 不再探测 tar.exe，两平台都在包内递归查找
> `aixcoding-cli(.exe)`（修订二十九/三十）。

### 3.4 mock 调试接口（仅测试）

```
POST /debug/config   # mode/version/force_update/force_upgrade/slow_ms/raw_body/drop_fields
GET  /debug/requests # 逐条请求日志（参数、时间、返回码）
POST /debug/reset
```

## 4. 测试方法

### 4.1 开发 checkout 里演练（Mac）

```bash
uv run python aixcoding/mock/update/server.py        # :7778，默认 update 模式，候选 999.0.0
export AIXCODING_ENVIRONMENT=local
export AIXCODING_UPDATE_FORCE=1                      # 只豁免 SOURCE 门（必须显式加，源码运行才自动升级）
unset CI
rm -f ~/.chrys/aixcoding-update.json          # update-failures / update-skip-today 已退役，删不删都无影响
uv run aixcoding-cli
```

场景热切换（不用重启 mock）：

```bash
curl -X POST http://127.0.0.1:7778/debug/config -d '{"mode":"no_update"}'      # 204
curl -X POST http://127.0.0.1:7778/debug/config -d '{"mode":"error"}'          # 500 静默
curl -X POST http://127.0.0.1:7778/debug/config -d '{"mode":"garbage"}'        # 解析失败静默
curl -X POST http://127.0.0.1:7778/debug/config -d '{"force_upgrade":true}'    # 强更弹窗（仅一个按钮）
curl -X POST http://127.0.0.1:7778/debug/config -d '{"slow_ms":20000}'         # 客户端 15s 超时
curl -X POST http://127.0.0.1:7778/debug/config -d '{"force_update":true,"version":"0.0.1"}'  # 脏数据
```

弹窗要重新触发就删 `~/.chrys/aixcoding-update.json`。只验 client 层可跳过 TUI：

```bash
uv run python -c "import asyncio; from chrys.service.aixcoding.update.client import check_for_update; print(asyncio.run(check_for_update()))"
```

### 4.2 真实安装的客户端在线上测（Linux 测试机）

**10 秒自证请求发没发**：

```bash
cat ~/.chrys/aixcoding-update.json
# checked_at 为今天 → 已发过；latest 有值 → 服务端回过 200；两者皆无 → 被门挡了或还没到点
```

**抓包看真实请求**（明文 HTTP，最直观）：

```bash
sudo tcpdump -i any -nn -A -s0 'tcp port 80 and (host 81.89.182.150 or host 82.187.34.98)'
rm -f ~/.chrys/aixcoding-update.json && aixcoding-cli
# 期待: GET /csas/api/v2/releases/check?clientType=cli&platform=linux&architecture=x64&currentVersion=<版本>
```

**mock 当外挂请求日志服务器**（server.py 纯标准库单文件，拷到测试机即可）：

```bash
python3 server.py &
mkdir -p ~/.chrys && printf '[update]\nbase_url = "http://127.0.0.1:7778"\n' >> ~/.chrys/aixcoding.toml
rm -f ~/.chrys/aixcoding-update.json && aixcoding-cli
curl http://127.0.0.1:7778/debug/requests | python3 -m json.tool
```

### 4.3 〔已作废〕dev 环境手动复现整条链路

> **本节已作废（design 修订二十一 / 终审建议 2）**：原文复现的是
> "wrapper 下载镜像 `install.sh` → `bash install.sh` → `exec aixcoding-cli`"
> 旧通道，已于修订二十一退役；其中 `Update failed - see the output above.`
> 也是旧失败文案（现为 `更新失败——输出见下方。`）。不要按本节操作。
>
> 现行链路：检查端点照 §4.1/§4.2（tier 表维持现状）；点"立即更新"后由
> flow 下载 `artifact.url` 的包，wrapper 从本地包解包并运行包内
> `aixcoding-cli install`，成功后开新窗口重启——见 design §3.4 / 修订二十一至三十一。
> 排障按 §6，日志位于 `~/.chrys/updates/<version>/install.log`。

### 4.4 状态文件参考

| 文件 | 内容/规则 |
|---|---|
| `aixcoding-update.json` | `checked_at`（仅观测）/ `latest` / `force_upgrade` / `skipped_version`；原子写；损坏降级为默认 |
| ~~`update-failures`~~ | 修订 32 退役：wrapper 不再写，flow 不再读，残留文件惰性 |
| ~~`update-skip-today`~~ | 修订 32 退役：不再有"当日不检查"的整日关闸 |

`latest` 非空、且不等于运行版本、且不等于 `skipped_version` 时才弹框；`checked_at` 不参与任何判定（每次启动都检查）。

被"跳过此版本"过的版本，**一旦服务端把它标为 `forceUpgrade` 就会重新弹强更框**
（force 优先于 skip，2026-12-07 更正裁决）：强更框仅"立即更新"、Esc/点击外部不可关，
`skipped_version` 记录保留但不生效。运行版本等于候选版本时（服务端脏数据）仍不弹。

## 5. 已知问题（2026-11-19 审查结论，历史记录）

> 以下为当时基线的审查结论，**多数已随修订 21-31 修复或退役**，仅作历史留痕；
> 当前状态以 design 修订记录与 §6 排障表为准。已闭环项：② Windows 路径转义
> （`_ps_quote` 与 POSIX `shlex.quote` 对称）、④ 代理通道（旧 `curl|bash` 退役）、
> ⑥ `artifact.url` 死字段（现为下载地址）。

1. **纯 HTTP + 包无摘要校验**（高）：检查与下载均为明文 HTTP，无 `artifact.sha256`；
   风险虽因脚本通道退役而改变形态（不再 `curl|bash`，但解包后仍直接执行），
   设计修订 24/31 已登记，**未闭环**。
2. ~~Windows wrapper 路径未转义~~（已修复：`_ps_quote`）。
3. ~~skip-today 连强更一起压掉~~（已闭环：修订 32 退役 D2 门，强更不再被挡）。
4. ~~代理策略不一致~~（旧 `curl|IRM` 通道退役，已闭环）。
5. ~~失败与成功同罚~~（已闭环：修订 21 每次启动都检查、修订 32 退役失败闸）。
6. 其余：wrapper 等 PID 的复用竞态、`read_state` 的 bool 穿透、`_should_ask` 不比较
   semver（信任服务端）；~~`artifact.url` 死字段~~（已闭环，现为下载地址）。

## 6. 排障速查

| 症状 | 排查 |
|---|---|
| 看不到 `releases/check` 请求 | 五道门逐个查（`AIXCODING_UPDATE_FORCE` / `$CI` / 设置 / flavor / web driver）；源码 checkout 必须带 `AIXCODING_UPDATE_FORCE=1` 才自动检查。修订 32 起每次真检查必有两条主通道 INFO：`更新检查请求：GET …/releases/check?…` 与 `更新检查响应：HTTP …`（文件卷 `~/.chrys/aixcoding-logs/aixcoding.log` 一定记录；F6 面板的 `aixcoding` 标签需 `[logging] panel = true`，`httpx` 标签一直有） |
| 弹窗出现但检查请求返回 400 | 检查端点（tier 表）路径未在网关发布——服务端部署问题，非客户端 bug；直接 `curl -sS '<检查 URL>'` 看响应体（不再有 mirror `install.sh` 通道，§4.3 已作废） |
| 客户端 F6 Log Viewer 看不到更新日志 | 分两种：`aixcoding.*` 记录需要 `[logging] panel = true`（默认 false，只在文件卷），`httpx` 记录一直可见；DETAIL 级追踪（URL 全量/headers/body）只在 `aixcoding.detail.log` |
| 安装失败，想看完整 install 输出 | 输出已落盘到 `~/.chrys/updates/<version>/install.log`（Windows: `%APPDATA%/.chrys/updates/<version>/install.log`）；失败时终端会回显日志内容并打印该路径。成功时终端静默，日志仍在同路径可查 |
| 新窗口没出现，但旧终端也静默 | 启动器存在≠能开窗：SSH 到 GNOME / WSL 下 `command -v gnome-terminal` 成功但 D-Bus 不可用，启动噪音已被 `>/dev/null 2>&1` 静音；判据是检查是否有新进程（`pgrep -f aixcoding-cli`）。无窗口时 wrapper 会走手工提示分支（`如未出现命令提示符，请按回车…`） |
| Windows 报"包格式与平台不符：Windows 仅支持 .zip 离线包" | 后端给 Windows 下发了非 zip 包（契约冻结：Windows = zip、POSIX = tar.gz；design 修订二十八）。核对 `artifact.url` 后缀与发布侧平台映射，不是客户端环境问题——客户端不再尝试 tar.exe |
| Windows 报"安装日志不可写：…" | **手动冒烟项**（终审建议 3）：把 `%APPDATA%\.chrys\updates\<version>` 设为只读后触发更新，确认 wrapper 明确失败且不误报成功，回显含真实 IO 原因；恢复写权限后重试。CI 只做字符串断言，不覆盖该分支 |
| 想立即重试 | 直接重启即可（每次启动都检查）。想清掉缓存/跳过版本再测：删 `~/.chrys/aixcoding-update.json`；`update-skip-today` / `update-failures` 已退役，残留文件可随手删掉 |
