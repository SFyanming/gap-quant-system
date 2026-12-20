"""
HTML报告生成器
生成深色金融风风格的完整HTML报告，含详细推理展示
"""
import os
from datetime import datetime


def generate_html(analysis_result: dict, stock_code: str, output_dir: str = "output") -> str:
    """
    生成完整HTML报告

    Args:
        analysis_result: analyze_gap.analyze 返回的结构化结果
        stock_code: 股票代码
        output_dir: 输出目录

    Returns:
        生成的HTML文件路径
    """
    os.makedirs(output_dir, exist_ok=True)

    gap = analysis_result.get("gap", {})
    gap_type = analysis_result.get("gap_type", {})
    quality = analysis_result.get("quality_score", {})
    observation = analysis_result.get("observation", {})
    stock_name = analysis_result.get("stock_name", "")
    reasoning = gap_type.get("reasoning", {})

    amplitude = gap.get("amplitude", 0)
    direction = gap.get("direction", "平开")
    level = gap.get("level", "平开")
    open_price = gap.get("open_price", 0)
    pre_close = gap.get("pre_close", 0)
    current_price = gap.get("current_price", 0)
    volume = gap.get("volume", 0)

    gap_type_name = gap_type.get("type", "未知")
    gap_type_detail = gap_type.get("detail", "")
    # 格式化详细推理（换行转HTML）
    gap_type_detail_html = gap_type_detail.replace("\n", "<br>")

    overall = quality.get("overall", "C（一般缺口）")
    event_support = quality.get("event_support", "中")
    structure_fit = quality.get("structure_fit", "中")
    gap_fill_risk = quality.get("gap_fill_risk", "中")
    intraday_continuity = quality.get("intraday_continuity", "中")
    total_score = quality.get("total_score", 6)
    max_score = quality.get("max_score", 12)

    confirm_signals = observation.get("confirm_signals", [])
    weak_signals = observation.get("weak_signals", [])
    conclusion = observation.get("conclusion", "")

    # 推理数据
    evidence_chain = reasoning.get("evidence_chain", [])
    risk_factors = reasoning.get("risk_factors", [])
    confidence_label = reasoning.get("confidence", "中")
    event_analysis = reasoning.get("event_analysis", {})
    position_context = reasoning.get("position_context", {})
    amplitude_analysis = reasoning.get("amplitude_analysis", {})
    market_context = reasoning.get("market_context", {})

    score_map = {"高": 90, "中": 55, "低": 20}
    radar_data = {
        "事件支撑": score_map.get(event_support, 50),
        "结构配合": score_map.get(structure_fit, 50),
        "回补风险": score_map.get(gap_fill_risk, 50),
        "日内延续": score_map.get(intraday_continuity, 50),
    }

    overall_color = "#4CAF50" if overall.startswith("A") else \
                    "#2196F3" if overall.startswith("B") else \
                    "#FF9800" if overall.startswith("C") else "#f44336"

    confidence_color = {"高": "#4CAF50", "中": "#FF9800", "低": "#f44336"}.get(confidence_label, "#8899aa")

    # 构建推理证据HTML
    evidence_html = ""
    for i, ev in enumerate(evidence_chain):
        evidence_html += f'<div class="evidence-item">{i+1}. {ev}</div>\n'

    # 构建风险因素HTML
    risk_html = ""
    for rf in risk_factors:
        risk_html += f'<div class="risk-item">⚠ {rf}</div>\n'

    # 构建市场环境HTML
    market_html = ""
    for key, val in market_context.items():
        if isinstance(val, bool):
            market_html += f'<div class="mkt-item"><span class="mkt-label">{key}</span><span class="mkt-val {"green" if val else "red"}">{"是" if val else "否"}</span></div>\n'
        elif isinstance(val, float) and key in ("board_avg_change",):
            market_html += f'<div class="mkt-item"><span class="mkt-label">{key}</span><span class="mkt-val {"green" if val >= 0 else "red"}">{val:+.2f}%</span></div>\n'
        elif isinstance(val, str):
            market_html += f'<div class="mkt-item"><span class="mkt-label">{key}</span><span class="mkt-val">{val}</span></div>\n'

    # 构建位置分析HTML
    pos_html = ""
    if position_context:
        pct = position_context.get("percentile", 0)
        pos_analysis = position_context.get("analysis", "")
        pos_html = f'''
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:10px;">
            <div class="info-chips"><span class="chip-label">百分位</span><span class="chip-val">{pct}%</span></div>
            <div class="info-chips"><span class="chip-label">位置区间</span><span class="chip-val">{position_context.get("position_level", "")}</span></div>
            <div class="info-chips"><span class="chip-label">位置基础</span><span class="chip-val">{position_context.get("position_base", "")}</span></div>
            <div class="info-chips"><span class="chip-label">回补风险</span><span class="chip-val">{position_context.get("gap_risk", "")}</span></div>
        </div>
        <div class="reasoning-text">{pos_analysis}</div>
        '''

    # 构建事件分析HTML
    event_html = ""
    if event_analysis:
        matched_kws = event_analysis.get("matched_keywords", [])
        kws = "、".join(matched_kws[:5]) if matched_kws else "无"
        event_html = f'''
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:10px;">
            <div class="info-chips"><span class="chip-label">事件类型</span><span class="chip-val">{event_analysis.get("event_type", "未知")}</span></div>
            <div class="info-chips"><span class="chip-label">事件强度</span><span class="chip-val">{event_analysis.get("event_strength", "弱")}</span></div>
            <div class="info-chips"><span class="chip-label">置信度</span><span class="chip-val">{event_analysis.get("confidence", "低")}</span></div>
            <div class="info-chips"><span class="chip-label">匹配关键词数</span><span class="chip-val">{event_analysis.get("keyword_count", 0)}</span></div>
        </div>
        <div class="reasoning-text">匹配关键词：{kws}</div>
        <div class="reasoning-text" style="margin-top:4px;">{event_analysis.get("event_detail", "")}</div>
        '''

    # 构建幅度分析HTML
    amp_html = ""
    if amplitude_analysis:
        amp_html = f'''
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:10px;">
            <div class="info-chips"><span class="chip-label">跳空幅度</span><span class="chip-val">{amplitude_analysis.get("amplitude", 0):.2f}%</span></div>
            <div class="info-chips"><span class="chip-label">幅度等级</span><span class="chip-val">{amplitude_analysis.get("level_desc", "")}</span></div>
        </div>
        <div class="reasoning-text">{amplitude_analysis.get("analysis", "")}</div>
        '''

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>跳空预期解读 - {stock_name}({stock_code})</title>
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{
    font-family: 'PingFang SC', 'Microsoft YaHei', 'Helvetica Neue', Arial, sans-serif;
    background: #0a0e17;
    color: #e0e6ed;
    padding: 20px;
    min-height: 100vh;
}}
.container {{ max-width: 1000px; margin: 0 auto; }}
.header {{
    background: linear-gradient(135deg, #0d1b2a 0%, #1b2838 100%);
    border: 1px solid #2a3a4a;
    border-radius: 12px;
    padding: 24px 30px;
    margin-bottom: 20px;
    display: flex;
    justify-content: space-between;
    align-items: center;
}}
.header h1 {{
    font-size: 22px;
    color: #ffd700;
    letter-spacing: 1px;
}}
.header .subtitle {{
    font-size: 13px;
    color: #8899aa;
    margin-top: 4px;
}}
.header .time {{ font-size: 12px; color: #667788; }}
.score-badge {{
    display: inline-block;
    padding: 6px 16px;
    border-radius: 20px;
    font-size: 18px;
    font-weight: bold;
    color: #fff;
    background: {overall_color};
    box-shadow: 0 0 20px {overall_color}44;
}}
.confidence-badge {{
    display: inline-block;
    padding: 3px 10px;
    border-radius: 12px;
    font-size: 12px;
    font-weight: bold;
    color: #fff;
    background: {confidence_color};
    margin-left: 8px;
}}
.section {{
    background: linear-gradient(135deg, #0f1a2e 0%, #162033 100%);
    border: 1px solid #1e2d42;
    border-radius: 10px;
    padding: 20px 24px;
    margin-bottom: 16px;
}}
.section-title {{
    font-size: 16px;
    color: #ffd700;
    margin-bottom: 14px;
    padding-bottom: 8px;
    border-bottom: 1px solid #1e2d42;
    display: flex;
    align-items: center;
    gap: 8px;
}}
.section-title .icon {{ font-size: 18px; }}
.data-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
    gap: 12px;
}}
.data-item {{
    background: #0d1829;
    border: 1px solid #1a2638;
    border-radius: 8px;
    padding: 12px 14px;
}}
.data-item .label {{ font-size: 11px; color: #667788; margin-bottom: 4px; }}
.data-item .value {{ font-size: 18px; font-weight: bold; color: #e0e6ed; }}
.data-item .value.green {{ color: #4CAF50; }}
.data-item .value.red {{ color: #f44336; }}
.data-item .value.gold {{ color: #ffd700; }}

/* 跳空类型卡片 */
.gap-type-card {{
    background: #0d1829;
    border: 1px solid #1a2638;
    border-radius: 8px;
    padding: 16px;
    margin-bottom: 12px;
}}
.gap-type-card .type-name {{
    font-size: 18px;
    font-weight: bold;
    color: #ffd700;
    margin-bottom: 10px;
}}
.gap-type-card .type-detail {{
    font-size: 13px;
    color: #8899aa;
    line-height: 1.8;
    white-space: pre-line;
    font-family: 'SF Mono', 'Fira Code', 'Consolas', monospace;
}}

/* 推理区 */
.reasoning-section {{
    background: #0b1420;
    border: 1px solid #1a2840;
    border-radius: 8px;
    padding: 14px 16px;
    margin-top: 12px;
}}
.reasoning-title {{
    font-size: 14px;
    color: #ffd700;
    margin-bottom: 10px;
    display: flex;
    align-items: center;
    gap: 6px;
}}
.evidence-item {{
    padding: 6px 10px;
    margin-bottom: 4px;
    border-radius: 4px;
    font-size: 13px;
    line-height: 1.6;
    color: #c8d0d8;
    border-left: 2px solid #2a4a6a;
}}
.risk-item {{
    padding: 6px 10px;
    margin-bottom: 4px;
    border-radius: 4px;
    font-size: 13px;
    line-height: 1.6;
    color: #ef9a9a;
    background: #1a0a0a;
    border-left: 2px solid #f44336;
}}
.info-chips {{
    display: flex;
    justify-content: space-between;
    background: #0d1829;
    border: 1px solid #1a2638;
    border-radius: 6px;
    padding: 8px 12px;
}}
.chip-label {{ font-size: 12px; color: #667788; }}
.chip-val {{ font-size: 13px; color: #e0e6ed; font-weight: bold; }}
.reasoning-text {{ font-size: 13px; color: #8899aa; line-height: 1.6; }}

/* 质量评分 */
.quality-grid {{
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 10px;
    margin-bottom: 14px;
}}
.quality-item {{
    background: #0d1829;
    border: 1px solid #1a2638;
    border-radius: 8px;
    padding: 12px;
    text-align: center;
}}
.quality-item .q-label {{ font-size: 12px; color: #667788; margin-bottom: 6px; }}
.quality-item .q-value {{ font-size: 20px; font-weight: bold; }}
.quality-bar {{
    height: 4px;
    border-radius: 2px;
    margin-top: 8px;
    background: #1a2638;
    overflow: hidden;
}}
.quality-bar-fill {{
    height: 100%;
    border-radius: 2px;
    transition: width 0.8s ease;
}}

.radar-container {{
    display: flex;
    justify-content: center;
    margin: 10px 0;
}}

/* 市场环境 */
.mkt-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
}}
.mkt-item {{
    display: flex;
    justify-content: space-between;
    background: #0d1829;
    border: 1px solid #1a2638;
    border-radius: 6px;
    padding: 8px 12px;
    font-size: 13px;
}}
.mkt-label {{ color: #667788; }}
.mkt-val {{ color: #e0e6ed; }}
.mkt-val.green {{ color: #4CAF50; }}
.mkt-val.red {{ color: #f44336; }}

/* 观察框架 */
.signal-list {{
    list-style: none;
    padding: 0;
}}
.signal-list li {{
    padding: 8px 12px;
    margin-bottom: 6px;
    border-radius: 6px;
    font-size: 13px;
    line-height: 1.5;
}}
.signal-list .confirm {{
    background: #0a1f1a;
    border-left: 3px solid #4CAF50;
    color: #a5d6a7;
}}
.signal-list .weak {{
    background: #1f0a0a;
    border-left: 3px solid #f44336;
    color: #ef9a9a;
}}

.conclusion-box {{
    background: linear-gradient(135deg, #0d1b2a 0%, #162033 100%);
    border: 1px solid #ffd70044;
    border-radius: 10px;
    padding: 16px 20px;
    margin-top: 14px;
}}
.conclusion-box .c-label {{ font-size: 12px; color: #ffd700; margin-bottom: 6px; }}
.conclusion-box .c-text {{ font-size: 15px; line-height: 1.7; color: #e0e6ed; }}

.footer {{
    text-align: center;
    padding: 20px;
    font-size: 11px;
    color: #445566;
}}

@media (max-width: 600px) {{
    .header {{ flex-direction: column; text-align: center; gap: 10px; }}
    .data-grid {{ grid-template-columns: repeat(2, 1fr); }}
    .quality-grid {{ grid-template-columns: 1fr; }}
    .mkt-grid {{ grid-template-columns: 1fr; }}
}}
</style>
</head>
<body>
<div class="container">

    <!-- 头部 -->
    <div class="header">
        <div>
            <h1>📊 跳空预期解读</h1>
            <div class="subtitle">{stock_name} ({stock_code}) · 实时分析</div>
        </div>
        <div style="text-align:right;">
            <div class="score-badge">{overall}</div>
            <div class="time" style="margin-top:6px;">{analysis_result.get("analysis_time", "")}</div>
        </div>
    </div>

    <!-- 跳空概况 -->
    <div class="section">
        <div class="section-title"><span class="icon">📈</span> 跳空概况</div>
        <div class="data-grid">
            <div class="data-item">
                <div class="label">跳空方向</div>
                <div class="value {'green' if direction=='高开' else 'red' if direction=='低开' else ''}">{direction}</div>
            </div>
            <div class="data-item">
                <div class="label">跳空幅度</div>
                <div class="value {'green' if amplitude>0 else 'red'}">{amplitude:+.2f}%</div>
            </div>
            <div class="data-item">
                <div class="label">跳空等级</div>
                <div class="value gold">{level}</div>
            </div>
            <div class="data-item">
                <div class="label">开盘价 / 昨收</div>
                <div class="value" style="font-size:15px;">{open_price:.2f} / {pre_close:.2f}</div>
            </div>
            <div class="data-item">
                <div class="label">最新价</div>
                <div class="value gold">{current_price:.2f}</div>
            </div>
            <div class="data-item">
                <div class="label">成交量</div>
                <div class="value" style="font-size:15px;">{_fmt_volume(volume)}</div>
            </div>
        </div>
    </div>

    <!-- 跳空类型判断（含详细推理） -->
    <div class="section">
        <div class="section-title">
            <span class="icon">🔍</span> 跳空类型判断
            <span class="confidence-badge">置信度:{confidence_label}</span>
        </div>
        <div class="gap-type-card">
            <div class="type-name">{gap_type_name}</div>
            <div class="type-detail">{gap_type_detail_html}</div>
        </div>

        <!-- 详细推理链 -->
        <div class="reasoning-section">
            <div class="reasoning-title">📋 证据链（共{len(evidence_chain)}项）</div>
            {evidence_html}
        </div>

        {risk_html if risk_factors else ''}

        <!-- 事件分析 -->
        {f'''
        <div class="reasoning-section" style="margin-top:10px;">
            <div class="reasoning-title">📌 事件分析</div>
            {event_html}
        </div>
        ''' if event_analysis else ''}

        <!-- 位置分析 -->
        {f'''
        <div class="reasoning-section" style="margin-top:10px;">
            <div class="reasoning-title">📌 位置分析</div>
            {pos_html}
        </div>
        ''' if position_context else ''}

        <!-- 幅度分析 -->
        {f'''
        <div class="reasoning-section" style="margin-top:10px;">
            <div class="reasoning-title">📌 幅度分析</div>
            {amp_html}
        </div>
        ''' if amplitude_analysis else ''}

        <!-- 市场环境 -->
        {f'''
        <div class="reasoning-section" style="margin-top:10px;">
            <div class="reasoning-title">📌 市场环境</div>
            <div class="mkt-grid">
                {market_html}
            </div>
        </div>
        ''' if market_context else ''}
    </div>

    <!-- 缺口质量评分 -->
    <div class="section">
        <div class="section-title"><span class="icon">⭐</span> 缺口质量评分</div>
        <div class="quality-grid">
            {_quality_item_html("事件支撑度", event_support, score_map.get(event_support, 50), "#4CAF50")}
            {_quality_item_html("结构配合度", structure_fit, score_map.get(structure_fit, 50), "#2196F3")}
            {_quality_item_html("回补风险", gap_fill_risk, score_map.get(gap_fill_risk, 50), "#FF9800")}
            {_quality_item_html("日内延续性", intraday_continuity, score_map.get(intraday_continuity, 50), "#9C27B0")}
        </div>

        <div class="radar-container">
            {_generate_radar_svg(radar_data)}
        </div>
        <div style="text-align:center; font-size:13px; color:#667788; margin-top:6px;">
            综合评分：{total_score}/{max_score} · <span style="color:{overall_color};font-weight:bold;">{overall}</span>
        </div>
    </div>

    <!-- 观察框架 -->
    <div class="section">
        <div class="section-title"><span class="icon">👁️</span> 观察框架</div>

        <div style="margin-bottom:12px;">
            <div style="font-size:13px; color:#4CAF50; margin-bottom:6px;">✅ 强势确认信号</div>
            <ul class="signal-list">
                {''.join(f'<li class="confirm">• {s}</li>' for s in confirm_signals)}
            </ul>
        </div>

        <div style="margin-bottom:12px;">
            <div style="font-size:13px; color:#f44336; margin-bottom:6px;">⚠️ 转弱信号</div>
            <ul class="signal-list">
                {''.join(f'<li class="weak">• {s}</li>' for s in weak_signals)}
            </ul>
        </div>

        <div class="conclusion-box">
            <div class="c-label">💡 一句话结论</div>
            <div class="c-text">{conclusion}</div>
        </div>
    </div>

    <div class="footer">
        跳空预期解读 · 数据来源：腾讯财经/新浪财经（实时） · 沙箱环境
    </div>
</div>
</body>
</html>"""

    filename = f"{stock_code}_gap_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
    filepath = os.path.join(output_dir, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html)

    return os.path.abspath(filepath)


def _fmt_volume(vol: int) -> str:
    if vol >= 100000000:
        return f"{vol / 100000000:.2f}亿"
    elif vol >= 10000:
        return f"{vol / 10000:.1f}万"
    return str(vol)


def _quality_item_html(label: str, level: str, score: int, color: str) -> str:
    bar_color = "#4CAF50" if level == "高" else "#FF9800" if level == "中" else "#f44336"
    return f'''
    <div class="quality-item">
        <div class="q-label">{label}</div>
        <div class="q-value" style="color:{bar_color}">{level}</div>
        <div class="quality-bar">
            <div class="quality-bar-fill" style="width:{score}%;background:{bar_color};"></div>
        </div>
    </div>'''


def _generate_radar_svg(data: dict) -> str:
    labels = list(data.keys())
    values = list(data.values())

    n = len(labels)
    cx, cy, r = 150, 160, 120
    width, height = 300, 320

    angles = [(-90 + i * 360 / n) for i in range(n)]

    grid_layers = 5
    grid_lines = ""
    for layer in range(1, grid_layers + 1):
        lr = r * layer / grid_layers
        points = []
        for angle in angles:
            rad = angle * 3.14159 / 180
            px = cx + lr * __import__("math").cos(rad)
            py = cy + lr * __import__("math").sin(rad)
            points.append(f"{px:.1f},{py:.1f}")
        pts = " ".join(points)
        grid_lines += f'<polygon points="{pts}" fill="none" stroke="#1a2638" stroke-width="1" />\n        '

    axis_labels = ""
    for i, label in enumerate(labels):
        angle = angles[i]
        rad = angle * 3.14159 / 180
        lx = cx + (r + 28) * __import__("math").cos(rad)
        ly = cy + (r + 28) * __import__("math").sin(rad)
        anchor = "middle"
        if lx < cx - 10:
            anchor = "end"
        elif lx > cx + 10:
            anchor = "start"
        axis_labels += f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" dominant-baseline="middle" fill="#8899aa" font-size="12">{label}</text>\n        '

    data_points = []
    for i, val in enumerate(values):
        angle = angles[i]
        rad = angle * 3.14159 / 180
        lr = r * val / 100
        px = cx + lr * __import__("math").cos(rad)
        py = cy + lr * __import__("math").sin(rad)
        data_points.append(f"{px:.1f},{py:.1f}")
    data_pts = " ".join(data_points)

    data_dots = ""
    for i, val in enumerate(values):
        angle = angles[i]
        rad = angle * 3.14159 / 180
        lr = r * val / 100
        px = cx + lr * __import__("math").cos(rad)
        py = cy + lr * __import__("math").sin(rad)
        data_dots += f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4" fill="#ffd700" />\n        '

    data_labels = ""
    for i, val in enumerate(values):
        angle = angles[i]
        rad = angle * 3.14159 / 180
        lr = r * val / 100
        px = cx + lr * __import__("math").cos(rad)
        py = cy + lr * __import__("math").sin(rad)
        data_labels += f'<text x="{px:.1f}" y="{py - 8:.1f}" text-anchor="middle" fill="#ffd700" font-size="11" font-weight="bold">{val}</text>\n        '

    svg = f'''<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg">
        {grid_lines}
        {axis_labels}
        <polygon points="{data_pts}" fill="#ffd70022" stroke="#ffd700" stroke-width="2" />
        {data_dots}
        {data_labels}
    </svg>'''

    return svg