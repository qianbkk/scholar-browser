#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全文直读器：面向 AI 精读的结构化正文获取（免强求下载 PDF）。

两条路径：
  1. read-doi ：按 DOI 走合规结构化全文接口（arXiv HTML -> Europe PMC JATS XML
                -> Elsevier ScienceDirect Article Retrieval API），校园网 IP + 免费
                Elsevier API Key 可直接拉取学校已购期刊全文 XML，绕开单篇 PDF 阅读器限制。
  2. read-pdf ：读取本地已下载 PDF 的目录与按页正文（可选依赖 PyMuPDF；缺失时优雅提示），
                自动识别 KDH/CAJ 私有格式与扫描件（无文本层）。

核心原则：
  - 仅用 Python 标准库完成全部网络与 XML/HTML 解析（PyMuPDF 仅 read-pdf 懒加载）。
  - 严格诚实：区分完整全文（complete_article=true）与仅摘要（abstract_only），不伪造全文。
  - 默认直连（不读系统代理），保障校园网机构 IP 授权有效；公开源可按需加 --proxy / --auto-proxy。

退出码：0 拿到完整正文 / 3 仅摘要或无全文源 / 4 文件魔数校验失败 / 2 参数或可选依赖缺失
"""

import argparse
import html as html_lib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

import _net

PDF_MAGIC = b"%PDF-"
DEFAULT_UA = "scholar-browser/3.9 (academic fulltext reader)"
UA_TMPL = "scholar-browser/3.9 (academic fulltext reader; contact: {email})"

set_proxy = _net.set_proxy
norm_doi = _net.norm_doi
resolve_setting = _net.resolve_setting
_jout = _net.jout
_open = _net.open_url


def _ua(email):
    return UA_TMPL.format(email=email) if email else DEFAULT_UA


def _fetch_text(url, headers=None, timeout=30, max_bytes=8 * 1024 * 1024):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with _open(req, timeout) as r:
            ctype = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            raw = r.read(max_bytes)
            return raw.decode("utf-8", "replace"), r.status, ctype, r.geturl(), None
    except urllib.error.HTTPError as e:
        try:
            body = e.read(4096).decode("utf-8", "replace")
        except Exception:
            body = ""
        return body, e.code, (e.headers.get("Content-Type") or "").lower(), url, "http_%d" % e.code
    except Exception as e:
        return "", None, "", url, "network_error:%s" % type(e).__name__


def _clean_ws(s):
    return re.sub(r"[ \t\r\n]+", " ", s or "").strip()


def _local_tag(tag):
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""


def _elem_text(el):
    return _clean_ws("".join(el.itertext()))


# ---------- 1) arXiv HTML 解析 ----------

class _ArxivHTMLParser(HTMLParser):
    """提取 arXiv HTML（LaTeXML）正文中的标题、摘要与分节段落。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_article = False
        self.article_depth = 0
        self.skip_depth = 0
        self.cur_tag = None
        self.buf = []
        self.title = ""
        self.blocks = []  # [(kind, text)]

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        cls = dict(attrs).get("class", "") or ""
        if t == "article":
            self.in_article = True
            self.article_depth += 1
            return
        if not self.in_article:
            return
        if t in ("script", "style", "nav", "footer", "figure", "table", "math"):
            self.skip_depth += 1
            return
        if "ltx_bibliography" in cls or "ltx_page_footer" in cls:
            self.skip_depth += 1
            return
        if self.skip_depth > 0:
            return
        if t in ("h1", "h2", "h3", "h4", "p"):
            self.cur_tag = t
            self.buf = []

    def handle_endtag(self, tag):
        t = tag.lower()
        if t == "article" and self.in_article:
            self.article_depth -= 1
            if self.article_depth <= 0:
                self.in_article = False
            return
        if not self.in_article:
            return
        if self.skip_depth > 0:
            if t in ("script", "style", "nav", "footer", "figure", "table", "math", "section"):
                self.skip_depth = max(0, self.skip_depth - 1)
            return
        if self.cur_tag == t:
            txt = _clean_ws(html_lib.unescape("".join(self.buf)))
            if txt:
                if t == "h1" and not self.title:
                    self.title = txt
                elif t in ("h1", "h2", "h3", "h4"):
                    self.blocks.append(("heading", txt))
                elif len(txt) >= 20:
                    self.blocks.append(("para", txt))
            self.cur_tag = None
            self.buf = []

    def handle_data(self, data):
        if self.in_article and self.skip_depth == 0 and self.cur_tag:
            self.buf.append(data)


def parse_arxiv_html(html_text):
    p = _ArxivHTMLParser()
    p.feed(html_text or "")
    sections = []
    cur_head = "Body"
    cur_paras = []
    for kind, txt in p.blocks:
        if kind == "heading":
            if cur_paras:
                sections.append({"heading": cur_head, "text": "\n\n".join(cur_paras)})
                cur_paras = []
            cur_head = txt
        else:
            cur_paras.append(txt)
    if cur_paras:
        sections.append({"heading": cur_head, "text": "\n\n".join(cur_paras)})
    total_chars = sum(len(s["text"]) for s in sections)
    return {
        "title": p.title,
        "abstract": "",
        "sections": sections,
        "complete_article": total_chars >= 1500 and len(sections) >= 2,
    }


# ---------- 2) Europe PMC JATS XML 解析 ----------

def parse_jats_xml(xml_text):
    root = ET.fromstring(xml_text)
    title = ""
    abstract_parts = []
    sections = []

    for el in root.iter():
        lt = _local_tag(el.tag)
        if lt == "article-title" and not title:
            title = _elem_text(el)
        elif lt == "abstract" and not abstract_parts:
            for p in el.iter():
                if _local_tag(p.tag) == "p":
                    t = _elem_text(p)
                    if t:
                        abstract_parts.append(t)

    body = None
    for el in root.iter():
        if _local_tag(el.tag) == "body":
            body = el
            break

    if body is not None:
        for child in list(body):
            lt = _local_tag(child.tag)
            if lt == "sec":
                head = ""
                paras = []
                for sub in child.iter():
                    slt = _local_tag(sub.tag)
                    if slt == "title" and not head:
                        head = _elem_text(sub)
                    elif slt == "p":
                        t = _elem_text(sub)
                        if t:
                            paras.append(t)
                if paras:
                    sections.append({"heading": head or "Section", "text": "\n\n".join(paras)})
            elif lt == "p":
                t = _elem_text(child)
                if t:
                    sections.append({"heading": "Body", "text": t})

    total_chars = sum(len(s["text"]) for s in sections)
    return {
        "title": title,
        "abstract": "\n\n".join(abstract_parts),
        "sections": sections,
        "complete_article": total_chars >= 1000 and len(sections) >= 1,
    }


# ---------- 3) Elsevier ScienceDirect Article Retrieval XML 解析 ----------

def parse_elsevier_xml(xml_text):
    root = ET.fromstring(xml_text)
    title = ""
    abstract_parts = []
    sections = []

    for el in root.iter():
        lt = _local_tag(el.tag)
        if lt == "title" and not title:
            # 优先 coredata dc:title
            t = _elem_text(el)
            if t:
                title = t
        elif lt == "description" and not abstract_parts:
            t = _elem_text(el)
            if t:
                abstract_parts.append(t)

    # 提取结构化正文章节（ce:sections / ce:section）
    sec_containers = [el for el in root.iter() if _local_tag(el.tag) == "sections"]
    seen_sec = set()
    for cont in sec_containers:
        for sec in list(cont):
            if _local_tag(sec.tag) != "section":
                continue
            head = ""
            paras = []
            for sub in sec.iter():
                slt = _local_tag(sub.tag)
                if slt == "section-title" and not head:
                    head = _elem_text(sub)
                elif slt in ("para", "simple-para"):
                    t = _elem_text(sub)
                    if t:
                        paras.append(t)
            if paras:
                key = (head, paras[0][:80])
                if key not in seen_sec:
                    seen_sec.add(key)
                    sections.append({"heading": head or "Section", "text": "\n\n".join(paras)})

    # 兜底：部分 Elsevier 文章使用 rawtext
    if not sections:
        for el in root.iter():
            if _local_tag(el.tag) == "rawtext":
                t = _elem_text(el)
                if len(t) >= 1000:
                    sections.append({"heading": "Full Text", "text": t})
                    break

    total_chars = sum(len(s["text"]) for s in sections)
    return {
        "title": title,
        "abstract": "\n\n".join(abstract_parts),
        "sections": sections,
        "complete_article": total_chars >= 1000 and len(sections) >= 1,
    }


def render_markdown(doc, doi="", source="", max_chars=60000):
    lines = ["# %s" % (doc.get("title") or "(题名缺失)"), ""]
    meta = []
    if doi:
        meta.append("- DOI：`%s`" % doi)
    if source:
        meta.append("- 正文来源：`%s`" % source)
    meta.append("- 完整正文：`%s`" % ("true" if doc.get("complete_article") else "false"))
    lines.extend(meta)
    if doc.get("sections"):
        lines.append("- 章节数：%d（%s）" % (
            len(doc["sections"]),
            " / ".join((s["heading"] or "Section")[:40] for s in doc["sections"][:12]),
        ))
    lines.append("")
    if doc.get("abstract"):
        lines.extend(["## Abstract", "", doc["abstract"], ""])
    for sec in doc.get("sections") or []:
        lines.extend(["## %s" % (sec["heading"] or "Section"), "", sec["text"], ""])
    full = "\n".join(lines).strip() + "\n"
    truncated = len(full) > max_chars
    if truncated:
        full = full[:max_chars].rstrip() + "\n\n...[已按 max_chars=%d 截断]...\n" % max_chars
    return full, truncated


# ---------- 在线通道执行 ----------

def _try_arxiv_html(doi, arxiv_id, email):
    aid = arxiv_id
    if not aid:
        m = re.match(r"^10\.48550/arxiv\.(.+)$", doi, flags=re.I)
        if m:
            aid = m.group(1)
    if not aid:
        return None, {"source": "arxiv_html", "ok": False, "reason": "not_arxiv"}
    url = "https://arxiv.org/html/%s" % urllib.parse.quote(aid, safe="/.")
    text, status, ctype, final_url, err = _fetch_text(
        url, {"User-Agent": _ua(email), "Accept": "text/html,*/*"}, timeout=30
    )
    if err or status != 200 or "html" not in ctype:
        return None, {"source": "arxiv_html", "ok": False, "status": status, "reason": err or "not_html", "url": url}
    doc = parse_arxiv_html(text)
    if not doc["complete_article"]:
        return None, {"source": "arxiv_html", "ok": False, "status": status, "reason": "incomplete_html", "url": final_url}
    return doc, {"source": "arxiv_html", "ok": True, "status": status, "url": final_url}


def _try_epmc_xml(doi, email):
    q = urllib.parse.urlencode({
        "query": 'DOI:"%s"' % doi,
        "format": "json",
        "resultType": "core",
        "pageSize": 3,
    })
    surl = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + q
    raw, status, _, _, err = _fetch_text(surl, {"User-Agent": _ua(email), "Accept": "application/json"}, timeout=25)
    if err or status != 200:
        return None, {"source": "europepmc_xml", "ok": False, "status": status, "reason": err or "search_failed"}
    try:
        data = json.loads(raw)
        rows = (data.get("resultList") or {}).get("result") or []
    except Exception:
        return None, {"source": "europepmc_xml", "ok": False, "reason": "invalid_json"}
    pmcid = None
    for row in rows:
        if row.get("pmcid"):
            pmcid = row["pmcid"]
            break
    if not pmcid:
        return None, {"source": "europepmc_xml", "ok": False, "reason": "no_pmcid"}
    xurl = "https://www.ebi.ac.uk/europepmc/webservices/rest/%s/fullTextXML" % urllib.parse.quote(pmcid, safe="")
    xml_text, xstatus, _, final_url, xerr = _fetch_text(
        xurl, {"User-Agent": _ua(email), "Accept": "application/xml,text/xml"}, timeout=35
    )
    if xerr or xstatus != 200 or "<" not in xml_text[:200]:
        return None, {"source": "europepmc_xml", "ok": False, "status": xstatus, "pmcid": pmcid, "reason": xerr or "no_xml"}
    try:
        doc = parse_jats_xml(xml_text)
    except ET.ParseError:
        return None, {"source": "europepmc_xml", "ok": False, "pmcid": pmcid, "reason": "xml_parse_error"}
    if not doc["complete_article"]:
        return None, {"source": "europepmc_xml", "ok": False, "pmcid": pmcid, "reason": "abstract_only"}
    return doc, {"source": "europepmc_xml", "ok": True, "pmcid": pmcid, "url": final_url}


def _try_elsevier_api(doi, email, api_key, inst_token):
    if not api_key:
        return None, {
            "source": "elsevier_api",
            "ok": False,
            "reason": "skipped_no_api_key",
            "hint": "配置 ELSEVIER_API_KEY（dev.elsevier.com 免费申请）+ 校园网直连可拉取已购 Elsevier 全文 XML",
        }
    url = "https://api.elsevier.com/content/article/doi/%s?view=FULL" % urllib.parse.quote(doi, safe="/")
    headers = {
        "User-Agent": _ua(email),
        "Accept": "application/xml",
        "X-ELS-APIKey": api_key,
    }
    if inst_token:
        headers["X-ELS-Insttoken"] = inst_token
    xml_text, status, _, final_url, err = _fetch_text(url, headers=headers, timeout=35)
    if err or status != 200:
        return None, {"source": "elsevier_api", "ok": False, "status": status, "reason": err or "api_error"}
    try:
        doc = parse_elsevier_xml(xml_text)
    except ET.ParseError:
        return None, {"source": "elsevier_api", "ok": False, "status": status, "reason": "xml_parse_error"}
    if not doc["complete_article"]:
        return doc, {
            "source": "elsevier_api",
            "ok": False,
            "status": status,
            "reason": "abstract_only_no_entitlement",
            "hint": "Elsevier 仅返回摘要：请确认本机处于校园网直连出口（无代理），且学校已订阅该刊",
        }
    return doc, {"source": "elsevier_api", "ok": True, "status": status, "url": final_url}


def cmd_read_doi(a):
    doi = norm_doi(a.doi)
    email, _ = resolve_setting(a.email, "SCHOLAR_EMAIL", "email")
    els_key, _ = resolve_setting(a.elsevier_key, "ELSEVIER_API_KEY", "elsevier_api_key")
    els_inst, _ = resolve_setting(a.elsevier_insttoken, "ELSEVIER_INST_TOKEN", "elsevier_inst_token")

    order = ["arxiv", "epmc", "elsevier"] if a.source == "auto" else [a.source]
    attempts = []
    chosen_doc = None
    chosen_src = ""
    fallback_abs = None

    for src in order:
        if src == "arxiv":
            doc, att = _try_arxiv_html(doi, a.arxiv_id, email)
        elif src == "epmc":
            doc, att = _try_epmc_xml(doi, email)
        elif src == "elsevier":
            doc, att = _try_elsevier_api(doi, email, els_key, els_inst)
        else:
            continue
        attempts.append(att)
        if att.get("ok") and doc:
            chosen_doc = doc
            chosen_src = att["source"]
            break
        if doc and doc.get("abstract") and fallback_abs is None:
            fallback_abs = (doc, att["source"])

    if chosen_doc:
        md, trunc = render_markdown(chosen_doc, doi=doi, source=chosen_src, max_chars=a.max_chars)
        if a.out:
            os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
            with open(a.out, "w", encoding="utf-8") as f:
                f.write(md)
        out = {
            "ok": True,
            "doi": doi,
            "source": chosen_src,
            "complete_article": True,
            "title": chosen_doc.get("title", ""),
            "sections": [s["heading"] for s in chosen_doc.get("sections") or []],
            "chars": len(md),
            "truncated": trunc,
            "out": a.out or None,
            "attempts": attempts,
        }
        if not a.out:
            out["markdown"] = md
        return _jout(out, 0)

    out = {
        "ok": False,
        "doi": doi,
        "complete_article": False,
        "reason": "no_fulltext_api_passed",
        "abstract_available": bool(fallback_abs),
        "attempts": attempts,
        "hint": "结构化正文接口未命中完整全文：英文订阅刊可转 L3 或配 ELSEVIER_API_KEY + 校园网直连；中文知网可走 L3 HTML阅读",
    }
    if fallback_abs:
        doc, src = fallback_abs
        out["title"] = doc.get("title", "")
        out["abstract"] = doc.get("abstract", "")
        out["abstract_source"] = src
    return _jout(out, 3)


# ---------- 本地 PDF 读取 ----------

def _parse_page_spec(spec, total):
    if not spec:
        return list(range(1, total + 1))
    pages = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo_s, hi_s = part.split("-", 1)
            lo = max(1, int(lo_s)) if lo_s.strip() else 1
            hi = min(total, int(hi_s)) if hi_s.strip() else total
            if lo <= hi:
                pages.update(range(lo, hi + 1))
        else:
            n = int(part)
            if 1 <= n <= total:
                pages.add(n)
    return sorted(pages)


def read_local_pdf(path, pages_spec=None, toc_only=False, max_chars=60000):
    if not os.path.isfile(path):
        return {"ok": False, "file": path, "reason": "missing"}, 2
    with open(path, "rb") as f:
        head = f.read(16)
    if head.startswith(b"KDH") or head.startswith(b"CAJ") or head.startswith(b"HZ "):
        fmt = "kdh" if head.startswith(b"KDH") else "caj"
        return {
            "ok": False,
            "file": path,
            "format": fmt,
            "reason": "proprietary_format_use_cnki_html_read",
            "hint": "该文件为知网 %s 格式，需 CAJViewer/E-Study；若只需 AI 精读请走知网「HTML阅读」通道或中文期刊官网真 PDF（L1.5）" % fmt.upper(),
        }, 4
    if not head.startswith(PDF_MAGIC):
        return {"ok": False, "file": path, "reason": "not_pdf_magic"}, 4

    try:
        try:
            import pymupdf as fitz  # type: ignore
        except ImportError:
            import fitz  # type: ignore
    except ImportError:
        return {
            "ok": False,
            "file": path,
            "format": "pdf",
            "reason": "missing_pymupdf",
            "hint": "安装可选依赖 pymupdf（uv pip install pymupdf）后即可直接提取本地 PDF 目录与正文",
        }, 2

    doc = fitz.open(path)
    try:
        total = doc.page_count
        toc = [{"level": lv, "title": ttl, "page": pg} for lv, ttl, pg in (doc.get_toc() or [])]
        meta = doc.metadata or {}
        if toc_only:
            return {
                "ok": True,
                "file": path,
                "format": "pdf",
                "page_count": total,
                "title": meta.get("title") or "",
                "author": meta.get("author") or "",
                "toc": toc,
            }, 0

        try:
            selected = _parse_page_spec(pages_spec, total)
        except ValueError:
            return {"ok": False, "file": path, "reason": "invalid_pages_spec"}, 2

        chunks = []
        char_counts = []
        used = 0
        truncated = False
        for pg in selected:
            txt = (doc.load_page(pg - 1).get_text("text") or "").strip()
            char_counts.append(len(txt))
            block = "## Page %d\n\n%s\n" % (pg, txt)
            if used + len(block) > max_chars:
                remain = max(0, max_chars - used)
                if remain > 64:
                    chunks.append(block[:remain] + "\n...[截断]...\n")
                truncated = True
                break
            chunks.append(block)
            used += len(block)

        avg_chars = (sum(char_counts) / len(char_counts)) if char_counts else 0.0
        scanned = total > 0 and avg_chars < 30.0
        header = "# %s\n\n- 文件：`%s`\n- 页数：%d（已提取 %d 页）\n" % (
            meta.get("title") or os.path.basename(path),
            os.path.basename(path),
            total,
            len(char_counts),
        )
        if scanned:
            header += "- 提示：**疑似扫描件/纯图片版**（平均每页不足 30 字，需 OCR 或人工查看）\n"
        md = header + "\n" + "\n".join(chunks)
        return {
            "ok": True,
            "file": path,
            "format": "pdf",
            "page_count": total,
            "pages_extracted": len(char_counts),
            "title": meta.get("title") or "",
            "author": meta.get("author") or "",
            "toc_count": len(toc),
            "toc": toc[:40],
            "chars": len(md),
            "avg_chars_per_page": round(avg_chars, 1),
            "scanned_likely": scanned,
            "truncated": truncated,
            "markdown": md,
        }, 0
    finally:
        doc.close()


def cmd_read_pdf(a):
    rec, code = read_local_pdf(a.file, pages_spec=a.pages, toc_only=a.toc, max_chars=a.max_chars)
    if code == 0 and a.out and rec.get("markdown"):
        os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(rec["markdown"])
        rec["out"] = a.out
        del rec["markdown"]
    return _jout(rec, code)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser(
        prog="read_fulltext.py",
        description="全文直读器：DOI 在线结构化正文（arXiv HTML / Europe PMC XML / Elsevier API）与本地 PDF 文本提取",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("read-doi", help="按 DOI 直取结构化全文并转为 Markdown")
    d.add_argument("--doi", required=True, help="目标文献 DOI")
    d.add_argument("--arxiv-id", default="", help="可选：已知 arXiv ID（如 1706.03762）")
    d.add_argument("--source", choices=("auto", "arxiv", "epmc", "elsevier"), default="auto",
                   help="指定正文通道，默认 auto（arXiv HTML -> Europe PMC XML -> Elsevier API）")
    d.add_argument("--elsevier-key", default="", help="Elsevier API Key（缺省读 ELSEVIER_API_KEY / config.json）")
    d.add_argument("--elsevier-insttoken", default="", help="可选：Elsevier 机构 InstToken")
    _net.add_net_args(d)
    d.add_argument("--max-chars", type=int, default=60000, help="最大输出字符数，默认 60000")
    d.add_argument("--out", default="", help="将 Markdown 写入文件；省略时随 JSON 返回")
    d.set_defaults(func=cmd_read_doi)

    p = sub.add_parser("read-pdf", help="读取本地 PDF 目录与正文（识别 KDH/CAJ 与扫描件）")
    p.add_argument("--file", required=True, help="本地 PDF 文件路径")
    p.add_argument("--pages", default="", help="页码范围，如 1-3,8；省略则按 max-chars 读全文")
    p.add_argument("--toc", action="store_true", help="仅读取目录与元数据")
    p.add_argument("--max-chars", type=int, default=60000, help="最大输出字符数，默认 60000")
    p.add_argument("--out", default="", help="将提取的 Markdown 写入文件")
    p.set_defaults(func=cmd_read_pdf)

    args = ap.parse_args()
    _net.apply_net_args(args)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main() or 0)
