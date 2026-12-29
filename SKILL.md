---
name: scholar-browser
slug: scholar-browser
displayName: 学术文献获取
summary: 宽泛发现 + 开放获取直取 + 浏览器协作，检索学术文献并自动归集到工作区
license: MIT
agent_created: true
display_name: 学术文献获取
display_name_en: Scholar Literature Fetcher
description: 学术文献检索与全文获取：从主题或 DOI 出发，先宽泛发现拿标识符，再开放获取直取 PDF（魔数校验），中文先试期刊官网，需登录时才用用户自己的浏览器逐页操作，拿不到全文则回填题录与摘要；文件自动校验、去重、规范命名后归集到工作区。用于查文献、检索文献、搜论文、找文献、下载论文、文献综述、文献归集、导出题录、OA 全文、这篇能不能下，以及点名知网 CNKI、万方、维普、Web of Science、PubMed、arXiv、ScienceDirect、Google Scholar 时要检索或取全文。不适用于通用网页抓取、表单填写、站点测试、软件/视频/素材下载、商品社媒采集、专利与标准检索。
description_zh: 五通道分层路由的文献获取：发现 → 中文期刊官网 → 开放获取直取 → 浏览器协作 → 摘要回填，自动归集。无登录态时仅 OA 通道可用，订阅刊给题录+摘要+链接。
description_en: Five-channel literature workflow - discovery, Chinese journal sites, open-access fetch with magic-byte validation, browser-assisted retrieval, abstract backfill; auto-adopts into the workspace. Not for general scraping, form filling, or site QA.
version: 3.9.0
---

# 学术文献获取与精读工作流

> **渐进式加载原则**：本文件是唯一常驻骨架。任何任务仅必读 `references/limits.md`（~3.5 KB），其余按 §7 路由表**按需最多再读 1–2 个文件**，不要全量加载。

铁律：**能直取/直读就不开浏览器；开了就逐页真人式操作；文件先过魔数闸门；只认本次新增、不碰历史；不编造平台文案；失败必带 reason，不静默。**

`<skill_dir>` = 本文件目录，`<workspace>` = 工作区根。脚本统一用 `python "<skill_dir>/scripts/xxx.py"` 调用（Python 3.9+，核心仅标准库，勿用 `python -m scripts.xxx`）。下载目录禁止硬编码，由 `litadopt.py init-baseline` 自动解析。
**运行环境**：脚本层跨 Agent 通用；**L3 按可用后端自动适配**（AGY 优先 `browsermcp` → `chrome-devtools` → 内置 `browser` 子代理；WorkBuddy 用 `mcp__browser__*`；详查 `browser-and-runtime.md`）；无可用后端按 §8 降级。**校园网/机构 IP 授权走代理即失效**，脚本默认直连。

## 1. 五通道路由（按顺序判定，L1.6 兜底）

| 通道 | 做什么 | 工具 |
|---|---|---|
| **L1 发现** | 主题 → 题名 + DOI/PMID/arXiv ID | `oa_fetch.py search`（支持 `--sort dual` / `--source epmc`）/ `cite` + 站内检索 |
| **L1.5 中文期刊官网** | 中文 DOI → 官网真 PDF（**优于知网**） | `fetch_cn_journal.py` |
| **L2 直取 / 直读** | 标识符 → 过闸门 PDF 或结构化正文 MD | `oa_fetch.py resolve` / `fetch`；`read_fulltext.py`（arXiv / EPMC / 校园网 Elsevier / 本地 PDF） |
| **L3 浏览器协作** | 需登录或交互的全文下载 / 知网 HTML 阅读 | 可用浏览器后端（`browser-and-runtime.md`）+ 平台 SOP |
| **L1.6 摘要回填** | 拿不到全文 → 题录 + 摘要原文 + 可打开链接 | 出版商页/镜像站/RIS/开放图谱（`discovery-and-read.md` §4） |

**判定顺序**：
1. 已有 DOI/PMID/arXiv ID → 直接走 L2（只需 AI 精读先试 `read_fulltext.py read-doi`，需 PDF 走 `oa_fetch.py fetch`）。
2. 只有主题 → L1 拿标识符 → L2。
3. 目标是**知网 / 万方 / 维普** → 跳过 L2，直接 L3（中文订阅库直连无意义）；维普与 Web of Science 不可自动化，仅作只读核验或转人工。
4. 中文文献有 DOI → 先 L1.5 官网，再万方，最后知网：官网与万方给**真 PDF**，知网多给 KDH/CAJ（需阅读器；只需阅读时优先知网 HTML 在线阅读）。
5. L2 失败按 §1.1 的 `reason` 分流；确认拿不到全文 → L1.6 兜底，不空手。

### 1.1 失败分流（顶层单候选直接给真因，多候选全失败才给 `no_candidate_passed`，须读 `reasons[]`）

- **换候选**：`html_landing` `not_found_404` `server_error_*` `not_pdf` `not_pdf_octet` `not_pdf_magic` `json_error_body` `network_error:*`（耗尽 → L3）
- **转 L3**：`cloudflare_challenge` `login_wall` `need_auth` `paywall_landing`（校验/登录交真实浏览器）
- **硬停不重试**：`captcha` `forbidden_403`；`no_candidate` 直接 L3
- **限重试一次**：`rate_limited_429` 退避 1 次；`too_large` `too_small_*` `partial_suffix` `truncated_no_eof` `size_mismatch` `missing` 重下 1 次；`no_candidate_passed` 回读 `reasons[]`

## 2. 不可协商红线（完整版见 `limits.md`）

1. **凭据归用户**：登录只在用户浏览器完成，不读取、不保存、不回显凭据或 Cookie。
2. **尊重权限边界**：只取公开或用户有权访问的内容；无权限（`Get Access`/锁图标/跳登录）即停该条目转正规渠道；遇人机校验/403 停队列标「需人工」。
3. **人工节奏与授权启动**：逐篇串行留间隔；仅在用户明确授权时启动浏览器，不 `taskkill`。
4. **不误伤文件与标签**：只处理本轮基线后新增 + 魔数通过的文件；收尾只关本轮新增标签，用户原有页不动。

## 3. 执行流水线（每步校验通过再继续）

- [ ] 1 `litadopt.py init-baseline`（非默认或沙箱下载目录加 `--root`）
- [ ] 2 L1 发现拿 DOI/标识（已有直接跳第 3 步）
- [ ] 3 L2 直取/直读，或授权后选 L3 后端（共享浏览器前先用 `tab_session.py` 存标签基线）
- [ ] 4 归集 `scan-new` → `adopt` → `verify`（PDF/KDH/CAJ 均按魔数判，非 PDF 标「需阅读器」）
- [ ] 5 清场：只关本轮新增标签，输出每篇交付记录

## 4. 核心命令（批量/专项/引文/Zotero 见 `commands.md`）

```bash
# 诊断与自检
python "<skill_dir>/scripts/oa_fetch.py" config
python "<skill_dir>/scripts/audit.py"

# L1 发现与引文滚雪球
python "<skill_dir>/scripts/oa_fetch.py" search --query "<关键词>" --from-year 2020 --limit 25 --sort dual --out <dir>/q1.json
python "<skill_dir>/scripts/oa_fetch.py" cite --doi <种子DOI> --direction cited_by --limit 30

# 全文直读（只看/精读）与题录/规范引文（format: json|md|bibtex|gbt7714）
python "<skill_dir>/scripts/read_fulltext.py" read-doi --doi <DOI> --out "<workspace>/文献/<主题>/xx.md"
python "<skill_dir>/scripts/read_fulltext.py" read-pdf --file "<path>" --pages 1-5
python "<skill_dir>/scripts/oa_fetch.py" meta --doi <DOI> --format md

# L2 直取与魔数校验
python "<skill_dir>/scripts/oa_fetch.py" resolve --doi <DOI>
python "<skill_dir>/scripts/oa_fetch.py" fetch --doi <DOI> --out "<workspace>/文献/<主题>/xx.pdf"
python "<skill_dir>/scripts/oa_fetch.py" check --file "<path>"

# 归集（scan-new 返回的 plan 传给 adopt --plan）
python "<skill_dir>/scripts/litadopt.py" init-baseline --workspace "<workspace>" [--root "<下载目录>"]
python "<skill_dir>/scripts/litadopt.py" scan-new --workspace "<workspace>" --target-dir "<workspace>/文献/<主题>" [--allow-unconfirmed]
python "<skill_dir>/scripts/litadopt.py" adopt --plan <plan> --workspace "<workspace>" --target-dir "<workspace>/文献/<主题>" [--keep-sources]
python "<skill_dir>/scripts/litadopt.py" verify --workspace "<workspace>"
python "<skill_dir>/scripts/litadopt.py" report --workspace "<workspace>" --format table
```

**归集三铁律**：① `scan-new` 对 L2/手工/独立沙箱文件判 `manual_drop`（`selected=0`），核对属本轮后加 `--allow-unconfirmed` 重扫，不手改 plan；② `adopted=0` 且有可移条目视为失败（退 3），`verify` 非 0 不得继续；③ **默认把本次下载的文献移入工作区**（复制→MD5 核验→删源，**plan 之外的文件一律不碰**；`--keep-sources` 才留源，`rollback` 可放回）。

## 5. 交付契约（让用户能自己继续）

- **拿到全文**：文件落盘或正文快照落盘 + 校验通过 + 记录（来源、`via`、OA/版本；KDH/CAJ 注明需阅读器）。
- **没拿到全文**：必给题名、作者、来源、年、DOI/ID、**摘要（不编造）**、**至少一个可打开链接**、替代路径与 **`fail_reason`**（仅取 `need_subscription` / `need_verify` / `need_institution` / `not_found`）。注：`meta` 的 `ok:true` 只代表题录可取，全文状态看 `fulltext`。
- **落盘规范**：`<workspace>/文献/<主题>/`，`NN_题名_作者_来源.{pdf|caj|kdh}`，状态在 `<workspace>/.litadopt/`。

## 6. 按需加载路由表（每次任务必读 `limits.md`，其余最多再读 1–2 个）

| 任务场景 | 读取文件 |
|---|---|
| **任何任务开始（唯一必读）** | `references/limits.md` |
| 检索式语法 / L1–L2 判定 / 全文直读 / 拿不到全文补摘要 | `references/discovery-and-read.md` |
| 要开浏览器（AGY `browsermcp` / `chrome-devtools` / 内置 `browser`、JS 探针、DOM 回退、标签清场、代理） | `references/browser-and-runtime.md` |
| 操作中文库（期刊官网 L1.5 / 知网与 HTML 阅读 / 万方 / 维普） | `references/platforms-cn.md` |
| 操作外文库（arXiv / PubMed / ScienceDirect 含批量 ZIP 与 RIS / WoS / GS） | `references/platforms-global.md` |
| 批量直取 / 引文批量导出 / Zotero 推送 / 归集排错回滚 / 派子代理简报 | `references/commands.md` |
| 几十篇结果要做 A/B/C/D 价值分级 | `references/triage.md`（个人定制放 `~/.scholar-browser/triage.md`） |

## 7. 确定性出口（降级出声、失败带因）

- **L3 不可用**（无后端 / 未获授权 / 平台不支持）：顶层写 `"degraded_to_l1_6": true`，`degraded_reason` 取 `no_browser` / `no_auth` / `unsupported`，仍交付完题录 + 摘要 + 链接。
- **部分/全部无全文**：单条保留 `ok: false` + `fail_reason` + `attempts[]`；全失败顶层写 `"all_fulltext_failed": true`。
- **脚本退出码**：`0` 成功 / `3` 部分成功或待确认 / `4` 校验失败 / `2` 参数错 / `1` 异常；非 0 不得当成功。
