# -*- coding: utf-8 -*-
"""
跳空缺口解读 · Web 服务入口
依赖: flask, requests
启动: python app.py  (默认 0.0.0.0:8000)
"""
import os
from flask import Flask, request, jsonify

import gap_engine
import report

app = Flask(__name__)
# 路径前缀：挂在域名子路径下（如 dafen.yanming.site/gap/），留空则根路径
PREFIX = os.environ.get("GAP_PREFIX", "").rstrip("/")
if PREFIX:
    app.static_url_path = PREFIX + "/static"
BASE = os.path.dirname(os.path.abspath(__file__))
INDEX_HTML = open(os.path.join(BASE, "templates", "index.html"), encoding="utf-8").read()

# ===== 限时 cohort 链接（15 天有效期，独立令牌入口）=====
import json as _json
import datetime as _dt
import secrets as _secrets

COHORT_FILE = os.path.join(BASE, "cohorts.json")
_cohort_cache = {"data": None, "mtime": -1}


def _load_cohorts():
    """读取 cohorts.json（令牌 -> 过期 ISO 时间），带 mtime 缓存"""
    try:
        mtime = os.path.getmtime(COHORT_FILE)
    except OSError:
        return {}
    if _cohort_cache["data"] is not None and _cohort_cache["mtime"] == mtime:
        return _cohort_cache["data"]
    try:
        with open(COHORT_FILE, encoding="utf-8") as f:
            data = _json.load(f)
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}
    _cohort_cache["data"], _cohort_cache["mtime"] = data, mtime
    return data


def _check_cohort(token):
    """返回 (token有效, 过期时间datetime或None, 是否已过期)"""
    exp = _load_cohorts().get(token)
    if not exp:
        return (False, None, False)
    try:
        exp_dt = _dt.datetime.fromisoformat(exp)
    except Exception:
        return (False, None, False)
    expired = _dt.datetime.now() > exp_dt
    return (True, exp_dt, expired)


def _expired_html():
    return ('<div style="max-width:520px;margin:90px auto;padding:30px;text-align:center;'
            'font-family:-apple-system,\'PingFang SC\',\'Microsoft YaHei\',sans-serif;'
            'color:#8a5a5a;line-height:1.85">'
            '<div style="font-size:48px">⏰</div>'
            '<h2 style="color:#c62828;margin:16px 0 10px;font-size:22px">链接已过期</h2>'
            '<p style="font-size:15px">本期「跳空缺口解读」体验链接有效期为 15 天，已停止使用。</p>'
            '<p style="margin-top:12px;color:#9a8a8a;font-size:13px">如需继续使用，请联系班主任重新开通权限。</p>'
            '</div>'), 403


def _cohort_index_html(token, exp_dt):
    """复用首页，但把提交目标改到令牌接口，并加一行有效期提示"""
    h = _index_html()
    h = h.replace("fetch('/analyze'", f"fetch('/g/{token}/analyze'")
    note = (f'<div style="background:#fff8e1;border:1px solid #ffe082;border-radius:12px;'
            f'padding:10px 14px;margin-top:16px;font-size:13px;color:#8a6d3b;text-align:center">'
            f'🕒 本期链接有效期至 <b>{exp_dt.strftime("%Y-%m-%d")}</b>，过期后请联系班主任重新开通权限</div>')
    h = h.replace('<div class="box">', note + '\n  <div class="box">', 1)
    return h


def _do_analyze(q):
    res, quote, pos, evt, board, code = gap_engine.analyze_query(q)
    html = report.build_report_html(res, quote, pos, evt, board, code)
    if PREFIX:
        html = html.replace('href="/"', f'href="{PREFIX}/"')
    return html


def _cohort_analyze(token):
    q = (request.form.get("query", "") or "").strip()
    if not q:
        return "<p style='padding:40px;font-family:sans-serif;color:#c62828'>请输入股票代码或名称</p>", 400
    try:
        return _do_analyze(q)
    except ValueError as e:
        return f"<p style='padding:40px;font-family:sans-serif;color:#c62828'>无法解读：{e}</p>", 400
    except Exception as e:
        return f"<p style='padding:40px;font-family:sans-serif;color:#c62828'>分析失败：{e}</p>", 500


def _index_html():
    h = INDEX_HTML.replace('src="/static/ghs.png', f'src="{report.GHS_URI}"')
    if PREFIX:
        h = h.replace("fetch('/analyze'", f"fetch('{PREFIX}/analyze'")
    return h


def _reg(rule, **kw):
    """同时注册「带前缀」与「不带前缀」两条路由的装饰器"""
    def deco(f):
        app.route(rule, **kw)(f)
        if PREFIX:
            app.route(PREFIX + rule, **kw)(f)
        return f
    return deco


@_reg("/")
def index():
    return _index_html()


@_reg("/analyze", methods=["POST"])
def analyze():
    """表单提交：返回完整报告 HTML"""
    if request.is_json:
        q = (request.json or {}).get("query", "")
    else:
        q = request.form.get("query", "")
    q = (q or "").strip()
    if not q:
        return "<p style='padding:40px;font-family:sans-serif;color:#c62828'>请输入股票代码或名称</p>", 400
    try:
        res, quote, pos, evt, board, code = gap_engine.analyze_query(q)
        html = report.build_report_html(res, quote, pos, evt, board, code)
        if PREFIX:
            html = html.replace('href="/"', f'href="{PREFIX}/"')
        return html
    except ValueError as e:
        return (f"<p style='padding:40px;font-family:sans-serif;color:#c62828'>"
                f"无法解读：{e}</p>"), 400
    except Exception as e:
        return (f"<p style='padding:40px;font-family:sans-serif;color:#c62828'>"
                f"分析失败：{e}</p>"), 500


@_reg("/api/analyze")
def api_analyze():
    """JSON 接口：?code=603421 或 ?query=贵州茅台"""
    q = request.args.get("code") or request.args.get("query") or ""
    q = q.strip()
    if not q:
        return jsonify({"ok": False, "error": "缺少 code/query 参数"}), 400
    try:
        res, quote, pos, evt, board, code = gap_engine.analyze_query(q)
        html = report.build_report_html(res, quote, pos, evt, board, code)
        m = res.get("_metrics", {})
        return jsonify({
            "ok": True,
            "code": code,
            "name": res.get("stock_name") or quote.get("name"),
            "gap_type": res.get("gap_type", {}).get("type"),
            "overall": res.get("quality_score", {}).get("overall"),
            "metrics": {
                "gap_status": m.get("gap_status"),
                "volume": m.get("volume"),
                "three_type": m.get("three_type"),
                "hist_stats": m.get("hist_stats"),
                "tactical": m.get("tactical"),
                "recent_gap": m.get("recent_gap"),
                "t5_gap": m.get("t5_gap"),
            },
            "report_html": html,
        })
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@_reg("/healthz")
def healthz():
    return jsonify({"ok": True})


@_reg("/g/<token>")
def cohort_index(token):
    ok, exp_dt, expired = _check_cohort(token)
    if not ok:
        return _expired_html()[0], 404
    if expired:
        return _expired_html()
    return _cohort_index_html(token, exp_dt)


@_reg("/g/<token>/analyze", methods=["POST"])
def cohort_analyze(token):
    ok, exp_dt, expired = _check_cohort(token)
    if not ok:
        return _expired_html()[0], 404
    if expired:
        return _expired_html()
    return _cohort_analyze(token)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    app.run(host="0.0.0.0", port=port, debug=False)
