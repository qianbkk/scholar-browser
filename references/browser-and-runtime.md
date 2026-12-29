# 浏览器后端适配、工具边界与运行期管理

> 何时读：需要进入 L3 浏览器协作（后端选型、AGY 专项用法、DOM/截图策略、失败回退、标签基线清场、网络出口与代理配置）。

## 1. 自动选型优先级与七动作映射

进入 L3 前检查当前会话实际可用的工具列表，按优先级选第一个可用后端（不硬编码单一客户端）：

| 优先级 | 后端 | 登录态与指纹 | 适用场景与核验状态 |
|---|---|---|---|
| **1（首选）** | AGY/通用 **`browsermcp`**（`browser` 工具）<br>WorkBuddy **`mcp__browser__*`**（`type=extension`） | **直接复用用户真实 Chrome / Edge 会话与指纹** | 知网 / 万方 / SD / CARSI / WebVPN 全场景（WorkBuddy【实】；`browsermcp`【模】，首次按 §1.1 冒烟） |
| **2** | AGY/通用 **`chrome-devtools` MCP** | 持久化 Chrome Profile（或 `--browser-url` 挂载日常 Chrome） | 校园网 IP 直连开箱可用；Cookie 站登一次持久化【模】 |
| **3** | AGY 内置 **`browser` 子代理** / **Playwright MCP** | 隔离实例（无预存 Cookie，用户可在可见窗格临时登录） | 零 MCP 兜底、OA 交互页、L1.6 渲染取摘要【模】 |
| **4（降级）** | 无可用后端 | — | 按 `SKILL.md` §7 输出 `degraded_to_l1_6: true`（`no_browser`）+ `checklist` |

### 七个语义动作跨后端对照表（平台 SOP 统一按此映射）

| # | 语义动作 | AGY：`browsermcp` | AGY/通用：`chrome-devtools` | AGY：内置 `browser` 子代理 | WorkBuddy：`mcp__browser__*`【实】 | Playwright MCP |
|---|---|---|---|---|---|---|
| 1 | 检连通/登录态 | `tab list` | `list_pages` | `invoke_subagent(TypeName="browser", Model="flash")` | `browsers_list` / `browser_info`（`type=extension`） | 启动即独立实例 |
| 2 | 取已有标签 | `tab list` → `tab_session.py` | `list_pages` → `tab_session.py` | 无用户已有标签 | `user_open_tabs` → `tab_session.py` | 无 |
| 3 | 新建/切/关标签 | `tab new` / `tab select` / `tab close` | `new_page` / `select_page` / `close_page` | 指令中要求串行处理 | `tabs_new` / `tab_focus` / `tabs_close` | `browser_tabs` |
| 4 | 读结构/文本 | `snapshot -i` / `find` / `get text --max all` / `eval` | `take_snapshot` / `evaluate_script` | 要求核对题名/机构名/权限 | `dom_cua_get_visible_dom` | `browser_snapshot` |
| 5 | 点击/输入/滚动 | `click` / `fill` / `type` / `press` / `scroll` | `click` / `fill` / `hover` / `press_key` | 按 SOP 交互，遇校验即停 | `cua_execute` / `cua_click` / `dom_cua_*` | `browser_click` / `browser_type` |
| 6 | 截图双验 | `screenshot` | `take_screenshot` | 以宿主事实与截图核验 | `tab_screenshot` | `browser_take_screenshot` |
| 7 | 导航/取 URL | `goto` / `reload` / `get url` / `get title` / `wait` | `navigate_page` / `wait_for` / `list_pages` | 汇报最终页 URL 与状态 | `tab_goto` / `tab_reload` / `tab_url` / `tab_title` | `browser_navigate` |

### 1.1 首次启用新后端的四条冒烟（用 `https://example.com`）

① 能列/开页并明确会话态（复用登录态 / 独立 Profile / 隔离）；② 能读出 `Example Domain` 与链接 `href`；③ 能截图双验（或标「未截图核验」）；④ 能只关新建页且不动用户原有页、`tab_session.py` 可解析其标签输出。任一不通过则降级。

## 2. AGY 各后端专项要点与单次 JS 探针

- **`browsermcp`（首选）**：`commands` 可一次传多行步骤（遇错即停）；导航后旧 ref 失效须重跑 `snapshot -i`；关页前先 `tab select <id>` 再 `tab close`；下载落用户 Chrome 目录，`litadopt.py` 已支持 Edge/Chrome/Chromium/Brave 多浏览器 `History`。
- **`chrome-devtools` MCP**：
  - 两种启动方式（`mcp_config.json`）：① 默认独立持久化 Profile + **`--chromeArg=--no-proxy-server`**（保障校园网 IP 直连，开箱即用）；② 日常 Chrome 开远程调试后加 **`--browser-url=http://localhost:<端口>`** 挂载已有 CARSI/知网会话。
  - 已知详情页 URL 直接 `navigate_page(pageId=..., type="url", url=...)`，**不要点结果页题名新开标签**（每篇省 3 次调用）；`close_page` 不能关最后一页，剩单页时导航到 `about:blank`。独立 Profile 的下载如不在系统默认 History 里，核对后加 `--allow-unconfirmed`（目录不同另加 `--root`）。
- **AGY 内置 `browser` 子代理**：派发时写清预算与停机条件；需用户登录或过校验时子代理暂停 → 请用户在浏览器窗格完成 → 用 `send_message` 恢复同一子代理会话。其下载落在沙箱目录，归集用 `litadopt.py --root "<目录>" --no-history --allow-unconfirmed` 或直接 `oa_fetch.py check`。
- **单次 JS 探针模式（`evaluate_script` / `eval`）**：将同页检查收束为 1 次调用——① 优先检测人机校验/未登录标记，命中即停；② 一次性返回题名/摘要/机构名/权限与链接 `href`（**严禁读取 Cookie/localStorage/凭据 input**）；③ 确认有权限再单次触发下载。

## 3. DOM 与截图策略及失败回退

**两条腿走路**：先读 DOM/快照找结构化链接与 `href`，再截图补静态文本（结果数与静态摘要常不在 DOM 中；注意过滤用户翻译插件注入的链接）。

| 现象 | 判定与处置 |
|---|---|
| **DOM 空/超时，截图正常** | SPA 型（知网/万方/维普）：DOM 只找控件，题录看截图；若 DOM 与坐标点击均持续超时（如维普）→ 判不可脚本化，转只读截图或人工 |
| **截图空白，DOM 完整** | `render_blank`（SD 详情页、WoS 实测）：按 DOM 读，**不反复截图重试**，不据此判无权限 |
| **输入未写入** | 提交前必读回 `input.value` 或截图确认；为空绝不按 Enter；仍失败用直达结果页 URL 回退（构造 URL 标 `未验证`） |
| **SPA 提交后 URL 不变** | 知网与 Google Scholar 提交后地址栏不变，以 DOM/截图判成功；PubMed 等跳转页须 **URL + 截图双验**（校验页 URL 也会变） |
| **建页/关页报超时** | 多为假失败：先查当前标签列表复核，已建则复用、已关则不重试；同一操作最多重试 1 次 |
| **DOM 节点过期 / 扩展断开** | `stale` 重拍快照；扩展断开时请用户在浏览器点一次扩展图标恢复，**不要重启浏览器**或回退易被拦截的内置 Electron 浏览器 |
| **点了下载暂无文件** | 勿 8 秒就判失败（知网实测可慢至 60 秒）；≤30 秒无中间态重截页面，90 秒仍无文件记「需人工」 |

## 4. 标签基线清场与网络出口配置

### 4.1 标签页会话基线（共享用户浏览器必做）

万方等站点弹出的下载中转页（`oss.wanfangdata.com.cn`）驻留后一旦切回会重跑 JS 重复下载并扣额度，必须收尾清场。`<tmp>` 取当前 Agent scratch 目录或 `<workspace>/.scholar-browser/tmp`（`tab_session.py` 自动兼容 JSON 与 `list_pages` / `tab list` 文本行，大段输出用 `--tabs -`）：

```bash
S="<skill_dir>/scripts/tab_session.py"
D="<tmp>/browser-session"
python "$S" snapshot --tabs '<操作前标签列表>' --out "$D/baseline.json"
python "$S" snapshot --tabs '<操作后标签列表>' --out "$D/current.json"
python "$S" plan --baseline "$D/baseline.json" --current "$D/current.json" \
    --own-ids "5,7" --own-pattern "oss\.wanfangdata|kns\.cnki\.net" \
    --keep-pattern "webvpn|登录|login" --json-out "$D/close-plan.json"
```

- 默认 `safe` 模式：基线内与 `keep-pattern` 保留；仅对 `CLOSE` 项**串行、间隔 300ms、最多重试 1 次**关闭；`ASK` 项不关并写入汇报。隔离会话后端（AGY 内置 `browser` / 独立 Playwright）无用户原有页，可省基线比对但仍须关中转页。

### 4.2 代理、邮箱与个人配置（升级不丢）

配置优先级：`<workspace>/.scholar-browser/` > `~/.scholar-browser/` > 内置模板（用 `oa_fetch.py config` 查实际生效源与脱敏状态）：

| 配置项 | 用途与注意 |
|---|---|
| `config.json` (`email` / `SCHOLAR_EMAIL`) | Unpaywall 必需真实邮箱（10 万次/天，1 个即够），Crossref/OpenAlex 礼貌池；非登录凭据 |
| `config.json` (`elsevier_api_key` / `ELSEVIER_API_KEY`) | `dev.elsevier.com` 免费个人 Key + 校园网直连 → `read_fulltext.py` 直拉已购 Elsevier 全文 XML（校外另需 VPN 或 `elsevier_inst_token`） |
| **网络出口分区** | 脚本默认直连；公开境外站（GS/PubMed/OpenAlex）不通时加 `--auto-proxy` 或 `--proxy http://127.0.0.1:<端口>`；**机构订阅库（Elsevier/Springer/Wiley/知网/万方）必须直连**。Windows HTTP 代理用户可将订阅库及其 CDN（`*.sciencedirect.com`, `*.sciencedirectassets.com`, `*.elsevier.com`, `els-cdn.com`, `doi.org`, `*.springer.com`, `*.wiley.com`, `*.cnki.net`, `*.wanfangdata.com.cn`）加入系统代理例外 `ProxyOverride`（TUN 模式无效，需直连分流或关代理） |
| **校园网校外入口（WebVPN / CARSI）** | 校内直连即可，校外由用户自行登录门户后贴入对应库链接（不同库 hash 独立）；Skill 不保存机构域名与 hash |
