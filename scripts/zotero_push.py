#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""零依赖本地 Zotero Connector 推送脚本（可选联动）。

通过 Zotero 桌面端本地 Connector 接口（默认 http://localhost:23119/connector）
将文献题录幂等推入当前打开的 Zotero 文献库：
  - 基于题名/DOI 内容哈希生成确定性 sessionID：201=新入库，409=已存在（幂等视为成功）；
  - 仅使用 Python 标准库，Zotero 未运行时优雅返回退出码 3，不影响主流程；
  - 支持 --ping 检测连通、--dry-run 预览条目、--json 读 meta/search/ris JSON、--doi 现场查题录。

退出码：0 成功（或 dry-run/ping 通过）/ 3 Zotero 未运行或推送失败 / 2 参数错误
"""

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request

DEFAULT_ENDPOINT = "http://localhost:23119/connector"


def _jout(obj, code=0):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()
    return code


def _split_author(name):
    s = (name or "").strip()
    if not s:
        return None
    if re.search(r"[\u4e00-\u9fff]", s):
        return {"creatorType": "author", "lastName": s, "firstName": ""}
    if "," in s:
        last, first = [x.strip() for x in s.split(",", 1)]
        return {"creatorType": "author", "lastName": last, "firstName": first}
    parts = s.split()
    if len(parts) == 1:
        return {"creatorType": "author", "lastName": parts[0], "firstName": ""}
    return {"creatorType": "author", "firstName": " ".join(parts[:-1]), "lastName": parts[-1]}


def _item_type(raw_type):
    t = (raw_type or "").lower()
    if "proceedings" in t or "conference" in t:
        return "conferencePaper"
    if "dissertation" in t or "thesis" in t:
        return "thesis"
    if "book" in t or "monograph" in t:
        return "book"
    if "preprint" in t or "posted-content" in t:
        return "preprint"
    return "journalArticle"


def to_zotero_item(src, tags=None):
    """兼容 oa_fetch meta、search item 或扁平 dict，转为 Zotero Connector item。"""
    rec = src.get("record") if isinstance(src.get("record"), dict) else src
    doi = (src.get("doi") or rec.get("doi") or (rec.get("ids") or {}).get("doi") or "").strip()
    title = (rec.get("title") or src.get("title") or "").strip()
    authors = rec.get("authors") or src.get("authors") or []
    creators = [c for c in (_split_author(a) for a in authors) if c]
    year = str(rec.get("year") or src.get("year") or "").strip()
    venue = (rec.get("venue") or rec.get("journal") or src.get("venue") or "").strip()
    abstract = (rec.get("abstract") or src.get("abstract") or "").strip()
    url = (rec.get("url") or src.get("url") or ("https://doi.org/%s" % doi if doi else "")).strip()

    item = {
        "itemType": _item_type(rec.get("type") or src.get("type")),
        "title": title or (doi if doi else "Untitled"),
        "creators": creators,
        "date": year,
        "publicationTitle": venue,
        "volume": str(rec.get("volume") or ""),
        "issue": str(rec.get("issue") or ""),
        "pages": str(rec.get("pages") or ""),
        "DOI": doi,
        "url": url,
        "abstractNote": abstract,
        "tags": [{"tag": t.strip()} for t in (tags or []) if t and t.strip()],
    }
    return {k: v for k, v in item.items() if v not in ("", None)}


def make_session_id(items):
    keys = sorted((it.get("DOI") or it.get("title") or "").lower() for it in items)
    return "sb-" + hashlib.md5("|".join(keys).encode("utf-8", "replace")).hexdigest()[:12]


def _post(endpoint, action, payload=None, timeout=15):
    url = endpoint.rstrip("/") + "/" + action.lstrip("/")
    body = json.dumps(payload if payload is not None else {}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Zotero-Connector-API-Version": "3",
        },
        method="POST",
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            return r.status, raw, None
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace") if hasattr(e, "read") else ""
        return e.code, raw, None
    except Exception as e:
        return 0, "", type(e).__name__


def load_records(json_path):
    with open(json_path, "r", encoding="utf-8-sig") as f:
        data = json.load(f)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for k in ("items", "records", "works"):
            if isinstance(data.get(k), list):
                return data[k]
        return [data]
    return []


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser(
        prog="zotero_push.py",
        description="零依赖本地 Zotero Connector 推送工具（幂等去重）",
    )
    ap.add_argument("--ping", action="store_true", help="仅检测本地 Zotero Connector 是否在线")
    ap.add_argument("--json", default="", help="输入 JSON（支持 oa_fetch meta/search/cite-export 输出）")
    ap.add_argument("--doi", default="", help="按单个 DOI 现场查题录并推送")
    ap.add_argument("--tag", action="append", default=[], help="附加标签，可重复传入")
    ap.add_argument("--endpoint", default=os.environ.get("ZOTERO_CONNECTOR_URL") or DEFAULT_ENDPOINT,
                    help="本地 Zotero Connector 地址，默认 http://localhost:23119/connector")
    ap.add_argument("--dry-run", action="store_true", help="仅生成并预览待推送条目，不发请求")
    a = ap.parse_args()

    if a.ping:
        st, raw, err = _post(a.endpoint, "ping", {})
        ok = st == 200
        return _jout({"ok": ok, "status": st, "endpoint": a.endpoint,
                      "detail": raw[:200] if raw else err}, 0 if ok else 3)

    raw_recs = []
    if a.json:
        if not os.path.isfile(a.json):
            return _jout({"ok": False, "error": "file_not_found", "path": a.json}, 2)
        raw_recs.extend(load_records(a.json))
    if a.doi:
        import oa_fetch
        raw_recs.append(oa_fetch.meta_record(a.doi))

    if not raw_recs:
        return _jout({"ok": False, "error": "need --json, --doi, or --ping"}, 2)

    zitems = [to_zotero_item(r, tags=a.tag) for r in raw_recs if isinstance(r, dict)]
    sid = make_session_id(zitems)
    payload = {"sessionID": sid, "uri": "https://scholar-browser.local/", "items": zitems}

    if a.dry_run:
        return _jout({"ok": True, "dry_run": True, "session_id": sid, "count": len(zitems), "items": zitems}, 0)

    st, raw, err = _post(a.endpoint, "saveItems", payload)
    if st in (200, 201):
        return _jout({"ok": True, "status": "saved", "http_status": st,
                      "session_id": sid, "count": len(zitems)}, 0)
    if st == 409:
        return _jout({"ok": True, "status": "already_saved", "http_status": 409,
                      "session_id": sid, "count": len(zitems)}, 0)
    if st == 0:
        return _jout({"ok": False, "status": "zotero_not_running", "error": err,
                      "endpoint": a.endpoint, "hint": "请先启动本地 Zotero 桌面端后再重试"}, 3)
    return _jout({"ok": False, "status": "push_failed", "http_status": st,
                  "detail": raw[:300]}, 3)


if __name__ == "__main__":
    sys.exit(main() or 0)
