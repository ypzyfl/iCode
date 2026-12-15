# 设计：仅正式 Release 的安装包独立验证

<!-- 本次改变已签 R2 范围，需责任人本人重新作出本阶段签认；AI 不代填。 -->

- 责任人：兰荣达
- 状态：已确认
- 确认日期： 2026-12-04
- 确认意见：无

## 做什么

### macOS 原生启动修复（2026-12-11）

`fix/macos-native-launcher` 基于 `main_aixcoding_cli` 的 `6451ab5b`。现有 Shell App 入口没有原生架构声明，macOS 可能为脚本入口请求 Rosetta（[Apple 说明](https://developer.apple.com/documentation/apple-silicon/building-a-universal-macos-binary)）。在现有 PKG 工具中依据 CLI 的 Mach-O 架构生成 `LSArchitecturePriority`（ARM 为 `arm64`，Intel 为 `x86_64`）及布尔值 `LSRequiresNativeExecution=true`；现有载荷校验同时拒绝声明缺失、错架构或允许转译的 App。

这是现有启动入口的缺陷修复，只修改定制工具、测试、安装说明和本批文档，不改变 R2 清单。复用原 PKG 和原始 Release 二进制，不引入原生编译器、第三方依赖、签名变更或豁免；DMG 草案另行保留。配置与安装校验不能代替无 Rosetta 的 M1 真机双击验收。

### Windows Setup 迁移补充

本补充单独签认，页首确认记录对应原四平台方案。

- 责任人签认：张治洲
- 确认日期：2026-12-04
- 确认意见：已确认

从 `feat/main_aixcoding_cli_0.38.0_zzz` 的 `d939b49b` 迁入 Windows Setup 模板、打包与安装校验脚本及双次安装冒烟脚本，包含 `524c6bbc` 之后的修订。复用源设计已批准的 Inno Setup 7.1.1 编译器、固定摘要和签名检查。

R2 申请：在 `.github/workflows/aixcoding-release-installers.yml` 的 package job 增加约 12–20 行 Windows 专用打包与试装步骤。Windows x64 与 ARM64 分别使用 `windows-latest` 与 `windows-11-arm`。沿用此独立工作流的正式 Release 准入、只读权限与 Artifact 上传。

在定制工具 `aixcoding/tools/release_installers.py` 扩展矩阵，按版本和架构读取离线 ZIP，核对摘要并提取唯一根普通文件 `aixcoding-cli.exe`。将对应的 Setup 和来源记录上传到各架构的 Artifact。验收覆盖六平台矩阵、Windows ZIP 成员校验、架构匹配及两个原生 runner 上的离线安装、重装、PATH、快捷方式和命令启动。

源分支通过 `cd.yml` 构建并发布 Release 附件。目标分支已经签认独立安装验证阶段，故本补充选择输出 Actions Artifacts；发布附件留待后续发布阶段决策。

实施分支 `feat/release-installers` 基于最新 `origin/main_aixcoding_cli`。该基线没有旧安装包接线，主 CD 在新分支保持零差异；不迁入此前两批历史方案。

只给正式 Release 生成安装包，普通 test 不生成。先做独立验证，通过后再单独接入主 CD。

## 怎么跑

1. 手动输入正式版本，如 `v0.35.4`；拒绝草稿、预发布、dev/test 和未发布版本。
2. 下载 Linux、macOS、Windows 的 ARM64 和 x86_64 正式版离线包并核对 SHA256。Windows 使用 ZIP，其他平台优先 tar.gz。
3. 六个 GitHub-hosted 原生 runner 分别生成 DEB、未签名 PKG 或 Windows Setup，验证安装、重装及普通用户离线启动。
4. 只上传本次 Actions Artifacts，不改 Release、Tag 或 PyPI。不在本机打包、安装。

## 文件与取舍

- 新增独立工作流、标准库辅助工具 `aixcoding/tools/release_installers.py` 和 `aixcoding/tests/packaging/test_release_installers.py`。
- 辅助工具负责 Release 准入、精确摘要、安全读取唯一根普通文件及来源记录；不增加子进程、依赖或豁免。
- 随本批引入 Linux DEB 与 macOS PKG 两个打包工具（含已批准的唯一 S603 豁免）及 Windows Setup 脚本，并配套 `test_macos_pkg.py`、`test_deb.py`、`test_release_installers.py`、`smoke.ps1`、`DEB.md`、`MACOS-PKG.md` 和本批文档。
- 选择独立流隔离安装验证，当前不直接接主 CD，也不生成开发版安装包。GitHub 调度放工作流，处理逻辑放定制工具（R1）；保留并行遥测改动。

## 备选方案对比

| 方案 | 优点 | 缺点 | 升级冲突面（文件数×行数×耦合度，R1） | 结论 |
|---|---|---|---|---|
| 方案 A：独立手动 workflow（`aixcoding-release-installers.yml`）+ 只读权限 + 仅上传 Actions Artifacts | 与主 CD 和 Release 附件完全隔离，验证失败零发布风险；逻辑外置定制目录 | 验证通过后接入主 CD 需另立批次 | 1 个 fork 独有 workflow（139 行），上游 `cd.yml` 0 行改动、低耦合 | **采纳** |
| 方案 B（旧分支方案）：直接改上游 `.github/workflows/cd.yml` 并自动上传 Release 附件 | 少一套独立工作流 | 打包/试装风险直接进入主发布链路，且随上游 `cd.yml` 演进冲突频繁 | 修改上游 `cd.yml`（约 94+ 行），高耦合 | **否决** |
| 方案 C：dev/test 预发布版本也生成安装包 | 提前在测试版演练 | 放大 Runner 耗时与失败面，且与“仅正式版产包”业务口径冲突 | 同方案 A/B，但触发频率显著增加 | **否决** |

**R12 迁移重审结论（目标基线下是否有比旧实现更好的方案）**：
- **结构**：将 Release 准入、摘要校验、安全解包与各平台打包/试装脚本全部收敛至 `aixcoding/tools/` 与 `aixcoding/release/`，workflow 仅留薄调度壳。
- **挂点**：目标基线 `main_aixcoding_cli` 无旧接线，相较源分支（`feat/main_aixcoding_cli_0.38.0_zzz`）直接改 `cd.yml`，改为独立 `workflow_dispatch` 入口并收窄为 `contents: read` + 仅上传 Artifacts。
- **上游行数**：上游 `cd.yml` 改动从约 94+ 行降为 0 行，仅新增 1 个 fork 独有 workflow 文件（139 行）。结论：**当前独立验证流在三维度均优于旧实现，不平移旧分支对 `cd.yml` 的直接接线。**

## 上游改动清单（R2）


| 文件 | 修改范围 | 预估行数与归属 |
|---|---|---|
| `.github/workflows/cd.yml` | 仅逆向移除本会话尚未提交的 Linux DEB 与 macOS PKG 构建/上传/收集片段，保留原六平台归档、wheel、CI和发布逻辑 | −94/+0；不恢复整个文件快照，不影响并行内容 |
| `.github/workflows/aixcoding-release-installers.yml` | 新增手动输入、正式 Release 预检、四原生矩阵、下载/验证/打包/runner试装、只读权限与 Artifact 上传 | 新增≤220行；GitHub 调度只能在此，解析/解包算法外置 |

权限为 contents:read，无写入 Release 的 token 使用或上传命令。复用当前已 SHA 固定的 checkout/setup-uv/upload/download actions，不新增 action 来源。超过范围停下申请。

## 迁移与已批准豁免

原工作区94行接线已逆向撤出；新分支不迁入旧两批文档及登记，仅保留下列独立流定制点。其余遥测、版本及主CD变更不带入。

责任人于2026-12-04明确批准 PKG 工具唯一调用处 S603 豁免。理由：原生命令固定 allowlist、sudo仅installer、无shell、参数已校验；动态参数仍触发静态规则。只保留这一行理由及本设计指向，不新增依赖或其他豁免。

## 对上游隐式行为的假设

1. **正式 Release 离线包命名模式**：上游 `cd.yml` 产出的六平台离线包固定按 `aixcoding-cli-<version>-<target>.{tar.gz,zip}` 命名（Linux/macOS 为 `tar.gz` 优先，Windows 为 `zip`） → `release_installers.py` 按版本与目标架构精确匹配资产名与 asset ID → 若上游调整命名规则，`plan` 阶段立即报错中止，不会误用或静默跳过资产。
2. **`SHA256SUMS.txt` 清单格式**：上游 `cd.yml` 生成的 `SHA256SUMS.txt` 遵循 `sha256sum` 两空格分隔格式（`<64位hex>  <filename>` 或 `<64位hex> *<filename>`） → `release_installers.py` 严格按行解析并核对下载包摘要 → 若格式变更或摘要不匹配，校验阶段立即失败，阻断后续打包与上传。
3. **离线归档成员结构**：上游离线归档根级仅包含唯一普通可执行文件 `aixcoding-cli`（Windows ZIP 为 `aixcoding-cli.exe`，允许 `./` 前缀），不含符号链接、目录项或路径穿越成员 → `release_installers.py` 与 `build_deb.py` 在解包时强制校验唯一根普通文件 → 若上游改变归档内部目录层级，解包阶段立即报错失败。

## 定制点登记预告


| id | 落点 | marker 锚 | 预期计数 | anchor | risk | removal_condition |
|---|---|---|---|---|---|---|
| release-installers:dispatch | `.github/workflows/aixcoding-release-installers.yml` | AIxCoding release installers: | 1 | workflow_dispatch、正式 Release 元数据及四平台矩阵 | 高（安装制品验证） | 〔机制退役〕独立验证流退役并经新设计接入主 CD |

## 限制与回退

Release 文件命名和 SHA 清单必须一致；缺失、重复成员、链接、路径穿越、错架构或摘要不符均失败。分别记录工具提交与 Release/输入包哈希；附件更新导致不匹配时重跑，不跳过检查。

只消费成功 job 的制品。runner 检查不等于内网目标机准入、GUI或真断网已验收。回退仅移除独立流及其辅助工具/测试，保留原主 CD、通用打包工具、正式附件和用户数据。

## ADR

[正式版独立验证决策](../../standards/adr/release-installers--release-only-validation.md) 取代旧 test 也产包、直接接主 CD 的方案；新决策签认后生效。
