# 专项命令、归集排错与子代理简报

> 何时读：需要批量检索/下载、全文直读、规范引文导出、Zotero 推送、导入 SD ZIP / RIS、归集排错回滚，或派子代理执行批量任务。

## 1. 脚本总览（核心仅 Python 3.9+ 标准库）

| 脚本 | 职责 |
|---|---|
| `scripts/oa_fetch.py` | L1 发现（`search` 含 `dual`/`epmc`、`cite`）、L2 直取（`resolve`/`fetch`/`batch`/`probe`/`check`）、题录与引文（`meta`/`cite-export`/`checklist`）、诊断（`config`） |
| `scripts/read_fulltext.py` | 全文直读：`read-doi`（arXiv HTML / Europe PMC XML / 校园网 Elsevier API）与 `read-pdf`（可选 `pymupdf` 读本地 PDF、识别 KDH/CAJ 与扫描件） |
| `scripts/fetch_cn_journal.py` | L1.5 中文期刊官网真 PDF 批量抓取 |
| `scripts/litadopt.py` | 下载归集：`init-baseline` / `scan-new` / `adopt` / `verify` / `report` / `rollback` / `purge` |
| `scripts/sd_zip.py` | ScienceDirect 批量 ZIP 解压 + 魔数校验 + MD5 去重 + `NN_` 落位 |
| `scripts/ris_meta.py` | 出版商 RIS 导出解析（题录 + 原文摘要） |
| `scripts/zotero_push.py` | 本地 Zotero Connector（`localhost:23119`）零依赖幂等推送 |
| `scripts/tab_session.py` | 标签页会话基线与清场计划（兼容 JSON 与 `list_pages`/`tab list` 文本行） |
| `scripts/audit.py` | 技能只读自检（frontmatter / 版本一致 / 路由登记 / 链接与章节 / 脚本可用 / 卫生） |
| `scripts/_config.py`、`scripts/_net.py` | 内部模块（非 CLI）：分层配置解析与统一网络/直连/代理/DOI 底座 |

## 2. 检索、直读、引文与专项命令

```bash
# L1 双路合并（高被引 + 最新去重）与 Europe PMC 免费检索
python "<skill_dir>/scripts/oa_fetch.py" search --query "<关键词>" --from-year 2020 --limit 30 --sort dual --out "<tmp>/q_dual.json"
python "<skill_dir>/scripts/oa_fetch.py" search --query "<关键词>" --source epmc --sort recent --limit 25 --out "<tmp>/q_epmc.json"

# 全文直读（DOI 在线正文 Markdown；或本地 PDF 目录/按页文本）
python "<skill_dir>/scripts/read_fulltext.py" read-doi --doi <DOI> --out "<workspace>/文献/<主题>/正文快照/01_paper.md"
python "<skill_dir>/scripts/read_fulltext.py" read-doi --doi <Elsevier_DOI> --source elsevier --out "<workspace>/文献/<主题>/正文快照/02_sd.md"
python "<skill_dir>/scripts/read_fulltext.py" read-pdf --file "<path>" --toc
python "<skill_dir>/scripts/read_fulltext.py" read-pdf --file "<path>" --pages 1-5 --out "<tmp>/p1_5.md"

# 规范引文（GB/T 7714-2015 / BibTeX）与 Zotero 本地推送
python "<skill_dir>/scripts/oa_fetch.py" meta --doi <DOI> --format gbt7714
python "<skill_dir>/scripts/oa_fetch.py" cite-export --list <DOI清单或JSON> --format gbt7714 --out "<workspace>/文献/<主题>/参考文献.txt"
python "<skill_dir>/scripts/oa_fetch.py" cite-export --list <DOI清单或JSON> --format bibtex --out "<workspace>/文献/<主题>/references.bib"
python "<skill_dir>/scripts/zotero_push.py" --ping
python "<skill_dir>/scripts/zotero_push.py" --json "<tmp>/q_dual.json" --tag "课题" --dry-run

# L2 批量直取 / 可点击手工清单 / 中文期刊官网 / SD ZIP / RIS
python "<skill_dir>/scripts/oa_fetch.py" batch --list <DOI清单> --out-dir "<tmp>/oa-batch" --interval 2
python "<skill_dir>/scripts/oa_fetch.py" checklist --list <DOI清单> --out "<workspace>/文献/待下载清单.md"
python "<skill_dir>/scripts/fetch_cn_journal.py" --csv "<清单.csv>" --dest "<workspace>/文献/中文官网PDF" --out "<tmp>/cn.json" [--force]
python "<skill_dir>/scripts/sd_zip.py" --zip "<下载目录>/ScienceDirect_articles_*.zip" --target-dir "<workspace>/文献/<主题>" [--dry-run]
python "<skill_dir>/scripts/ris_meta.py" --ris "<下载目录>/ScienceDirect_citations_*.ris" --md "<workspace>/文献/导出题录与摘要.md"
```

## 3. 归集目录解析、状态与回滚

- **下载目录解析顺序**（`litadopt.py` 跨平台自动解析，禁止硬编码）：`--root` → Edge/Chrome 组策略 `DownloadDirectory` → Edge/Chrome/Chromium/Brave `Preferences` → Windows `User Shell Folders` / Linux XDG `user-dirs.dirs` → `~/Downloads`。
- **History 辅助佐证**：`litadopt.py` 只读合并本机 Edge/Chrome/Chromium/Brave（`Default` 与 `Profile *`）的 `History`；L2 直取、手工放入或独立沙箱浏览器文件不在其中会标 `manual_drop`（`selected=0`），核对属本轮后加 `--allow-unconfirmed`（独立目录另加 `--root` / `--no-history`）。
- **状态与安全**：台账在 `<workspace>/.litadopt/`（`operations.jsonl` 追加写，`lock` 原子锁，残留锁用 `--force-unlock`）；`litadopt.py` 公共参数必须写在子命令**之后**。
- **回滚与来源映射**：
  ```bash
  python "<skill_dir>/scripts/litadopt.py" adopt --plan <plan> --workspace "<workspace>" --target-dir "<workspace>/文献/<主题>" --source-map "<map.json>"
  python "<skill_dir>/scripts/litadopt.py" rollback --batch <batch-id> --workspace "<workspace>"
  ```
  - 退出码：`0` 成功 / `3` 部分成功或待确认 / `4` 校验失败 / `5` 锁或需确认 / `6` TOCTOU / `2` 参数错 / `1` 异常。

## 4. 派子代理简报与硬预算

主会话派子代理做检索/下载/归集时，指令必须同时写清 **动作序列（或目标 URL）+ 硬预算 + 停机条件 + 回报 JSON**：

| 预算项 | 上限 | 越界动作 |
|---|---|---|
| 单篇步数 / 耗时 | ≤ 6 步 / ≤ 90 秒 | 标 `failed` 并跳下一篇，绝不死磕 |
| 单动作重试 / 截图 / 快照 | 重试 ≤ 1 次 / 截图 ≤ 2 张 / 快照 ≤ 2 次 | 超限立即换方案或跳过 |
| 整批规模 | ≤ 10 条/批（批间 ≥ 30 秒） | 超量拆批 |

**禁止四条死法**：① 反复重试关页（报错先查标签列表）；② 反复截图分析同页；③ 死磕单篇订阅/校验失败；④ 去知网详情页找下载按钮（在结果页）。
**整队停机条件**：人机校验 / JS 校验页 / 403 / 429 / 跳登录页 / 机构名消失出现 `Get Access` → 标 `blocked` 交回主会话。
**主会话验收 6 条**：文件数一致、`litadopt.py verify` 退出 0、下载目录回基线、新增标签已清空、无 MD5 重复、命名来源为真刊名（非 `JCZG`/`BIGO` 知网内部表名）。
