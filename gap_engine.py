# -*- coding: utf-8 -*-
"""
缺口解读 Web 服务 · 分析引擎
把「跳空缺口解读 skill」封装成可调用的函数：
  resolve_query()  —— 代码/名称 -> 交易所代码
  analyze_query()  —— 跑完整分析，返回结构化结果
"""
import os
import re
import sys
import json
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
logger = logging.getLogger("gap_engine")

# 把内置的 skill 加入 import 路径（scripts 包在 gap_skill/scripts）
BASE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.join(BASE, "gap_skill")
if SKILL_DIR not in sys.path:
    sys.path.insert(0, SKILL_DIR)

# 本地代码-名称索引（install.sh 会在服务器上拉全量覆盖）
_STOCK_INDEX = {}
try:
    with open(os.path.join(BASE, "stock_list.json"), encoding="utf-8") as _f:
        _STOCK_INDEX = json.load(_f)
except Exception:
    logger.warning("stock_list.json 未找到，名称解析将仅依赖在线接口")


def _lookup_index(name: str):
    """在本地索引里查名称/代码，返回交易所代码或 None"""
    if not _STOCK_INDEX:
        return None
    if name in _STOCK_INDEX:
        return _STOCK_INDEX[name]["full"]
    # 模糊：名称包含
    hits = [v["full"] for k, v in _STOCK_INDEX.items()
            if k.endswith(name) or name in k]
    if hits:
        return hits[0]
    return None


def resolve_query(query: str) -> str:
    """代码或名称 -> 交易所代码（如 sh603421 / sz000001）"""
    q = (query or "").strip()
    if not q:
        raise ValueError("查询内容为空")
    # 纯代码：可带 sh/sz 前缀，或 6 位纯数字
    if re.fullmatch(r"(sh|sz)?\d{6}", q, re.I):
        return q.lower()
    # 否则按名称解析
    return resolve_name(q)


def resolve_name(name: str) -> str:
    """名称 -> 交易所代码：先查本地索引，再回落东财 suggest 接口"""
    hit = _lookup_index(name)
    if hit:
        return hit
    try:
        import requests
        # 东财 suggest：中文名 / 拼音 / 代码均可识别
        resp = requests.get(
            "https://searchapi.eastmoney.com/api/suggest/get",
            params={
                "input": name,
                "type": "14",
                # 东财 suggest 公开 web token（非私密凭据），可通过环境变量覆盖
                "token": os.environ.get("EASTMONEY_SEARCH_TOKEN", "D43BF722C8E33BDC906FB84D85E326E8"),
                "count": "8",
            },
            timeout=8,
        )
        rows = ((resp.json() or {}).get("QuotationCodeTable") or {}).get("Data") or []
        # 只认 A 股（Classify=AStock），过滤基金/债券/港美股
        for row in rows:
            if row.get("Classify") != "AStock":
                continue
            mkt = row.get("MktNum") or ""
            code = row.get("Code") or ""
            if len(code) == 6 and code.isdigit():
                return ("sh" if mkt == "1" else "sz") + code
    except Exception as e:
        logger.warning("在线名称解析失败: %s", e)
    raise ValueError(f"无法识别股票名称「{name}」，请改用 6 位代码（如 603421）")


def _pre_gap_percentile(hist, gap_day):
    """缺口起跳前的位置：缺口日前一交易日收盘价，在之前60个交易日高低区间中的百分位。
    用于「结构契合」判定——若用跳空后的当前价判位置，跳空本身的涨幅会把价格推上
    60日区间顶部，导致向上缺口几乎恒判「高位/低契合」。
    找不到缺口日或样本不足时返回 None。"""
    try:
        idx = next((i for i, h in enumerate(hist or [])
                    if str(h.get("day", "")).startswith(str(gap_day or ""))), None)
        if not idx or idx < 6:
            return None
        seg = hist[max(0, idx - 60):idx]
        hi = max(float(h["high"]) for h in seg if h.get("high"))
        lo = min(float(h["low"]) for h in seg if h.get("low"))
        pre_close = float(hist[idx - 1].get("close") or 0)
        if hi <= lo or pre_close <= 0:
            return None
        return round(min(max((pre_close - lo) / (hi - lo) * 100, 0), 100), 1)
    except Exception:
        return None


def analyze_query(query: str, use_mock: bool = False):
    """
    执行完整分析流程。
    返回: (result, quote, position_data, event_data, board_data, code)
    """
    code = resolve_query(query)
    logger.info("解析到代码: %s", code)

    from scripts.datahub import DataHub
    from scripts.indicators.position_judge import get_position_detail
    from scripts.indicators.event_matcher import match_event_type
    from scripts.analyze_gap import analyze

    if use_mock:
        from scripts.mock_data import generate_mock_data
        clean = re.sub(r"^(sh|sz)", "", code, flags=re.I)
        all_data = generate_mock_data(clean)
        data_source = "mock"
    else:
        hub = DataHub(timeout=8)
        all_data = hub.get_data("all", code)
        if not all_data.get("success"):
            logger.warning("实时数据失败，降级到模拟数据: %s", all_data.get("error"))
            from scripts.mock_data import generate_mock_data
            clean = re.sub(r"^(sh|sz)", "", code, flags=re.I)
            all_data = generate_mock_data(clean)
            data_source = "mock(降级)"
        else:
            data_source = "live"

    quote = all_data.get("quote", {})
    news_data = all_data.get("news", {})
    board_data = all_data.get("board", {})

    # ---- 先拉历史日K（一次拉取，位置分析 / 实战指标共用）----
    try:
        from gap_metrics import fetch_history
        hist = fetch_history(code, count=400)
    except Exception as e:
        logger.warning("历史日K获取失败: %s", e)
        hist = []

    # ---- 位置分析：用真实历史数据计算 MA / 60日高低点（此前 quote 无 ma/high_60d 字段，
    #      兜底值导致百分位恒约54%、均线偏离恒为0，多只股票评分雷同）----
    closes = [float(h["close"]) for h in hist if h.get("close")]
    price_now = float(quote.get("price") or 0) or (closes[-1] if closes else 0.0)
    _ma = lambda n: round(sum(closes[-n:]) / n, 3) if len(closes) >= n else 0.0
    ma5, ma10, ma20 = _ma(5), _ma(10), _ma(20)
    _recent = hist[-60:] if len(hist) >= 5 else []
    high_60d = max((float(h["high"]) for h in _recent if h.get("high")), default=0.0) \
        or float(quote.get("high") or 0) * 1.0
    low_60d = min((float(h["low"]) for h in _recent if h.get("low")), default=0.0) \
        or float(quote.get("low") or 0) * 1.0
    position_data = get_position_detail(
        current_price=price_now,
        high_60d=high_60d,
        low_60d=low_60d,
        ma5=ma5,
        ma10=ma10,
        ma20=ma20,
    )
    event_data = match_event_type(news_data.get("news", []))
    result = analyze(
        stock_data=quote,
        position_data=position_data,
        event_data=event_data,
        board_data=board_data,
    )
    # ---- 实战增强指标（历史数据 + 5 大维度）----
    try:
        from gap_metrics import compute_metrics
        metrics = compute_metrics(quote, hist, position_data,
                                  news_data=news_data, event_data=event_data)
    except Exception as e:
        logger.warning("gap_metrics 计算失败: %s", e)
        metrics = {}

    # ---- 质量评分校准（结构契合 / 抗回补能力改用真实数据重判）----
    # 旧逻辑缺陷：
    #   1) 抗回补能力只看跳空幅度（>3% 一律判「回补风险高」→ 恒 30/100）；
    #   2) 结构契合依赖的均线偏离恒为 0 → 恒「中」。
    # 现改：抗回补 = T-5 主缺口真实回补状态 + 站稳天数；结构契合 = 真实百分位 + MA20 偏离。
    try:
        qs = result.get("quality_score") or {}
        t5 = metrics.get("t5_gap") or {}
        t5p = t5.get("primary") if t5.get("found") else None
        pct = position_data.get("percentile", 50)
        ma20_dev = position_data.get("ma20_deviation", 0)
        up_gap = bool(t5p and t5p.get("direction") == "up")
        if t5p:
            # 结构契合：看缺口「起跳前」的位置（跳空前一日收盘在之前60个交易日区间的百分位），
            # 而非跳空后的当前价——向上跳空必然把当前价推上60日区间顶部，按当前价判会几乎恒判「低」。
            # 经典理论：低位整理后的跳空突破最扎实，高位起跳=追高。
            pre_pct = _pre_gap_percentile(hist, t5p.get("day"))
            if pre_pct is None:
                pre_pct = pct  # 缺口日不在历史序列中时，退回当前百分位
            if up_gap:
                if pre_pct < 45:
                    sf = "高"
                    sf_detail = f"缺口起跳前股价位于近60日 {pre_pct:.0f}% 分位，低位起跳、结构扎实"
                elif pre_pct > 75:
                    sf = "低"
                    sf_detail = f"缺口起跳前股价位于近60日 {pre_pct:.0f}% 分位，高位起跳、追高结构不理想"
                else:
                    sf = "中"
                    sf_detail = f"缺口起跳前股价位于近60日 {pre_pct:.0f}% 分位，起跳位置尚可"
            else:
                # 向下跳空：低位向下=弱势下探、结构差；中高位向下=破位开始
                if pre_pct < 30:
                    sf = "低"
                    sf_detail = f"缺口起跳前股价位于近60日 {pre_pct:.0f}% 分位，低位弱势下探、结构不佳"
                else:
                    sf = "中"
                    sf_detail = f"缺口起跳前股价位于近60日 {pre_pct:.0f}% 分位，破位下行、位置尚可"
            # 抗回补：已回补=高风险(30)；未回补且站稳≥3日=低风险(90)；未回补未满3日=中(60)
            if t5p.get("filled"):
                gfr = "高"
                gfr_detail = f"缺口已回补"
            elif (t5p.get("hold_days") or 0) >= 3:
                gfr = "低"
                gfr_detail = f"缺口未回补，已站稳 {t5p.get('hold_days')} 个交易日"
            else:
                gfr = "中"
                gfr_detail = f"缺口未回补，站稳 {t5p.get('hold_days') or 0} 个交易日（未满 3 日）"
        else:
            # 近5日无缺口：沿用旧幅度逻辑，但结构契合用真实均线偏离
            amp = result.get("gap", {}).get("amplitude", 0) or 0
            if pct < 40 and amp > 0 and ma20_dev < 3:
                sf = "高"
            elif pct > 70 and amp > 0:
                sf = "低"
            else:
                sf = "中"
            abs_amp = abs(amp)
            sf_detail = f"近5日无主缺口，按当前股价位于近60日 {pct:.0f}% 分位判定"
            if abs_amp > 3.0:
                gfr, gfr_detail = "高", "跳空幅度大于3%"
            elif abs_amp < 0.5:
                gfr, gfr_detail = "低", "跳空幅度小于0.5%"
            else:
                gfr, gfr_detail = "中", "跳空幅度0.5%-3%"
        qs["structure_fit"] = sf
        qs["structure_fit_detail"] = sf_detail
        qs["gap_fill_risk"] = gfr
        qs["gap_fill_detail"] = gfr_detail
        sm = {"高": 3, "中": 2, "低": 1}
        qs["total_score"] = (sm.get(qs.get("event_support"), 2) + sm.get(sf, 2)
                             + (4 - sm.get(gfr, 2)) + sm.get(qs.get("intraday_continuity"), 2))
        ts = qs["total_score"]
        qs["overall"] = ("A（优质缺口）" if ts >= 10 else
                         "B（良好缺口）" if ts >= 7 else
                         "C（一般缺口）" if ts >= 5 else "D（风险缺口）")
        result["quality_score"] = qs
    except Exception as e:
        logger.warning("质量评分校准失败: %s", e)

    # ---- 无缺口闸门：T-5 扫描口径 =「开盘价开在昨日最高/最低价之外」（经典价格区间口径）。
    #      扫描未发现缺口时，当日的高开/低开只是普通开盘行为，不构成缺口——
    #      不得按当日行情推演给出质量评分/评级（否则无缺口个股也会被打出 A 级高分）。
    #      仅在扫描结果真实存在（compute_metrics 成功产出 t5_gap）时启用闸门，
    #      避免历史数据拉取失败导致误杀。
    t5_raw = metrics.get("t5_gap")
    no_gap = bool(t5_raw is not None and not t5_raw.get("found"))
    if no_gap:
        qs = result.get("quality_score") or {}
        qs["overall"] = ""
        qs["total_score"] = 0
        result["quality_score"] = qs
    result["no_gap"] = no_gap

    result["_metrics"] = metrics
    result["_data_source"] = data_source
    # 原始新闻列表（标题/日期/来源）供报告层展示具体事件内容
    result["_news"] = news_data.get("news", [])[:8]
    # T-5 缺口扫描结果作为主结论锚点暴露给报告层
    result["t5_gap"] = metrics.get("t5_gap", {})
    result["hard_filters"] = (
        metrics.get("t5_gap", {}).get("primary", {}).get("hard_filters")
        if metrics.get("t5_gap", {}).get("found") else None
    )
    return result, quote, position_data, event_data, board_data, code


if __name__ == "__main__":
    r, q, p, e, b, c = analyze_query("603421")
    print(json.dumps(r, ensure_ascii=False, indent=2, default=str))
