# 发现、检索语法、全文直读与摘要回填

> 何时读：找文献、构造检索式、判断 L2 失败码、用 `read_fulltext.py` 直读正文，或拿不到全文要回填摘要（L1.6）。

## 1. L1 宽泛发现与检索语法

### 1.1 渠道优先级与构造要点

| 序 | 渠道 | 用法与特点 |
|---|---|---|
| 1 | **OpenAlex**（`oa_fetch.py search` 默认） | 覆盖最广；免 Key 按 IP 共享日额度，429 自动降级 Crossref → Europe PMC；稳用配 `SCHOLAR_OPENALEX_KEY` |
| 2 | **Europe PMC**（`--source epmc`） | 免费免 Key，自带 `pmcid` 与 OA 标记，适合与 `read_fulltext.py` 串联拿全文 XML |
| 3 | **Crossref**（`--source crossref`） | DOI 权威元数据核验，防 AI 幻觉题名/年份 |
| 4 | **引文滚雪球**（`oa_fetch.py cite`） | 从 3–5 篇种子 DOI 查 `cited_by`（最新进展）与 `references`（奠基工作），替代 Google Scholar |
| 5 | **中文站内检索** | 开放 API 对中文期刊覆盖弱，中文文献走知网/万方站内检索（`platforms-cn.md`） |

**检索避坑**：
- 优先 `--sort dual`（高被引 + 最新发表双路合并去重），兼顾经典与前沿；
- 词义泛化（如 `coupling`）时加 `--field title_abstract`；长词组拆成「方法词」+「场景词」分别搜再取交集；
- 确认版本差异：preprint / accepted manuscript / 正式版（VoR）须在交付中标明。

### 1.2 八平台检索语法与精确直达速查

> 硬规则：有 DOI/PMID/arXiv ID 直接直达，不翻检索页；标【未】字段不得进确定性 SOP。

| 平台 | 常用字段与运算符 | 精确直达 / 注意 |
|---|---|---|
| **CNKI** | `SU`主题 `TKA`篇关摘 `TI`题名 `KY`关键词 `AB`摘要 `AU`作者 `AF`机构 `JN`/`LY`刊名 `YE`年 `FU`基金；`=`精确 `%`模糊 `%=`相关；`AND/OR/NOT` 前后空格 | 完整题名一框式检索通常唯一命中；国内版 `DOI=`【未】 |
| **万方** | `AND OR NOT`、`""` 精确、`()`、优先级 `()>NOT>AND>OR` | `https://s.wanfangdata.com.cn/paper?q=<词>&p=1`；字段标识符【未】 |
| **维普** | 大写标识符：`U`任意 `M`题名关键词 `T`题名 `K`关键词 `A`作者 `J`刊名 `SU`主题 | 不可自动化，仅人工或只读截图 |
| **PubMed / PMC** | `[ti]` `[tiab]` `[au]` `[ta]` `[mh]` `[dp]` `[pmid]` `[aid]` `[lid]` | **无 `[DOI]` 字段**，DOI 走 `[aid]`/`[lid]`；直达 `/<PMID>/` 与 `pmc.ncbi.nlm.nih.gov/articles/PMC<id>/` |
| **arXiv** | `ti:` `au:` `abs:` `cat:` `id:` `all:`；`AND/OR/ANDNOT`；`*` 不能在首位 | `/abs/{id}`、`/html/{id}`、`/pdf/{id}` |
| **ScienceDirect** | 表单字段 terms/title/author/years/DOI；布尔**全大写**，`NOT>AND>OR` | 不支持一框多 DOI 拼 OR；直达 `/search?qs=<词>` |
| **Web of Science** | `TS` `TI` `AB` `AU` `DO` `SO` `PY` `UT`（`TI=(...)` 属 Query Builder） | 不可自动化，仅作只读核验 |
| **Google Scholar** | `"短语"` `OR` `-排除` `intitle:` `author:` `site:` `filetype:` | 无官方 API，**禁自动化翻页/批抓**，只作人工或读一屏 |

## 2. L2 魔数闸门与 `reason` 分流表

`oa_fetch.py` 严格按「2xx 状态 → Content-Type → 前 5 字节 `%PDF-` → Content-Length 一致 → 末 8 KB 含 `%%EOF` 且 ≥5 KB」校验，全部通过才原子落盘，失败删除 `.part` 不留垃圾。

**读对字段**：单候选失败时顶层 `reason` 即真因；多候选全失败时顶层为 `no_candidate_passed`，分流须读 `reasons[]` / `attempts[].reason`：

| `reason` | 含义 | 下一步动作 |
|---|---|---|
| `ok` | 通过闸门 | 完成，记录 `via` |
| `html_landing` / `not_found_404` / `server_error_*` / `not_pdf` / `not_pdf_octet` / `not_pdf_magic` / `json_error_body` | 返回非 PDF 或失效链接 | 换下一个候选；耗尽 → L3 |
| `cloudflare_challenge` / `login_wall` / `need_auth` / `paywall_landing` | 需真实浏览器或机构权限 | 转 L3（无权限则转正规渠道） |
| `captcha` / `forbidden_403` | 人机校验或明确拒绝 | **硬停不重试**；403 不等于无 OA，可换候选或交 L3 |
| `rate_limited_429` | 限流 | 退避重试 1 次；仍 429 则停或转 L3 |
| `too_large` / `too_small_*` / `partial_suffix` / `truncated_no_eof` / `size_mismatch` / `missing` | 文件不完整 | 重下 1 次；仍坏换源 |
| `network_error:*` | 网络或证书错误 | 境外公开站试 `--auto-proxy`；`SSLCertVerificationError` 提示用户处理，不关校验 |
| `no_candidate` / `no_candidate_passed` | 无候选 / 候选全败 | `no_candidate` 直接 L3；`no_candidate_passed` 回读 `reasons[]` 分流 |

## 3. 全文直读通道（AI 查看/精读，免强求 PDF）

当用户目标是**阅读理解、提取方法/数据或写综述**时，优先走 `scripts/read_fulltext.py`（比下载再解析 PDF 更干净、更快，且避开订阅单篇 PDF 阅读器卡点）：

1. **`read-doi` 在线结构化正文**（按序自动路由）：
   - **arXiv HTML**（`arxiv.org/html/{id}`）：LaTeXML 清晰分节正文【实】；
   - **Europe PMC JATS XML**（`ebi.ac.uk/europepmc/webservices/rest/{PMCID}/fullTextXML`）：免费免 Key，实测可直拉被站点 403 拦下 PDF 的 OA 文献完整正文【实】；
   - **Elsevier ScienceDirect Article Retrieval API**（`api.elsevier.com/content/article/doi/{DOI}?view=FULL`）：需在 `~/.scholar-browser/config.json` 配免费个人 `elsevier_api_key`（`dev.elsevier.com` 申请）并保持**校园网直连**，实测可直拉学校已购非 OA 订阅刊完整 XML 正文【实】；若仅返回摘要，脚本诚实标 `complete_article: false`（`abstract_only_no_entitlement`），此时排查是否开了代理或学校未订该刊。
2. **`read-pdf` 本地 PDF 提取**：利用可选依赖 `pymupdf` 读目录与按页正文，自动检出扫描件与 KDH/CAJ。
3. **中文知网精读**：知网下载常给 KDH 不可读，优先走 `platforms-cn.md` §2 的 **HTML 在线阅读**通道。

## 4. L1.6 摘要回填（拿不到全文的兜底底线）

铁律：**取不到摘要多为入口问题而非权限问题；每条摘要必须标来源，DOI/卷期从已核验清单取，绝不编造。**

| 序 | 通道 | 适用与实测要点 |
|---|---|---|
| 1 | **出版商/期刊落地页**（带渲染） | 英文首选（Elsevier/Springer/SSRN）；SD 直接 curl 会 403，改用 AGY 浏览器后端读文本；DOI 可先正则抽 PII（`pii/([A-Z0-9]{10,})`）直达 `/science/article/abs/pii/{PII}` |
| 2 | **出版商 RIS 导出** → `ris_meta.py` | ScienceDirect 批量导出含完整出版商原文摘要（`AB` 字段，题名在 `T1`） |
| 3 | **中文四入口** | ① 期刊官网文章页；② `link.cnki.net/doi/<DOI>`；③ 知网学位 `cdmd.cnki.com.cn/Article/CDMD-<校代码>-<id>.htm`；④ 百度学术/高校维普镜像（万方滑块或 `mall.cnki.net` 403 时换此路；正文搜 `摘\s*要[:：]` 比查 `#abstract` 稳；JS 空壳可用搜索引擎多组词切片拼回） |
| 4 | **开放图谱**（`oa_fetch.py meta`） | Crossref JATS → OpenAlex 倒排索引 → Semantic Scholar（无 key 易 429，退避 1 次即过）→ PubMed XML |

**交付单条模板**：`序号 · 题名` + `来源 年, 卷(期):页 | DOI` + `可打开链接` + **主要内容**（压缩为“做了什么 + 方法 + 关键数字 + 对本课题何用”2–4 句）+ `摘要来源` + 不可得原因与替代路径。
