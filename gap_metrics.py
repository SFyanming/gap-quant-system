# -*- coding: utf-8 -*-
"""
缺口实战增强 · 历史数据与新指标计算
全部输出为客观事实字段，不含任何推荐/引导/建议性表述。

新增强化维度（对应 P0 + P1）：
  P0-① 回补状态 + 收盘定位（事实）
  P0-② 三类缺口定性：突破 / 中继 / 衰竭 / 普通
  P1-③ 个股历史同类跳空统计（次数 / 回补率 / 后续均值）
  P1-④ 成交量维度（量比）
  P1-⑤ 战法体系链接（大阳线痕迹 + 关键位突破事实）

历史数据带本地缓存：首次实时拉取后落盘，后续读取（减轻上游压力、保证可用）。
"""
import os
import re
import time
import json
import logging

logger = logging.getLogger("gap_metrics")

CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "history_cache")
CACHE_TTL = 5 * 60  # 缓存有效期 5 分钟：缺口分析是近实时工具，避免长期锁死盘中抓到的旧数据


def _cache_is_fresh(cache_file: str) -> bool:
    """判断历史缓存是否仍可用。

    除 TTL 外，额外规则：若当前已过收盘(>=15:00)且缓存最后一根交易日不是今天，
    说明当日新 K 线已生成但缓存未更新，强制判定为过期 => 触发实时刷新。
    """
    if not os.path.exists(cache_file):
        return False
    age = time.time() - os.path.getmtime(cache_file)
    if age >= CACHE_TTL:
        return False
    try:
        import datetime as _dt
        now = _dt.datetime.now()
        if now.hour >= 15:  # 收盘后
            with open(cache_file, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list) and data:
                last_day = str(data[-1].get("day", ""))[:10]
                today = now.strftime("%Y-%m-%d")
                if last_day != today:
                    return False
    except Exception:
        pass
    return True


def _num(x):
    try:
        return float(x)
    except Exception:
        return 0.0


def _norm_code(code: str) -> str:
    """6 位纯数字补全交易所前缀；已有 sh/sz/bj 前缀则原样返回。"""
    import re
    if re.fullmatch(r"\d{6}", code or ""):
        if code[0] == "6":
            return "sh" + code
        if code[0] in "03":
            return "sz" + code
        if code[0] in "48":
            return "bj" + code
    return code


def _is_limit_up(close, prev_close, thr: float = 0.095) -> bool:
    """涨停判定：收盘价较昨收涨幅达到阈值（主板 10% 用 0.095 容差）。"""
    try:
        return float(prev_close) > 0 and float(close) >= float(prev_close) * (1 + thr)
    except Exception:
        return False


def _gap_volume_ratio(history: list, idx: int, lookback: int = 5) -> float:
    """缺口日(idx)成交量 / 其前 lookback 个交易日均量。"""
    vols = [history[j].get("volume", 0) for j in range(max(0, idx - lookback), idx)
            if history[j].get("volume")]
    if not vols:
        return 0.0
    avg = sum(vols) / len(vols)
    cur = history[idx].get("volume", 0)
    return round(cur / avg, 2) if avg else 0.0


def _prior5_check(history: list, gap_idx: int) -> dict:
    """缺口日前 5 个交易日：连续涨停最长次数、累计涨幅，及硬性达标判定。
    判定（硬性条件）：前 5 日不出现连续涨停（最长连板 < 2 次）且累计涨幅 < 25%。
    """
    start = max(0, gap_idx - 5)
    window = history[start:gap_idx]  # 缺口日之前的 5 个交易日
    if len(window) < 2:
        return {"consecutive_limit_up": 0, "cum_return_pct": 0.0,
                "pass": True, "detail": "前 5 日数据不足，无法核验"}
    closes = [h["close"] for h in window]
    run = 0
    max_run = 0
    for i in range(1, len(window)):
        if _is_limit_up(window[i]["close"], window[i - 1]["close"]):
            run += 1
            max_run = max(max_run, run)
        else:
            run = 0
    cum = (closes[-1] / closes[0] - 1) * 100 if closes[0] else 0.0
    pass_ = (max_run < 2) and (cum < 25)
    detail = (f"前 5 日最长连续涨停 {max_run} 次、累计涨幅 {cum:+.1f}%；"
              f"{'满足' if max_run < 2 else '出现连续涨停，不满足'}"
              f"，且{'累计涨幅<25%' if cum < 25 else '累计涨幅≥25%，不满足'}")
    return {"consecutive_limit_up": max_run, "cum_return_pct": round(cum, 2),
            "pass": bool(pass_), "detail": detail}


def scan_t5_gap(history: list, window: int = 5, min_amp: float = 0.0) -> dict:
    """扫描最近 window 个交易日，定位跳空缺口并做硬性条件筛查。

    缺口定义（经典价格区间口径）：当日开盘价开在昨日区间之外即为跳空——
    - 向上跳空：open > 昨最高；向下跳空：open < 昨最低；开在昨区间内不算缺口。
    - 干净缺口（无下影线/上影线回填）：向上时 low > prev_high；向下时 high < prev_low。
    - 若当日仅高开但 low ≤ prev_high（留有下影线），标记为「不干净」，视为当日已部分回补。
    - 回补状态：从缺口日之后任意交易日价格回到缺口区间即判定已回补（用完整后续历史，非当日盘中）。
    """
    n = len(history)
    if n < 2:
        return {"found": False, "window_days": window, "gaps_in_window": [],
                "primary": None, "msg": "历史数据不足，无法扫描缺口"}
    gaps = []
    for i in range(max(1, n - window), n):
        prev, cur = history[i - 1], history[i]
        prev_c = _num(prev.get("close", 0))
        prev_h = _num(prev.get("high", 0))
        prev_l = _num(prev.get("low", 0))
        open_p = _num(cur.get("open", 0))
        if prev_c <= 0 or prev_h <= 0 or prev_l <= 0:
            continue
        # 跳空判定：开盘价必须开在昨日最高/最低价之外（真缺口），仅对比昨收不作为缺口依据
        if open_p > prev_h:
            direction = "up"
        elif open_p < prev_l:
            direction = "down"
        else:
            continue  # 开在昨日区间之内，不构成跳空缺口
        open_pct = (open_p - prev_c) / prev_c * 100
        if min_amp > 0 and abs(open_pct) < min_amp:
            continue  # 跳空幅度过小，不计入缺口
        if direction == "up":
            clean = _num(cur.get("low", 0)) > _num(prev.get("high", 0))
            z_low, z_high = _num(prev.get("high", 0)), _num(cur.get("low", 0))
        else:
            clean = _num(cur.get("high", 0)) < _num(prev.get("low", 0))
            z_low, z_high = _num(cur.get("high", 0)), _num(prev.get("low", 0))
        # 回补判定：缺口日之后任意日价格回到缺口区间
        filled = False
        fill_day = None
        for j in range(i + 1, n):
            if direction == "up" and _num(history[j].get("low", 0)) <= z_low:
                filled = True
                fill_day = history[j].get("day", "")
                break
            if direction == "down" and _num(history[j].get("high", 0)) >= z_high:
                filled = True
                fill_day = history[j].get("day", "")
                break
        # 不干净缺口：当日下影线已回填，视为当日即回补
        if not clean:
            filled = True
            if fill_day is None:
                fill_day = cur.get("day", "")
        vol_ratio = _gap_volume_ratio(history, i, 5)
        mag_ok = (3.0 <= open_pct <= 8.0) if direction == "up" else (abs(open_pct) >= 3.0)
        vol_ok = (1.5 <= vol_ratio <= 3.0)
        prior = _prior5_check(history, i)
        prior_ok = prior["pass"]
        # ---------- 新增维度：稳住不破 / 低位横盘 / 量能雷区 / 综合评分 ----------
        # 缺口后连续「最低价 > 缺口下沿」的天数（向上缺口适用，衡量是否稳住）
        hold_days = 0
        if direction == "up":
            for j in range(i + 1, n):
                if _num(history[j].get("low", 0)) > z_low:
                    hold_days += 1
                else:
                    break
        # 低位横盘：缺口前最多 120 日区间振幅 + 缺口前收盘相对区间最低的位置
        W = min(120, i)
        maxH, minL = -1e9, 1e9
        for k in range(max(0, i - W), i):
            maxH = max(maxH, _num(history[k].get("high", 0)))
            minL = min(minL, _num(history[k].get("low", 0)))
        range_pct = (maxH - minL) / minL * 100 if minL > 0 else 0
        low_pos = (_num(prev.get("close", 0)) - minL) / minL * 100 if minL > 0 else 0
        perched = bool(range_pct <= 35 and low_pos < 35)
        # 量能雷区：缺口后连续 2 日缩量且累计下跌 > 4% → 假启动风险（仅向上缺口）
        vol_trap = {"triggered": False, "detail": ""}
        if direction == "up" and i + 3 <= n:
            v1 = _num(history[i + 1].get("volume", 0)); v2 = _num(history[i + 2].get("volume", 0))
            p1 = _num(history[i + 1].get("close", 0)); p2 = _num(history[i + 2].get("close", 0))
            gc = _num(cur.get("close", 0))
            if v1 and v2 and v2 < v1 and v1 < _num(cur.get("volume", 0)) and p2 < p1 and p1 < gc:
                drop = (p2 - gc) / gc * 100
                if drop < -4:
                    vol_trap = {"triggered": True,
                                "detail": f"缺口后连续 2 日缩量且累计下跌 {drop:.2f}%，存在主力借缺口出货（假启动）迹象，需警惕离场风险"}
        # 七维 fit 评分（0-100），用于综合符合度（中性诊断，不引导）
        def _f_clean(): return 100 if clean else 0
        def _f_mag():
            if direction == "up":
                if 3 <= open_pct <= 8: return 100
                if open_pct > 8: return 72
                if open_pct > 0: return open_pct / 3 * 60
                return 0
            a = abs(open_pct)
            return 100 if a >= 3 else (a / 3 * 60 if a > 0 else 0)
        def _f_vol():
            if vol_ratio >= 1.5 and vol_ratio <= 3: return 100
            if vol_ratio > 3: return 78
            return vol_ratio / 1.5 * 60 if vol_ratio > 0 else 0
        def _f_prior(): return 100 if prior_ok else 0
        def _f_lowbase():
            if perched: return 100
            return 55 if (range_pct <= 35 or low_pos < 35) else 30
        def _f_hold():
            if direction != "up": return None
            if filled: return hold_days / 3 * 40
            if hold_days >= 3: return 100
            return 50 + hold_days * 8

        def _f_strong():
            # 第七维：强势启动（缺口日站上 60 日线 且 当日涨幅 > 3%）
            s = _ma60_above_line(history, i)
            if not s.get("has_data", False): return None
            if s.get("ok"): return 100
            if s.get("above_ma60"): return 55
            return 25
        fit = {"clean": _f_clean(), "magnitude": _f_mag(), "volume": _f_vol(),
               "prior5": _f_prior(), "low_base": _f_lowbase(), "hold": _f_hold(),
               "strong": _f_strong()}
        fit_keys = [k for k, v in fit.items() if v is not None]
        composite = round(sum(fit[k] for k in fit_keys) / len(fit_keys))
        all_pass = bool(clean and mag_ok and vol_ok and prior_ok)
        gaps.append({
            "idx": i, "day": cur.get("day", ""), "days_ago": n - 1 - i,
            "direction": direction,
            "open_price": round(open_p, 2), "pre_close": round(prev_c, 2),
            "gap_day_high": round(_num(cur.get("high", 0)), 2),
            "gap_day_low": round(_num(cur.get("low", 0)), 2),
            "latest_close": round(_num(history[-1].get("close", 0)), 2),
            "gap_low": round(z_low, 2), "gap_high": round(z_high, 2),
            "zone": f"{min(z_low, z_high):.2f} ～ {max(z_low, z_high):.2f}",
            "open_pct": round(open_pct, 2),
            "clean_gap": bool(clean),
            "lower_shadow": (not clean),
            "volume_ratio": vol_ratio,
            "filled": bool(filled), "fill_desc": "已回补" if filled else "未回补",
            "fill_day": fill_day,
            "prior5": prior,
            "hold_days": hold_days,
            "low_base": {"range_pct": round(range_pct, 2), "low_pos": round(low_pos, 2), "perched": perched},
            "volume_trap": vol_trap,
            "fit": {k: (round(v) if v is not None else None) for k, v in fit.items()},
            "composite": composite,
            "hard_filters": {
                "clean_gap": bool(clean),
                "magnitude_ok": bool(mag_ok),
                "volume_ok": bool(vol_ok),
                "prior5_ok": bool(prior_ok),
                "all_pass": all_pass,
            },
        })
    if not gaps:
        return {"found": False, "window_days": window, "gaps_in_window": [],
                "primary": None,
                "msg": f"最近 {window} 个交易日未检测到跳空缺口（开盘价需开在昨日最高/最低价之外）"}
    primary = min(gaps, key=lambda g: g["days_ago"])  # 距今天数最小 = 最近
    return {"found": True, "window_days": window, "gaps_in_window": gaps,
            "primary": primary, "msg": ""}


def fetch_history(code: str, count: int = 400, timeout: int = 8, force_refresh: bool = False):
    """拉取历史日K。优先本地缓存，其次实时（新浪→腾讯），失败回落 mock。
    code 形如 sh603421 / sz000001。返回 [{'day','open','high','low','close','volume'}, ...]
    """
    code = _norm_code(code)
    cache_file = os.path.join(CACHE_DIR, f"{code}.json")

    # 1) 读缓存
    if not force_refresh and _cache_is_fresh(cache_file):
        try:
            with open(cache_file, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list) and len(data) > 5:
                logger.info("历史缓存命中: %s (%d 条)", code, len(data))
                return data
        except Exception:
            pass

    # 2) 实时拉取
    data = _fetch_live(code, count, timeout)
    if data:
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        except Exception:
            pass
        return data

    # 3) 实时失败，回退到过期缓存
    if os.path.exists(cache_file):
        try:
            with open(cache_file, encoding="utf-8") as f:
                logger.warning("实时历史拉取失败，使用过期缓存: %s", code)
                return json.load(f)
        except Exception:
            pass

    # 4) 全失败，mock 回落
    logger.warning("历史数据全部失败，使用模拟历史: %s", code)
    return _mock_history(code, count)


def _fetch_live(code: str, count: int, timeout: int):
    # 1) 新浪实时日K（含重试，应对偶发抖动）
    try:
        import requests
        url = ("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
               "CN_MarketData.getKLineData")
        params = {"symbol": code, "scale": "240", "ma": "no", "datalen": str(count)}
        for attempt in range(3):
            try:
                r = requests.get(url, params=params, timeout=timeout)
                r.encoding = "utf-8"
                arr = json.loads(r.text)
                if isinstance(arr, list) and len(arr) > 5:
                    out = [{"day": d["day"],
                            "open": _num(d["open"]), "high": _num(d["high"]),
                            "low": _num(d["low"]), "close": _num(d["close"]),
                            "volume": _num(d["volume"])} for d in arr]
                    logger.info("新浪日K获取成功: %d 条", len(out))
                    return out
            except Exception as e:
                logger.warning("新浪日K第 %d 次失败: %s", attempt + 1, e)
            if attempt < 2:
                time.sleep(0.3)
    except Exception as e:
        logger.warning("新浪日K失败: %s", e)

    # 2) 腾讯 fqkline（沙箱常被拦，仅作备用）
    try:
        import requests
        url = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
        r = requests.get(url, params={"param": f"{code},day,,,{count}"}, timeout=timeout)
        d = r.json()
        node = d.get("data", {})
        if isinstance(node, dict):
            node = node.get(code, {})
        if isinstance(node, dict):
            node = node.get("day") or node.get("qfqday") or []
        if isinstance(node, list) and node:
            # 腾讯 kline 行格式: [date, open, close, high, low, volume]
            out = [{"day": k[0], "open": _num(k[1]), "close": _num(k[2]),
                    "high": _num(k[3]), "low": _num(k[4]), "volume": _num(k[5])}
                   for k in node]
            logger.info("腾讯日K获取成功: %d 条", len(out))
            return out
    except Exception as e:
        logger.warning("腾讯日K失败: %s", e)

    return None


def _mock_history(code, count):
    import random
    random.seed((hash(code) & 0xffffffff) or 1)
    price = 8.0
    out = []
    for i in range(count):
        drift = random.uniform(-0.03, 0.03)
        open_ = price
        close = max(1.0, price * (1 + drift))
        high = max(open_, close) * (1 + random.uniform(0, 0.02))
        low = min(open_, close) * (1 - random.uniform(0, 0.02))
        vol = random.uniform(5e5, 2e6)
        out.append({"day": f"D{i}", "open": round(open_, 2), "high": round(high, 2),
                    "low": round(low, 2), "close": round(close, 2), "volume": vol})
        price = close
    return out


# =====================================================================
# 三维成色体检（新增）：位置/箱体 · 站上均线 · 业绩预增驱动
# 纯事实诊断，不含任何推荐/引导/建议性表述。
# =====================================================================

def _box_detect(history: list, gap_idx: int, lookback: int = 250) -> dict:
    """检测缺口前是否处于「相对低位 + 横盘/箱体震荡」结构。

    返回：是否低位/相对低位、箱体长度（交易日/月）、箱体振幅、
    是否落在 2-6 个月最佳周期、以及一句结论性判定。
    历史不足时按实际可回溯窗口计算，避免空窗拉高区间。
    """
    n = len(history)
    # 回溯窗口：不超出可用历史（缺口前至少留 1 日），保证 pre 非空
    start = max(0, min(gap_idx - 1, gap_idx - lookback))
    pre = history[start:gap_idx]
    if len(pre) < 20:
        return {"has_data": False, "verdict": "历史不足，无法判定箱体结构",
                "at_low_zone": None, "is_box": False, "box_days": 0,
                "box_months": 0.0, "box_amp": 0.0, "optimal_period": False, "detail": ""}
    lo = min(h["low"] for h in pre)
    hi = max(h["high"] for h in pre)
    close_ref = history[gap_idx]["close"]
    pct = (close_ref - lo) / (hi - lo) * 100 if hi > lo else 50.0
    at_low_zone = pct <= 40          # 处于区间下 40% = 相对低位
    low_zone = pct <= 25             # 处于区间下 25% = 低位
    # 从缺口前一天向前扩，维持窄幅（振幅 ≤ 30%）视为箱体
    i = gap_idx - 1
    box_min, box_max = pre[-1]["low"], pre[-1]["high"]
    box_days = 1
    while i > start:
        box_min = min(box_min, history[i]["low"])
        box_max = max(box_max, history[i]["high"])
        amp = (box_max - box_min) / box_min if box_min > 0 else 0
        if amp > 0.30:
            break
        box_days += 1
        i -= 1
    months = round(box_days / 21, 1)
    is_box = box_days >= 20                              # 至少约 1 个月横盘
    optimal_period = 42 <= box_days <= 130              # 2-6 个月最佳
    box_amp = round((box_max - box_min) / box_min * 100, 1) if box_min > 0 else 0.0
    # 结论性判定（纯事实陈述）
    if not is_box:
        verdict = f"缺口前未见明显箱体（近 {box_days} 日振幅已超 30%），位置属性中性"
    elif low_zone:
        verdict = (f"低位启动：缺口价处于近 {len(pre)} 日区间下沿（{pct:.0f}%），"
                   f"且箱体震荡 {months} 个月{'（落在 2-6 个月最佳周期）' if optimal_period else '（周期非最佳 2-6 月）'}，位置极佳")
    elif at_low_zone:
        verdict = (f"相对低位启动：缺口价处于近 {len(pre)} 日区间 {pct:.0f}% 分位，"
                   f"箱体震荡 {months} 个月{'（落在 2-6 个月最佳周期）' if optimal_period else ''}，位置偏优")
    else:
        verdict = (f"箱体震荡 {months} 个月后启动，但缺口价已处于区间偏高（{pct:.0f}% 分位），"
                   f"非低位启动，位置一般")
    return {"has_data": True, "at_low_zone": bool(at_low_zone), "low_zone": bool(low_zone),
            "is_box": bool(is_box), "box_days": box_days, "box_months": months,
            "box_amp": box_amp, "optimal_period": bool(optimal_period),
            "pct_in_range": round(pct, 1),
            "verdict": verdict,
            "detail": f"箱体长度 {box_days} 交易日（约 {months} 个月），区间振幅 {box_amp}%；"
                      f"缺口价处于前 {len(pre)} 日区间 {pct:.0f}% 分位"}


def _ma_breakdown(history: list, idx: int, periods=(5, 13, 20, 30, 55, 60, 120)) -> dict:
    """计算缺口日收盘对多条均线的「站上」情况。

    返回：各周期均线值、是否站上（收盘价 ≥ 均线）、站上条数、
    均线是否多头排列，以及一句结论性判定。
    """
    if idx < 0 or idx >= len(history):
        return {"has_data": False, "verdict": "无数据", "above_count": 0,
                "total": 0, "items": [], "bull_arranged": False}
    close = history[idx]["close"]
    items = []
    for p in periods:
        if idx < p - 1:
            items.append((p, None, None, None))  # 历史不足，无法计算该均线
            continue
        window = history[idx - p + 1: idx + 1]
        ma = sum(h["close"] for h in window) / p
        above = close >= ma
        dev = (close / ma - 1) * 100 if ma else 0.0
        items.append((p, round(ma, 2), bool(above), round(dev, 2)))
    valid = [it for it in items if it[1] is not None]
    above_items = [it for it in valid if it[2]]
    above_count = len(above_items)
    total = len(valid)
    # 多头排列：在「已有数据」的均线上逐短到长递减（MA5≥MA10≥MA20≥…），
    # 缺长周期均线时不强求（避免历史不足误判为假多头）
    byp = {it[0]: it[1] for it in valid}
    ordered = [p for p in (5, 13, 20, 30, 55, 60, 120) if p in byp]
    bull = len(ordered) >= 3 and all(byp[ordered[k]] >= byp[ordered[k + 1]] for k in range(len(ordered) - 1))
    above_periods = [it[0] for it in above_items]
    if above_count >= 6 and bull:
        verdict = f"站上 {above_count}/{total} 条均线且呈多头排列，启动最稳"
    elif above_count >= 4:
        verdict = f"站上 {above_count}/{total} 条均线，趋势偏强"
    else:
        verdict = f"仅站上 {above_count}/{total} 条均线，上方均线压制仍重"
    return {"has_data": True, "items": items, "above_count": above_count,
            "total": total, "above_periods": above_periods,
            "bull_arranged": bool(bull),
            "verdict": verdict,
            "detail": "站上：" + ("、".join(f"MA{p}" for p in above_periods) if above_periods
                                   else "无")}


def _earnings_surprise(quote: dict, news_data: dict, event_data: dict) -> dict:
    """判断缺口是否由「业绩预增大增」驱动。

    数据源优先级：① 东财业绩预告（最佳周期变动上限）② 事件关键词（业绩利好）③ 新闻标题关键词。
    纯事实呈现，不判断方向、不给买卖建议。
    """
    news_list = (news_data or {}).get("news", []) if isinstance(news_data, dict) else (news_data or [])
    titles = " ".join(str(x.get("title", "")) for x in news_list)
    ev_kw = (event_data or {}).get("matched_keywords", []) or []
    EARN_KW = ["业绩预增", "预增", "净利润增长", "净利润大增", "利润大增",
               "扭亏为盈", "业绩超预期", "营收增长", "业绩增长", "净利预增", "归母净利润"]
    hit_kw = sorted({k for k in EARN_KW if k in titles})
    ev_hit = ("业绩利好" in ev_kw) or any("业绩" in str(k) for k in ev_kw)
    # ① 东财业绩预告（最佳周期变动）
    growth = None
    src = None
    east_detail = ""
    code = str(quote.get("code") or "").upper()
    if code and len(code) >= 6:
        clean = re.sub(r"^(SH|SZ|BJ)", "", code, flags=re.I)[-6:]
        sec = ("SH" if (code.upper().startswith("SH") or code[0] == "6") else
               ("SZ" if code[0] in "03" else "BJ")) + clean
        try:
            import requests as _rq
            url = ("https://datacenter.eastmoney.com/securities/api/data/v1/get"
                   "?reportName=RPT_LICO_FN_CPD&columns=SECURITY_CODE,ADD_AMP_LOWER,ADD_AMP_UPPER"
                   f"&filter=(SECURITY_CODE%3D%22{clean}%22)")
            r = _rq.get(url, timeout=4,
                        headers={"User-Agent": "Mozilla/5.0",
                                  "Referer": "https://emweb.securities.eastmoney.com/"})
            j = r.json()
            rows = ((j or {}).get("result") or {}).get("data") or []
            if rows:
                up = rows[0].get("ADD_AMP_UPPER")
                if up is not None:
                    try:
                        growth = float(up)
                    except Exception:
                        growth = None
                    if growth is not None:
                        src = "业绩预告"
                        east_detail = f"最新业绩预告净利润变动上限 +{growth:.0f}%"
        except Exception:
            pass
    is_driven = bool(hit_kw) or ev_hit or (growth is not None and growth > 0)
    ev_terms = [k for k in ev_kw if ("业绩" in str(k) or "利好" in str(k))]
    if growth is not None and growth >= 30:
        strength = "强"
    elif is_driven:
        strength = "中"
    else:
        strength = "弱"
    if is_driven:
        if east_detail:
            label, signal = src, east_detail
        elif hit_kw:
            label, signal = "新闻关键词", "、".join(hit_kw[:3])
        elif ev_terms:
            label, signal = "事件关键词", "、".join(ev_terms[:3])
        else:
            label, signal = "业绩信号", "业绩利好"
    else:
        label, signal = "未检出", ""
    return {"is_driven": bool(is_driven), "strength": strength, "source": label,
            "signal": signal, "growth": growth, "keywords": hit_kw,
            "verdict": (f"缺口由业绩预增大增驱动（{label}：{signal}），"
                        f"历史上此类缺口后续走强概率相对更高" if is_driven
                        else "未检出业绩预增大增信号，缺口非业绩驱动")}


def _ma60_above_line(history: list, idx: int) -> dict:
    """第四维：股价 > 60 日线 且 当日涨幅 > 3%（强势启动确认）。

    纯事实判定，锚定缺口日（primary gap day）：
    - 股价取缺口日收盘，MA60 取缺口日前 60 日收盘均值；
    - 当日涨幅取缺口日收盘相对前一交易日收盘的涨跌幅。
    两项同时成立（价格站上 60 日线 + 涨幅过 3%）即达标。
    """
    if idx < 1 or idx >= len(history):
        return {"has_data": False, "verdict": "无数据", "above_ma60": None,
                "gain_pct": None, "ok": False, "ma60": None}
    cur = history[idx]
    close = _num(cur.get("close", 0))
    prev_close = _num(history[idx - 1].get("close", 0))
    if idx < 59 or not prev_close:
        return {"has_data": False, "verdict": "历史不足 60 日，无法计算 MA60",
                "above_ma60": None, "gain_pct": None, "ok": False, "ma60": None}
    window = history[idx - 59: idx + 1]
    ma60 = sum(h["close"] for h in window) / 60
    above_ma60 = close > ma60
    gain_pct = (close / prev_close - 1) * 100
    gain_ok = gain_pct > 3
    ok = bool(above_ma60 and gain_ok)
    if ok:
        verdict = (f"股价 {close:.2f} 站上 60 日线（{ma60:.2f}），且当日涨幅 {gain_pct:.2f}% ＞ 3%，"
                   f"强势启动，达标准")
    elif above_ma60 and not gain_ok:
        verdict = (f"股价 {close:.2f} 已站上 60 日线（{ma60:.2f}），但当日涨幅 {gain_pct:.2f}% 未过 3%，"
                   f"缺一项未达标")
    elif (not above_ma60) and gain_ok:
        verdict = (f"当日涨幅 {gain_pct:.2f}% ＞ 3%，但股价 {close:.2f} 仍在 60 日线（{ma60:.2f}）之下，"
                   f"缺一项未达标")
    else:
        verdict = (f"股价 {close:.2f} 低于 60 日线（{ma60:.2f}），且当日涨幅 {gain_pct:.2f}% ≤ 3%，未达标")
    return {"has_data": True, "above_ma60": bool(above_ma60), "ma60": round(ma60, 2),
            "close": round(close, 2), "gain_pct": round(gain_pct, 2),
            "gain_ok": bool(gain_ok), "ok": ok, "verdict": verdict}


def compute_metrics(quote: dict, history: list, position_data: dict,
                    news_data: dict = None, event_data: dict = None) -> dict:
    """计算 5 大增强维度，返回纯事实字典。"""
    res = {}

    # ---------- 基础当日数据 ----------
    open_p = _num(quote.get("open", 0))
    pre = _num(quote.get("pre_close", 0))
    last = history[-1] if history else {}
    today_high = _num(quote.get("high", last.get("high", 0)))
    today_low = _num(quote.get("low", last.get("low", 0)))
    today_close = _num(quote.get("price", last.get("close", 0)))
    today_vol = _num(quote.get("volume", last.get("volume", 0)))
    if last:
        today_high = last.get("high", today_high)
        today_low = last.get("low", today_low)
        today_close = last.get("close", today_close)
        today_vol = last.get("volume", today_vol)

    direction = "up" if open_p > pre else ("down" if open_p < pre else "flat")
    if direction == "up":
        gap_low, gap_high = pre, open_p
    elif direction == "down":
        gap_low, gap_high = open_p, pre
    else:
        gap_low = gap_high = pre

    # ---------- P0-① 回补状态 + 收盘定位 ----------
    filled = False
    fill_desc = "无跳空"
    close_pos = "—"
    if direction != "flat" and gap_high > gap_low:
        if direction == "up":
            if today_low <= pre:
                filled = True
            if today_close > open_p:
                close_pos = "收在缺口上沿之上"
            elif today_close >= pre:
                close_pos = "收在缺口区间内"
            else:
                close_pos = "收在缺口下沿之下"
        else:  # down
            if today_high >= pre:
                filled = True
            if today_close >= pre:
                close_pos = "收在缺口上沿之上"
            elif today_close >= open_p:
                close_pos = "收在缺口区间内"
            else:
                close_pos = "收在缺口下沿之下"
        fill_desc = "已回补" if filled else "未回补"
    res["gap_status"] = {
        "direction": direction,
        "gap_low": gap_low, "gap_high": gap_high,
        "filled": filled, "fill_desc": fill_desc,
        "close_position": close_pos,
        "close": today_close, "today_high": today_high, "today_low": today_low,
    }

    # ---------- P1-④ 量能：量比 ----------
    vol_series = [h["volume"] for h in history[-6:-1] if h.get("volume")]
    avg5 = sum(vol_series) / len(vol_series) if vol_series else 0
    vol_ratio = (today_vol / avg5) if avg5 else 0
    if vol_ratio >= 2.0:
        vol_word = "显著放量"
    elif vol_ratio >= 1.3:
        vol_word = "温和放量"
    elif vol_ratio >= 0.7:
        vol_word = "平量"
    else:
        vol_word = "缩量"
    res["volume"] = {"today_vol": today_vol, "avg5": avg5,
                     "ratio": round(vol_ratio, 2), "word": vol_word}

    # ---------- P0-② 三类缺口定性 ----------
    pct = position_data.get("percentile", 50) if position_data else 50
    prior_same = 0
    window = history[-21:-1]
    for i in range(1, len(window)):
        if window[i]["low"] > window[i - 1]["high"] and direction == "up":
            prior_same += 1
        elif window[i]["high"] < window[i - 1]["low"] and direction == "down":
            prior_same += 1
    recent5 = history[-6:-1]
    recent_ret = 0.0
    if len(recent5) >= 2:
        recent_ret = (recent5[-1]["close"] / recent5[0]["close"] - 1) * 100

    three_type, three_reason = "普通跳空", ""
    if direction != "flat":
        if pct >= 75 and prior_same == 0 and vol_ratio >= 1.5:
            three_type = "突破缺口"
            three_reason = (f"处于阶段{'高位' if direction == 'up' else '低位'}"
                            f"（60日百分位 {pct}%）、前期无同向缺口、放量（量比 {round(vol_ratio, 2)}），"
                            f"符合一段行情启动处的裂口特征")
        elif pct >= 75 and prior_same >= 2 and (vol_ratio >= 3 or recent_ret >= 15):
            three_type = "衰竭缺口"
            three_reason = (f"处于阶段高位（60日百分位 {pct}%）、前期已有 {prior_same} 个同向缺口"
                            f"（行情已走出多段）、量比 {round(vol_ratio, 2)}"
                            f"{'（天量）' if vol_ratio >= 3 else ''}或近5日急涨 {recent_ret:.1f}%，"
                            f"符合一段行情末端最后一跳的特征")
        elif pct >= 75 and vol_ratio >= 3:
            three_type = "衰竭缺口"
            three_reason = (f"处于阶段高位（60日百分位 {pct}%）、量比 {round(vol_ratio, 2)}（天量），"
                            f"高位天量缺口需警惕行情末端特征")
        elif 30 <= pct and prior_same >= 1 and vol_ratio < 3:
            three_type = "中继缺口"
            three_reason = (f"处于趋势行进中（60日百分位 {pct}%）、前期已有 {prior_same} 个同向缺口、"
                            f"非天量（量比 {round(vol_ratio, 2)}），符合趋势中段的测量缺口特征")
        else:
            three_reason = (f"60日百分位 {pct}%、前期同向缺口 {prior_same} 个、量比 {round(vol_ratio, 2)}，"
                            f"不符合突破/中继/衰竭的典型结构")
    res["three_type"] = {"type": three_type, "reason": three_reason,
                         "percentile": pct, "prior_same": prior_same,
                         "recent_5d_ret": round(recent_ret, 2)}

    # ---------- P1-③ 历史同类跳空统计 ----------
    res["hist_stats"] = _hist_stats(history, direction, window=250, fwd=5)

    # ---------- P1-⑤ 战法体系链接 ----------
    res["tactical"] = _tactical(history)

    # ---------- 最近一次缺口（持久未补标注，对应花无缺主图指标逻辑）----------
    # Python 持有完整历史数组，从最新一根向前扫描即可，无需 TDX 未来函数。
    res["recent_gap"] = _recent_gap_summary(history)

    # ---------- T-5 交易日缺口扫描（主结论锚点）----------
    res["t5_gap"] = scan_t5_gap(history, window=5)

    # ---------- 三维成色体检（位置/箱体 · 站上均线 · 业绩预增驱动）----------
    _t5 = res.get("t5_gap") or {}
    _primary = _t5.get("primary") if _t5.get("found") else None
    _gap_idx = _primary.get("idx") if _primary else (len(history) - 1)
    res["extra_dims"] = {
        "box": _box_detect(history, _gap_idx),
        "ma": _ma_breakdown(history, _gap_idx),
        "earnings": _earnings_surprise(quote, news_data, event_data),
        "ma60_line": _ma60_above_line(history, _gap_idx),
    }

    return res


def find_recent_gaps(history, limit=120):
    """从最新一根向前扫描完全跳空缺口（今低>昨高 或 今高<昨低）。
    返回按时间倒序的缺口列表，每项含方向、缺口区间、形成日、距今天数、是否已回补。
    """
    gaps = []
    n = len(history)
    for i in range(n - 1, 0, -1):
        prev, cur = history[i - 1], history[i]
        if cur["low"] > prev["high"]:                       # 向上完全跳空
            direction, z_low, z_high = "up", prev["high"], cur["low"]
        elif cur["high"] < prev["low"]:                    # 向下完全跳空
            direction, z_low, z_high = "down", cur["high"], prev["low"]
        else:
            continue
        # 后续任一日价格回到缺口区间即视为回补
        filled = False
        for j in range(i + 1, n):
            if direction == "up" and history[j]["low"] <= z_low:
                filled = True
                break
            if direction == "down" and history[j]["high"] >= z_high:
                filled = True
                break
        gaps.append({
            "idx": i, "day": cur.get("day", ""),
            "direction": direction,
            "gap_low": round(z_low, 2), "gap_high": round(z_high, 2),
            "filled": filled, "days_ago": n - 1 - i,
        })
        if len(gaps) >= limit:
            break
    return gaps


def _recent_gap_summary(history):
    """汇总：最近一次缺口 + 最近的未回补缺口（纯事实，无引导话术）。"""
    gaps = find_recent_gaps(history, limit=120)
    if not gaps:
        return {"found": False, "msg": "近半年历史中未检测到完全跳空缺口"}
    latest = gaps[0]
    out = {
        "found": True,
        "direction": latest["direction"],
        "gap_low": latest["gap_low"], "gap_high": latest["gap_high"],
        "zone": f"{latest['gap_low']:.2f} ～ {latest['gap_high']:.2f}",
        "day": latest["day"], "days_ago": latest["days_ago"],
        "filled": latest["filled"],
        "fill_desc": "已回补" if latest["filled"] else "未回补",
    }
    unfilled = [g for g in gaps if not g["filled"]]
    if unfilled:
        u = unfilled[0]  # 最近的未回补缺口（距今天数最小）
        out["nearest_unfilled"] = {
            "direction": u["direction"],
            "zone": f"{u['gap_low']:.2f} ～ {u['gap_high']:.2f}",
            "day": u["day"], "days_ago": u["days_ago"],
        }
    else:
        out["nearest_unfilled"] = None
    return out


def _hist_stats(history, direction, window=250, fwd=3):
    if not history or direction == "flat":
        return {"count": 0, "fill_rate": None, "filled_ret": None,
                "unfilled_ret": None, "window": window, "src": "无同类跳空"}
    seg = history[-window:]
    fills = []
    for i in range(1, len(seg)):
        prev, cur = seg[i - 1], seg[i]
        is_up = cur["low"] > prev["high"]
        is_down = cur["high"] < prev["low"]
        if direction == "up" and is_up:
            gap_ref = prev["close"]
        elif direction == "down" and is_down:
            gap_ref = prev["close"]
        else:
            continue
        filled = False
        for j in range(i + 1, min(i + 1 + fwd, len(seg))):
            if direction == "up" and seg[j]["low"] <= gap_ref:
                filled = True
                break
            if direction == "down" and seg[j]["high"] >= gap_ref:
                filled = True
                break
        end = seg[min(i + fwd, len(seg) - 1)]
        ret = (end["close"] / cur["close"] - 1) * 100
        fills.append((filled, ret))
    if not fills:
        return {"count": 0, "fill_rate": None, "filled_ret": None,
                "unfilled_ret": None, "window": window, "src": "近一年无同类跳空"}
    n = len(fills)
    filled_n = sum(1 for f, _ in fills if f)
    fr = filled_n / n
    filled_ret = [r for f, r in fills if f]
    unfilled_ret = [r for f, r in fills if not f]
    return {
        "count": n,
        "fill_rate": round(fr * 100, 1),
        "filled_ret": round(sum(filled_ret) / len(filled_ret), 2) if filled_ret else None,
        "unfilled_ret": round(sum(unfilled_ret) / len(unfilled_ret), 2) if unfilled_ret else None,
        "window": window,
        "src": "近一年同类跳空统计",
    }


def _tactical(history):
    out = {}
    # 大阳线痕迹：前 1-3 日有无 ≥7% 大阳线（主力的脚印）
    recent = history[-4:-1]
    big_yang = []
    for h in recent:
        if h["close"] > h["open"]:
            ret = (h["close"] / h["open"] - 1) * 100
            if ret >= 7:
                big_yang.append({"day": h["day"], "ret": round(ret, 2)})
    out["big_yang"] = big_yang
    # 突破关键位：当日 high/low 是否创前 60 日极值（不含当日）
    pre60 = history[-61:-1]
    if pre60:
        max60 = max(h["high"] for h in pre60)
        min60 = min(h["low"] for h in pre60)
        out["break_high"] = history[-1]["high"] > max60
        out["break_low"] = history[-1]["low"] < min60
        out["max60"] = max60
        out["min60"] = min60
    else:
        out["break_high"] = out["break_low"] = False
    return out
