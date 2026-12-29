# scholar-browser

学术文献检索、全文直读与归集工作流（`SKILL.md` 通用技能）。**原生适配 Antigravity（AGY）与 WorkBuddy**，核心脚本层可在 Claude Code、Codex、Cursor 等任意兼容 Agent 直接通用。

五通道分层路由：**L1 宽泛发现**（OpenAlex / Crossref / Europe PMC，支持高被引+最新双路合并）→ **L1.5 中文期刊官网真 PDF** → **L2 开放获取直取与全文直读**（arXiv HTML / Europe PMC XML / 校园网 Elsevier API / 本地 PDF 提取）→ **L3 浏览器协作**（自动选型 + 知网 HTML 在线阅读）→ **L1.6 摘要回填兜底**。下载文件自动魔数校验、MD5 去重、规范命名并归集到工作区，支持导出 GB/T 7714 / BibTeX 与可选推送 Zotero。

## 适用边界

**效果上限由你的合法访问权限决定。** 本技能不提供、不索取、不代替任何机构权限，登录只在你自己的浏览器完成。

| 你的账号状态 | 能用到哪层 | 实际效果 |
|---|---|---|
| **校园网 / 机构订阅**（校网 IP、CARSI 或 WebVPN） | L1 → L3 全通 | ScienceDirect 可走官方 API 直读全文 XML 或批量 ZIP；知网/万方可下全文或走知网 HTML 在线精读（**主场景**） |
| **个人订阅** | L1 → L3，按订阅范围 | 有权限的同左；无权限退回「题录 + 摘要 + 可打开链接」 |
| **无机构、无订阅** | L1 / L1.5 / L2 / L1.6 | 公开 OA 可直取 PDF 或直读 arXiv/Europe PMC 正文；中文限开放刊官网 PDF；订阅刊给题录 + 摘要 + 链接 |

## 安装

**方式一：Antigravity（AGY，推荐）**

全局安装（所有工作区生效，支持自动语义触发与 `/scholar-browser` 命令）：

```bash
git clone -c core.autocrlf=false <this-repo> ~/.gemini/config/skills/scholar-browser
```

Windows 对应 `C:\Users\<你>\.gemini\config\skills\scholar-browser`；项目级安装放到 `<workspace>/.agents/skills/scholar-browser`。L3 后端自动按序选型：`browsermcp`（真实 Chrome 登录态）→ `chrome-devtools` MCP（建议加 `--chromeArg=--no-proxy-server` 保障校园网 IP 直连，或 `--browser-url` 挂载日常 Chrome）→ AGY 内置 `browser` 子代理。

**方式二：WorkBuddy**

- 技能 → 添加技能 → 上传 zip；或克隆到 `~/.workbuddy/skills/scholar-browser`（Windows：`C:\Users\<你>\.workbuddy\skills\scholar-browser`）。

**方式三：Claude Code / Codex / 其他兼容 Agent**

克隆到目标 Agent 技能目录（`~/.claude/skills/scholar-browser`、`~/.codex/skills/scholar-browser` 或 `.agents/skills/scholar-browser`）。脚本层仅用 Python 标准库直接可用；L3 按 `references/browser-and-runtime.md` 自动映射或降级为 L1.6 + `checklist`。

## 个人配置（放在技能目录外，升级不丢）

优先级：`<项目>/.scholar-browser/` > `~/.scholar-browser/`（推荐） > 内置模板。

| 文件 | 作用 |
|---|---|
| `config.json` | 邮箱与可选 API Key：`{"email": "you@example.com", "elsevier_api_key": "..."}` |
| `triage.md` | 你的文献 A/B/C/D 分级标准（可从 `references/triage.md` 复制定制） |
| `cn_journal_map.json` | 扩展中文期刊官网 DOI 前缀映射（合并内置 5 本刊） |

查实际生效位置与脱敏配置态：`python <skill_dir>/scripts/oa_fetch.py config`。

## 目录结构（精简单一事实源，渐进式披露）

```text
SKILL.md                         常驻精简骨架 + 内嵌按需路由表（~10 KB，117 行）
CHANGELOG.md                     版本记录（放在根目录，不占 AI 参考上下文）
references/                      7 个高内聚文档（任务仅必读 limits.md，其余按需读 1–2 个）
  limits.md                      唯一必读：合规红线、登录失效信号、文件安全契约
  discovery-and-read.md          L1 发现与 8 平台语法 / L2 码表 / 全文直读 / L1.6 摘要回填
  browser-and-runtime.md         多后端选型与 7 动作表 / AGY JS 探针 / DOM 回退 / 标签清场与代理
  platforms-cn.md                中文期刊官网 L1.5 / 知网与 HTML 阅读 / 万方 / 维普
  platforms-global.md            arXiv / PubMed / ScienceDirect(含批量 ZIP 与 RIS) / WoS / GS
  commands.md                    脚本总览 / 专项命令 / 归集排错回滚 / 子代理简报与硬预算
  triage.md                      文献价值分级内置模板
scripts/                         核心零依赖 CLI（Python 3.9+ 标准库；仅 read-pdf 可选 pymupdf）
  oa_fetch.py                    L1 检索(dual/epmc) / L2 直取 / meta / cite-export / batch / checklist / check / config
  read_fulltext.py               全文直读：arXiv HTML / Europe PMC XML / 校园网 Elsevier API / 本地 PDF
  fetch_cn_journal.py            L1.5 中文期刊官网真 PDF
  litadopt.py                    下载归集（跨平台 Edge/Chrome 多浏览器 History + 魔数 + MD5 + 回滚）
  sd_zip.py / ris_meta.py        ScienceDirect 批量 ZIP 导入 / RIS 原文摘要解析
  zotero_push.py                 本地 Zotero Connector 零依赖幂等推送
  tab_session.py                 标签页基线快照与清场计划（JSON / 多后端文本行）
  _config.py / _net.py           内部模块：分层配置解析 / 统一网络、代理、DOI 底座
  audit.py                       只读自检门禁
tests/                           行为与契约回归（cases.yaml / run_cases.py / run_flow.py）
```

## 兼容性

| 层 / 后端 | 适用范围 | 状态 |
|---|---|---|
| 脚本层（发现 / 直读 / 直取 / 引文 / Zotero 推送 / 归集） | **任意 Agent（Windows / macOS / Linux）** | 核心仅标准库，实测全通；`litadopt.py` 兼容 Edge/Chrome/Chromium/Brave |
| L3：`browsermcp` / `chrome-devtools` / 内置 `browser` | **Antigravity / 通用 MCP 客户端** | 已按本地 schema 适配，首次按 `references/browser-and-runtime.md` §1.1 冒烟 |
| L3：`mcp__browser__*`（browser-use） | **WorkBuddy** | 本机全链路实测 |
| L3：Playwright MCP | **Claude Code / Codex / 通用** | 7 动作映射见 `references/browser-and-runtime.md` |

## 打包约定与自检

仓库**不放任何点文件**（如 `.gitignore`）；本地忽略规则写进 `.git/info/exclude`，所有文本保持 LF 换行。改动或发布前跑只读验收：

```bash
python <skill_dir>/scripts/audit.py --verbose
python <skill_dir>/tests/run_cases.py
python <skill_dir>/tests/run_flow.py
```

## 版本

当前 `3.9.0`。变更记录见 [CHANGELOG.md](./CHANGELOG.md)。

## License

MIT
