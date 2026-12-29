# -*- coding: utf-8 -*-
"""公共网络、DOI 与配置工具（内部模块，非 CLI；仅 Python 标准库）。

统一收口：
  - 默认直连（不读系统代理，保障校园网机构 IP 授权有效）；
  - 显式 --proxy 与 --auto-proxy（直连网络失败降级环境变量代理一次，HTTPError 不降级）；
  - 分层配置读取（CLI > 环境变量 > 项目级/用户级 config.json，脱敏诊断）；
  - DOI 规范化与标准单行 JSON 输出。
"""

import json
import os
import re
import sys
import urllib.error
import urllib.request

import _config

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_STATE = {"proxy": "", "auto": False, "notes": []}


def env_proxy():
    for k in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        v = os.environ.get(k)
        if v:
            return v
    return ""


def set_proxy(value, auto=False):
    """value: '' 直连 / None 跟随环境变量 / 'http://host:port' 显式代理。"""
    _STATE["proxy"] = value
    _STATE["auto"] = bool(auto)


def proxy_notes():
    return list(_STATE["notes"])


def proxy_mode_label(args=None):
    if args is not None:
        if getattr(args, "proxy", None):
            return "explicit(%s)" % args.proxy
        if getattr(args, "auto_proxy", False):
            return "auto(direct->env)"
        return "direct(default)"
    if _STATE["proxy"]:
        return "explicit(%s)" % _STATE["proxy"]
    if _STATE["auto"]:
        return "auto(direct->env)"
    return "direct(default)"


def open_url(req, timeout=25):
    """统一出口：默认直连；开启 auto 时仅在网络层失败后降级环境代理一次。

    HTTPError（403/404/429…）属于站点业务响应，不降级代理。
    """
    def direct():
        return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=timeout)

    def via(px):
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": px, "https": px})
        ).open(req, timeout=timeout)

    proxy = _STATE["proxy"]
    if _STATE["auto"] and proxy == "":
        try:
            return direct()
        except urllib.error.HTTPError:
            raise
        except Exception as e:
            px = env_proxy()
            if not px:
                raise
            note = "direct_failed(%s)→env_proxy %s" % (type(e).__name__, px)
            _STATE["notes"].append(note)
            sys.stderr.write("[proxy] %s\n" % note)
            return via(px)

    if proxy is None:
        return urllib.request.urlopen(req, timeout=timeout)
    if proxy == "":
        return direct()
    return via(proxy)


def add_net_args(parser):
    parser.add_argument("--email", help="真实邮箱（Unpaywall 必需、Crossref 礼貌池建议）；缺省读 SCHOLAR_EMAIL / config.json")
    parser.add_argument("--proxy", help="显式代理，如 http://127.0.0.1:<端口>（默认直连，不用代理）")
    parser.add_argument("--no-proxy", action="store_true", help="强制直连（默认即直连，保留兼容）")
    parser.add_argument(
        "--auto-proxy",
        action="store_true",
        help="直连网络失败时降级环境变量代理一次（用于直连不可达的境外公开站）",
    )


def apply_net_args(args):
    if getattr(args, "proxy", None):
        set_proxy(args.proxy)
    elif getattr(args, "auto_proxy", False):
        set_proxy("", auto=True)
    else:
        set_proxy("")


def jout(obj, code=0):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()
    return code


def norm_doi(s):
    s = (s or "").strip()
    s = re.sub(r"^https?://(dx\.)?doi\.org/", "", s, flags=re.I)
    s = re.sub(r"^doi:\s*", "", s, flags=re.I)
    return s.strip()


def load_config_dict():
    path, src = _config.find("config.json", SKILL_DIR)
    if not path:
        return {}, "none"
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return (d if isinstance(d, dict) else {}), "config(%s)" % src
    except Exception:
        return {}, "none"


def resolve_setting(cli_val, env_name, cfg_key):
    if cli_val:
        return cli_val.strip(), "cli"
    ev = (os.environ.get(env_name) or "").strip()
    if ev:
        return ev, "env"
    cfg, src = load_config_dict()
    val = cfg.get(cfg_key)
    if isinstance(val, str) and val.strip():
        return val.strip(), src
    return None, "none"


def resolve_email(cli_val):
    val, src = resolve_setting(cli_val, "SCHOLAR_EMAIL", "email")
    if val and "@" in val:
        return val, src
    return None, "none"


def key_status(env_name, cfg_key):
    """仅报配置态与来源，绝不回显密钥内容。"""
    _, src = resolve_setting(None, env_name, cfg_key)
    return {"configured": src != "none", "source": src}


def mask_mail(m):
    if not m or "@" not in m:
        return m
    u, d = m.split("@", 1)
    return (u[:1] + "***@" + d) if u else "***@" + d
