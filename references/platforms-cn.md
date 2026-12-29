# 中文文献平台 SOP（期刊官网 L1.5 / 知网 / 万方 / 维普）

> 优先级铁律：**有中文 DOI 先试 L1.5 期刊官网 → 再万方 → 最后知网**（官网与万方给真 PDF，知网期刊多给 KDH；只需 AI 精读中文内容时优先走知网 HTML 在线阅读）。通用浏览器映射见 `browser-and-runtime.md`。

## 1. 中文期刊官网 PDF（L1.5，优先于知网）

- **脚本**：`scripts/fetch_cn_journal.py --csv <清单.csv> --dest <目录> --out <结果.json> [--force]`（内置 5 本通用工程/力学刊，扩展刊放 `~/.scholar-browser/cn_journal_map.json`，格式 `{"10.xxxxx": "https://<官网>/cn/article/doi/{doi}"}`，支持 `{doi}` 与 `{tail}`）。
- **核心避坑【实】**：
  1. `<meta name="citation_pdf_url">` 常指向文章页自身 → 脚本同时解析 `href` 中的 `.pdf` 并优先 `/pdf/preview/`，逐个校验前 4 字节 `b"%PDF"` + 末 8 KB 含 `%%EOF`。
  2. `curl` 保持默认 UA、不加 `--compressed`（部分本地代理会拦截自定义 UA 报 502）；大文件给足超时（`--max-time 240`）。
  3. 官网 URL 规范化去 `:80` 与双斜杠；清单个别 DOI 截断可能返回 HTTP 200 但正文含 `Error 404`，必须核验解析到标题或 `.pdf` 链接。
  4. 官网遇滑块验证或 JS 挑战页（如 59 B `<script>` / HTTP 202 WAF）立即停机转人工，不硬闯；域名失效先核实期刊现官网。

## 2. 中国知网 CNKI（A 级【实】）

### 2.1 入口与登录判据
- 首页 `https://www.cnki.net/`；检索直达 `https://kns.cnki.net/kns8s/search?classid=WD0FTY92&korder=SU&kw=<URL编码题名>`；CARSI `fsso.cnki.net`。
- **权限判据**：右上角显示 `<机构名>` 且结果页下载链接 `title="下载"`（开代理通常仍有效，与 Elsevier 不同）；出现 `title="未登录"` 或跳 `login.cnki.net` 即停机交人工登录（页面「IP 登录」按钮脚本点击实测无效）。

### 2.2 最短操作路径（检索 / 下载）
1. **直达结果页**（免去输入提交抖动）：新开受控页访问上述检索直达 URL（完整题名一框式常唯一命中）。
2. **读结果页**：DOM 可读机构名、题名链接（`kcms2/article/abstract?v=...`）、作者/来源链接、被引/下载数、下载链接 `title`；结果数、字段下拉与详情页 h1/摘要需截图或 `evaluate_script`。**严禁读取 DOM 中 `input[name=CookieName]`**。
3. **进详情页**：**不要点结果页题名**（实测无反应），直接取题名 `href` 用 `navigate_page` / `goto` 跳转。
4. **下载（结果页直落，详情页无下载按钮）**：
   - 同篇若同时提供 PDF 与 CAJ，优先 PDF；只有一种就点一次，**切勿连点产生 `(1)~(N)` 重复扣额副本**；篇间留 4–6 秒。
   - **AGY 单次 JS 探针（详情页，【联·待实测】）**：`evaluate_script` 先查滑块（`#tcaptcha_transform_dy` 可见）或未登录（`[class*="notlogged"]`）→ 命中即停；否则一次读 `.brief h1`、摘要、关键词及 `#pdfDown`/`#cajDown`，确认登录且需下载时单次触发。
5. **文件格式与归集**：下载后缀常为 `.caj`，真实格式以魔数为准（期刊常为 `KDH 2.00` 或 `%PDF-1.6`，学位论文多为真 `CAJ`），尾挂 `<FileProperty>...</FileProperty>`。`litadopt.py` 会按魔数自动改后缀；KDH/CAJ 注明需 CAJViewer / 知网 E-Study。

### 2.3 ★ 在线阅读通道：HTML 全文直读（免下 KDH、AI 直接精读）
若用户只需查看内容/提炼要点/写综述（或下载只给 KDH）：
1. 打开结果页 `title="HTML阅读"` 链接或详情页 HTML 阅读入口（不扣下载配额）；
2. **先判完整性**：出现「试读」「登录查看全文」「未登录」或人机校验 → 标 `trial: true` / `blocked` 停手，不把试读当全文；
3. 用 AGY `evaluate_script` 或 `browsermcp: get text --max all` 抽取章节标题与正文，保存至 `<workspace>/文献/<主题>/正文快照/<NN>_<题名>.md`（标明来源 `CNKI HTML阅读`、`完整正文` 与日期）。

## 3. 万方数据（B 级【实】）

- **优势**：机构权限内下载直接产出**真 PDF**（`%PDF-1.4/1.6`），比知网 KDH 更易读。
- **最短路径**：
  1. 直达 `https://s.wanfangdata.com.cn/paper?q=<URL编码题名>&p=1`（结果页即带约 150 字截断摘要；搜索框 placeholder 首页半角逗号、结果页全角逗号，勿精确匹配）；
  2. 权限判据：按钮区有「下载」即可下，仅「原文传递」= 机构未购；按钮组（在线阅读 / 下载 / 全文快报 / 引用 / 收藏）不在普通 DOM 快照中，须局部截图确认位置或用 `evaluate_script` 定位；题名 `<span>` 点击不跳转；
  3. 遇滑块验证立即停机交人工；每篇只点一次，篇间留 3–5 秒。
- **★ 关键坑（必守）**：
  1. **中转页会复活重下并重复扣费**：每次点「下载」会弹出 `oss.wanfangdata.com.cn` 中转页，切回该页会重跑 JS 再次下载并扣 3.0 额度（URL `transaction` 参数可查 `turnover` 扣费）。**必须点完下载 3–5 秒后立刻导航到空白页（`about:blank`）再关掉，绝不要攒到最后统一切过去关**。
  2. **追踪尾与判重**：万方 PDF 在 `%%EOF` 后追加带时间戳的 `wftrace` 明文尾 → `pypdf` 会误报且每次 MD5 不同，须用 `read_fulltext.py`（PyMuPDF）核验并结合题名+页数判重。

## 4. 维普 CQVIP（不可自动化【实】）

- 入口 `www.cqvip.com` / `qikan.cqvip.com`（机构名仅在 `qikan` 显示）。
- **结论**：两域 DOM/点击交互均持续超时，仅可只读加载截图。遇到维普不要耗费步数，直接转知网/万方替代，或请用户在自己浏览器手动检索后由 AI 只读整理。
