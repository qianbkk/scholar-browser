# 外文文献平台 SOP（arXiv / PubMed / ScienceDirect / WoS / GS）

> 能走 L2 直取（`oa_fetch.py`）或全文直读（`read_fulltext.py`）就不开浏览器。通用浏览器映射与失败回退见 `browser-and-runtime.md`。

## 1. arXiv（OA 预印本【实】）

- **首选 L2**：有 arXiv ID 时直接 `read_fulltext.py read-doi --doi 10.48550/arXiv.<id>`（拿 HTML 分节正文）或 `oa_fetch.py fetch --url https://arxiv.org/pdf/<id>`，无需开浏览器。
- **浏览器要点**：首页无自由搜索框，须进 `/search/`（`input[name=query]` + `Search`）；结果页题名非链接，详情入口为 `arXiv:{id}` 锚点，`[pdf]` 链接 DOM 可读；摘要静态须截图；官方 API 限每 3 秒 1 次、单连接。引用时注意标注预印本，区别于期刊正式版。

## 2. PubMed / PMC（生物医学【实】）

- **首选 L2**：有 DOI 时 `read_fulltext.py read-doi` 会自动走 **Europe PMC JATS XML** 直拉免费全文；PubMed 题录与摘要由 `oa_fetch.py meta` 走 E-utilities XML 自动补齐。
- **浏览器要点**：首页 `input[name=term]` 无字段下拉，字段写进检索词（如 `"surrogate model"[ti]`，**无 `[DOI]` 字段**，用 `[aid]`/`[lid]`）。直连偶现 JS 校验页（此时 URL 已变 `/?term=...`），须 **URL + 截图双验**，遇校验停机或对境外公开站切代理；默认列表页无摘要，只有 PMC 条目有免费 PDF。

## 3. ScienceDirect / Elsevier（机构订阅核心通道【实】）

### 3.1 优先通道：官方 API 全文直读（校园网免浏览器【实】）
- 在 `~/.scholar-browser/config.json` 配置免费个人 `elsevier_api_key`（`dev.elsevier.com` 申请），**保持校园网直连（无代理）**，执行 `read_fulltext.py read-doi --doi <DOI> --source elsevier` 直接拉取学校已购期刊的结构化完整 XML 正文。

### 3.2 浏览器关键约束与单篇 PDF 落盘边界
- **代理致命**：必须走机构 IP 直连（含 CDN `sciencedirectassets.com` / `els-cdn.com`）；走代理会变成境外出口并触发校验页且失去 `<学校> Institutional Access` 标识。直连后仍显示 `Get Access` 时，导航到 `Access through your institution` 请用户走 CARSI/Shibboleth 登录。
- **页面特性**：首页为三框快速检索（`input[name=qs]` 有联想下拉，勿误点）；一框式**不支持多 DOI 拼 OR**；详情页偶现正文未绘制空白截图（`render_blank`），但 DOM 中题名/期刊/DOI/`View PDF` 齐全，**按 DOM 读、勿误判无权限**。
- **单篇 PDF 边界**：单篇点 `View PDF` 只会进浏览器内置阅读器（Edge 策略与 `always_open_pdf_externally` 均无法绕开系统「另存为」对话框，无头/CDP 同样被站点校验拦下）→ **不要反复试单篇自动下载**。需要 PDF 落盘时走下方批量 ZIP 或 `oa_fetch.py checklist` 交用户手动另存。

### 3.3 批量 ZIP 下载与 RIS 原文摘要导出
1. **批量 PDF ZIP（唯一自动落盘通道）**：结果页（`/search?qs=...`）**勾选 ≥2 篇**（单篇目标连带多勾 1 篇）→ 点 `Download N articles` → 服务端打包直落 `ScienceDirect_articles_*.zip`（3 篇≈8s、24 篇≈80s，服务器自动剔除无权限条目）→ 用 `scripts/sd_zip.py --zip <zip> --target-dir "<workspace>/文献/<主题>"` 魔数校验 + 去重落位。
   - **坑**：顶部「全选」只在「0 选中」时点一次有效，部分选中状态下无效 → 刷新回空状态再点，或逐行勾选；站点偶发 `Something went wrong`，最多重试 1 次，失败即转 API 直读或 `checklist`。官方日限额：结果页 100 篇/天、期号页 250 篇/天。
2. **RIS 原文摘要导出**：结果页勾选 → `Export` → `Export citation to RIS` → `scripts/ris_meta.py --ris <file.ris> --md <out.md>`（含完整出版商原文摘要 `AB`，题名在 `T1`）。

## 4. Web of Science 与 Google Scholar（非自动化下载站【实】）

- **Web of Science**：`webofscience.com` 跳 `webofscience.clarivate.cn/wos/`；未登录也能进检索页且不显示机构名（不能据此判有订阅）；存在必须交互关闭的 Cookie 横幅（勿代点）且输入不可脚本化。仅作只读核验，拿到 DOI 转 L2 或出版商。
- **Google Scholar**：直连常超时（记 `timeout`，公开站可试代理）；键盘 Enter 不提交须点 `btnG`；提交后 URL 不变须截图。**无官方 API，严禁翻页/批抓/爬 Cited by**——仅允许读一屏帮用户核题名，引文扩展改用 `oa_fetch.py cite`。

## 5. 表外平台（SpringerLink / Wiley / IEEE / Scopus 等）

不在保证范围。用户点名时按统一字段模板临时试（`entry / auth / search_box / results / detail / download / blockers`），未实测字段标「待实测」，绝不声称已验证；无批量 ZIP 通道的订阅单篇直接走 `oa_fetch.py checklist` + `litadopt.py` 归集。
