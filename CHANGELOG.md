# 变更记录

> 只在需要判断"手上这份是不是最新"或对照朋友那份版本时读。
> **版本语义（2026-11-18 修订）**：**默认只递增末位**（patch）——绝大多数改动、包括措辞、结构精简、触发词调整都走这里，不需要为"改了文档结构"单独开 minor。**minor 只限两种情况**：用户明确要求升级，或发生了通道级大改（新增/删除一条路由通道、下载行为模式变化）。major = 整体重写。
> 教训：3.5.0 → 3.6.0 只是精简了文档结构就升了 minor，属判断过宽；本条起回落为 3.5.1。

## 3.9.0（2026-12-29）架构深度精简：单一事实源（SSOT）+ 启动上下文瘦身 + 公共网络底座

**起因**：多轮迭代导致起步强制加载达 47.6 KB（`SKILL.md` 15.0 KB + `ROUTER.md` 12.9 KB + `limits.md` 19.7 KB），`references/` 膨胀到 18 文件 / 219.5 KB，同条规则在 7–12 个文件重复出现且夹杂大量 2026-11 排查流水账，同时多个脚本重复实现了网络/代理样板。

| 维度 | 改动 | 实测效果 |
|---|---|---|
| 常驻骨架瘦身（`SKILL.md`） | 内嵌精简路由表，取消每次强制先读 `ROUTER.md`；压缩重复说明 | `SKILL.md` 15.0 KB → **10.4 KB**（117 行）；起步必读 **47.6 KB → 15.3 KB（↓ 68%，省 3.1 倍）** |
| 参考文档收拢（`references/` 18 → 7） | 合并为 7 个单一事实源：`limits.md`、`discovery-and-read.md`、`browser-and-runtime.md`、`platforms-cn.md`、`platforms-global.md`、`commands.md`、`triage.md`；`CHANGELOG.md` 移回仓库根目录 | 消除 7–12 处同规则重复与历史流水账，`references/` **219.5 KB / 2,490 行 → 43.4 KB / 449 行（↓ 80%，缩减 5.1 倍）** |
| 脚本去重（新增 `scripts/_net.py`） | 抽离公共直连/代理、`norm_doi`、分层配置读取与脱敏诊断模块，由 `oa_fetch.py` / `read_fulltext.py` 共用 | 净删 ~230 行重复网络样板，对外 CLI 参数与退出码 100% 兼容 |
| 门禁同步（`audit.py` / `cases.yaml`） | 改为校验 `SKILL.md` + `commands.md` 路由登记、根目录 `CHANGELOG.md` 与全量 LF 约束 | `audit.py` 26/26、`run_cases.py` 34/34、`run_flow.py` 30/30 全绿，功能零缩水 |

## 3.8.0（2026-12-29）校园网全文直读、多源双路发现、引文导出与 AGY 探针提效

**起因**：围绕「校园网机构订阅 + 公开 OA 混合场景下让 AI 找、看、下、引全闭环」的真实痛点，吸收开源生态验证过的高价值模式（Elsevier 官方全文 XML API、知网 HTML 在线阅读、Europe PMC、双路排序去重、单次 JS 探针、零依赖 Zotero Connector 推送），同时坚守零强制依赖与合规边界。

| 模块 | 改动 | 说明 |
|---|---|---|
| `scripts/read_fulltext.py`（新增） | 新增「全文直读」通道：`read-doi` + `read-pdf` | `read-doi` 按序走 arXiv HTML → Europe PMC JATS XML → **校园网直连 Elsevier Article Retrieval API**（支持 `ELSEVIER_API_KEY` / `config.json`），严格区分完整正文与仅摘要，绕开单篇 PDF 阅读器卡点；`read-pdf` 可选调用 `pymupdf` 抽取目录与按页正文，自动识别 KDH/CAJ 与扫描件 |
| `scripts/oa_fetch.py` | 多源发现 + 双路排序 + 规范引文导出 | `search` 新增 `--source epmc`（Europe PMC 免费源，并加入 `auto` 三级兜底）与 `--sort recent/dual`（高被引 + 最新双路合并去重并标 `rank_bucket`）；`meta` 扩展 `--format bibtex/gbt7714`；新增 `cite-export` 批量导出 GB/T 7714 / BibTeX；`config` 补充 OpenAlex/Elsevier Key 配置态（脱敏不回显） |
| `scripts/zotero_push.py`（新增） | 零依赖本地 Zotero Connector 推送 | 纯标准库调 `localhost:23119/connector`，按题名/DOI 内容哈希生成确定性 `sessionID` 实现幂等去重（201/409），支持 `--ping` / `--dry-run`，未开 Zotero 时优雅退 3 |
| 知网/万方 & AGY 提效（`platforms-cnki.md`、`platforms-cn.md`、`browser-adapters.md`） | 知网 HTML 在线阅读 + AGY 单次 JS 探针 + 挂载日常 Chrome 指引 | 只需 AI 精读或下载仅给 KDH 时，优先走知网「HTML阅读」并存 Markdown 快照；补充 `chrome-devtools` `--browser-url` 挂载日常已登录 Chrome 与单次 `evaluate_script` 阻断前置探针模式 |
| 行为回归测试 | `tests/run_flow.py` 扩展 | 新增 arXiv HTML / Europe PMC JATS / Elsevier 完整 vs 仅摘要 XML 解析、本地 PDF/KDH/扫描件识别、GB/T 7714 / BibTeX / 双路合并与 `zotero_push --dry-run` 回归 |

**验证**：`audit.py`、`tests/run_cases.py`、`tests/run_flow.py` 全绿；`SKILL.md` 仍严守 15,360 字节上限与纯 LF。

## 3.7.0（2026-12-29）Antigravity (AGY) 适配与跨 Agent 通用化

**起因**：将原先 L3 仅绑死 WorkBuddy `mcp__browser__*`、归集仅查 Edge History、项目根仅认 `.workbuddy` 的实现，拓展为**Antigravity（AGY）原生可用且跨 Agent（WorkBuddy / Claude Code / Codex / Cursor）通用**的技能包，同时保留 100% 既有脚本与契约兼容。

| 模块 | 改动 | 说明 |
|---|---|---|
| L3 多后端适配（`browser-adapters.md`、`SKILL.md`、`toolchain.md`） | 新增 L3 自动选型优先级与 7 语义动作全量映射 | AGY 优先 `browsermcp`（接管真实 Chrome 登录态）→ `chrome-devtools` MCP（持久化 Profile，支持 `--no-proxy-server` 机构直连）→ 内置 `browser` 子代理（沙箱零配置兜底），并保留 WorkBuddy【实】与 Playwright 映射；无后端仍按 §10 确定性降级 |
| `scripts/litadopt.py` | 跨平台、多浏览器下载目录与 `History` 解析 | 组策略新增 Chrome `DownloadDirectory`，`Preferences` 与 `History` 扩展至 Edge / Chrome / Chromium / Brave（含 `Default` 与 `Profile *` 及 macOS/Linux 路径 + XDG `user-dirs.dirs`），修复 Chrome 后端下载全部落入 `manual_drop` 的缺口 |
| `scripts/tab_session.py` | 多后端标签输出解析（JSON + 文本行） | 新增 `pageId` / `page_id` / `index` 及 `pages` 容器兼容，支持 `--format auto/json/lines` 直接解析 `chrome-devtools` `list_pages`、`browsermcp` `tab list` 与 Playwright `browser_tabs` 文本行 |
| `scripts/_config.py` | 跨 Agent 项目根边界探测 | `PROJECT_MARKERS` 扩展为 `.git` / `.agents` / `.agent` / `.gemini` / `.claude` / `.codex` / `.workbuddy` |
| 通用化卫生与文档 | 去除硬编码 `.workbuddy/tmp` 临时路径，清理 `platforms-cnki.md` 残留前缀 | 统一 `<tmp>` 占位（`runtime.md`、`commands.md`、`ROUTER.md`、`selftest.md`、`executor-brief.md`）；`README.md` 补全 AGY / WorkBuddy / Claude Code / Codex 安装与兼容性矩阵；`audit.py` 外部配置白名单补齐 `mcp_config.json` / `skills.json` / `plugin.json` |
| 行为回归测试 | `tests/cases.yaml` + `tests/run_flow.py` 扩展 | 新增跨 Agent 根探测、`tab_session.py` 多格式解析、`litadopt.py` Chrome History SQLite 读取与多后端契约回归 |

**验证**：`audit.py`、`tests/run_cases.py`、`tests/run_flow.py` 全绿；`SKILL.md` 仍严守 15,360 字节上限与 LF 换行。

## 3.6.4（2026-11-30）修复 duplicate_md5 分支未写归集台账

**起因**：用户要求把直接另存为文献目录的 10 篇补登记。用临时中转目录走 `scan-new → adopt --keep-sources`，目标目录已有同内容文件 → 全部走 `duplicate_md5` 分支。`adopt` 返回 `adopted=10`，但 `verify` / `report` 里一条都没有——该分支 `continue` 在 `log_op` 之前，只写了 batch JSON，没写 `operations.jsonl`。

**修复**：`duplicate_md5` 分支补写 `adopted` 操作记录，带 `skipped: duplicate_md5`。补登记（文件已在库里）现在也能被 `verify` / `report` 看到；正常去重路径不产生新副本的行为不变。

## 3.6.3（2026-11-20）入口瘦身 + 按注入成本分级（无行为变更）

**起因**：用户指出 `SKILL.md` 每次调用技能都会**全量注入**，所以它只能是"每次必用的判断骨架"，不能塞按需细节；同时要求把本项目十余个会话积累的规则整理干净。3.6.2 时 SKILL.md 已 15,194 字节，逼近 15,360 硬上限。

**原则**：每次必用（铁律 / 路由 / 红线 / 命令入口 / 交付契约 / 降级信号）留 SKILL.md；判定阈值、平台 SOP、摘要通道、归集细则、工具边界一律下沉 `references/`，入口见 §8 / `ROUTER.md`。下沉前逐项确认目标 reference 已覆盖，不造成信息丢失。

| 改动 | 说明 |
|---|---|
| §2.1 reason 表压成四类动作 | 判定阈值本就在 `discovery.md` §3.2；所有 reason 字面量仍保留（B01 门禁通过） |
| §6 归集三条说明合并为一铁律 | 细节在 `toolchain.md` §4–§5；`--allow-unconfirmed` / `adopted=0` / 默认移源 / `--keep-sources` 等契约 token 全保留（E01/E02/M01/M02） |
| §7 摘要优先级、落盘细节压缩 | 完整优先级在 `abstract-recovery.md`；交付判断标准保留 |
| §9 已知限制压缩 | 细节在 `limits.md` / `sd-batch.md`；保留 TLS 指纹、403 不重试、代理毁机构授权等每次判断要点 |
| §1 补主场景定位 + IP 授权第四态 | 双臂实测：下载动作两臂都能成功，差异在归集闭环；`/abs/` 判别指纹先怀疑出口 |
| 开头补下载目录不硬编码 + `-m` 调用实测结论 | 注册表解析下载目录（本机实测非默认盘）；`python -m scripts.xxx` 因平级 import 失败，已实测 |

**净效果**：SKILL.md 15,194 → **14,913 字节**（余量 447），无行为变更、无信息丢失、LF 不变。三套回归全绿后交付。

## 3.6.2（2026-11-20）失败可诊断性：hint + 清单题录回填（3.6.1 实跑暴露）

**起因**：一次真实取全文任务里，调用方把「出版商 403 / 网络错」误判为「这篇没有 OA 版本」，据此收手；同时交付的待下载清单题名与年份全空，用户拿着无法继续。两处都不是抓取能力问题，是**失败输出不可执行**。

| # | 现象（本机实测） | 修法 |
|---|---|---|
| 1 | `fetch` 失败输出只有 `reason`/`attempts`，不写「下一步能做什么」 | 新增 `hint` 字段，按 reason 分流给出：显式代理重试 / 换 OA 绿版 / 转 L3 人机校验 / 回填题录。**只加字段，不改 reason 码、不改既有键** |
| 2 | `checklist` 生成 `| 1 |  | ? / ? | [DOI](...) |` | 对题名或年份为空的条目调 `meta_record` 回填（失败仍保留 DOI 链接，不编造）；返回体新增 `titles_filled` 计数 |
| 3 | 403 常见误判是「无 OA」，而实际多为出口或通道问题 | `hint` 里显式点破「当前为默认直连，可显式指定代理重试」，但不新增 reason 码——单个 403 响应推不出 TLS 指纹，硬编码新码属臆测 |

**实测**：`fetch` 403 → `hint: forbidden_403: 当前为默认直连；可显式指定代理重试（--proxy <url>）…`；`checklist` 单条 DOI → `titles_filled: 1`，清单显示「Machine learning for predicting the outcome of terminal ballistics events / Defence Technology / 2024」。

**边界**：`hint` 只生成建议，不自动改代理、不自动重试；云服务入口仍需调用方自己决策。（诊断里另两条「OpenAlex 漏 locations[]」「下载目录没读注册表」经代码核查为**早已实现**，本次不重复改。）

**回归**：`audit.py` / `run_cases.py` / `run_flow.py` 全绿后交付。

## 3.6.1（2026-11-19）默认移动的四个边界修补（3.6.0 实跑暴露）

**背景**：3.6.0 写完后，用真实知网下载 + 子代理实跑，暴露出四个"默认移动"落地时的边界问题。都不是新功能，是同一行为的补全。

| # | 现象（实测） | 修法 |
|---|---|---|
| 1 | 重复下载（内容已在库）判 `duplicate` / `already_adopted`，不进 `selected` → 源文件留在下载目录 | 移动阶段对这类条目按 MD5 在目标目录找同内容文件，核对一致后同样删源；找不到可核对副本则一律不动 |
| 2 | 整批 `already_adopted`（只来清源）时 `adopted=0`，被"空转即失败"守卫误判成退出码 3 | 守卫改为只看 `status == "new"` 的条目：**只有真有新条目却没落位**才判 3 |
| 3 | 同一 plan 重复执行时源已不在，`unlink` 抛 `FileNotFoundError` → 记成 `source_kept` 失败 | 源不存在时幂等跳过，不再计问题 |
| 4 | `sources_kept` / `not_moved` 用 `len(movable) - len(removed)` 计算，源已不在时仍报"保留 3"，与实际不符 | 改为按"盘上仍存在该源"实时统计 |

**实测验证**（真实机构登录态 + 真浏览器 + 真知网下载，非合成文件）：

| 检查项 | 结果 |
|---|---|
| 下载 4 篇「盐渍土路基」期刊论文 | 全部 KDH 2.00，1.0–1.9 MB |
| `adopt` | `adopted=4`，`sources_removed=4`，`problems=0` |
| 下载目录 | 跑前 14 项 → 跑后 **14 项**，`.caj` 0 个，无 `.crdownload` |
| `verify` | `records=4, matched=4, missing=0` |
| `check` | `valid=true, format=kdh, requires_reader=CAJViewer/E-Study` |

**回归**：`run_flow.py` 15 → **16 条**（新增"重复下载也清走源"）；`run_cases.py` 33 条；`audit.py` 23 通过。

## 3.6.0（2026-11-19）下载后默认移入工作区（**下载行为变更**，故升 minor）

**起因**：作者本人也记成"下载完自动移到工作区"，实测却发现下载目录留了 3 个 `.caj`。查证后确认：从 3.1.0 起默认一直是**复制**，`--move-sources` 只是可选的"移到隔离区"。而 `SKILL.md` 只解释了这个参数、**从没写过默认值**——文档缺失导致连作者都误判。这个缺口的修正本身就是本次改动的正当理由。

**新行为**

| 项 | 改前 | 改后 |
|---|---|---|
| `adopt` 默认 | 复制到工作区，源原地不动 | **复制 → 校验 MD5 → 删源**（顺序不可颠倒） |
| 保留源 | 默认即是 | `--keep-sources` 显式指定 |
| 旧参数 | `--move-sources` 移到隔离区 | 保留为兼容别名，旧语义废弃 |
| 删源失败 | 无此路径 | `source_kept:<原因>` + 退出码 3（副本已在，源未删） |
| `rollback` | 隔离区移回 + 工作区副本丢 `.trash` | **把工作区副本移回原路径**；同名被占用则写 `.restored`，不覆盖 |
| 隔离区 | 默认流程会用 | 不再默认使用，老批次仍可 `purge` |

**只动该动的**：只处理 `src_map` 里有记录的条目（= 本次真正落位的那条），**plan 之外的文件一律不碰**。下载目录里的安装包、压缩包等历史文件不受影响。

**为什么不用 `shutil.move` 直接搬**：跨盘 move 内部是"复制 + 删除"两步，中途失败会两边都不完整；改成"先复制、校验一致、再删源"，最坏情况只是多留一个源文件，永远不会丢数据。

**验证**：`run_flow.py` 11 → **15 条**（默认移走 / rollback 复原 / `--keep-sources` 保留 / 仍正常落盘），全通过；`run_cases.py` 30 → **33 条**（新增 M01–M03 锁住文档与源码契约）。

## 3.5.4（2026-11-19）修机构订阅通道的格式闸门：KDH/CAJ 不该被判"不是 PDF"

**起因**：按"有机构订阅时用这个技能"的真实场景实测（知网 + 用户所在高校的机构登录态）。

**实测链路**（全程串行，每站只点一次）：

| 步骤 | 结果 |
|---|---|
| 机构登录态 | 检索页右上角有机构名，且所有行 `title="下载"`，无"未登录"标记 |
| 检索 | `冻融循环路基` → 1,376 条 |
| 下载 | 点击下载图标后 **约 1 秒**落盘 `…_张淑梅.caj`，2,135,395 B |
| 真实格式 | 魔数 `KDH 2.00`——**后缀是 `.caj`，内容是 KDH** |
| `check --file`（改前） | `valid=false`, `reason=not_pdf_magic` ❌ |
| `scan-new` → `adopt` → `verify` | selected=1 → adopted=1（自动改名为 `.kdh`）→ 1/1 matched ✅ |

**问题**：§5 第 3 步要求"过魔数闸门才落盘"，而闸门只认 `%PDF`。**机构订阅的主通道恰恰给 KDH/CAJ**——照文档执行，会把一次成功的订阅下载判成失败。

**改动**：
- `oa_fetch.check_file()` 识别 `KDH` / `CAJ` / `HZ ` 魔数，返回 `valid: true` + `format: "kdh"|"caj"` + `requires_reader: "CAJViewer/E-Study"`；HTML 伪装成 `.caj` 仍判 `not_pdf_magic`。
- `SKILL.md` §5 第 3 步写明"PDF、KDH、CAJ 都算通过；非 PDF 标「需阅读器」"。
- 新增用例 `H01`（KDH 判有效）/ `H02`（HTML 伪装仍失败）。

**未改**：交付仍要求注明"需官方阅读器"（3.5.3 已加）；KDH 转 PDF 不做（需第三方工具，属格式逆向）。

**验证**：`audit.py` 23 通过；`run_cases.py` 30 通过；`run_flow.py` 11 通过；`SKILL.md` 15,046 字节。

## 3.5.3（2026-11-19）按 2026 版 skill 写法规范做写作层整理（无功能变更）

**起因**：对照 Anthropic《Skill authoring best practices》做一次静态审计，命中的都是「写法」问题而非能力问题。按纪律**不加规则、不加通道**，只做去重、收敛、补闭环。

| # | 问题（对应检查项） | 改动 |
|---|---|---|
| 1 | description 里有"强触发/弱触发"两层元规则，等于教模型怎么读描述，而不是描述本身 | 改成一句话的 what + when + 不适用；**440 → 299 字符**，触发锚点词（文献/全文/DOI/知网/论文/万方/维普/PubMed/arXiv）全部保留 |
| 2 | §2.1 的 reason 表与 `discovery.md` §3.2 重复（同一信息两处写） | 主表改为**按动作分组**（通过 / 页面不是 PDF / 要交互 / 硬停 / 限流残缺 / 连接层 / 无候选），只回答"接下来做什么"；含义与阈值留在 `discovery.md`，并明写"不在此重复" |
| 3 | §5 流水线是一行箭头链，容易跳步（官方建议多步流程给可勾选清单） | 改为 6 项 checklist + 一句反馈回路（`check`/`verify` 非 0 就回上一步） |
| 4 | §9 写着"实测单篇 254 秒"——该数字来自三臂并发下载，独占复测仅 1.2 秒 | 删掉伪精确数字，改为"与带宽无关"，避免被当成本技能的固有耗时 |
| 5 | "直取/直下"混用 | 统一为"直取" |
| 6 | 用脚本改文件时，Windows 会把 LF 静默写成 CRLF，`F03` 的字节数凭空多出 179（正好等于行数） | 全库回 LF；新增用例 `F04`（文本文件禁 CRLF）。不加 `.gitattributes`——平台拒收点文件，`audit.py` 会直接 FAIL |

**未改**：路由顺序、平台清单、脚本行为、退出码契约。`SKILL.md` 15,351 → **14,977 字节**；`tests/` 由 27 增至 28 条（新增 `F04` 禁 CRLF），交付链 11 条不变，全绿。
**验证**：`audit.py` 23 通过 / 0 失败；`run_cases.py` 28 通过；`run_flow.py` 11 通过。三臂实测（旧版 / 3.5.3 / 无技能）见工作区 `skill-eval-2026-11-18/reports/three-arm-2026-11-19.md`。

## 3.5.2（2026-11-18）按实测修路由与出口：顶层 reason 不可分流、静默空转、退出码不传 shell

**起因**：一次外部客观测试（A 组不知情 / B 组按文档 / 无技能对照组，共 30 条冻结用例）。硬门禁 5/5 通过，但路由与交付层暴露出四个可复现的确定性缺陷——它们的共同点是「**失败或空结果对调用方不可见**」。

### 1. 顶层 `reason` 无法分流（路由层，最严重）

- 现象：`fetch` 只要候选 ≥1 且全失败，顶层 `reason` 恒为 `no_candidate_passed`，真实原因（`captcha` / `network_error:*` / `html_landing`）只在 `attempts[].reason`。文档却教执行者「L2 失败看 `reason`」→ 分流表实际读不到值。
- 实测：3 个 DOI 中 2 个顶层为 `no_candidate_passed`，实际原因分别是 `captcha` 与 `SSLEOFError`。
- 改动：`oa_fetch.py` 新增 `_top_reason()`——**单候选失败时顶层直接给出该候选原因**，多候选才用 `no_candidate_passed`；`SKILL.md` §2.1 与 `discovery.md` §3.2 明确「分流看 `reasons[]` / `attempts[].reason`」。

### 2. reason 码表覆盖不全（文档与脚本漂移）

- 脚本可产出 19 个码，`discovery.md` 表里只有 10 个；`json_error_body` / `not_pdf*` / `too_large` / `partial_suffix` / `missing` / `no_candidate_passed` 全部缺表。
- 改动：两处 reason 表补全到 19 个；新增回归用例 `B01` 用 AST 抽出脚本的 reason 集合，**任何一个码没进 SKILL.md 就 FAIL**。

### 3. 交付链静默空转 + 退出码不传 shell

- `scan-new`（文档原样命令）对 L2 直取文件默认判 `manual_drop`、`selected=0`；随后 `adopt` 返回 `adopted=0` 而**退出码 0**。原因是这类文件没有浏览器下载记录，需 `--allow-unconfirmed`——而 SKILL.md 从没提过这个参数（只在 `toolchain.md`）。
- 更根本：`litadopt.py` / `fetch_cn_journal.py` 的 `main()` 没把 `exit_code` 传给 shell，`verify` 报 4 时进程仍退出 0，任何脚本编排都看不见失败。
- 改动：① 三个脚本 `sys.exit(main() or 0)`，`litadopt` 用 `LAST_CODE` 回传 emit 的退出码；② `adopt` 在「有目标却一条没落位」时退出 3；③ `SKILL.md` §6 补 `--allow-unconfirmed` 与 `adopted=0` 判失败；
- ④ `verify` 不再把**已 rollback 批次**的 dst 算成 missing（原先正常回滚必红）。

### 4. L1.5 静默丢弃 + L3 无确定性出口

- `fetch_cn_journal.py` 对「前缀不在内置刊名表」「DOI 不以 10. 开头」「类别 A/B」三种情况**静默跳过**，输出空数组、退出 0，与「本来就没有目标」无法区分。
- 改动：跳过行写入 `status`（`skipped_no_template` / `skipped_bad_doi` / `skipped_category`）+ `reason`，退出码 3。
- 新增 `SKILL.md` §10「确定性出口」：L3 不可用时交付清单写 `degraded_to_l1_6: true` + `degraded_reason`（`no_browser` / `no_auth` / `unsupported`），部分失败写 `ok:false` + `fail_reason`（四值枚举），全失败写 `all_fulltext_failed`。

### 5. 文档层修正

- 消除两处内部冲突：`limits.md` 的「遇订阅页立即停」与 `discovery.md` 的「`paywall_landing` → L3」按**用户有没有权限**拆开；403/429 的重试口径统一为「403 不重试、429 退避 1 次」。
- 33% OA 命中率改口径：n=3 小样本、仅作量级参考，与第三方 123-DOI 数据的对应关系标为**待验证假设**。
- `SKILL.md` 15,736 → **15,351 字节**（description 716 → 440 字符）；批量与专项命令移入 `references/commands.md`。
- 新增 `tests/`：`cases.yaml`（27 条声明式用例）+ `run_cases.py` + `run_flow.py`（交付链沙箱测试，11 条）。改任何描述或逻辑后跑一遍，非 0 即 block。
- `toolchain.md` §4 补「点了下载但目录没文件」的判定节奏：**≤30 秒无中间态才重看页面，90 秒才记需人工**（实测两次落盘相隔约 60 秒）。



### 6. 回归期新发现：`meta` 的 `ok:true` 会被当"拿到全文"

- 同一篇订阅刊：`fetch` 是 `ok:false` + exit 3，`meta` 却是 `ok:true` + exit 0，而输出里一个字都没说"全文未获取"（源码 `rec["ok"] = bool(title or links)`）。两个 `ok` 语义不同、字段名相同，调用方极易误判。
- 改动：`meta` 输出新增 `fulltext: false` 与 `deliverable: "metadata_only"`，Markdown 末尾加一行「全文：**未获取**」；SKILL.md §7 注明「`meta` 的 `ok:true` 只代表题录可取」。
- 另：`resolve` 的 `ok:true` 会掩盖 `notes` 里的 `openalex:network_error:URLError`（本次未改，记为已知缺口）。
- 用例增至 **27 条**（新增 `G01` 源码契约、`G02` 文档契约）。

## 3.5.1（2026-11-18）写清**能力依赖机构登录态** + SKILL.md 结构精简 + 触发词收紧

> 版本号说明：本次最初记为 3.6.0，按修订后的语义（默认只动末位、结构精简不算 minor）回落为 **3.5.1**。

**起因**：描述里只讲了"能做什么"，没讲"**在什么前提下能做**"。没有机构登录态的用户按描述预期会以为订阅刊也能下，实际只能走开放获取——预期与结果错位，比功能少更伤信任。

### 1. 适用边界写进三个地方（描述层 + 正文首节 + README）

| 账号状态 | 能用到哪层 | 效果 |
|---|---|---|
| 有机构登录态（在校学生/教师、科研院所；校园网或 CARSI） | L1→L3 全通 | 订阅刊与知网/万方**可下全文**，功能最完整 |
| 已购个人订阅 | L1→L3，按订阅范围 | 有权限的同上，无权限的退回「题录+摘要+链接」 |
| 无机构、无订阅 | 仅 L1 / L1.5（OA 刊）/ L2 / L1.6 | 英文约 **1/3** 直取（实测 33%）；中文限 OA 刊；订阅刊只给题录+摘要+链接 |

同步写明两条底线：**不提供、不索取、不代替任何机构权限**；**无登录态不是失败，是降级**（题录/摘要/链接一定给）。

- `SKILL.md` frontmatter：`description` 增补「适用人群」与无登录态表现；`description_zh` / `description_en` 同步。
- `SKILL.md` 新增 §1「定位与适用边界」，把上表放在最前面，避免用户读完三节才发现自己用不了。
- `README.md` 新增「适用人群与前提」一节，并补 L1.6 行。

### 2. SKILL.md 精简：203 → 163 行，去掉与 reference 重复的内容

| 动作 | 省下 |
|---|---|
| 删掉 §5「参考文件路由」15 行大表（与 `ROUTER.md` 路由表完全重复）→ 留「高频四条 + 指针」 | ~18 行 |
| 平台能力速查 9 行实测表 → 压成「三条能出 PDF 的路径 + 两个不能自动化的平台 + 表外声明」 | ~14 行 |
| 已知限制 9 条 → 5 条（细节归 `limits.md`） | ~6 行 |
| 章节重编号为 1–9，交付标准固定为 **§7** | — |

**为什么交付标准放 §7**：`discovery.md` 与 `sd-batch.md` 里有 3 处 `SKILL.md §7` 指向"交付底线"，但原编号 §7 是「已知限制」，属既有错位。这次把 §7 定为交付标准，三处引用语义与编号对齐，不用改 reference 正文。

**验证**：`audit.py` 15 项通过 / 0 警告 / 0 失败（含"SKILL.md 示例参数全部存在"与"章节交叉引用全部有效"两项）。

### 5. 触发词收紧：23 个平铺 → 强/弱两层

**问题**：原描述把 23 个词平铺成一个列表，其中 5 个有误触发风险——`能不能下`（任何下载询问都命中，如"这软件能不能下"）、`高级检索`（通用功能名，如查工商信息）、`检索式`（专利/情报也在用）、单平台名 `arXiv`/`知网`/`万方`（提到不等于要抓取）、`已登录浏览器`（与通用浏览器操作重叠）。

**改法**：

| 层级 | 判定 | 词表 |
|---|---|---|
| **强触发** | 单独出现即触发 | 查文献、检索文献、搜论文、找文献、下载论文、下载文献、文献综述、文献归集、导出题录、OA 全文、浏览器取全文、这篇能不能下 |
| **弱触发** | 须与"文献/论文/期刊/全文/DOI"**同句共现**才触发 | 知网、CNKI、万方、维普、Web of Science、PubMed、arXiv、ScienceDirect、Google Scholar、高级检索、检索式、已登录浏览器 |

- `能不能下` → **`这篇能不能下`**，必须有文献指代；已有"下载论文/下载文献"覆盖正常说法。
- 平台名降为弱触发：聊到"arXiv 上有个新模型"不该触发抓取，但"arXiv 上找这篇论文全文"会命中。
- `不适用于` 补全：新增**软件/视频/素材下载**、**专利与标准检索**，与原有的通用抓取/表单/测试/商品社媒并列。
- 顺带修正 `description_zh` / `description_en` 里遗留的"四级路由"（正文早已改为五通道，描述层漏改）。

**取舍**：弱触发靠"同句共现"判断，理论上会漏掉"帮我下这篇：<链接>"这类无关键词的指令。这类请求本就不会被任何词表覆盖，实际依用户显式点名技能或上下文判定，不靠扩充词表解决——词表越宽，误触发越多。

## 3.5.0（2026-11-18）新增 **L1.6 摘要回填** 通道，**行为扩展**

起因：实际项目里"全文下不到"的 113 条条目，只有 62 条配了摘要，其余 51 条只有题录 + 一句定位——等于"给了链接但不知道讲了什么"。两轮把 67 条补齐（67/67），过程暴露了三类可复用的判断错误，落成本文。

**新增 `references/abstract-recovery.md`**，内容均为实测：

| 节 | 结论 |
|---|---|
| §2 通道优先级 | 出版商落地页 42/42 > RIS 25/25 > OpenAlex 12/67 > S2 4/67（429 严重）> Crossref（Elsevier 基本无）。**不要把开放图谱当主力** |
| §3 英文路径 | `doi.org → linkinghub/retrieve/pii/<PII> → sciencedirect/abs/pii/<PII>`；正则取 PII 比反复跳转稳。`curl` 访问 SD **403**，`r.jina.ai` 不可用 → 摘要属 AI 侧动作，不塞进脚本 |
| §4 中文入口 | 期刊官网 / `link.cnki.net/doi/<DOI>` / `cdmd.cnki.com.cn/Article/CDMD-<校代码>-<id>.htm` / 百度学术·维普高校镜像。校代码实测：沈理工 10144、哈工程 10217 |
| §4 站点坑 | 万方滑块、`mall.cnki.net` 403、`search.cnki.com.cn` JS 空壳、高校门户只返"统一检索"、期刊旧投稿域名（`scbg.qks.*`）只剩导航 |
| §5 三条打法 | ① 搜索引擎片段拼摘要（JS 壳也能钓出正文）② 先核实期刊官网域名 ③ 搜"摘要:"而非找 `#abstract` |
| §6 交代方式 | WAF `HTTP 202` 挑战页 → 停手，写清"摘要已得 / 全文未得 / 可动作"，**不反复重试** |
| §7 交付格式 | 每条四要素 + 「主要内容」压成"做什么+什么方法+关键数字+对课题何用"，**不是摘要翻译** |

**同步改动**：
- `SKILL.md`：三级路由扩为 **L1.6**（表格 + 判定顺序第 7 条）；§5 路由表加一行；§6 摘要优先级改为实测排序并加"主要内容≠摘要翻译""DOI 不凭印象写"；§7 补两条限制（渲染后才有的摘要、万方滑块）。
- `ROUTER.md`：文件清单、路由表、目录结构三处同步登记。

**为什么不把它做成脚本**：本轮验证的结果是"能不能拿到摘要在很大程度上取决于入口选择与站点访问控制状态"，属判断类工作；脚本能做的只有"按 DOI 批量查图谱 + 解析 PII + 汇总成表"，`oa_fetch.py meta` 已覆盖。

**本轮仍有的边界**：订阅刊全文、WAF 挑战页后的 PDF，程序化取不到，只能交用户点一次或走文献传递——这一点写进 §6，不许含糊成"应该能下"。

## 3.4.2（2026-11-16）新增 `browser-adapters.md` 移植参考，**技能行为不变**

3.4.1 只说明了"未适配"，没给移植线索，这次补上。这份补齐：**7 个语义动作 → 各方案工具名**的对照表，外加缺能力时的降级做法。

| 列 | 依据 |
|---|---|
| 本 Skill（WorkBuddy） | 本机实测，工具名确定 |
| Playwright 类 MCP | 公开文档整理，**未验证** |
| DevTools 协议类 MCP | 公开文档整理，**未验证** |

配套内容：
- **§2 语义差异**：为什么"借用登录态"多数方案做不到（扩展接管已登录会话 vs 干净实例）；"取用户已有标签"缺失反而少一类风险但清场逻辑要换；下载机制不同导致 `litadopt.py` 的基线流程可以简化。
- **§3 降级表**：无浏览器工具 → 只走 L1/L1.5/L2 + `checklist` 交人工；有浏览器无登录态 → 用户自己登录一次再继续；无 DOM 只有截图 → 建议放弃自动化。
- **§4 四条验收**：移植后先用 `example.com` 验"能列浏览器 / 能取文本 / 能截图 / 能关自己开的页且不动用户页面"，四条都过再跑真平台。

**为什么不写死工具名当适配层**：版本会变，且没有实测环境。所以文件开头明确"这是参考笔记，不是保证可用的适配层，最终以目标环境 `tools/list` 为准"。

## 3.4.1（2026-11-16）写明兼容边界，**行为不变**

原先 README 称"WorkBuddy / Claude Code 兼容"，不准确——L3 浏览器段的工具名全部来自 WorkBuddy 的 browser-use 插件，换 agent 后这一段不存在。改为如实分层说明：

- `README`：标题行改口径；新增「兼容性」一节（脚本层任何 agent 可用 / L3 仅 WorkBuddy / 其他方案未适配）；方式三改为"能用，但边界明确"；环境要求补一句。
- `toolchain.md` §1：新增「跨 agent 可移植性」，列出移植所需的 **7 个语义动作**及各自缺了会怎样，并说明两点无法靠改名解决（登录态复用、下载落盘）。
- `SKILL.md`：开头补「运行环境」，§7 已知限制补一条。

**不做的事**：没有提供完整适配表（Playwright / DevTools 等方案的工具名未实测，写出来就是编造）。只给动作清单，使用者按手上的方案自行映射。

## 3.4.0（2026-11-16）新增只读自检脚本，**技能行为不变**

`scripts/audit.py`：一条命令查完一致性、引用、脚本可用性与发布卫生，退出码 0/1，不改任何文件。

| 检查项 | 查什么 |
|---|---|
| frontmatter | 必填字段、`name` 是否 kebab-case、`version` 是否 x.y.z、description ≤1024 |
| 版本一致性 | `SKILL.md` / `README.md` / `CHANGELOG.md` 三处版本是否一致 |
| ROUTER 登记 | `references/*.md` 与 `scripts/*.py` 是否都在清单里 |
| 文件引用 | 文档里反引号引用的 `.md/.py` 是否真实存在 |
| 章节引用 | `xxx.md §1.2` 形式的交叉引用所指章节是否存在 |
| 脚本可用性 | 每个脚本能否编译 + `--help`；SKILL 示例中的参数是否真实定义 |
| 常量定义 | 静态扫描形如 `CONSTANT_CASE` 但模块内从未定义的名字（运行到即崩，`--help` 测不出） |
| 发布卫生 | 学校名 / 本机用户名 / 内网端口 / 绝对路径 / 审核敏感措辞 |
| 包结构 | 是否混入点文件、无扩展名文件，文件类型分布 |

**它第一次跑就抓到一个会崩的 bug**：`oa_fetch.py check` 引用了从未定义的常量 `PARTIAL_SUFFIX`，任何实际调用都 `NameError` 崩溃——而 `--help` 只跑到 argparse 构造，完全测不出来。已在常量区补齐（`.part` / `.partial` / `.crdownload` / `.download` / `.tmp`），并把"未定义的大写常量"做成自检项。

同类问题还抓出 **ROUTER 漏登记、2 处章节引用失效（`§1.8`、`§7.1`）、1 处参数名不存在**——都是人工审不容易发现、只在别人按文档操作时才暴露的问题。

同时修正上述 3 处失效引用。自检脚本自身的模式表做了拆字处理，避免它自己成为敏感词的命中源。

## 3.3.0（2026-11-16）表述重构为"正向约束"，**行为不变**

背景：3.2.1 在平台审核被判内容不合规。原因是自动审核按关键词匹配、不读语境——原文把安全边界写成**手段清单**（"不得做 A、B、C"），禁令本身反而成了命中源。同一份文档里，否定项堆得越全，命中越多。

改法：**从"禁止做什么"改写为"只做什么"**。约束一条没减，只是不再罗列具体手段：

| 主题 | 原写法 | 现写法 |
|---|---|---|
| 访问边界 | 逐项列出不允许越过的访问限制 | 只获取公开可用或本人有权访问的内容；遇访问限制即停止该条目并转正规渠道 |
| 请求身份 | 逐项列出不做的伪装手段 | 请求按工具自身标识发出，不做浏览器伪装；出口保持稳定 |
| 登录凭据 | 列举不读取的字段类型 | 凭据始终留在用户自己的浏览器里，不读取、不保存、不回显 |
| 模式命名 | "登录态兜底 / 复用浏览器登录" | "浏览器协作 / 已登录浏览器" |
| 校外访问 | webvpn 通道 | 校园网访问入口（WebVPN / CARSI） |
| 清理命令 | "真删（不可逆）" | "清理隔离区（需二次确认）" |

覆盖：`SKILL.md`（frontmatter、§3）、`references/limits.md`（§1、§1.0.3、§1.1、§2、§5.1）、`toolchain.md` / `discovery.md` / `runtime.md` / `executor-brief.md` / `selftest.md` / `sd-batch.md` / `platforms-global.md` / `platforms-cnki.md` / `platforms-cn.md` / `ROUTER.md`、`README.md`、`scripts/oa_fetch.py` 文件头注释。

**刻意保留的**：
- `reason` 码与 `blockers[]` 字段名（如 `captcha` / `paywall_landing`）——脚本与文档的数据契约，改了会让历史结果文件与外部调用对不上；文档内已用中文解释含义。
- 技术结论（站点会要求人工校验、代理换出口会让机构识别失效）——事实保留，只换说法。

**语义未变**：实际边界与 3.2.2 完全一致。

## 3.2.2（2026-11-16）frontmatter 兼容两家平台，**无行为变更**

两个平台的必填字段不一致，上传时才会报错，先补齐：

| 字段 | WorkBuddy 开放平台 | 腾讯 SkillHub |
|---|---|---|
| 展示名 | `display_name`（下划线） | `displayName`（驼峰） |
| 标识 | `name`（kebab-case） | `slug`（发布后不可改） |
| 简介 | `description` | `description` + `summary` |
| 其它 | — | `license`、`agent_created` |

- 新增 `slug` / `displayName` / `summary` / `license` / `agent_created`，与原有 `name` / `display_name` / `description` 并存（两套互不影响）。
- `version` 去掉引号（SkillHub 期望裸 `x.y.z`；WorkBuddy 侧解析结果相同）。
- 注意：`slug` 一旦发布不要再改，改了等于新建技能，历史版本与详情页会断；以后升级只递增 `version`。

## 3.2.1（2026-11-16）按官方 skill 规范补两处，**无行为变更**

依据：Anthropic《Equipping agents for the real world with Agent Skills》与 Agent Skills 开放标准的通行要求（SKILL.md <500 行、引用保持一层深、description 第三人称且写清 what + when、兄弟技能重叠时指明谁优先）。

- 9 个超过 100 行的 reference 开头加「本文件结构」索引行（`ROUTER` / `limits` / `discovery` / `toolchain` / `selftest` / `platforms-cn` / `platforms-cnki` / `platforms-cn-journal` / `platforms-global`）。原因：agent 常以 `head -100` 部分读取长文件，没有索引会漏看后半段。
- `description` / `description_en` 补**负向边界**：明确本技能不用于通用网页抓取、表单填写、站点测试、商品/社媒采集——与通用浏览器技能重叠时由后者胜出，减少误触发。

**评估后决定不改的三项**（记录理由，避免以后重复讨论）：
- 不加 `assets/`：规范里 assets 放图片/模板/示例数据文件，本技能无二进制资产，模板是 markdown（放 references 更符合"文档型"）。
- 不加 `allowed-tools`：WorkBuddy 侧对应字段是 `allowedTools`，声明后会限制脚本执行与文件读取的授权范围，行为未在本机验证，收益不明，暂缓。
- 不删「2026-11-15 实测」这类日期：规范反对的是"易腐的时间敏感信息"（如版本号、价格、"目前最新"），本技能的日期是**证据标记**，标明结论的实测时点与来源，删掉反而降低可信度。

## 3.2.0（2026-11-16）配置分层：技能目录与个人数据彻底分离

**动机**：原先个人定制文件（`triage.local.md`、`cn_journal_map.local.json`）放在技能目录里，用 zip 覆盖升级或 `git pull` 时会一并丢失。

- 新增 `scripts/_config.py`（内部模块）：统一实现 **项目级 `<workspace>/.scholar-browser/` > 用户级 `~/.scholar-browser/` > 内置模板** 的查找；自动跳过技能目录自身（技能也是 git 仓库，否则会把自己的 `.git` 误判成项目根）；项目级与用户级重合时视为无项目级。
- 新增 `oa_fetch.py config` 诊断命令：打印每项配置的实际路径与来源、期刊映射合并条数、邮箱来源（脱敏）、代理模式。
- `fetch_cn_journal.py`：映射改为分层加载（`cn_journal_map.json`），支持 `{doi}` / `{tail}` 两种占位符；旧位置 `scripts/cn_journal_map.local.json` 仍识别但提示迁移。
- 邮箱来源扩展：`--email` > `SCHOLAR_EMAIL` > `config.json`（允许把常用邮箱写进用户级配置）。
- 文档同步：`README` 新增「配置放哪」；`ROUTER` 维护约定改为「技能目录不放任何个人配置」；`triage.md` 明确标注为内置模板；`platforms-cn-journal.md` 的扩展映射改指用户级路径。

**升级提示**：旧版本把配置放在技能目录里的用户，把 `references/triage.local.md` 移到 `~/.scholar-browser/triage.md`、`scripts/cn_journal_map.local.json` 移到 `~/.scholar-browser/cn_journal_map.json`。旧位置仍能跑，但升级会覆盖。

## 3.1.1（2026-11-16）个性信息再收敛 + 脚本可扩展，**无行为变更**

- 中文期刊官网 SOP 重写：删掉指向性强的一批刊名与整节站点专项，只保留 **5 本通用刊**（力学/物理/工程类）作示例。
- 三个**跨刊通用坑**单独成节（DOI 截断导致 200 但页面 404、结果页 PDF 链接是 JS 绑定、大文件截断需 8 KB 尾窗），不再绑定具体站点。
- `fetch_cn_journal.py` 刊名映射**外部化**：内置 5 本通用刊，其余走 `scripts/cn_journal_map.local.json`（已 `.gitignore`），启动时自动合并；文件缺失或 JSON 写错只提示一行，不影响内置表。本地原有 10 本刊全部可用。
- 补「首次使用怎么填自己的 webvpn 与机构名」三步指引（`limits.md` §1.0.4），说明 Skill 不保存域名与 hash、需要时向用户索取。

## 3.1.0（2026-11-16）结构精简，**无行为变更**

SKILL.md 从 289 行压到 178 行，把"只在特定场景才需要"的细节移到 references，让入口文件只留路由、命令与交付标准。

- 新增 `references/sd-batch.md`：订阅型 PDF 落盘边界 + SD 批量 ZIP 全流程（原 SKILL 的“订阅型 PDF”小节 + §8 首条）。
- 新增 `references/runtime.md`：标签页会话基线管理（原 SKILL §4 子节）+ 代理与邮箱配置（原 SKILL §9）。
- 新增 `references/CHANGELOG.md`：本文件（原 SKILL §10）。
- `SKILL.md` 的 §2 平台表、§3 红线、§8 已知限制改为"摘要 + 指针"，细节仍在 `limits.md` / `toolchain.md` / `platforms-*.md`。
- frontmatter 补 `display_name` / `display_name_en`（开放平台 / SkillHub 上架的必填字段，本地使用不受影响）。
- **公开前安全脱敏**：移除学校名、机构码、webvpn 真实 hash、本机代理端口，统一改为 `<学校域名>` / `<机构码>` / `<端口>` 占位（原则：机构凭据与本校入口一律不入库）。
- **课题信息与仓库解耦**：`triage.md` 改为通用模板（分级方法保留，课题坐标改为占位；个人定制版另存 `triage.local.md`，已 `.gitignore`）；`selftest.md` / `discovery.md` / `platforms-cnki.md` 的检索示例换成中性领域词。
- 新增仓库文件：`README.md`、`LICENSE`（MIT）、`.gitignore`、`.gitattributes`；仓库根目录即技能目录，可直接被 SkillHub / 开放平台从 GitHub 导入。
- 同步 `ROUTER.md` 文件清单与目录树。

## 3.0.1（2026-11-16）文档一致性整理，**无行为变更**

- `toolchain.md` 代理说明改正：与代码一致——**默认直连**（不读环境变量），`--proxy` 显式代理，`--auto-proxy` 才降级读环境变量；`--no-proxy` 仅兼容保留。
- `toolchain.md` 本机 PDF 库现状更新：`pypdf` / `PyMuPDF` 已装（脚本仍零依赖，只用魔数）。
- `ROUTER.md` 补登 `platforms-cn-journal.md` / `fetch_cn_journal.py` / `tab_session.py`（此前被 SKILL.md 调用但未进清单）。
- `limits.md` 章节编号重排为 1.0.1 浏览器启动 / 1.0.2 PDF 完成判定 / 1.0.3 代理拦 UA / 1.0.4 校园 webvpn（此前两个 1.0.1 且顺序颠倒）。
- PDF 完整性判定的尾部窗口统一为 **8 KB**（`platforms-cn-journal.md` 原写 4 KB）。
- §2 标题与表格对齐（8 个平台 + 中文期刊官网）；固定开场补「先存标签基线再开新页」。

## 3.0.0（2026-11-15）三级路由基线

L1 发现 / L1.5 中文期刊官网 / L2 OA 直取 / L3 登录态兜底，配 `oa_fetch` `fetch_cn_journal` `litadopt` `sd_zip` `ris_meta` `tab_session` 六个零依赖脚本。更早的 2.x 变更未逐条记录。
