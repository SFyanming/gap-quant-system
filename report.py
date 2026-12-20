# -*- coding: utf-8 -*-
"""
缺口解读报告 · 红白配色可视化 HTML 生成器
输入 analyze_query() 的结构化结果，输出自包含 HTML。
严格事实陈述：不出现任何推荐 / 引导 / 建议性话术。
新增区块：回补状态与收盘定位、三类缺口定性、量能事实、历史统计参照、战法体系链接。
"""

import base64
import math
import os

# 公安备案图标：启动时读入并内嵌为 base64，任何域名/路径下都不会破损
_GHS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "ghs.png")
GHS_URI = "data:image/png;base64," + base64.b64encode(open(_GHS_PATH, "rb").read()).decode()


# ---------- 通用映射 ----------
_LEVEL_MAP = {"高": 90, "中": 60, "低": 30}


def _fmt_pct(v):
    if v is None:
        return "—"
    return f"{'+' if v >= 0 else ''}{v}%"


# 颜色语义：红=好/涨/向上，橙=中性偏提示，深绿=不好/跌/向下（中式行情配色，老年学员一眼懂）
_GOOD = "#c62828"    # 红：偏正面
_BAD = "#1b5e20"     # 深绿：偏负面
_MID = "#e65100"     # 橙：中性提示
_NEU = "#3a3a3a"     # 灰黑：中性事实


def _pct_color(v):
    if v is None:
        return _NEU
    return _GOOD if v >= 0 else _BAD


def _fmt_pct_col(v):
    """带颜色的百分比：正=红，负=深绿"""
    if v is None:
        return "—"
    return f'<b style="color:{_pct_color(v)}">{_fmt_pct(v)}</b>'


def _svg_posbar60(pct, pos_level=""):
    """近 60 日位置尺：横向渐变条（绿=低位 → 橙=中位 → 红=高位），游标=当前百分位。"""
    try:
        pct = max(0.0, min(100.0, float(pct)))
    except (TypeError, ValueError):
        return ""
    x = 40 + 600 * pct / 100
    lx = max(70, min(610, x))
    return (f'<svg width="100%" viewBox="0 0 680 56" style="max-width:560px">'
            f'<defs><linearGradient id="pbGrad" x1="0" y1="0" x2="1" y2="0">'
            f'<stop offset="0%" stop-color="#81c784"/><stop offset="50%" stop-color="#ffcc80"/>'
            f'<stop offset="100%" stop-color="#e57373"/></linearGradient></defs>'
            f'<rect x="40" y="16" width="600" height="14" rx="7" fill="url(#pbGrad)" opacity="0.9"/>'
            f'<rect x="40" y="16" width="600" height="4" rx="2" fill="#ffffff" opacity="0.35"/>'
            f'<line x1="{x:.1f}" y1="8" x2="{x:.1f}" y2="38" stroke="#b71c1c" stroke-width="2.5"/>'
            f'<circle cx="{x:.1f}" cy="23" r="6.5" fill="#b71c1c" stroke="#ffffff" stroke-width="2"/>'
            f'<text x="40" y="52" fill="#8d6e63" font-size="11">60日最低</text>'
            f'<text x="640" y="52" fill="#8d6e63" font-size="11" text-anchor="end">60日最高</text>'
            f'<text x="{lx:.1f}" y="52" fill="#b71c1c" font-size="12.5" font-weight="700" text-anchor="middle">{pct}%{" · " + pos_level if pos_level else ""}</text>'
            f'</svg>')


def _svg_fillbar(fr):
    """历史缺口 3–5 日回补比例横条。"""
    try:
        fr = max(0.0, min(100.0, float(fr)))
    except (TypeError, ValueError):
        return ""
    x = 46 + 280 * fr / 100
    lx = max(70, min(310, x))
    return (f'<svg width="100%" viewBox="0 0 360 42" style="max-width:340px">'
            f'<rect x="46" y="10" width="280" height="12" rx="6" fill="#f5e3e3"/>'
            f'<rect x="46" y="10" width="{x - 46:.1f}" height="12" rx="6" fill="#ef6c00" opacity="0.85"/>'
            f'<line x1="{x:.1f}" y1="4" x2="{x:.1f}" y2="28" stroke="#b71c1c" stroke-width="2.5"/>'
            f'<text x="46" y="40" fill="#8d6e63" font-size="11">0%</text>'
            f'<text x="326" y="40" fill="#8d6e63" font-size="11" text-anchor="end">100%</text>'
            f'<text x="{lx:.1f}" y="40" fill="#b71c1c" font-size="12" font-weight="700" text-anchor="middle">回补 {fr}%</text>'
            f'</svg>')


def _kv_table(rows, note=None):
    """rows: [(label, value_html), ...] → 红头紧凑表格，提升单位信息密度。"""
    body = "".join(
        f'<tr><td class="kl">{l}</td><td class="kv">{v}</td></tr>' for l, v in rows)
    nt = f'<p class="note" style="margin-top:8px">{note}</p>' if note else ""
    return f'<table class="grade">{body}</table>{nt}'


def _svg_gap_diagram(open_p, pre, price, high, low):
    """跳空缺口示意图：返回 SVG 字符串"""
    xs = [pre, open_p, high, low, price]
    xmin, xmax = min(xs), max(xs)
    pad = (xmax - xmin) * 0.25 or 0.5
    xmin -= pad
    xmax += pad

    def sx(v):
        return 40 + 520 * (v - xmin) / (xmax - xmin)

    gap_y, base_y = 60, 120
    ref = sx(pre)
    bar = sx(open_p)
    down = open_p < pre
    # 颜色语义：向下跳空=绿色阴影+绿色箭头；向上跳空=红色阴影+红色箭头
    shade_col = "#dff0df" if down else "#fde0e0"
    arrow_col = "#2e7d32" if down else "#c62828"
    shade_word = "绿色" if down else "红色"
    x1, x2 = min(ref, bar), max(ref, bar)
    shade = f'<rect x="{x1:.1f}" y="{gap_y}" width="{x2 - x1:.1f}" height="{base_y - gap_y}" fill="{shade_col}" opacity="0.9"/>'
    arrow = f'<line x1="{ref:.1f}" y1="{gap_y - 10}" x2="{bar:.1f}" y2="{gap_y - 10}" stroke="{arrow_col}" stroke-width="2" marker-end="url(#arr)"/>'

    def marker(v, label, color, yy, row):
        """row=0 主行标签；row=1 错位下行标签（带虚线指引，避免相邻价格标签重叠）。"""
        x = sx(v)
        ly = yy + (20 if row == 0 else 52)
        vy = yy + (34 if row == 0 else 66)
        guide = (f'<line x1="{x:.1f}" y1="{yy + 6}" x2="{x:.1f}" y2="{ly - 12}" '
                 f'stroke="{color}" stroke-width="1" stroke-dasharray="2,3" opacity="0.55"/>'
                 if row == 1 else "")
        return (f'<line x1="{x:.1f}" y1="{yy - 6}" x2="{x:.1f}" y2="{yy + 6}" '
                f'stroke="{color}" stroke-width="2"/>'
                f'{guide}'
                f'<text x="{x:.1f}" y="{ly}" fill="{color}" font-size="11" text-anchor="middle">{label}</text>'
                f'<text x="{x:.1f}" y="{vy}" fill="#c62828" font-size="10" text-anchor="middle">{v}</text>')

    # 标签防重叠：5 个标记按 x 排序，相邻太近（<58px）时错位到第二行
    vals = [pre, open_p, high, low, price]
    labels = [("昨收", "#9e9e9e"), ("今开", "#2e7d32"), ("最高", "#c62828"),
              ("最低", "#2e7d32"), ("现价", "#ef6c00")]
    order = sorted(range(5), key=lambda i: sx(vals[i]))
    row_of = {}
    prev_x, prev_row = -9999, 0
    for i in order:
        x = sx(vals[i])
        if x - prev_x < 58:
            row_of[i] = 1 - prev_row
        else:
            row_of[i] = 0
        prev_x, prev_row = x, row_of[i]

    mk = ""
    for i, (lab, col) in enumerate(labels):
        mk += marker(vals[i], lab, col, base_y, row_of[i])

    note = (f"灰色虚线为昨收 {pre}，箭头指向今开 {open_p}，中间{shade_word}阴影为"
            f"{'向下' if down else '向上'}跳空缺口（{abs((open_p - pre) / pre * 100):.2f}%）。"
            f"缺口当日最高 {high}、最低 {low}，最新收盘 {price}。")
    return (f'<svg width="100%" viewBox="0 0 600 200">'
            f'<defs><marker id="arr" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">'
            f'<path d="M0,0 L6,3 L0,6 Z" fill="{arrow_col}"/></marker></defs>'
            f'<line x1="40" y1="{base_y}" x2="560" y2="{base_y}" stroke="#e0b0b0"/>'
            f'{shade}{arrow}{mk}</svg>', note)


def _svg_radar(dims):
    """n 维雷达图。dims: [(label, value0-100, sublabel), ...]"""
    n = len(dims)
    cx = cy = 160
    R = 126
    pts_inner = []
    for lvl in (0.25, 0.5, 0.75, 1.0):
        pp = " ".join(
            f"{cx + R * lvl * math.cos(-math.pi/2 + i * 2 * math.pi/n):.1f},"
            f"{cy + R * lvl * math.sin(-math.pi/2 + i * 2 * math.pi/n):.1f}"
            for i in range(n))
        pts_inner.append(pp)
    grid = "".join(f'<polygon points="{p}" fill="none" stroke="#ffd5d5"/>' for p in pts_inner)
    axis_lines = "".join(
        f'<line x1="{cx}" y1="{cy}" x2="{cx + R * math.cos(-math.pi/2 + i*2*math.pi/n):.1f}" '
        f'y2="{cy + R * math.sin(-math.pi/2 + i*2*math.pi/n):.1f}" stroke="#e0b0b0"/>'
        for i in range(n))
    poly = " ".join(
        f"{cx + R * (dims[i][1]/100.0) * math.cos(-math.pi/2 + i*2*math.pi/n):.1f},"
        f"{cy + R * (dims[i][1]/100.0) * math.sin(-math.pi/2 + i*2*math.pi/n):.1f}"
        for i in range(n))
    labels = ""
    for i, (lab, _, sub) in enumerate(dims):
        ang = -math.pi/2 + i * 2 * math.pi / n
        lx = cx + (R + 22) * math.cos(ang)
        ly = cy + (R + 22) * math.sin(ang)
        labels += (f'<text x="{lx:.1f}" y="{ly:.1f}" fill="#c62828" font-size="11" text-anchor="middle">{lab}</text>'
                   f'<text x="{lx:.1f}" y="{ly+14:.1f}" fill="#e53935" font-size="10" text-anchor="middle">{sub}</text>')
    return (f'<svg width="100%" viewBox="0 0 320 320">{grid}{axis_lines}'
            f'<polygon points="{poly}" fill="#e5393522" stroke="#e53935" stroke-width="2"/>{labels}</svg>')


def _svg_scorebar(score, mx, overall, tier, composite=None):
    """综合质量评分：立体圆环仪表（渐变弧+刻度）+ 评级勋章 两图并排，
    底部 D/C/B/A 渐变色带指针。（七维符合度仪表已按需求移除，七维明细见量化诊断雷达）"""
    score = max(0, min(mx, int(score)))
    gletter = (overall.split("（")[0].strip() or " ")[0]
    # 颜色语义：红=强(A) / 橙=中(B) / 棕=弱中(C) / 绿=弱(D)
    gcol = {"A": "#c62828", "B": "#ef6c00", "C": "#8d6e63", "D": "#2e7d32"}.get(gletter, "#ef6c00")

    # —— 左：圆环仪表 ——
    cx, cy, R, SW = 240, 116, 80, 20
    frac = score / mx
    a0 = -math.pi / 2
    if frac >= 0.999:
        prog = (f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="url(#qgGrad)" '
                f'stroke-width="{SW}"/>')
    elif frac > 0:
        a1 = a0 + 2 * math.pi * frac
        x0, y0 = cx + R * math.cos(a0), cy + R * math.sin(a0)
        x1, y1 = cx + R * math.cos(a1), cy + R * math.sin(a1)
        large = 1 if frac > 0.5 else 0
        prog = (f'<path d="M{x0:.1f},{y0:.1f} A{R},{R} 0 {large} 1 {x1:.1f},{y1:.1f}" '
                f'stroke="url(#qgGrad)" stroke-width="{SW}" fill="none" stroke-linecap="round"/>')
    else:
        prog = ""
    # 12 个刻度齿（亮齿数=得分）
    ticks = ""
    for i in range(mx):
        ang = a0 + 2 * math.pi * (i + 0.5) / mx
        r1, r2 = R + SW / 2 + 4, R + SW / 2 + 11
        tx1, ty1 = cx + r1 * math.cos(ang), cy + r1 * math.sin(ang)
        tx2, ty2 = cx + r2 * math.cos(ang), cy + r2 * math.sin(ang)
        tc = "#e53935" if i < score else "#f0c8c8"
        tw = 3 if i < score else 2
        ticks += (f'<line x1="{tx1:.1f}" y1="{ty1:.1f}" x2="{tx2:.1f}" y2="{ty2:.1f}" '
                  f'stroke="{tc}" stroke-width="{tw}" stroke-linecap="round"/>')
    dial = (f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="#ffe9e9" stroke-width="{SW}"/>'
            f'{prog}{ticks}'
            f'<circle cx="{cx}" cy="{cy}" r="{R - SW / 2 - 6}" fill="#ffffff"/>'
            f'<text x="{cx}" y="{cy + 12}" fill="#b71c1c" font-size="46" font-weight="800" text-anchor="middle">{score}</text>'
            f'<text x="{cx}" y="{cy + 38}" fill="#b08a8a" font-size="15" text-anchor="middle">/ {mx} 分</text>')

    # —— 右：评级勋章 ——
    mcx, mcy, mr = 560, 110, 44
    medal = (f'<polygon points="{mcx - 16},{mcy - mr - 20} {mcx + 16},{mcy - mr - 20} {mcx},{mcy - mr + 6}" '
             f'fill="{gcol}" opacity="0.85"/>'
             f'<circle cx="{mcx}" cy="{mcy}" r="{mr}" fill="{gcol}"/>'
             f'<circle cx="{mcx}" cy="{mcy}" r="{mr - 5}" fill="none" stroke="#ffffff" stroke-width="2" opacity="0.55"/>'
             f'<ellipse cx="{mcx - 14}" cy="{mcy - 18}" rx="14" ry="8" fill="#ffffff" opacity="0.28"/>'
             f'<text x="{mcx}" y="{mcy + 12}" fill="#ffffff" font-size="34" font-weight="800" text-anchor="middle">{gletter}<tspan font-size="17"> 级</tspan></text>'
             f'<text x="{mcx}" y="{mcy + mr + 26}" fill="{gcol}" font-size="16" font-weight="700" text-anchor="middle">{tier}</text>')

    # —— 底：D/C/B/A 渐变色带 + 得分指针 ——
    bx, bw, by, bh = 40, 720, 218, 14
    zx = lambda v: bx + bw * v / mx  # 分值→x
    pointer = (f'<polygon points="{zx(score):.1f},{by - 3} {zx(score) - 8:.1f},{by - 15} {zx(score) + 8:.1f},{by - 15}" '
               f'fill="#b71c1c" stroke="#ffffff" stroke-width="1.5"/>'
               f'<line x1="{zx(score):.1f}" y1="{by - 3}" x2="{zx(score):.1f}" y2="{by + bh + 2}" '
               f'stroke="#b71c1c" stroke-width="2" stroke-dasharray="2,2"/>')
    zones = [("D", 0, 4, "#2e7d32"), ("C", 5, 6, "#8d6e63"),
             ("B", 7, 9, "#ef6c00"), ("A", 10, 12, "#c62828")]
    zlabels = ""
    for nm, lo, hi, col in zones:
        zc = (zx(lo) + zx(hi + 1)) / 2 if hi < mx else (zx(lo) + zx(hi)) / 2
        zlabels += (f'<text x="{zc:.1f}" y="{by + bh + 20}" fill="{col}" font-size="14" font-weight="700" text-anchor="middle">{nm}</text>'
                    f'<text x="{zc:.1f}" y="{by + bh + 35}" fill="#b08a8a" font-size="10" text-anchor="middle">{lo}–{hi} 分</text>')

    return (f'<svg width="100%" viewBox="0 0 800 272">'
            f'<defs>'
            f'<linearGradient id="qgGrad" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0%" stop-color="#ff8a80"/><stop offset="100%" stop-color="#c62828"/></linearGradient>'
            f'<linearGradient id="qzGrad" x1="0" y1="0" x2="1" y2="0">'
            f'<stop offset="0%" stop-color="#81c784"/><stop offset="{4 / mx * 100:.1f}%" stop-color="#a1887f"/>'
            f'<stop offset="{6 / mx * 100:.1f}%" stop-color="#ef6c00"/><stop offset="{9 / mx * 100:.1f}%" stop-color="#c62828"/>'
            f'<stop offset="100%" stop-color="#b71c1c"/></linearGradient>'
            f'</defs>'
            f'{dial}{medal}'
            f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="7" fill="url(#qzGrad)"/>'
            f'<rect x="{bx}" y="{by}" width="{bw}" height="4" rx="2" fill="#ffffff" opacity="0.35"/>'
            f'{pointer}{zlabels}'
            f'</svg>')


def _gauge_parts(cx, cy, R, score, fs=38):
    """半圆指针仪表盘零件（无 svg 包装）：分段色带（绿=弱/橙=中/红=强）+ 刻度 + 指针 + 百分数。
    可单独包装成 _svg_gauge，也可嵌入其他 SVG 并排布局。"""
    score = max(0, min(100, int(score)))

    def pt(v, r=None):
        r = R if r is None else r
        ang = math.pi * (1 - v / 100.0)  # 0→180°(最左) 100→0°(最右)
        return (cx + r * math.cos(ang), cy - r * math.sin(ang))

    def arc(v1, v2, col):
        a, b = pt(v1), pt(v2)
        return (f'<path d="M{a[0]:.1f},{a[1]:.1f} A{R},{R} 0 0 1 {b[0]:.1f},{b[1]:.1f}" '
                f'stroke="{col}" stroke-width="14" fill="none"/>')

    segs = arc(0, 59.5, "#a5d6a7") + arc(60.5, 79.5, "#ffcc80") + arc(80.5, 100, "#e57373")
    ticks = ""
    for v in (0, 50, 100):
        x1, y1 = pt(v, R - 20)
        x2, y2 = pt(v, R - 27)
        tx, ty = pt(v, R - 40)
        ticks += (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#b08080" stroke-width="2"/>'
                  f'<text x="{tx:.1f}" y="{ty + 4:.1f}" fill="#b08080" font-size="11" text-anchor="middle">{v}</text>')
    nx, ny = pt(score, R - 30)
    needle = (f'<line x1="{cx}" y1="{cy}" x2="{nx:.1f}" y2="{ny:.1f}" stroke="#b71c1c" stroke-width="5" stroke-linecap="round"/>'
              f'<circle cx="{cx}" cy="{cy}" r="9" fill="#b71c1c"/>'
              f'<circle cx="{cx}" cy="{cy}" r="4" fill="#fff"/>')
    col = "#2e7d32" if score < 60 else ("#ef6c00" if score < 80 else "#c62828")
    word = "弱" if score < 60 else ("中" if score < 80 else "强")
    return (f'{segs}{ticks}{needle}'
            f'<text x="{cx}" y="{cy + 40}" fill="{col}" font-size="{fs}" font-weight="800" text-anchor="middle">{score}<tspan font-size="{int(fs * 0.5)}">%</tspan></text>'
            f'<text x="{cx}" y="{cy + 58}" fill="{col}" font-size="13" font-weight="600" text-anchor="middle">七维符合度：偏{word}</text>')


def _svg_gauge(score):
    """独立半圆仪表盘（保留原接口）。"""
    return (f'<svg width="100%" viewBox="0 0 300 210">{_gauge_parts(150, 132, 92, score, fs=38)}</svg>')


def _svg_thermo(value, up):
    """温度计（横屏立体玻璃管）：跳空幅度 0-10% 横向刻度，3-8% 阴影合适区，液柱=实际幅度（向上红/向下绿）。"""
    v = max(0.0, min(10.0, abs(value)))
    x0, x1, yc, H = 58, 312, 58, 24   # 玻璃管左右端、纵向中心、管高
    L = x1 - x0
    f = v / 10.0
    mcol = "#c62828" if up else "#2e7d32"
    gid = "thR" if up else "thG"
    defs = ('<defs>'
            f'<linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="0">'
            + ('<stop offset="0%" stop-color="#a01414"/><stop offset="40%" stop-color="#e53935"/>'
               '<stop offset="65%" stop-color="#ff8a80"/><stop offset="100%" stop-color="#a01414"/>'
               if up else
               '<stop offset="0%" stop-color="#1b5e20"/><stop offset="40%" stop-color="#43a047"/>'
               '<stop offset="65%" stop-color="#a5d6a7"/><stop offset="100%" stop-color="#1b5e20"/>')
            + '</linearGradient>'
            '<linearGradient id="thGlass" x1="0" y1="0" x2="1" y2="0">'
            '<stop offset="0%" stop-color="#e6d4d4"/><stop offset="35%" stop-color="#ffffff"/>'
            '<stop offset="100%" stop-color="#dfc8c8"/></linearGradient>'
            '</defs>')
    tube = (f'<rect x="{x0}" y="{yc - H / 2}" width="{L}" height="{H}" rx="12" '
            f'fill="url(#thGlass)" stroke="#e0b0b0" stroke-width="2"/>')
    # 3-8% 合适区阴影
    bx1, bx2 = x0 + 0.3 * L, x0 + 0.8 * L
    band = f'<rect x="{bx1:.1f}" y="{yc - H / 2 + 2}" width="{bx2 - bx1:.1f}" height="{H - 4}" fill="#fde0e0" opacity="0.75"/>'
    # 液柱（自左端球泡延伸到幅度位置）
    fill_w = max(0.0, f * L)
    mercury = f'<rect x="{x0}" y="{yc - H / 2 + 4}" width="{fill_w:.1f}" height="{H - 8}" rx="8" fill="url(#{gid})"/>'
    # 左端球泡
    bulb = (f'<circle cx="{x0 - 12}" cy="{yc}" r="17" fill="url(#{gid})"/>'
            f'<circle cx="{x0 - 17}" cy="{yc - 6}" r="5" fill="#ffffff" opacity="0.4"/>')
    # 玻璃高光
    gloss = f'<rect x="{x0 + 3}" y="{yc - H / 2 + 3}" width="{L - 6}" height="4" rx="2" fill="#ffffff" opacity="0.5"/>'
    # 刻度
    ticks = ""
    for vv in range(0, 11, 2):
        xx = x0 + vv / 10.0 * L
        ticks += (f'<line x1="{xx:.1f}" y1="{yc + H / 2}" x2="{xx:.1f}" y2="{yc + H / 2 + 6}" stroke="#b08080" stroke-width="1.5"/>'
                  f'<text x="{xx:.1f}" y="{yc + H / 2 + 19}" fill="#8a5a5a" font-size="10" text-anchor="middle">{vv}%</text>')
    # 合适区标注（左上，避免与读数重叠）
    band_lab = (f'<text x="{x0}" y="{yc - H / 2 - 7}" fill="#c62828" font-size="11" text-anchor="start">'
                f'{"合适区 3-8%" if up else "幅度线 ≥3%"}</text>')
    # 实际幅度读数（固定右上角）
    readout = f'<text x="{x1}" y="{yc - H / 2 - 7}" fill="{mcol}" font-size="15" font-weight="800" text-anchor="end">{abs(value):.2f}%</text>'
    return (f'<svg width="100%" viewBox="0 0 360 96">{defs}{tube}{band}{mercury}{bulb}{gloss}{ticks}{band_lab}{readout}</svg>')


def _svg_volbar(ratio):
    """量能尺（立体玻璃管）：0-5 倍横管，液柱=实际量比，1.5-3 倍合适区虚线框，立体滑块钮标注。"""
    ratio = float(ratio)
    r = max(0.0, min(5.0, ratio))
    x0, x1, y, H = 30, 300, 42, 26
    X = lambda v: x0 + v / 5.0 * (x1 - x0)
    in_band = 1.5 <= ratio <= 3.0
    mcol = "#c62828" if in_band else "#8a5a5a"
    liq = "volR" if in_band else "volG"
    knob_edge = "#8e0e0e" if in_band else "#4e3b3b"
    defs = ('<defs>'
            '<linearGradient id="volR" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0%" stop-color="#f28b8b"/><stop offset="30%" stop-color="#e53935"/>'
            '<stop offset="100%" stop-color="#9e1010"/></linearGradient>'
            '<linearGradient id="volG" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0%" stop-color="#c4b0b0"/><stop offset="45%" stop-color="#9c8181"/>'
            '<stop offset="100%" stop-color="#6d5555"/></linearGradient>'
            '<linearGradient id="volGlass" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0%" stop-color="#e9d9d9"/><stop offset="45%" stop-color="#ffffff"/>'
            '<stop offset="100%" stop-color="#e0c8c8"/></linearGradient>'
            f'<radialGradient id="volKnob" cx="0.35" cy="0.3" r="1">'
            '<stop offset="0%" stop-color="#ffffff"/>'
            f'<stop offset="45%" stop-color="{mcol}"/>'
            f'<stop offset="100%" stop-color="{knob_edge}"/></radialGradient>'
            '</defs>')
    glass = (f'<rect x="{x0}" y="{y}" width="{x1 - x0}" height="{H}" rx="13" '
             f'fill="url(#volGlass)" stroke="#dcaeae" stroke-width="1.5"/>')
    band = (f'<rect x="{X(1.5):.1f}" y="{y + 2}" width="{X(3) - X(1.5):.1f}" height="{H - 4}" '
            f'fill="#f6c1c1" opacity="0.6"/>'
            f'<line x1="{X(1.5):.1f}" y1="{y - 6}" x2="{X(1.5):.1f}" y2="{y + H + 6}" stroke="#e09090" stroke-width="1.5" stroke-dasharray="4 3"/>'
            f'<line x1="{X(3):.1f}" y1="{y - 6}" x2="{X(3):.1f}" y2="{y + H + 6}" stroke="#e09090" stroke-width="1.5" stroke-dasharray="4 3"/>')
    lw = X(r) - (x0 + 2)
    liq_rx = 11 if lw > 22 else max(lw / 2, 2)
    liquid = (f'<rect x="{x0 + 2}" y="{y + 2}" width="{max(lw, 2):.1f}" height="{H - 4}" '
              f'rx="{liq_rx:.1f}" fill="url(#{liq})"/>')
    gloss = (f'<rect x="{x0 + 8}" y="{y + 3.5}" width="{x1 - x0 - 16}" height="5" rx="2.5" '
             f'fill="#ffffff" opacity="0.55"/>')
    kx = X(r)
    knob = (f'<circle cx="{kx:.1f}" cy="{y + H / 2}" r="12" fill="url(#volKnob)" '
            f'stroke="{knob_edge}" stroke-width="1"/>'
            f'<ellipse cx="{kx - 3.5:.1f}" cy="{y + H / 2 - 4:.1f}" rx="3.5" ry="2.2" fill="#ffffff" opacity="0.75"/>')
    ticks = "".join(
        f'<line x1="{X(v):.1f}" y1="{y + H}" x2="{X(v):.1f}" y2="{y + H + 6}" stroke="#b08080"/>'
        f'<text x="{X(v):.1f}" y="{y + H + 20}" font-size="11" fill="#8a5a5a" text-anchor="middle">{v}x</text>'
        for v in range(0, 6))
    band_lab = f'<text x="{(X(1.5) + X(3)) / 2:.1f}" y="{y - 12}" fill="#c62828" font-size="11.5" text-anchor="middle">合适区 1.5-3倍</text>'
    txt = f'{ratio:g}x' + ('' if ratio <= 5 else '（超尺）')
    rx_pos = min(max(kx, x0 + 34), x1 - 34)
    readout = f'<text x="{rx_pos:.1f}" y="{y + H + 42}" fill="{mcol}" font-size="15.5" font-weight="800" text-anchor="middle">实际 {txt}</text>'
    return f'<svg width="100%" viewBox="0 0 330 114">{defs}{glass}{band}{liquid}{gloss}{knob}{ticks}{band_lab}{readout}</svg>'


def _svg_fillmeter(p):
    """回补水位计（立式）：玻璃缸+橙色水体，水面=最新收盘，灰虚线=昨收(回补线)，色带=缺口区间。"""
    up = p["direction"] == "up"
    lo = min(p["gap_low"], p["gap_high"], p["pre_close"], p["latest_close"], p["gap_day_low"])
    hi = max(p["gap_low"], p["gap_high"], p["pre_close"], p["latest_close"], p["gap_day_high"])
    pad = (hi - lo) * 0.08 or 1
    lo, hi = lo - pad, hi + pad
    tx, tw = 78, 92
    yt, yb = 36, 200
    Y = lambda v: yb - (v - lo) / (hi - lo) * (yb - yt)
    yl = Y(p["latest_close"])
    yp = Y(p["pre_close"])
    z_top, z_bot = Y(max(p["gap_low"], p["gap_high"])), Y(min(p["gap_low"], p["gap_high"]))
    zcol = "#fde0e0" if up else "#dcefdf"
    zword = "#c62828" if up else "#2e7d32"
    defs = ('<defs>'
            '<linearGradient id="fwWater" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0%" stop-color="#ffb74d"/><stop offset="40%" stop-color="#fb8c00"/>'
            '<stop offset="100%" stop-color="#e65100"/></linearGradient>'
            '<linearGradient id="fwGlass" x1="0" y1="0" x2="1" y2="0">'
            '<stop offset="0%" stop-color="#e3d2d2"/><stop offset="30%" stop-color="#ffffff"/>'
            '<stop offset="100%" stop-color="#dcc6c6"/></linearGradient>'
            '</defs>')
    shadow = f'<ellipse cx="{tx + tw / 2}" cy="{yb + 10}" rx="{tw * 0.62:.0f}" ry="6" fill="#000000" opacity="0.08"/>'
    glass = (f'<rect x="{tx}" y="{yt}" width="{tw}" height="{yb - yt}" rx="11" '
             f'fill="url(#fwGlass)" stroke="#d8a8a8" stroke-width="1.5"/>')
    water = (f'<rect x="{tx + 3}" y="{yl:.1f}" width="{tw - 6}" height="{max(yb - 3 - yl, 2):.1f}" '
             f'rx="7" fill="url(#fwWater)"/>')
    surface = (f'<ellipse cx="{tx + tw / 2}" cy="{yl:.1f}" rx="{(tw - 6) / 2:.1f}" ry="4.5" '
               f'fill="#ffab6b"/>'
               f'<ellipse cx="{tx + tw / 2}" cy="{yl - 1.5:.1f}" rx="{(tw - 6) / 2 - 6:.1f}" ry="2" '
               f'fill="#ffd9a8" opacity="0.9"/>')
    zone = (f'<rect x="{tx + 3}" y="{z_top:.1f}" width="{tw - 6}" height="{max(z_bot - z_top, 3):.1f}" '
            f'fill="{zcol}" opacity="0.72"/>')
    preline = (f'<line x1="{tx}" y1="{yp:.1f}" x2="{tx + tw}" y2="{yp:.1f}" stroke="#8a8a8a" '
               f'stroke-width="2.5" stroke-dasharray="5 4"/>')
    gloss = (f'<rect x="{tx + 9}" y="{yt + 7}" width="13" height="{yb - yt - 14}" rx="6" '
             f'fill="#ffffff" opacity="0.42"/>')
    # 左侧价格刻度（与昨收标签太近的刻度文字跳过，避免重叠）
    ticks = ""
    for i in range(5):
        v = lo + (hi - lo) * i / 4.0
        yy = Y(v)
        skip_txt = abs(yy - yp) < 13
        ticks += (f'<line x1="{tx - 6}" y1="{yy:.1f}" x2="{tx}" y2="{yy:.1f}" stroke="#c09090" stroke-width="1.2"/>'
                  + ('' if skip_txt else
                     f'<text x="{tx - 9}" y="{yy + 3.5:.1f}" fill="#b09090" font-size="9.5" text-anchor="end">{v:.2f}</text>'))
    # 左侧：昨收=回补线
    m1 = (f'<text x="{tx - 9}" y="{yp - 6:.1f}" fill="#8a8a8a" font-size="11" font-weight="600" text-anchor="end">昨收 {p["pre_close"]}</text>'
          f'<text x="{tx - 9}" y="{yp + 8:.1f}" fill="#9e9e9e" font-size="10" text-anchor="end">（回补线）</text>')
    # 右侧：缺口区间 / 最新收盘（带指示三角）
    zmid = (z_top + z_bot) / 2
    m2 = (f'<polygon points="{tx + tw + 2},{zmid - 4:.1f} {tx + tw + 9},{zmid:.1f} {tx + tw + 2},{zmid + 4:.1f}" fill="{zword}"/>'
          f'<text x="{tx + tw + 13}" y="{zmid + 4:.1f}" fill="{zword}" font-size="11.5" font-weight="600">缺口区间</text>')
    m3 = (f'<polygon points="{tx + tw + 2},{yl - 5:.1f} {tx + tw + 10},{yl:.1f} {tx + tw + 2},{yl + 5:.1f}" fill="#ef6c00"/>'
          f'<text x="{tx + tw + 14}" y="{yl + 4.5:.1f}" fill="#ef6c00" font-size="12.5" font-weight="800">最新收盘 {p["latest_close"]}</text>')
    return (f'<svg width="100%" viewBox="0 0 330 218">{defs}{shadow}{glass}{water}{zone}'
            f'{surface}{preline}{gloss}{ticks}{m1}{m2}{m3}</svg>')


def _svg_posruler(lb):
    """120 日低位位置尺（双立体温度计）：上行=缺口前收盘位置（0%=最低），下行=区间振幅（≤35% 为横盘）。"""
    lp = max(0.0, min(100.0, lb.get("low_pos") or 0))
    rp = max(0.0, min(100.0, lb.get("range_pct") or 0))
    yt, yb = 52, 134
    Y = lambda pct: yb - pct / 100.0 * (yb - yt)
    defs = ('<defs>'
            '<linearGradient id="prR" x1="0" y1="0" x2="1" y2="0">'
            '<stop offset="0%" stop-color="#a01414"/><stop offset="40%" stop-color="#e53935"/>'
            '<stop offset="65%" stop-color="#ff8a80"/><stop offset="100%" stop-color="#a01414"/></linearGradient>'
            '<linearGradient id="prG" x1="0" y1="0" x2="1" y2="0">'
            '<stop offset="0%" stop-color="#795548"/><stop offset="45%" stop-color="#a9989a"/>'
            '<stop offset="100%" stop-color="#6d4c41"/></linearGradient>'
            '<linearGradient id="prGlass" x1="0" y1="0" x2="1" y2="0">'
            '<stop offset="0%" stop-color="#e6d4d4"/><stop offset="35%" stop-color="#ffffff"/>'
            '<stop offset="100%" stop-color="#dfc8c8"/></linearGradient>'
            '</defs>')
    body = ""
    for cx, val, t1, t2 in ((88, lp, "缺口前收盘位置", "（0%=区间最低）"),
                            (232, rp, "120日区间振幅", "（≤35% 为横盘）")):
        good = val <= 35
        liq = "prR" if good else "prG"
        ecol = "#8e0e0e" if good else "#4e3b3b"
        mcol = "#c62828" if good else "#8a5a5a"
        ly = Y(val)
        body += (
            f'<text x="{cx}" y="22" fill="#8a5a5a" font-size="11" font-weight="600" text-anchor="middle">{t1}</text>'
            f'<text x="{cx}" y="35" fill="#b09090" font-size="9.5" text-anchor="middle">{t2}</text>'
            # 玻璃管
            f'<rect x="{cx - 10}" y="{yt}" width="20" height="{yb - yt}" rx="10" '
            f'fill="url(#prGlass)" stroke="#dcb0b0" stroke-width="1.3"/>'
            # 液柱 + 球泡
            f'<rect x="{cx - 7}" y="{ly:.1f}" width="14" height="{max(yb - ly, 4):.1f}" rx="7" fill="url(#{liq})"/>'
            f'<circle cx="{cx}" cy="{yb + 11}" r="13" fill="url(#{liq})" stroke="{ecol}" stroke-width="0.8"/>'
            f'<circle cx="{cx - 4}" cy="{yb + 7}" r="3.5" fill="#ffffff" opacity="0.45"/>'
            # 管身高光
            f'<rect x="{cx - 6.5}" y="{yt + 4}" width="4.5" height="{yb - yt - 8}" rx="2.2" fill="#ffffff" opacity="0.5"/>'
            # 35% 阈值虚线（白色衬底+红线，深色液柱上也清晰可见）
            f'<line x1="{cx - 15}" y1="{Y(35):.1f}" x2="{cx + 15}" y2="{Y(35):.1f}" stroke="#ffffff" stroke-width="3.2" opacity="0.9"/>'
            f'<line x1="{cx - 15}" y1="{Y(35):.1f}" x2="{cx + 15}" y2="{Y(35):.1f}" stroke="#e53935" stroke-width="1.6" stroke-dasharray="4 3"/>'
            # 读数
            f'<text x="{cx + 20}" y="{ly + 5:.1f}" fill="{mcol}" font-size="15" font-weight="800">{val:g}%</text>'
            # 底部阴影
            f'<ellipse cx="{cx}" cy="{yb + 28}" rx="17" ry="3.5" fill="#000000" opacity="0.08"/>')
    # 35%线标签（放两管之间上方，避免与读数相撞）
    thr_lab = f'<text x="160" y="{Y(35) - 6:.1f}" fill="#c62828" font-size="10" text-anchor="middle">35%线</text>'
    return f'<svg width="100%" viewBox="0 0 330 178">{defs}{body}{thr_lab}</svg>'


def _svg_checks(hf):
    """硬性条件四枚大圆牌：绿底✔=满足 / 橙底✘=不满足（与全文 tag 色彩语义一致）。"""
    items = [("无下影线", hf["clean_gap"]), ("幅度 3-8%", hf["magnitude_ok"]),
             ("量能 1.5-3x", hf["volume_ok"]), ("前5日健康", hf["prior5_ok"])]
    cells = ""
    for i, (lab, ok) in enumerate(items):
        cx = 45 + i * 82
        col = "#2e7d32" if ok else "#ef6c00"
        mark = "✔" if ok else "✘"
        cells += (f'<circle cx="{cx}" cy="34" r="23" fill="{col}"/>'
                  f'<text x="{cx}" y="43" fill="#fff" font-size="23" font-weight="800" text-anchor="middle">{mark}</text>'
                  f'<text x="{cx}" y="80" fill="#3a3a3a" font-size="12.5" font-weight="600" text-anchor="middle">{lab}</text>')
    return f'<svg width="100%" viewBox="0 0 330 90">{cells}</svg>'


def _svg_dim_checks(box, ma, earn, ma60):
    """四维成色四枚大圆牌：绿底✔=成立 / 橙底✘=不成立（与硬性条件四圆牌同风格）。
    圆牌下方标注关键数值，图形代替表格。"""
    ma_n = ma.get("above_count", 0) or 0
    ma_t = ma.get("total", 0) or 0
    pct = box.get("pct_in_range")
    pct_txt = f"{pct}%分位" if isinstance(pct, (int, float)) else "—"
    box_txt = f" · 箱体{box.get('box_months')}月" if box.get("is_box") else ""
    _gain = ma60.get("gain_pct")
    _gain_txt = f"涨{_gain:.1f}%" if isinstance(_gain, (int, float)) else "—"
    items = [
        ("位置/低位", bool(box.get("at_low_zone") or box.get("is_box")),
         pct_txt + box_txt),
        ("站上均线", ma_n >= 4, f"{ma_n}/{ma_t} 条"),
        ("业绩驱动", bool(earn.get("is_driven")),
         (earn.get("source") or "未检出")),
        ("强势启动", bool(ma60.get("ok")),
         f"{_gain_txt}·{'站MA60' if ma60.get('above_ma60') else '未站MA60'}"),
    ]
    cells = ""
    for i, (lab, ok, val) in enumerate(items):
        cx = 62 + i * 118
        col = "#2e7d32" if ok else "#ef6c00"
        mark = "✔" if ok else "✘"
        cells += (f'<circle cx="{cx}" cy="36" r="27" fill="{col}"/>'
                  f'<text x="{cx}" y="46" fill="#fff" font-size="27" font-weight="800" text-anchor="middle">{mark}</text>'
                  f'<text x="{cx}" y="86" fill="#3a3a3a" font-size="13" font-weight="700" text-anchor="middle">{lab}</text>'
                  f'<text x="{cx}" y="105" fill="#8a5a5a" font-size="11.5" text-anchor="middle">{val}</text>')
    return f'<svg width="100%" viewBox="0 0 480 112">{cells}</svg>'


CSS = """
:root{
  --red-900:#7d1414; --red-800:#9e1b1b; --red-700:#b71c1c; --red-600:#c62828;
  --red-500:#e53935; --red-400:#ef6c6c;
  --red-50:#fdeaea; --red-100:#fbe1e1; --rose:#fdf2f1; --cream:#fffaf7;
  --ink:#2f2a28; --ink-2:#5a4a4a; --muted:#9a7a76; --line:#f1dcd9; --line-2:#f6e2df;
  --good:#c62828; --bad:#1b5e20; --mid:#e65100; --neu:#3a3a3a;
}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;background:var(--cream);color:var(--ink);padding:24px;line-height:1.78;font-size:16.5px}
.wrap{max-width:980px;margin:0 auto}
header{background:linear-gradient(135deg,#b71c1c,#e53935);border-radius:18px;padding:22px 26px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;color:#fff;box-shadow:0 6px 20px rgba(183,28,28,.22)}
header .nm{font-size:25px;font-weight:700;color:#fff}
header .cd{color:#ffe3e3;font-size:15px;margin-top:4px}
.badge{background:#fff;color:#c62828;padding:7px 15px;border-radius:20px;font-size:14px;font-weight:700;box-shadow:0 2px 6px rgba(0,0,0,.12)}
/* ===== 区块节奏：用「色阶 + 留白」制造错落，不靠重边框 ===== */
.section{padding:6px 0 0;margin:30px 0}
.section h2,.panel h2{font-size:23px;font-weight:800;color:var(--red-700);padding-left:15px;border-left:5px solid var(--red-500);line-height:1.4;margin-bottom:16px}
/* 软面板：无边框，只靠浅色底 + 圆角 + 留白分层 */
.panel{background:var(--rose);border-radius:18px;padding:24px 26px;margin:26px 0}
.panel--cream{background:var(--cream)}
.row2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media(max-width:720px){.row2{grid-template-columns:1fr}}
ul{list-style:none;padding-left:0}
ul li{padding:8px 0;border-bottom:1px dashed var(--line);font-size:16px;color:var(--ink-2)}
ul li:last-child{border-bottom:none}
.kw{display:inline-block;background:var(--red-100);color:var(--red-700);padding:3px 12px;border-radius:8px;font-size:14.5px;margin:3px 6px 3px 0}
.note{font-size:14.5px;color:var(--muted);line-height:1.7}
footer{color:#b08a8a;font-size:12px;text-align:center;margin-top:26px;line-height:1.8}
.dimg{color:var(--bad)}
.up{color:var(--good)}
/* 步骤/术语（帮助页用） */
.step{display:flex;gap:12px;margin-bottom:12px}
.dot{flex:0 0 28px;height:28px;border-radius:50%;background:var(--red-500);color:#fff;font-weight:700;display:flex;align-items:center;justify-content:center;font-size:14px}
.step-body{border-bottom:1px dashed var(--line);padding:4px 0 10px;flex:1}
.step-t{color:var(--red-700);font-weight:700;font-size:16.5px}
.step-d{font-size:15.5px;color:var(--ink-2);line-height:1.7}
.glossary .term{border-bottom:1px dashed var(--line);padding:12px 0;margin-bottom:6px}
.glossary .term-t{color:var(--red-700);font-weight:700;font-size:16.5px;margin-bottom:6px}
.glossary .term-d{font-size:15.5px;color:var(--ink-2);line-height:1.8}
.glossary .term-d b{color:var(--red-700)}
/* —— 明细表：去格线，行间只留虚线 —— */
.grade{width:100%;border-collapse:collapse;margin:6px 0;font-size:16px}
.grade th,.grade td{border:none;padding:10px 0;text-align:left;vertical-align:top;line-height:1.65;border-bottom:1px dashed var(--line)}
.grade tr:last-child td{border-bottom:none}
.grade td.kl{color:var(--muted);font-weight:600;white-space:nowrap;width:30%;padding-right:14px}
.grade td.kv{color:var(--ink)}
.grade td.kv b{color:var(--red-700)}
.grade th{color:var(--red-700);font-weight:700;border-bottom:2px solid var(--line-2)}
.grade .gA td:first-child,.grade .gB td:first-child{color:var(--good);font-weight:700}
.grade .gC td:first-child{color:var(--mid);font-weight:700}
.grade .gD td:first-child{color:var(--red-700);font-weight:700}
.fact{font-size:16px;color:var(--ink-2);line-height:1.9}
.fact b{color:var(--red-700)}
.kv{display:grid;grid-template-columns:auto 1fr;gap:6px 14px;font-size:16px;margin-top:4px}
.kv .k{color:var(--red-700);font-weight:600;white-space:nowrap}
.kv .v{color:var(--ink)}
/* 状态小药丸：语义色标签（红=涨/优 绿=跌/弱 蓝=已翻篇 橙=提示） */
.tag{display:inline-block;background:var(--red-100);color:var(--red-700);padding:4px 14px;border-radius:16px;font-size:14.5px;font-weight:600;margin:2px 6px 2px 0;white-space:nowrap}
.tag.ok{background:#e9f4ea;color:#2e7d32}
.tag.no{background:#fdf1e0;color:#d96a00}
.tag.bad{background:#e9f4ea;color:#1b5e20}
.tag.done{background:#e8f1fa;color:#1565c0}
.tag.hot{background:#fbe4e4;color:#c62828}
svg text{font-family:inherit}
.back-top{display:inline-block;background:rgba(255,255,255,.18);border:1px solid rgba(255,255,255,.65);color:#fff;text-decoration:none;padding:5px 13px;border-radius:18px;font-size:13.5px;font-weight:600;white-space:nowrap}
.back-top:hover{background:rgba(255,255,255,.32)}
.back-bottom{display:block;width:100%;max-width:440px;margin:28px auto 4px;text-align:center;background:var(--red-600);color:#fff;text-decoration:none;padding:15px 20px;border-radius:14px;font-size:17px;font-weight:700;box-shadow:0 4px 12px rgba(198,40,40,.25)}
.back-bottom:hover{background:var(--red-700)}
/* —— 顶部关键三件事：保留方框（用户指定） —— */
.hero3{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:18px 0 8px}
@media(max-width:640px){.hero3{grid-template-columns:1fr}}
.h3-card{background:#fff;border:2px solid var(--red-500);border-radius:16px;padding:20px 16px;text-align:center;box-shadow:0 4px 12px rgba(198,40,40,.08)}
.h3-card .h3-k{font-size:15.5px;color:#c62828;font-weight:700}
.h3-card .h3-v{font-size:28px;font-weight:800;margin:8px 0 5px;color:var(--red-700)}
.h3-card .h3-s{font-size:13.5px;color:#8a5a5a;line-height:1.55}
.h3-card.up{border-color:#c62828;background:linear-gradient(135deg,#fdeaea,#f9d7d7)}
.h3-card.up .h3-v{color:var(--red-700)}
.h3-card.up .h3-k{color:#c62828}
.h3-card.dn{border-color:#2e7d32;background:linear-gradient(135deg,#e6f4e6,#d5ead5)}
.h3-card.dn .h3-v{color:#1b5e20}
.h3-card.dn .h3-k{color:#2e7d32}
.h3-card.done{border-color:#1976d2;background:linear-gradient(135deg,#e6f2fc,#d3e8fa)}
.h3-card.done .h3-v{color:#1565c0}
.h3-card.done .h3-k{color:#1976d2}
.h3-card.no{border-color:#ef6c00;background:linear-gradient(135deg,#fff3e0,#ffe6c7)}
.h3-card.no .h3-v{color:#e65100}
.h3-card.no .h3-k{color:#ef6c00}
.h3-card.gA{border-color:#c62828;background:linear-gradient(135deg,#fdeaea,#f9d7d7)}
.h3-card.gA .h3-v{color:var(--red-700)}
.h3-card.gA .h3-k{color:#c62828}
.h3-card.gB{border-color:#ef6c00;background:linear-gradient(135deg,#fff3e0,#ffe6c7)}
.h3-card.gB .h3-v{color:#e65100}
.h3-card.gB .h3-k{color:#ef6c00}
.h3-card.gC{border-color:#2e7d32;background:linear-gradient(135deg,#e6f4e6,#d5ead5)}
.h3-card.gC .h3-v{color:#1b5e20}
.h3-card.gC .h3-k{color:#2e7d32}
.mini{display:flex;flex-direction:column;align-items:center}
.mini .sub{font-size:15.5px;color:#c62828;font-weight:700;margin-bottom:8px}
.bw-item{font-size:16.5px;color:var(--ink);line-height:1.85;padding:9px 0;border-bottom:1px dashed var(--line)}
.bw-item:last-child{border-bottom:none}
.bw-item b{color:var(--red-700)}
/* —— 判定依据 / 提示条：浅色底带做强调 —— */
.verdict{margin:16px 0 4px;background:#fdf3f2;border-radius:12px;padding:14px 18px}
.verdict-t{font-size:17px;color:var(--red-700);font-weight:800;margin-bottom:6px}
.verdict-body{font-size:16.5px;color:var(--ink);line-height:1.9;margin:0}
.verdict-body b{color:var(--good)}
/* —— 三段成色体检：软面板 + 编号徽章 + 左侧红条，结构一目了然 —— */
.sub{background:var(--red-50);border-left:4px solid var(--red-700);border-radius:0 14px 14px 0;padding:18px 20px;margin:18px 0}
.sub--gate{background:#fde0e0;border-left-color:var(--red-600)}
.sub-h{display:flex;align-items:center;gap:10px;font-size:19px;font-weight:800;color:var(--red-700);margin-bottom:12px;line-height:1.4}
.s-badge{flex:0 0 30px;height:30px;border-radius:50%;background:linear-gradient(135deg,#c62828,#e53935);color:#fff;font-weight:800;display:flex;align-items:center;justify-content:center;font-size:15px;box-shadow:0 2px 6px rgba(198,40,40,.3)}
/* —— 数据明细：双栏去框，块之间用粗虚线 + 红方点小标题分层 —— */
.details{display:grid;grid-template-columns:1fr 1fr;gap:8px 34px}
@media(max-width:860px){.details{grid-template-columns:1fr}}
.d-block{padding:2px 0 6px}
.d-block .d-t{font-size:18.5px;color:var(--red-700);font-weight:800;margin:14px 0 6px;padding-bottom:8px;border-bottom:2px solid var(--line-2)}
.d-block .d-t::before{content:"";display:inline-block;width:11px;height:11px;background:var(--red-500);border-radius:3px;margin-right:9px;vertical-align:middle}
.details .d-block:first-child .d-t{margin-top:0}
.d-block .note{font-size:14.5px}
.d-sub{font-size:16px;color:var(--mid);font-weight:700;margin:16px 0 6px}
.d-sub.first{margin-top:10px}
.d-row{display:flex;justify-content:space-between;align-items:baseline;gap:14px;font-size:16px;padding:9px 0;border-bottom:1px dashed var(--line);line-height:1.65}
.d-row:last-child{border-bottom:none}
.d-row .dl{color:var(--muted);white-space:nowrap;flex:0 0 auto;font-weight:600}
.d-row .dv{color:var(--ink);text-align:right}
/* 备案信息 */
.beian{margin-top:14px;padding-top:12px;border-top:1px solid var(--line);font-size:12px;color:#9a8a8a;display:flex;justify-content:center;align-items:center;flex-wrap:wrap;gap:6px 12px;line-height:1.8}
.beian a{color:#9a8a8a;text-decoration:none;display:inline-flex;align-items:center;gap:4px}
.beian a:hover{color:var(--red-700)}
.beian img{width:16px;height:16px;vertical-align:-3px}
.beian .bsep{color:#e0c8c8}
/* ===== 手机适配：延续去框化，标签在上、内容通栏，仅虚线分隔 ===== */
@media(max-width:640px){
  .grade{display:block;border-collapse:separate;border-spacing:0;margin:4px 0}
  .grade tbody{display:block;width:100%}
  .grade tr{display:block;padding:4px 0 8px;border-bottom:1px dashed var(--line)}
  .grade tr:last-child{border-bottom:none}
  .grade td{display:block;border:none;padding:0;width:100%}
  .grade td.kl{width:auto;white-space:normal;color:var(--red-700);font-weight:700;font-size:16px;margin:8px 0 3px;padding:0}
  .grade td.kv{font-size:16px;color:var(--ink)}
  .grade td.kv .tag{margin-top:4px}
  .grade th{display:none}
  .d-row{flex-wrap:wrap;gap:3px 10px}
  .d-row .dv{flex:1 1 100%;text-align:left;min-width:0}
  .kv{font-size:16px;gap:6px 10px}
  .panel{padding:18px 15px;border-radius:14px}
  .section h2,.panel h2{font-size:21px}
  .sub{padding:15px 13px}
  .sub-h{font-size:17.5px}
}
/* ===== 手机适配（学员大多手机打开） ===== */
@media(max-width:480px){
  body{padding:14px 13px;font-size:16.5px}
  header{padding:16px 14px;border-radius:12px;gap:8px}
  header .nm{font-size:22px}
  header .cd{font-size:13.5px}
  .badge{padding:5px 12px;font-size:13.5px}
  .section{margin:24px 0}
  .h3-card{padding:16px 12px}
  .h3-card .h3-v{font-size:26px}
  .h3-card .h3-s{font-size:13.5px}
  .d-row{font-size:16px}
  .d-block .d-t{font-size:17.5px}
  .bw-item{font-size:16.5px}
  .verdict{padding:13px 15px}
  .verdict-body{font-size:16px}
  .verdict-t{font-size:16.5px}
  .tag{font-size:14.5px;padding:4px 12px}
  ul li{font-size:16px}
  .back-bottom{padding:15px 16px;font-size:17px;margin-top:24px}
  footer{font-size:11.5px;margin-top:20px}
}
"""


def _render_t5(t5, extra_dims=None, hard_block=""):
    """近5个交易日缺口扫描 + 十二维成色体检（基础门槛 / 硬性条件 / 成色深度）+ 量化诊断。纯事实呈现，无引导话术。"""
    if not t5 or not t5.get("found"):
        msg = (t5 or {}).get("msg", "最近 5 个交易日未检测到跳空缺口")
        return (f'<div class="section"><h2>近5个交易日缺口扫描</h2>'
                f'<div class="verdict"><div class="verdict-t">扫描结论</div>'
                f'<p class="verdict-body">{msg}。下文「缺口与回补」等模块改以当日行情推演，'
                f'可能与真实历史缺口存在差异，请以个股实际 K 线为准。</p></div>'
                f'</div>')

    p = t5["primary"]
    up = p["direction"] == "up"
    # —— 量化诊断：量能雷区风险提示（七维雷达已按需求删除，七维明细保留在四维圆牌中）——
    trap = ""
    vt = p.get("volume_trap") or {}
    if vt.get("triggered"):
        trap = (f'<div class="verdict" style="border-color:#ffcc80;background:#fff8f0">'
                f'<div class="verdict-t" style="color:#e65100">⚠️ 量能雷区 · 风险提示</div>'
                f'<p class="verdict-body">{vt.get("detail","")}</p></div>')
    # —— 温度计/量能尺内嵌硬性筛查②③项、七维仪表并入质量评估、低位位置尺已删除 ——
    diag_block = f'{trap}'
    dir_word = "向上跳空" if up else "向下跳空"
    dir_col = "#b71c1c" if up else "#1b5e20"
    fill_col = "#1565c0" if p["filled"] else "#e65100"

    hf = p["hard_filters"]

    def _chk(ok, label, val, svg=""):
        cls = "ok" if ok else "no"
        mark = "✔" if ok else "✘"
        svg_html = f'<div style="margin:10px 2px 2px;max-width:560px">{svg}</div>' if svg else ""
        return (f'<div class="d-row" style="display:block;padding:8px 0">'
                f'<div style="display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap">'
                f'<span class="dl">{label}</span>'
                f'<span class="dv"><span class="tag {cls}">{mark} {"满足" if ok else "不满足"}</span> '
                f'{val}</span></div>'
                f'{svg_html}</div>')

    rows = ""
    rows += _chk(hf["clean_gap"], "① 无下影线",
                 f"缺口当日最低价 {p['gap_day_low']} "
                 f"{'＞' if hf['clean_gap'] else '未站上' if up else '未跌破'} 昨{'高' if up else '低'}"
                 f"（{'干净缺口' if hf['clean_gap'] else '有下影线，不干净缺口'}）")
    rows += _chk(hf["magnitude_ok"], "② 幅度 3%–8%",
                 f"跳空幅度 {p['open_pct']:+.2f}%（{'向上' if up else '向下'}）",
                 svg=_svg_thermo(p['open_pct'], up))
    rows += _chk(hf["volume_ok"], "③ 量能 1.5–3 倍",
                 f"缺口当日量比 {p['volume_ratio']}（前 5 日均量对比）",
                 svg=_svg_volbar(p['volume_ratio']))
    rows += _chk(hf["prior5_ok"], "④ 前5日无连板/涨幅<25%",
                 p["prior5"]["detail"])
    all_pass = hf["all_pass"]
    verdict_tag = ('<span class="tag ok">✔ 四项全部满足</span>'
                   if all_pass else '<span class="tag no">✘ 存在不满足项</span>')
    checks = _svg_checks(hf)

    prior = p["prior5"]
    # ========== 四维成色体检（位置/箱体 · 站上均线 · 业绩驱动 · 强势启动），大圆牌图标化 ==========
    _ed = extra_dims or {}
    _box = _ed.get("box") or {}
    _ma = _ed.get("ma") or {}
    _earn = _ed.get("earnings") or {}
    _ma60 = _ed.get("ma60_line") or {}
    dim_block = ""
    if _ed:
        _driven = bool(_earn.get("is_driven"))
        _low_box = bool(_box.get("at_low_zone") or _box.get("is_box"))
        _ma_strong = (_ma.get("above_count", 0) or 0) >= 4
        _strong = bool(_ma60.get("ok"))
        _hit = sum([_driven, _low_box, _ma_strong, _strong])
        _combo_tag = ("四维共振" if _hit >= 4 else ("三维共振" if _hit == 3 else ("二维共振" if _hit == 2 else "单项支撑")))
        _combo_cls = "ok" if _hit >= 2 else "no"
        _pct = _box.get("pct_in_range")
        _box_pos = ("相对低位" if _box.get("at_low_zone")
                    else ("高位区" if (isinstance(_pct, (int, float)) and _pct > 70) else "中性"))
        _ma_above = _ma.get("above_periods") or []
        _g = _ma60.get("gain_pct")
        _gain_txt = (f"当日涨幅 {_g}%" if isinstance(_g, (int, float)) else "")
        _strong_sep = "、" if (_g is not None) else ""
        _detail_lines = (
            f'<div class="d-row"><span class="dl">① 位置 / 箱体</span>'
            f'<span class="dv">{_box_pos}'
            f'{"（" + str(_pct) + "% 分位）" if isinstance(_pct, (int, float)) else ""}；'
            f'{_box.get("verdict") or "—"}</span></div>'
            f'<div class="d-row"><span class="dl">② 站上均线</span>'
            f'<span class="dv">{_ma.get("above_count", 0)}/{_ma.get("total", 0)} 条'
            f'{"（" + "、".join(f"MA{x}" for x in _ma_above) + "）" if _ma_above else ""}；'
            f'{_ma.get("verdict") or "—"}</span></div>'
            f'<div class="d-row"><span class="dl">③ 业绩驱动</span>'
            f'<span class="dv">{"是（" + (_earn.get("source") or "") + "：" + (_earn.get("signal") or "") + "）" if _driven else "否"}；'
            f'{_earn.get("verdict") or "—"}</span></div>'
            f'<div class="d-row"><span class="dl">④ 强势启动</span>'
            f'<span class="dv">'
            f'{"达标" if _strong else "未达标"}'
            f'（股价 {_ma60.get("close")} {"站上" if _ma60.get("above_ma60") else "低于"} 60日线 {_ma60.get("ma60")}'
            f'{_strong_sep}'
            f'{_gain_txt}）；'
            f'{_ma60.get("verdict") or "—"}</span></div>')
        _combo = {4: "四维共振：低位/箱体 + 多均线站上 + 业绩驱动 + 强势启动（站上60日线且涨幅>3%）四项同时成立，缺口成色极佳；历史同结构中此类缺口后续走强的相对概率更高。",
                  3: "三维共振：四项中已达成三项，缺口成色偏优，后续走强的相对概率高于普通缺口；可结合其他维度综合观察。",
                  2: "二维共振：缺口成色偏优，后续走强的相对概率高于普通缺口；可结合其他维度综合观察。",
                  }.get(_hit, "单项支撑：缺口成色中性，暂未形成多重共振，后续走势需结合更多维度判断。")
        dim_block = f'''
  <div class="sub">
    <div class="sub-h"><span class="s-badge">3</span>十二维成色体检（成色深度检查）&nbsp;<span class="tag {_combo_cls}">{_combo_tag}</span></div>
    <div style="margin:8px 0 2px">{_svg_dim_checks(_box, _ma, _earn, _ma60)}</div>
    <div style="margin-top:10px">{_detail_lines}</div>
    <p class="note" style="margin-top:10px">{_combo}</p>
  </div>'''

    extra = ""
    gil = t5.get("gaps_in_window", [])
    others = [g for g in gil if g["day"] != p["day"]]
    if others:
        items = "".join(
            f'<div class="bw-item">{g["day"]}（距今 {g["days_ago"]} 日）：'
            f'{("向上" if g["direction"]=="up" else "向下")}跳空 {g["open_pct"]:+.2f}%，'
            f'{g["fill_desc"]}，{"无下影线" if g["clean_gap"] else "有下影线"}</div>'
            for g in others)
        extra = f'<div class="d-sub first">窗口内其他缺口（共 {len(others)} 个）</div>{items}'

    return f'''
<div class="section">
  <h2>十二维成色体检</h2>
  <p class="note" style="margin:-2px 0 14px">缺口形成于 <b>{p['day']}</b>（距今 {p['days_ago']} 个交易日），{dir_word} <b style="color:{dir_col}">{p['open_pct']:+.2f}%</b>，缺口当日量比 <b>{p['volume_ratio']}</b>。以下为硬性条件检查、基础门槛检查、成色深度检查与量化诊断。</p>
  {hard_block}
  <div class="sub">
    <div class="sub-h"><span class="s-badge">2</span>十二维成色体检（基础门槛检查）&nbsp;{verdict_tag}</div>
    <div style="margin:8px 0 2px">{checks}</div>
    <div style="margin-top:10px">{rows}</div>
    <p class="note" style="margin-top:10px">缺口区间：{p['zone']}；{'无下影线（干净缺口，最低价未回填昨高/昨低）' if p['clean_gap'] else '有下影线（不干净缺口，当日已部分回补）'}。前 5 日核查：最长连续涨停 {prior["consecutive_limit_up"]} 次、累计涨幅 {prior["cum_return_pct"]:+.1f}%。</p>
  </div>
  {dim_block}
  {diag_block}
  {extra}
</div>
'''


def build_report_html(result, quote, position_data, event_data, board_data, code) -> str:
    gap = result.get("gap", {})
    gtype = result.get("gap_type", {})
    quality = result.get("quality_score", {})
    obs = result.get("observation", {})
    reasoning = gtype.get("reasoning", {})
    data_source = result.get("_data_source", "live")
    metrics = result.get("_metrics", {}) or {}
    # 无缺口闸门：近5日扫描未发现真实缺口时，整体降级为「无缺口」展示，不给评分
    no_gap = bool(result.get("no_gap"))

    name = result.get("stock_name") or quote.get("name", "未知")
    analysis_time = result.get("analysis_time", "")
    open_p = gap.get("open_price", 0)
    pre = gap.get("pre_close", 0)
    price = gap.get("current_price", 0)
    high = gap.get("high", 0)
    low = gap.get("low", 0)
    amp = gap.get("amplitude", 0)
    level = gap.get("level", "")
    direction = gap.get("direction", "")
    # T-5 主缺口：覆盖当日 quote，作为主结论锚点（修正「当日盘中下影线误判已回补」问题）
    t5 = result.get("t5_gap") or {}
    t5_primary = t5.get("primary") if t5.get("found") else None
    if t5_primary:
        open_p = t5_primary.get("open_price", open_p)
        pre = t5_primary.get("pre_close", pre)
        high = t5_primary.get("gap_day_high", high)
        low = t5_primary.get("gap_day_low", low)
        price = t5_primary.get("latest_close", price)
        amp = t5_primary.get("open_pct", amp)
        direction = "高开" if t5_primary.get("direction") == "up" else "低开"
        level = ("显著跳空" if abs(amp) >= 3 else ("中等跳空" if abs(amp) >= 0.5 else "微弱跳空"))
    pct = position_data.get("percentile", 50)
    pos_level = position_data.get("position_level", "")
    gtype_name = gtype.get("type", "未知")
    overall = quality.get("overall", "")
    score = quality.get("total_score", 0)
    mx = quality.get("max_score", 12)
    event_type = event_data.get("event_type", "未知")
    evkw = event_data.get("matched_keywords", []) or []

    # 四维雷达
    es = _LEVEL_MAP.get(quality.get("event_support", "低"), 30)
    sf = _LEVEL_MAP.get(quality.get("structure_fit", "低"), 30)
    gfr = quality.get("gap_fill_risk", "中")
    gfr_val = {"高": 30, "中": 60, "低": 90}.get(gfr, 60)
    ic = _LEVEL_MAP.get(quality.get("intraday_continuity", "低"), 30)
    dims = [
        ("事件支撑", es, quality.get("event_support", "低")),
        ("结构契合", sf, quality.get("structure_fit", "低")),
        ("抗回补能力", gfr_val, f"回补风险{gfr}"),
        ("日内延续", ic, quality.get("intraday_continuity", "低")),
    ]

    svg_gap, gap_note = _svg_gap_diagram(open_p, pre, price, high, low)  # 已从页面移除，保留变量避免下游引用报错

    # 推理链
    evidence = reasoning.get("evidence_chain", []) or []
    steps = ""
    for i, ev in enumerate(evidence):
        if "：" in ev:
            t, d = ev.split("：", 1)
        else:
            t, d = f"依据 {i+1}", ev
        steps += (f'<div class="step"><div class="dot">{i+1}</div>'
                  f'<div class="step-body"><div class="step-t">{t}</div>'
                  f'<div class="step-d">{d}</div></div></div>')
    # conclusion 原字段含引导性措辞，已弃用，改用语事实小结（见下方 fact_summary）

    evkw_html = "".join(f'<span class="kw">{k}</span>' for k in evkw) or '<span class="note">未匹配到明确事件关键词</span>'

    # 事件面：按「订单面 / 资金面 / 评级面」分类罗列（仅罗列标签，不判断方向）
    kw_map = {
        "订单利好": ("订单面", "hot"), "订单利空": ("订单面", "bad"),
        "资金流入": ("资金面", "hot"), "资金流出": ("资金面", "bad"),
        "评级上调": ("评级面", "hot"), "评级下调": ("评级面", "bad"),
    }
    _cats = {}
    for k in evkw:
        label, cls = kw_map.get(k, ("其他面", "no"))
        _cats.setdefault(label, []).append((k, cls))
    if _cats:
        _parts = []
        for _cat, _items in _cats.items():
            _tags = " ".join('<span class="tag %s">%s</span>' % (_cls, _k) for _k, _cls in _items)
            _parts.append('<div class="d-row"><span class="dl">%s</span><span class="dv">%s</span></div>' % (_cat, _tags))
        event_list_html = "".join(_parts)
    else:
        event_list_html = '<p class="note">未从公开资讯中匹配到明确的事件标签。</p>'
    _ev_type = event_data.get("event_type", "未知")
    _ev_conf = event_data.get("confidence", "—")
    _ev_str = event_data.get("event_strength", "—")

    down = direction == "低开"
    gap_word = "向下跳空" if down else ("向上跳空" if direction == "高开" else "横向")
    # 跳空幅度颜色：负（向下跳空）=深绿提示，正（向上跳空）=红
    amp_col = _BAD if (isinstance(amp, (int, float)) and amp < 0) else _GOOD
    amp_signed = f"{amp:+.2f}%" if isinstance(amp, (int, float)) else f"{amp}%"

    # 评分环大白话（纯事实描述，无引导）——分条呈现，老年学员逐条读
    tier_map = {"A": "强势档", "B": "偏强档", "C": "中性档", "D": "弱势档"}
    tier = tier_map.get(overall.split("（")[0].strip(), "")
    # 颜色语义：红=好，橙=中，深绿=偏弱
    _gletter = (overall.split("（")[0].strip() or " ")[0]
    grade_cls = {"A": "gA", "B": "gB"}.get(_gletter, "gC" if _gletter in ("C", "D") else "")
    _lvl_col = {"高": _GOOD, "中": _MID, "低": _BAD}
    _score_col = _GOOD if score / mx >= 0.75 else (_MID if score / mx >= 0.5 else _BAD)
    _gfr_col = {90: _GOOD, 60: _MID, 30: _BAD}.get(gfr_val, _NEU)
    _ic_col = {90: _GOOD, 60: _MID, 30: _BAD}.get(ic, _NEU)
    gfr_word = {"高": "偏低（易回补）", "中": "中等", "低": "偏高（难回补）"}.get(gfr, "")
    ic_word = {90: "偏高", 60: "中等", 30: "偏低"}.get(ic, "中等")
    big_word = (
        f'<div class="bw-item">1、综合得分 <b style="color:{_score_col}">{score} / {mx} 分</b>，'
        f'评级 <b style="color:{_score_col}">{overall}</b>，属「{tier}」。</div>'
        f'<div class="bw-item">2、事件支撑：<b style="color:{_lvl_col.get(quality.get("event_support","低"), _NEU)}">{quality.get("event_support","低")}</b>'
        f'——{"有明确消息或事件当天带动" if quality.get("event_support","低")=="高" else ("当天有一定消息面配合" if quality.get("event_support","低")=="中" else "当天没有明显消息或事件带动，多为情绪性跳动")}。</div>'
        f'<div class="bw-item">3、结构契合：<b style="color:{_lvl_col.get(quality.get("structure_fit","低"), _NEU)}">{quality.get("structure_fit","低")}</b>'
        f'——{quality.get("structure_fit_detail") or "位置数据不足，按一般情形看待"}。</div>'
        f'<div class="bw-item">4、抗回补能力：<b style="color:{_gfr_col}">{gfr_val}/100（{gfr_word}）</b>'
        f'——{quality.get("gap_fill_detail") or "分数越高，这个缺口越不容易被补掉"}。</div>'
        f'<div class="bw-item">5、日内延续：<b style="color:{_ic_col}">{ic_word}</b>'
        f'——{"当天收盘比开盘位置好，盘中走得强" if ic==90 else ("当天盘中表现一般" if ic==60 else "当天盘中走弱")}。</div>'
    )

    # ---------- 新区块数据（重构为表格行，便于表格化高密度呈现） ----------
    m_status = metrics.get("gap_status", {})
    m_vol = metrics.get("volume", {})
    m_three = metrics.get("three_type", {})
    m_hist = metrics.get("hist_stats", {})
    m_tac = metrics.get("tactical", {})

    status_rows, three_rows, vol_rows, hist_rows, recent_rows, tac_rows = [], [], [], [], [], []

    # 回补 + 收盘定位（优先用 T-5 主缺口，避免当日 quote 误判「已回补」）
    # ——缺口来源/区间/干净程度已在「十二维成色体检」与扫描导语中展示，明细总表不再重复；仅保留无 T-5 数据时的兜底
    if t5_primary:
        status_rows = []
    elif m_status:
        gap_lo = m_status.get("gap_low", 0)
        gap_hi = m_status.get("gap_high", 0)
        status_rows = [
            ("缺口区间", f"昨收与今开之间<br>{gap_lo:.2f} ～ {gap_hi:.2f}"),
            ("收盘 / 现价站位", m_status.get("close_position", "")),
        ]
    else:
        status_rows = [("回补状态", "历史数据不足，无法判定回补状态与收盘定位。")]

    # —— 十二维成色体检（硬性条件检查）：跳空方向 / 回补状态 / 跳空类型 / 缺口定性 ——
    others = [g for g in (t5.get("gaps_in_window") or [])
              if not (t5_primary and g.get("day") == t5_primary.get("day"))]
    if t5_primary:
        _dir_ok = t5_primary.get("direction") == "up"
        _hdir = "向上跳空" if _dir_ok else "向下跳空"
        _hdir_col = _GOOD if _dir_ok else _BAD
        _dir_tag = f'<span class="tag {"ok" if _dir_ok else "no"}">{"✔" if _dir_ok else "✘"}</span>'
        _days = t5_primary.get("days_ago", 0)
        _unfilled = not t5_primary.get("filled")
        if _unfilled and _days >= 3:
            _hfill_tag = '<span class="tag ok">✔ 达标</span>'
            _hfill_note = f"已未回补 {_days} 个交易日，满足「至少 3–5 天未回补」要求"
        elif _unfilled:
            _hfill_tag = '<span class="tag hot">△ 未满 3 日</span>'
            _hfill_note = f"当前未回补，距今仅 {_days} 个交易日；要求至少 3–5 天未回补，暂未达标、继续观察"
        else:
            _hfill_tag = '<span class="tag no">✘ 已回补</span>'
            _hfill_note = f"缺口已回补（{t5_primary.get('fill_desc','')}），不满足未回补条件"
        _others_txt = ""
        if others:
            _o = "；".join(
                f"{g['day']}（距今 {g['days_ago']} 日）{'向上' if g['direction']=='up' else '向下'}跳空 {g['open_pct']:+.2f}%，{g['fill_desc']}"
                for g in others)
            _others_txt = f"<br>近 5 个交易日内还有其他缺口：{_o}"
        _h4 = (f'<span class="tag hot">{m_three.get("type", "普通跳空")}</span><br>'
               f'判定依据：{m_three.get("reason", "")}') if m_three else "数据不足，无法判定缺口类型。"
        # ③ 跳空类型：事件驱动时附上具体新闻/公告标题
        _etype_txt = ""
        if gtype.get("has_event_drive"):
            _news_items = []
            for _n in (result.get("_news") or []):
                _t = (_n.get("title") or "").replace("\n", " ").strip()
                if not _t:
                    continue
                # 过滤公告正文原文（以「证券代码」开头或含公告编号的原始公告体）
                if _t.startswith("证券代码") or "公告编号：" in _t[:30]:
                    continue
                if len(_t) > 52:
                    _t = _t[:52] + "…"
                _news_items.append((_n.get("date", ""), _n.get("source", ""), _t))
            if _news_items:
                _news_html = "".join(
                    f'<div style="margin-top:5px">· <b>{_d}</b>（{_s}）：{_t}</div>'
                    for _d, _s, _t in _news_items[:4])
                _etype_txt = (f'<span class="tag">{gtype_name}</span>（有事件驱动）'
                              f'<div style="margin-top:6px;color:#6d4c41;font-size:14px;font-weight:600">近两日相关消息：</div>{_news_html}')
            else:
                _etype_txt = f'<span class="tag">{gtype_name}</span>（有事件驱动，暂未抓取到具体新闻标题）'
        else:
            _etype_txt = f'<span class="tag">{gtype_name}</span>（无事件驱动）'
        hard_block = f'''
  <div class="sub sub--gate">
    <div class="sub-h"><span class="s-badge">1</span>十二维成色体检（硬性条件检查）</div>
    {_kv_table([
        ("① 跳空方向", f'{_dir_tag} <b style="color:{_hdir_col}">{_hdir}</b>'),
        ("② 回补状态", f'{_hfill_tag} {_hfill_note}<br>缺口形成于 <b>{t5_primary.get("day","")}</b>{_others_txt}'),
        ("③ 跳空类型", _etype_txt),
        ("④ 缺口定性", _h4),
    ])}
  </div>'''
    else:
        hard_block = ""

    # —— 数据明细总表新增可视化：近 60 日位置 / 历史缺口 / 事件面 ——
    posbar_html = _svg_posbar60(pct, pos_level)

    if m_hist and m_hist.get("count", 0) > 0:
        _hdir_word = "向上突破跳空" if (m_status.get("direction") == "up" if m_status else True) else "向下跳空"
        hist_html = (f'<div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap">'
                     f'<span class="tag hot">近一年 {_hdir_word} {m_hist.get("count")} 次</span>'
                     f'{_svg_fillbar(m_hist.get("fill_rate"))}</div>'
                     f'<div style="margin-top:4px;font-size:13.5px;color:#3a3a3a">'
                     f'回补后 5 日均波动 {_fmt_pct_col(m_hist.get("filled_ret"))}'
                     f'　·　未回补 5 日均波动 {_fmt_pct_col(m_hist.get("unfilled_ret"))}</div>'
                     f'<p class="note" style="margin:6px 0 0">以上为该股自身历史同向跳空的统计结果，反映该缺口在此前相似情形下的演化概率。</p>')
    else:
        hist_html = '<p class="note">近一年未出现同向跳空，暂无历史统计样本。</p>'

    _ev_str_cls = {"强": "hot", "中": "done", "弱": "bad"}.get(_ev_str, "")
    _ev_tags = "".join(f'<span class="tag hot">{k}</span>' for k in evkw) or '<span class="note">未匹配到事件关键词</span>'
    event_html = (f'<span class="tag {_ev_str_cls}">事件强度：{_ev_str}</span>'
                  f'<span class="tag done">置信度：{_ev_conf}</span>'
                  f'<span style="display:block;margin-top:6px">{_ev_tags}</span>')

    # 最近一次缺口（持久未补标注，对应花无缺主图指标）
    # ——方向/区间/形成日期/回补状态已在「十二维成色体检（硬性条件检查）」展示，明细总表不再重复；
    #    仅保留明细独有的「更早保留缺口」与无数据兜底
    m_recent = metrics.get("recent_gap", {})
    if m_recent and m_recent.get("found"):
        recent_rows = []
        nu = m_recent.get("nearest_unfilled")
        if nu and (nu.get("day") != m_recent.get("day")
                   or nu.get("direction") != m_recent.get("direction")):
            nu_dir = {"up": "向上", "down": "向下"}.get(nu.get("direction"), "")
            _nucol = _GOOD if nu.get("direction") == "up" else _BAD
            recent_rows.append(("更早保留缺口",
                f'<b style="color:{_nucol}">{nu_dir}跳空</b><br>{nu.get("zone","")}<br>'
                f'形成于 {nu.get("day","")}，距今 {nu.get("days_ago",0)} 个交易日'))
    elif m_recent:
        recent_rows = [("最近缺口", m_recent.get("msg", "历史数据不足，无法定位最近一次缺口。"))]
    else:
        recent_rows = [("最近缺口", "历史数据不足，无法定位最近一次缺口。")]

    # 战法链接
    if m_tac:
        by = m_tac.get("big_yang", [])
        if by:
            yang_txt = "；".join(f"前 {len(m_tac.get('big_yang'))-i} 日出现 +{d['ret']}% 大阳线（{d['day']}）" for i, d in enumerate(by))
            yang_html = f'<span class="tag hot">主力的脚印</span> {yang_txt}'
        else:
            yang_html = '<span class="tag bad">未出现</span> 前 1–3 日未出现 ≥7% 大阳线'
        if m_tac.get("break_high"):
            brk = f'<span class="tag hot">创阶段新高</span> 当日最高超越前 60 日最高 {m_tac.get("max60",0):.2f}'
        elif m_tac.get("break_low"):
            brk = f'<span class="tag bad">创阶段新低</span> 当日最低跌破前 60 日最低 {m_tac.get("min60",0):.2f}'
        else:
            brk = '<span class="tag hot">未突破</span> 当日未突破前 60 日高低点'
        tac_rows = [
            ("大阳线痕迹", yang_html),
            ("关键位突破", brk),
        ]
    else:
        tac_rows = [("战法链接", "战法链接数据不足。")]

    # 事实小结（纯事实拼装，不引用原模型 conclusion，避免引导性措辞）
    _fill = m_status.get("fill_desc", "") if m_status else ""
    _cpos = m_status.get("close_position", "") if m_status else ""
    _three = m_three.get("type", "") if m_three else ""
    if t5_primary:
        _fill = t5_primary.get("fill_desc", _fill)
        fact_summary = (f"{gap_word} <b style='color:{amp_col}'>{amp_signed}</b>（今开 {open_p} / 昨收 {pre}），"
                        f"形成于 {t5_primary.get('day','')}，当前{_fill}；"
                        f"三类定性为「{_three}」。")
    else:
        fact_summary = (f"{gap_word} <b style='color:{amp_col}'>{amp_signed}</b>（今开 {open_p} / 昨收 {pre}），"
                        f"当前{_fill}、收盘{_cpos}，评级 {overall}；"
                        f"三类定性为「{_three}」。")
    if no_gap:
        _dk = "高开" if direction == "高开" else ("低开" if direction == "低开" else "平开")
        fact_summary = (f"近5个交易日未检测到跳空缺口。当日{_dk} <b style='color:{amp_col}'>{amp_signed}</b>"
                        f"（今开 {open_p} / 昨收 {pre}），开盘价未开在昨日最高/最低价之外，"
                        f"属普通开盘，不构成缺口，因此不做缺口质量评分。")

    # 关键三件事（顶部单独拎出，给老年学员一眼看重点）
    # 颜色语义：向下=绿卡 / 向上=红卡；已回补=蓝卡 / 未回补=橙卡；质量 A=红 / B=橙 / C·D=绿
    _filled = bool(m_status and m_status.get("filled"))
    hero_dir = gap_word
    hero_fill = "已回补" if _filled else ("未回补" if m_status else "—")
    hero_fill_short = (m_status.get("fill_desc", "") if m_status else "暂无历史数据，无法判定")
    dir_cls = "dn" if direction == "低开" else ("up" if direction == "高开" else "")
    fill_cls = "done" if (m_status and _filled) else ("no" if m_status else "")
    # 关键三件事②以 T-5 主缺口的回补状态为准（修正当日 quote 误判）
    if t5_primary:
        _filled = bool(t5_primary.get("filled"))
        hero_fill = t5_primary.get("fill_desc", "—")
        hero_fill_short = f"缺口形成于 {t5_primary.get('day','')}（距今 {t5_primary.get('days_ago',0)} 个交易日）"
        fill_cls = "done" if _filled else "no"

    # 质量评估块（圆环仪表 + 勋章 + 七维符合度半圆仪表 三图并排 + 色带 + 大白话解读 + 判定依据）
    _composite = t5_primary.get("composite") if t5_primary else None
    svg_score = _svg_scorebar(score, mx, overall, tier, composite=_composite)
    if no_gap:
        quality_html = f'''
<div class="section panel">
  <h2>综合质量评分</h2>
  <p class="note">近5个交易日<b style="color:#c62828">未检测到跳空缺口</b>（缺口认定标准：开盘价开在昨日最高价之上，或昨日最低价之下）。当日的高开/低开只是普通开盘行为，不构成缺口，因此本轮<b style="color:#c62828">不做缺口质量评分</b>。</p>
  <div class="verdict">
    <div class="verdict-t">判定依据 · 一句话总结</div>
    <p class="verdict-body">{fact_summary}</p>
  </div>
</div>
'''
    else:
        quality_html = f'''
<div class="section panel">
  <h2>综合质量评分</h2>
  <div class="mini">{svg_score}</div>
  <div style="margin-top:14px">
    <p class="note" style="margin-bottom:6px"><b style="color:#c62828">大白话解读：</b></p>
    {big_word}
    <p class="note" style="margin-top:10px">分档规则：A(10–12) / B(7–9) / C(5–6) / D(0–4)，分越高缺口越干净越强。</p>
  </div>
  <div class="verdict">
    <div class="verdict-t">判定依据 · 一句话总结</div>
    <p class="verdict-body">{fact_summary}</p>
  </div>
</div>
'''

    # 近5个交易日缺口扫描 + 十二维成色体检（合并区块，图标化）
    t5_html = _render_t5(t5, metrics.get("extra_dims"), hard_block=hard_block)

    # 顶部三张结论卡：无缺口时整体降级，不展示方向/回补/评级
    if no_gap:
        hero_cards = '''
  <div class="h3-card">
    <div class="h3-k">① 缺口方向</div>
    <div class="h3-v">无缺口</div>
    <div class="h3-s">近5个交易日未出现跳空</div>
  </div>
  <div class="h3-card">
    <div class="h3-k">② 补上了没</div>
    <div class="h3-v">—</div>
    <div class="h3-s">无缺口，无需判定回补</div>
  </div>
  <div class="h3-card">
    <div class="h3-k">③ 质量好不好</div>
    <div class="h3-v">不评分</div>
    <div class="h3-s">无缺口不参与评级</div>
  </div>'''
    else:
        hero_cards = f'''
  <div class="h3-card {dir_cls}">
    <div class="h3-k">① 缺口方向</div>
    <div class="h3-v">{hero_dir}</div>
    <div class="h3-s">{level}</div>
  </div>
  <div class="h3-card {fill_cls}">
    <div class="h3-k">② 补上了没</div>
    <div class="h3-v">{hero_fill}</div>
    <div class="h3-s">{hero_fill_short}</div>
  </div>
  <div class="h3-card {grade_cls}">
    <div class="h3-k">③ 质量好不好</div>
    <div class="h3-v">{overall}</div>
    <div class="h3-s">{tier}</div>
  </div>'''

    html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{name} {code} 跳空缺口可视化分析</title>
<style>{CSS}</style></head>
<body><div class="wrap">

<header>
  <a href="/" target="_top" class="back-top">← 返回首页</a>
  <div><div class="nm">{name} <span style="color:#ffe3e3;font-size:15px;font-weight:600">{code}</span></div>
  <div class="cd">跳空缺口可视化分析 · {analysis_time}</div></div>
  <div class="badge">{'无跳空缺口' if no_gap else f'质量评级 {overall}'}</div>
</header>

<div class="hero3">
  {hero_cards}
</div>

{quality_html}

{t5_html}

<div class="section panel">
  <h2>其他数据补充</h2>
  <div class="details">
    <div class="d-block">
      <div class="d-t">缺口概况</div>
      {_kv_table(status_rows) if status_rows else ''}
      <div class="d-sub">近 60 日位置</div>
      {posbar_html}
      <div class="d-sub">历史缺口（3–5 日观察窗）</div>
      {hist_html}
      <div class="d-sub">事件面</div>
      {event_html}
    </div>
    <div class="d-block">
      <div class="d-t">{'最近缺口 &amp; 战法' if recent_rows else '战法链接'}</div>
      {_kv_table(recent_rows + tac_rows) if (recent_rows or tac_rows) else ''}
    </div>
  </div>
</div>

<footer>
  数据来源：腾讯财经实时行情接口（本次：{data_source}）· 历史数据：新浪财经日K · 分析模型：跳空缺口解读 skill v1.0<br>
  以上内容为AI生成的公开数据整理，仅供参考，不构成任何投资建议。股市有风险，投资决策请自行判断，或咨询持牌证券投资咨询机构。
</footer>

<!-- 备案信息由站点页脚（templates/index.html）统一展示，报告内不再重复，避免双重备案 -->

<a href="/" target="_top" class="back-bottom">← 返回查询其他个股</a>

</div></body></html>"""
    return html
