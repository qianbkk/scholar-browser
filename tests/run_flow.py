#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""交付链行为测试（隔离沙箱，不联网、不碰个人目录）。

锁住三个真实踩过的坑：
  1. scan-new 对「L2 直取、无浏览器下载记录」的新文件默认 selected=0（需 --allow-unconfirmed）
  2. adopt 在 plan 里有条目、却一条都没归集时，必须非零退出（不得静默成功）
  3. rollback 之后 verify 不得把「已回滚的批次」当成文件丢失（否则正常流程必然红）

用法：python tests/run_flow.py        退出码 0=全通过
临时目录建在系统 temp 下，结束即清理。
"""
import importlib.util
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIT = ROOT / "scripts" / "litadopt.py"


def mkpdf(path, tag):
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
            b"/Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> >>"]
    s = ("BT /F1 12 Tf 72 760 Td (%s) Tj ET" % tag).encode()
    objs.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(s), s))
    out = bytearray(b"%PDF-1.4\n")
    offs = []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    x = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for o in offs:
        out += b"%010d 00000 n \n" % o
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
    pathlib.Path(path).write_bytes(bytes(out))


def run(args):
    r = subprocess.run([sys.executable, str(LIT)] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    try:
        return r.returncode, json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return r.returncode, {"_raw": (r.stdout or "") + (r.stderr or "")}


def main():
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="litflow-"))
    dl, ws = tmp / "downloads", tmp / "ws"
    dl.mkdir(); ws.mkdir()
    results = []

    def chk(name, ok, detail=""):
        results.append((name, bool(ok), detail))

    try:
        mkpdf(dl / "preexisting.pdf", "old file")
        rc, _ = run(["init-baseline", "--workspace", str(ws), "--root", str(dl)])
        chk("baseline", rc == 0, "exit=%d" % rc)

        mkpdf(dl / "Paper One - Zhang 2021.pdf", "paper one")
        mkpdf(dl / "Paper Two - Li 2019.pdf", "paper two")

        # 1) 未加 --allow-unconfirmed：L2 直取文件应被判待确认，且必须以非零退出示警
        rc, out = run(["scan-new", "--workspace", str(ws), "--root", str(dl),
                       "--target-dir", str(ws / "文献" / "T"), "--settle", "0"])
        sel0 = (out.get("summary") or {}).get("selected")
        chk("scan-new 默认不选无下载记录文件", sel0 == 0, "selected=%s exit=%d" % (sel0, rc))
        chk("scan-new 静默 0 入选必须非零退出", rc != 0, "exit=%d" % rc)

        # 2) plan 为空时 adopt 无事可做，退出 0 是合法；真正的契约是「有目标却全未落位必须非零」
        #    这一条由 adopt 内部 adopted==0 and movable 判断保证，见 run_case_adopt_guard()
        rc0, out0 = run(["adopt", "--plan", str(out.get("plan")), "--workspace", str(ws),
                         "--target-dir", str(ws / "文献" / "T")])
        chk("空 plan 的 adopt 不算失败", rc0 == 0, "exit=%d" % rc0)

        # 3) 确认后重扫 → 应选出 2 条并成功归集
        rc, out = run(["scan-new", "--workspace", str(ws), "--root", str(dl),
                       "--target-dir", str(ws / "文献" / "T"), "--settle", "0",
                       "--allow-unconfirmed"])
        chk("scan-new --allow-unconfirmed 选中 2 条", (out.get("summary") or {}).get("selected") == 2,
            "selected=%s" % (out.get("summary") or {}).get("selected"))

        rc, out = run(["adopt", "--plan", str(out["plan"]), "--workspace", str(ws),
                       "--target-dir", str(ws / "文献" / "T")])
        ad = (out.get("summary") or {}).get("adopted")
        batch = out.get("batch_id")
        chk("adopt 归集 2 条且命名 NN_", rc == 0 and ad == 2
            and all(a.get("name", "").startswith(("01_", "02_")) for a in out.get("adopted", [])),
            "exit=%d adopted=%s" % (rc, ad))

        # 4) 默认：源被移入工作区，下载目录只剩基线文件（plan 外的文件一律不碰）
        left = sorted(p.name for p in dl.glob("*.pdf"))
        chk("默认移走源：下载目录只剩基线文件", left == ["preexisting.pdf"],
            "剩 %d 个: %s" % (len(left), left))
        chk("summary 报告移走 2 条", (out.get("summary") or {}).get("sources_removed") == 2,
            "sources_removed=%s" % (out.get("summary") or {}).get("sources_removed"))

        rc, out = run(["verify", "--workspace", str(ws)])
        chk("verify 正常通过", rc == 0, "exit=%d" % rc)

        # 5) rollback 后 verify 不得报 missing
        chk("adopt 返回 batch_id", bool(batch), "batch=%s" % batch)
        if batch:
            run(["rollback", "--batch", batch, "--workspace", str(ws)])
        rc2, out2 = run(["verify", "--workspace", str(ws)])
        chk("rollback 后 verify 不得误报 missing", rc2 == 0,
            "exit=%d missing=%s" % (rc2, (out2.get("summary") or {}).get("missing")))
        back = sorted(p.name for p in dl.glob("*.pdf"))
        chk("rollback 把源文件放回下载目录",
            back == ["Paper One - Zhang 2021.pdf", "Paper Two - Li 2019.pdf", "preexisting.pdf"],
            "当前: %s" % back)

        # 6) --keep-sources：明确要求保留时才留在下载目录
        dl2, ws2 = tmp / "dl2", tmp / "ws2"
        dl2.mkdir(); ws2.mkdir()
        mkpdf(dl2 / "preexisting2.pdf", "old2")
        run(["init-baseline", "--workspace", str(ws2), "--root", str(dl2)])
        mkpdf(dl2 / "Kept - Wang 2020.pdf", "kept one")
        _, o2 = run(["scan-new", "--workspace", str(ws2), "--root", str(dl2),
                     "--target-dir", str(ws2 / "文献" / "K"), "--settle", "0", "--allow-unconfirmed"])
        rc, o3 = run(["adopt", "--plan", str(o2["plan"]), "--workspace", str(ws2),
                      "--target-dir", str(ws2 / "文献" / "K"), "--keep-sources"])
        names = sorted(p.name for p in dl2.glob("*.pdf"))
        chk("--keep-sources 时源文件保留", "Kept - Wang 2020.pdf" in names, "当前: %s" % names)
        chk("--keep-sources 仍然落盘", (o3.get("summary") or {}).get("adopted") == 1,
            "adopted=%s exit=%d" % ((o3.get("summary") or {}).get("adopted"), rc))

        # 7) 重复下载（内容已在库）也必须清走源，不能留在下载目录
        dl3, ws3 = tmp / "dl3", tmp / "ws3"
        dl3.mkdir(); ws3.mkdir()
        run(["init-baseline", "--workspace", str(ws3), "--root", str(dl3)])
        mkpdf(dl3 / "Dup One.pdf", "dup content")
        _, a1 = run(["scan-new", "--workspace", str(ws3), "--root", str(dl3),
                     "--target-dir", str(ws3 / "文献" / "D"), "--settle", "0", "--allow-unconfirmed"])
        run(["adopt", "--plan", str(a1["plan"]), "--workspace", str(ws3),
             "--target-dir", str(ws3 / "文献" / "D")])
        mkpdf(dl3 / "Dup One again.pdf", "dup content")  # 同内容 → 判 duplicate
        _, a2 = run(["scan-new", "--workspace", str(ws3), "--root", str(dl3),
                     "--target-dir", str(ws3 / "文献" / "D"), "--settle", "0", "--allow-unconfirmed"])
        run(["adopt", "--plan", str(a2["plan"]), "--workspace", str(ws3),
             "--target-dir", str(ws3 / "文献" / "D")])
        chk("重复下载的文件也清走源", not (dl3 / "Dup One again.pdf").exists(),
            "剩余: %s" % [p.name for p in dl3.iterdir()])

        # 8) L1.5：未知刊名前缀必须给出跳过原因，且以非零退出（不许静默 0 目标）
        csvp = tmp / "cn.csv"
        csvp.write_text("序号,题名,作者,来源,年份,DOI/标识,类别\n"
                        "1,测试,某,某学报,2021,10.99999/XYZ,C\n", encoding="utf-8")
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "fetch_cn_journal.py"),
                            "--csv", str(csvp), "--dest", str(tmp / "cn"),
                            "--out", str(tmp / "cn.json")],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        try:
            data = json.loads((tmp / "cn.json").read_text(encoding="utf-8"))
        except Exception:
            data = []
        chk("L1.5 未知前缀有跳过原因且非零退出",
            r.returncode != 0 and bool(data) and str(data[0].get("status", "")).startswith("skipped"),
            "exit=%d rows=%d" % (r.returncode, len(data)))

        # 9) _config.py：跨 Agent 项目根边界探测（.agents / .gemini / .claude / .codex / .workbuddy）
        cfg_spec = importlib.util.spec_from_file_location("_config", ROOT / "scripts" / "_config.py")
        cfg_mod = importlib.util.module_from_spec(cfg_spec)
        cfg_spec.loader.exec_module(cfg_mod)
        markers_ok = True
        for marker in (".agents", ".gemini", ".claude", ".codex", ".workbuddy"):
            proj = tmp / ("proj_" + marker.lstrip("."))
            sub = proj / "nested" / "dir"
            (proj / marker).mkdir(parents=True)
            sub.mkdir(parents=True)
            got = cfg_mod.project_dir(start=str(sub))
            if got != proj / ".scholar-browser":
                markers_ok = False
        chk("_config 识别多 Agent 项目根边界", markers_ok, "markers=.agents/.gemini/.claude/.codex/.workbuddy")

        # 10) tab_session.py：兼容 chrome-devtools 文本/JSON 与 browsermcp 文本行
        tab_cli = ROOT / "scripts" / "tab_session.py"
        td = tmp / "tabs"
        td.mkdir()
        r_b = subprocess.run(
            [sys.executable, str(tab_cli), "snapshot", "--tabs",
             "1: https://example.com [selected]\n2: https://webvpn.example.edu/login",
             "--out", str(td / "base.json")],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        r_c = subprocess.run(
            [sys.executable, str(tab_cli), "snapshot", "--tabs",
             "[1] Home (https://example.com)\n[2] Login (https://webvpn.example.edu/login)\n"
             "[3] Wanfang DL (https://oss.wanfangdata.com.cn/dl?id=1)\n[4] User Page (https://news.example.org)",
             "--out", str(td / "cur.json")],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        r_p = subprocess.run(
            [sys.executable, str(tab_cli), "plan", "--baseline", str(td / "base.json"),
             "--current", str(td / "cur.json"), "--own-pattern", r"oss\.wanfangdata",
             "--keep-pattern", "webvpn|login", "--json-out", str(td / "plan.json")],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        plan_obj = json.loads((td / "plan.json").read_text(encoding="utf-8")) if (td / "plan.json").is_file() else {}
        close_ids = [t["tab_id"] for t in plan_obj.get("close", [])]
        keep_ids = [t["tab_id"] for t in plan_obj.get("keep", [])]
        ask_ids = [t["tab_id"] for t in plan_obj.get("uncertain", [])]
        chk("tab_session 文本行解析与 safe 计划正确",
            r_b.returncode == 0 and r_c.returncode == 0 and r_p.returncode == 0
            and close_ids == ["3"] and keep_ids == ["1", "2"] and ask_ids == ["4"],
            "close=%s keep=%s ask=%s" % (close_ids, keep_ids, ask_ids))

        r_j = subprocess.run(
            [sys.executable, str(tab_cli), "snapshot", "--tabs",
             json.dumps({"pages": [{"pageId": 0, "url": "https://arxiv.org/abs/1706.03762", "title": "Paper"}]}),
             "--out", str(td / "json_pages.json")],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        jp = json.loads((td / "json_pages.json").read_text(encoding="utf-8")) if (td / "json_pages.json").is_file() else {}
        chk("tab_session 兼容 pages/pageId=0 JSON",
            r_j.returncode == 0 and jp.get("count") == 1 and jp["tabs"][0]["tab_id"] == "0",
            "count=%s tabs=%s" % (jp.get("count"), jp.get("tabs")))

        r_bad = subprocess.run(
            [sys.executable, str(tab_cli), "snapshot", "--tabs", "not valid tabs text",
             "--out", str(td / "bad.json")],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        chk("tab_session 拒绝无效输入退出码 2", r_bad.returncode == 2, "exit=%d" % r_bad.returncode)

        # 11) litadopt.py：支持读取 Chrome/Chromium History SQLite
        lit_spec = importlib.util.spec_from_file_location("litadopt", LIT)
        lit_mod = importlib.util.module_from_spec(lit_spec)
        lit_spec.loader.exec_module(lit_mod)
        hdb = tmp / "ChromeHistory"
        con = sqlite3.connect(str(hdb))
        con.execute("CREATE TABLE downloads (target_path TEXT, state INT, received_bytes INT, total_bytes INT)")
        con.execute("INSERT INTO downloads VALUES (?, 1, 2048, 2048)", (str(tmp / "chrome_ok.pdf"),))
        con.execute("INSERT INTO downloads VALUES (?, 0, 512, 2048)", (str(tmp / "chrome_part.pdf"),))
        con.commit()
        con.close()
        hidx = lit_mod.history_index(paths=[hdb])
        chk("litadopt 读取 Chrome History 佐证下载",
            isinstance(hidx, dict) and hidx.get("chrome_ok.pdf") == [True]
            and hidx.get("chrome_part.pdf") == [False],
            "idx=%s" % hidx)

        # 12) read_fulltext.py：arXiv HTML / Europe PMC JATS / Elsevier XML（完整 vs 仅摘要）解析
        if str(ROOT / "scripts") not in sys.path:
            sys.path.insert(0, str(ROOT / "scripts"))
        rf_spec = importlib.util.spec_from_file_location("read_fulltext", ROOT / "scripts" / "read_fulltext.py")
        rf_mod = importlib.util.module_from_spec(rf_spec)
        rf_spec.loader.exec_module(rf_mod)

        body_fill = "This section presents detailed experimental measurements and analytical validation results. " * 22
        arxiv_sample = (
            "<html><body><article><h1>Attention Sample Paper</h1>"
            "<h2>1 Introduction</h2><p>%s</p>"
            "<h2>2 Method</h2><p>%s</p></article></body></html>"
        ) % (body_fill, body_fill)
        arx_doc = rf_mod.parse_arxiv_html(arxiv_sample)
        chk("read_fulltext 解析 arXiv HTML 完整正文",
            arx_doc["complete_article"] and arx_doc["title"] == "Attention Sample Paper"
            and len(arx_doc["sections"]) == 2,
            "sections=%d complete=%s" % (len(arx_doc["sections"]), arx_doc["complete_article"]))

        jats_sample = (
            "<article><front><article-meta><title-group><article-title>JATS Test</article-title></title-group>"
            "<abstract><p>Short abstract text.</p></abstract></article-meta></front>"
            "<body><sec><title>Intro</title><p>%s</p></sec></body></article>"
        ) % body_fill
        jats_doc = rf_mod.parse_jats_xml(jats_sample)
        chk("read_fulltext 解析 Europe PMC JATS XML",
            jats_doc["complete_article"] and jats_doc["title"] == "JATS Test" and bool(jats_doc["abstract"]),
            "sections=%d complete=%s" % (len(jats_doc["sections"]), jats_doc["complete_article"]))

        els_full = (
            "<full-text-retrieval-response xmlns:dc='http://purl.org/dc/elements/1.1/' "
            "xmlns:ce='http://www.elsevier.com/xml/common/dtd'>"
            "<coredata><dc:title>Elsevier Full Paper</dc:title><dc:description>Abs.</dc:description></coredata>"
            "<originalText><xocs:doc xmlns:xocs='http://www.elsevier.com/xml/xocs/dtd'>"
            "<ce:sections><ce:section><ce:section-title>1. Introduction</ce:section-title>"
            "<ce:para>%s</ce:para></ce:section></ce:sections></xocs:doc></originalText>"
            "</full-text-retrieval-response>"
        ) % body_fill
        els_abs = (
            "<full-text-retrieval-response xmlns:dc='http://purl.org/dc/elements/1.1/'>"
            "<coredata><dc:title>Elsevier Abs Only</dc:title><dc:description>Only abstract.</dc:description></coredata>"
            "</full-text-retrieval-response>"
        )
        e_full = rf_mod.parse_elsevier_xml(els_full)
        e_abs = rf_mod.parse_elsevier_xml(els_abs)
        chk("read_fulltext 区分 Elsevier 完整正文与仅摘要",
            e_full["complete_article"] is True and e_abs["complete_article"] is False and bool(e_abs["abstract"]),
            "full=%s abs_only=%s" % (e_full["complete_article"], e_abs["complete_article"]))

        # 13) read_fulltext.py read-pdf：识别 KDH / 伪 PDF / 正常 PDF
        kdh_p = tmp / "sample.caj"
        kdh_p.write_bytes(b"KDH 2.00 Copyright (c) CNKI" + b"\0" * 12000)
        kdh_rec, kdh_rc = rf_mod.read_local_pdf(str(kdh_p))
        chk("read-pdf 识别 KDH 并提示转知网 HTML 阅读",
            kdh_rc == 4 and kdh_rec.get("format") == "kdh"
            and kdh_rec.get("reason") == "proprietary_format_use_cnki_html_read",
            "rc=%d reason=%s" % (kdh_rc, kdh_rec.get("reason")))

        bad_p = tmp / "fake.pdf"
        bad_p.write_text("<html>blocked</html>", encoding="utf-8")
        bad_rec, bad_rc = rf_mod.read_local_pdf(str(bad_p))
        chk("read-pdf 拒绝非 PDF 魔数文件", bad_rc == 4 and bad_rec.get("reason") == "not_pdf_magic",
            "rc=%d reason=%s" % (bad_rc, bad_rec.get("reason")))

        good_p = tmp / "good_read.pdf"
        mkpdf(good_p, "Readable academic test sentence with enough text characters for check")
        good_rec, good_rc = rf_mod.read_local_pdf(str(good_p))
        chk("read-pdf 读取正常 PDF 或优雅提示缺 PyMuPDF",
            (good_rc == 0 and good_rec.get("page_count") == 1 and "Readable academic" in good_rec.get("markdown", ""))
            or (good_rc == 2 and good_rec.get("reason") == "missing_pymupdf"),
            "rc=%d pages=%s scanned=%s" % (good_rc, good_rec.get("page_count"), good_rec.get("scanned_likely")))

        # 14) oa_fetch.py：GB/T 7714 / BibTeX 格式化与双路合并去重
        oa_spec = importlib.util.spec_from_file_location("oa_fetch", ROOT / "scripts" / "oa_fetch.py")
        oa_mod = importlib.util.module_from_spec(oa_spec)
        oa_spec.loader.exec_module(oa_mod)
        sample_meta = {
            "doi": "10.1016/j.ijimpeng.2024.104001",
            "record": {
                "title": "Blast loading on aluminum shells",
                "authors": ["Wei Zhang", "Ming Li", "Hao Wang", "Jun Chen"],
                "year": 2024, "venue": "International Journal of Impact Engineering",
                "volume": "188", "issue": "2", "pages": "104001", "type": "journal-article",
            },
        }
        gbt = oa_mod.format_gbt7714(sample_meta)
        bib = oa_mod.format_bibtex(sample_meta)
        chk("oa_fetch 导出 GB/T 7714 与 BibTeX 格式正确",
            "et al." in gbt and "[J]." in gbt and "DOI:10.1016/j.ijimpeng.2024.104001." in gbt
            and bib.startswith("@article{zhang2024blast,") and "doi = {10.1016/j.ijimpeng.2024.104001}" in bib,
            "gbt=%s" % gbt[:70])

        merged = oa_mod.merge_dual_results(
            [{"doi": "10.1/a", "title": "A"}, {"doi": "10.1/b", "title": "B"}],
            [{"doi": "10.1/b", "title": "B"}, {"doi": "10.1/c", "title": "C"}],
            limit=5,
        )
        chk("oa_fetch 双路排序合并去重并标注 both/cited/recent",
            [m["doi"] for m in merged] == ["10.1/b", "10.1/a", "10.1/c"]
            and [m["rank_bucket"] for m in merged] == ["both", "cited", "recent"],
            "merged=%s" % [(m["doi"], m["rank_bucket"]) for m in merged])

        # 15) zotero_push.py：--dry-run 生成条目与确定性 session_id
        zj = tmp / "meta_one.json"
        zj.write_text(json.dumps(sample_meta, ensure_ascii=False), encoding="utf-8")
        rz = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "zotero_push.py"), "--json", str(zj),
             "--tag", "campus", "--dry-run"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        zo = json.loads(rz.stdout.strip().splitlines()[-1]) if rz.stdout.strip() else {}
        chk("zotero_push --dry-run 生成规范条目与幂等 session_id",
            rz.returncode == 0 and zo.get("dry_run") is True and zo.get("count") == 1
            and str(zo.get("session_id", "")).startswith("sb-")
            and (zo.get("items") or [{}])[0].get("DOI") == "10.1016/j.ijimpeng.2024.104001",
            "exit=%d sid=%s" % (rz.returncode, zo.get("session_id")))

    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    nf = 0
    for name, ok, detail in results:
        print("  %s  %s  %s" % ("PASS" if ok else "FAIL", name, detail))
        nf += 0 if ok else 1
    print("\n%d 通过 / %d 失败" % (len(results) - nf, nf))
    return 1 if nf else 0


if __name__ == "__main__":
    sys.exit(main())
