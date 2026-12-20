"""
核心分析引擎
整合各指标模块，进行完整的跳空预期解读分析
"""
import logging
from .indicators import gap_calculator as gc
from .indicators import position_judge as pj
from .indicators import event_matcher as em

logger = logging.getLogger("gap_analysis.analyze")


def analyze(stock_data: dict, position_data: dict, event_data: dict, board_data: dict) -> dict:
    """
    全部分析流程

    Args:
        stock_data: 行情数据
        position_data: 位置分析数据
        event_data: 事件关联数据
        board_data: 板块行情数据

    Returns:
        结构化分析结果字典
    """
    open_price = stock_data.get("open", 0)
    pre_close = stock_data.get("pre_close", 0)
    current_price = stock_data.get("price", 0)
    volume = stock_data.get("volume", 0)
    high = stock_data.get("high", 0)
    low = stock_data.get("low", 0)

    gap_amplitude = gc.calc_gap(open_price, pre_close)
    gap_level = gc.classify_gap_level(gap_amplitude)
    gap_direction = gc.get_gap_direction(open_price, pre_close)

    # 跳空类型分类（含详细推理）
    gap_type = _classify_gap_type(
        gap_amplitude=gap_amplitude,
        gap_direction=gap_direction,
        event_data=event_data,
        position_data=position_data,
        volume=volume,
        stock_data=stock_data,
        board_data=board_data,
    )

    # 缺口质量评分
    quality_score = _score_gap_quality(
        gap_amplitude=gap_amplitude,
        position_data=position_data,
        event_data=event_data,
        board_data=board_data,
        volume=volume,
        stock_data=stock_data,
    )

    # 观察框架
    observation = _generate_observation(
        gap_type=gap_type,
        quality_score=quality_score,
        gap_amplitude=gap_amplitude,
        gap_direction=gap_direction,
        position_data=position_data,
        event_data=event_data,
        stock_data=stock_data,
    )

    result = {
        "stock_code": stock_data.get("code", ""),
        "stock_name": stock_data.get("name", ""),
        "analysis_time": __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "gap": {
            "open_price": open_price,
            "pre_close": pre_close,
            "current_price": current_price,
            "high": high,
            "low": low,
            "amplitude": gap_amplitude,
            "level": gap_level,
            "direction": gap_direction,
            "volume": volume,
        },
        "gap_type": gap_type,
        "quality_score": quality_score,
        "observation": observation,
        "raw_data": {
            "event_data": event_data,
            "position_data": position_data,
            "board_data": board_data,
        },
    }

    return result


def _classify_gap_type(gap_amplitude: float, gap_direction: str,
                       event_data: dict, position_data: dict,
                       volume: int, stock_data: dict,
                       board_data: dict) -> dict:
    """
    跳空类型分类（含详细推理链）

    5种类型：
    - 事件驱动型：有明确事件支撑
    - 情绪强化型：事件+板块联动共振
    - 补涨补跌型：无事件，位置合理，小幅波动
    - 技术触发型：无事件，关键位置突破
    - 情绪性高低开：无事件，位置不合理
    """
    abs_amp = abs(gap_amplitude)
    event_type = event_data.get("event_type", "未知")
    event_strength = event_data.get("event_strength", "弱")
    confidence = event_data.get("confidence", "低")
    matched_keywords = event_data.get("matched_keywords", [])
    percentile = position_data.get("percentile", 50)
    position_level = position_data.get("position_level", "中位区间(30%-70%)")
    has_event = event_type not in ("未知", "多空交织")

    # 板块联动分析
    boards = board_data.get("boards", [])
    board_sync = False
    board_hot = False
    board_avg_change = 0.0
    if boards:
        changes = [b.get("change_pct", 0) for b in boards if b.get("change_pct", 0) != 0]
        if changes:
            board_avg_change = sum(changes) / len(changes)
        hot_levels = [b.get("hot_level", "低") for b in boards]
        board_sync = (gap_direction == "高开" and board_avg_change > 0) or \
                     (gap_direction == "低开" and board_avg_change < 0)
        board_hot = "高" in hot_levels

    # 成交量分析
    vol_ratio = 1.0  # 相对前日量比，无历史数据时默认1.0

    # ========== 构建推理链 ==========
    reasoning = {
        "primary_factor": "",
        "evidence_chain": [],
        "event_analysis": {},
        "position_context": {},
        "amplitude_analysis": {},
        "market_context": {},
        "risk_factors": [],
        "confidence": "中",
    }

    # 先分析事件
    reasoning["event_analysis"] = {
        "has_event_drive": has_event,
        "event_type": event_type,
        "event_strength": event_strength,
        "confidence": confidence,
        "matched_keywords": matched_keywords,
        "keyword_count": len(matched_keywords),
        "event_detail": event_data.get("event_type_detail", ""),
    }

    # 分析位置
    pos_analysis = _analyze_position_context(percentile, position_level,
                                              gap_direction, abs_amp)
    reasoning["position_context"] = pos_analysis

    # 分析幅度
    amp_analysis = _analyze_amplitude(abs_amp, gap_direction,
                                       event_strength if has_event else "弱",
                                       percentile)
    reasoning["amplitude_analysis"] = amp_analysis

    # 分析市场环境
    mkt_analysis = _analyze_market_context(
        gap_direction, board_sync, board_hot, board_avg_change,
        volume, stock_data.get("volume", 0))
    reasoning["market_context"] = mkt_analysis

    # ========== 综合判断 ==========
    # 收集所有证据
    evidence = []
    risk_factors = []

    # 证据1：事件驱动
    if has_event:
        ev_word = "有" if event_strength in ("强", "中") else "有但强度偏弱"
        evidence.append(f"事件驱动：{ev_word}明确事件驱动（{event_type}），匹配到{len(matched_keywords)}个关键词，事件强度{event_strength}，置信度{confidence}")
        if event_strength == "强":
            evidence.append("事件强度强：匹配到多个利好关键词，多源验证一致")
        elif event_strength == "中":
            evidence.append("事件强度中等：匹配到部分利好关键词，但未形成多源共振")
        else:
            evidence.append("事件强度偏弱：匹配到的关键词较少或相关性不足")
    else:
        evidence.append("事件驱动：无明显事件驱动信号，未匹配到关键事件关键词")

    # 证据2：位置分析
    evidence.append(f"位置分析：股价处于{position_level}（百分位{percentile}%），{pos_analysis['analysis']}")

    # 证据3：幅度分析
    evidence.append(f"幅度分析：跳空{abs_amp}%（{amp_analysis['level_desc']}），{amp_analysis['analysis']}")

    # 证据4：板块联动
    if board_sync:
        sync_desc = "同步" if gap_direction == "高开" else "同步"
        evidence.append(f"板块联动：{sync_desc}走强，板块平均涨幅{board_avg_change:+.2f}%{'，板块热度高' if board_hot else ''}")
    else:
        evidence.append(f"板块联动：{'板块走势与个股方向不一致' if boards else '无板块数据'}")

    # 证据5：量能分析
    if volume > 0:
        if gap_direction == "高开":
            if vol_ratio > 1.5:
                evidence.append("量能分析：成交量显著放大，资金入场意愿强")
            elif vol_ratio > 1.0:
                evidence.append("量能分析：成交量温和放大，市场参与度适中")
            else:
                evidence.append("量能分析：成交量无明显放大，需观察后续量能跟进")
        else:
            if vol_ratio > 1.5:
                evidence.append("量能分析：成交量放大伴随下跌，恐慌抛售迹象")
            elif vol_ratio > 1.0:
                evidence.append("量能分析：成交量温和放大，多空分歧加大")
            else:
                evidence.append("量能分析：成交量萎缩，卖压逐步衰竭")

    # 风险因素
    if "情绪" in str(event_type) or not has_event:
        risk_factors.append("缺乏事件驱动支撑，跳空持续性存疑")
    if percentile > 70:
        risk_factors.append(f"股价处于高位区间（{position_level}），追高风险偏大")
    if abs_amp > 3.0:
        risk_factors.append(f"跳空幅度过大（{abs_amp}%），回补风险较高")
    if not board_sync and boards:
        risk_factors.append("板块走势与个股方向不一致，缺乏板块共振支撑")
    if has_event and event_strength == "弱":
        risk_factors.append("事件强度偏弱，对股价的持续推动作用有限")

    reasoning["evidence_chain"] = evidence
    reasoning["risk_factors"] = risk_factors if risk_factors else ["暂无显著风险因素"]

    # ========== 最终类型判定 ==========
    gap_type_name, gap_type_detail, confidence_level = _final_judgment(
        has_event=has_event,
        event_strength=event_strength,
        abs_amp=abs_amp,
        percentile=percentile,
        gap_direction=gap_direction,
        board_sync=board_sync,
        board_hot=board_hot,
        event_type=event_type,
        position_level=position_level,
        confidence=confidence,
    )

    reasoning["primary_factor"] = gap_type_detail
    reasoning["confidence"] = confidence_level

    return {
        "type": gap_type_name,
        "detail": gap_type_detail,
        "has_event_drive": has_event,
        "reasoning": reasoning,
    }


def _analyze_position_context(percentile: float, position_level: str,
                               gap_direction: str, abs_amp: float) -> dict:
    """分析位置上下文"""
    if percentile < 30:
        base = "低位"
        if gap_direction == "高开":
            analysis = "股价处于60日周期低位，跳空突破空间充分，上涨阻力较小"
        else:
            analysis = "股价处于60日周期低位但低开，弱势格局延续"
        risk = "低"
    elif percentile > 70:
        base = "高位"
        if gap_direction == "高开":
            analysis = "股价处于60日周期高位，追高风险较大，需警惕冲高回落"
        else:
            analysis = "股价处于60日周期高位低开，可能形成顶部反转信号"
        risk = "高"
    else:
        base = "中位"
        if gap_direction == "高开":
            analysis = "股价处于60日周期中位，有向上突破空间但需观察量能配合"
        else:
            analysis = "股价处于60日周期中位，方向选择关键期"
        risk = "中"

    return {
        "percentile": percentile,
        "position_level": position_level,
        "position_base": base,
        "analysis": analysis,
        "gap_risk": risk,
    }


def _analyze_amplitude(abs_amp: float, gap_direction: str,
                        event_strength: str, percentile: float) -> dict:
    """分析跳空幅度"""
    if abs_amp >= 2.0:
        level_desc = "显著跳空"
        if event_strength in ("强", "中"):
            analysis = "跳空幅度显著且事件驱动明确，跳空与事件强度匹配度好"
        elif percentile < 30:
            analysis = "跳空幅度显著但缺乏事件支撑，可能为技术性突破或情绪驱动"
        else:
            analysis = "跳空幅度显著但缺乏事件和位置支撑，情绪成分偏大"
    elif abs_amp >= 0.5:
        level_desc = "中等跳空"
        if event_strength in ("强", "中"):
            analysis = "跳空幅度中等，有事件驱动配合，属于合理预期反映"
        else:
            analysis = "跳空幅度中等，但缺乏明确事件驱动，需观察后续走势"
    else:
        level_desc = "微弱跳空"
        analysis = "跳空幅度较小，属于正常波动范围，需结合其他维度判断"

    return {
        "amplitude": abs_amp,
        "level_desc": level_desc,
        "analysis": analysis,
    }


def _analyze_market_context(gap_direction: str, board_sync: bool,
                             board_hot: bool, board_avg_change: float,
                             volume: int, prev_volume: int) -> dict:
    """分析市场环境"""
    board_analysis = ""
    if board_sync and gap_direction == "高开":
        board_analysis = f"板块同步走强（均涨幅{board_avg_change:+.2f}%），形成板块共振"
        if board_hot:
            board_analysis += "，板块热度高"
    elif board_sync and gap_direction == "低开":
        board_analysis = f"板块同步走弱（均涨幅{board_avg_change:+.2f}%），系统性下跌"
    else:
        board_analysis = "板块走势与个股方向不一致，个股独立行情"

    vol_analysis = ""
    if volume > 0 and prev_volume > 0:
        ratio = volume / prev_volume if prev_volume > 0 else 1.0
        if ratio > 2.0:
            vol_analysis = "成交量大幅放大（2倍以上），资金剧烈博弈"
        elif ratio > 1.5:
            vol_analysis = "成交量显著放大，资金入场意愿强"
        elif ratio > 1.0:
            vol_analysis = "成交量温和放大，市场参与度适中"
        else:
            vol_analysis = "成交量无明显放大，市场观望情绪较浓"
    elif volume > 0:
        vol_analysis = "成交量数据正常"

    return {
        "board_sync": board_sync,
        "board_hot": board_hot,
        "board_avg_change": board_avg_change,
        "board_analysis": board_analysis,
        "volume_analysis": vol_analysis,
    }


def _final_judgment(has_event: bool, event_strength: str,
                    abs_amp: float, percentile: float,
                    gap_direction: str, board_sync: bool,
                    board_hot: bool, event_type: str,
                    position_level: str, confidence: str) -> tuple:
    """
    最终类型判定，返回 (type_name, detail, confidence_level)

    判定逻辑树：
    1. 有事件 + 幅度大 + 板块共振 → 情绪强化型
    2. 有事件 + 幅度大 → 事件驱动型
    3. 有事件 + 幅度小 → 事件驱动型(小幅)
    4. 无事件 + 幅度大 + 位置低 → 技术触发型
    5. 无事件 + 幅度大 + 位置高 → 情绪性高低开
    6. 无事件 + 幅度小 → 补涨补跌型
    """
    has_board_support = board_sync and board_hot

    if has_event and abs_amp >= 1.0 and event_strength in ("强", "中"):
        if has_board_support:
            # 事件+板块共振 → 情绪强化型
            detail = (
                f"【核心判定因子】事件驱动为主，板块共振强化\n"
                f"┌─ 事件维度：有明确驱动事件（{event_type}），事件强度{event_strength}，置信度{confidence}\n"
                f"├─ 板块维度：板块同步走强且热度高，形成事件+板块双重共振\n"
                f"├─ 幅度维度：跳空{abs_amp}%（显著），与事件强度匹配\n"
                f"├─ 位置维度：{position_level}（百分位{percentile}%）\n"
                f"└─ 结论：事件驱动为核心，板块共振强化了跳空力度，属于情绪强化型跳空"
            )
            return "情绪强化型", detail, "高"
        else:
            # 纯事件驱动
            detail = (
                f"【核心判定因子】事件驱动为主，个股独立行情\n"
                f"┌─ 事件维度：有明确驱动事件（{event_type}），事件强度{event_strength}，置信度{confidence}\n"
                f"├─ 幅度维度：跳空{abs_amp}%（显著），跳空幅度与事件强度匹配\n"
                f"├─ 位置维度：{position_level}（百分位{percentile}%），{('低位突破空间充分' if percentile < 30 else '中位有向上空间' if percentile < 70 else '高位需警惕风险')}\n"
                f"├─ 板块维度：{'板块同步走强' if board_sync else '板块走势独立'}\n"
                f"└─ 结论：有明确事件驱动且强度足够，跳空幅度合理，归类为事件驱动型跳空"
            )
            return "事件驱动型", detail, "高"

    elif has_event and abs_amp >= 1.0 and event_strength == "弱":
        detail = (
            f"【核心判定因子】有事件驱动但强度偏弱\n"
            f"┌─ 事件维度：有事件（{event_type}）但强度偏弱，置信度{confidence}\n"
            f"├─ 幅度维度：跳空{abs_amp}%（显著），但事件强度不足以支撑如此幅度\n"
            f"├─ 位置维度：{position_level}（百分位{percentile}%），{('位置偏高，追高风险大' if percentile > 70 else '位置适中')}\n"
            f"└─ 结论：虽有事件驱动但强度不足，跳空幅度与事件不匹配，归类为事件驱动型(弱)"
        )
        return "事件驱动型(弱)", detail, "中"

    elif has_event and abs_amp < 1.0:
        detail = (
            f"【核心判定因子】有事件支撑但跳空幅度较小\n"
            f"┌─ 事件维度：有事件（{event_type}），事件强度{event_strength}，置信度{confidence}\n"
            f"├─ 幅度维度：跳空仅{abs_amp}%（小幅），市场对事件的反应不够充分\n"
            f"├─ 位置维度：{position_level}（百分位{percentile}%），{('位置偏高限制上涨空间' if percentile > 70 else '位置适中')}\n"
            f"├─ 可能原因：①事件利好已被提前消化 ②市场对该事件不敏感 ③存在其他压制因素\n"
            f"└─ 结论：有事件但幅度偏小，归类为事件驱动型(小幅)"
        )
        return "事件驱动型(小幅)", detail, "中"

    elif not has_event and abs_amp >= 1.5 and percentile < 50:
        detail = (
            f"【核心判定因子】技术性突破，无明显事件驱动\n"
            f"┌─ 事件维度：无明显事件驱动，未匹配到关键事件关键词\n"
            f"├─ 幅度维度：跳空{abs_amp}%（显著），属于技术性跳空范畴\n"
            f"├─ 位置维度：{position_level}（百分位{percentile}%），位置偏低/中位，有突破空间\n"
            f"├─ 板块维度：{'板块同步走强' if board_sync else '板块走势独立'}\n"
            f"└─ 结论：无明显事件驱动但跳空幅度大，位置偏低，可能为技术性突破/关键支撑位反弹，归类为技术触发型"
        )
        return "技术触发型", detail, "中"

    elif not has_event and abs_amp >= 1.5 and percentile >= 50:
        detail = (
            f"【核心判定因子】情绪驱动为主，缺乏事件和结构支撑\n"
            f"┌─ 事件维度：无明显事件驱动\n"
            f"├─ 幅度维度：跳空{abs_amp}%（显著），但缺乏事件支撑\n"
            f"├─ 位置维度：{position_level}（百分位{percentile}%），位置偏高\n"
            f"├─ 风险提示：①高位跳空缺乏事件支撑，情绪成分偏大 ②追高风险较大 ③回补概率较高\n"
            f"└─ 结论：无明显事件驱动且位置偏高，跳空主要由市场情绪推动，归类为情绪性高低开"
        )
        return "情绪性高低开", detail, "低"

    else:
        detail = (
            f"【核心判定因子】正常波动，无明显驱动力\n"
            f"┌─ 事件维度：无明显事件驱动\n"
            f"├─ 幅度维度：跳空{abs_amp}%（小幅），属正常波动范围\n"
            f"├─ 位置维度：{position_level}（百分位{percentile}%），位置合理\n"
            f"├─ 板块维度：{'板块同步' if board_sync else '板块走势独立'}\n"
            f"└─ 结论：小幅跳空，无明显事件驱动，位置合理，属于正常波动范畴，归类为补涨补跌型"
        )
        return "补涨补跌型", detail, "高"


def _score_gap_quality(gap_amplitude: float, position_data: dict,
                       event_data: dict, board_data: dict,
                       volume: int, stock_data: dict) -> dict:
    """缺口质量评分（4维度）"""
    event_strength = event_data.get("event_strength", "弱")
    confidence = event_data.get("confidence", "低")
    _event_score = {"强": "高", "中": "中", "弱": "低"}

    event_support = _event_score.get(event_strength, "低")
    if confidence == "高" and event_strength == "强":
        event_support = "高"

    percentile = position_data.get("percentile", 50)
    ma5_dev = position_data.get("ma5_deviation", 0)
    ma20_dev = position_data.get("ma20_deviation", 0)

    if percentile < 40 and gap_amplitude > 0 and ma20_dev < 3:
        structure_fit = "高"
    elif percentile > 70 and gap_amplitude > 0:
        structure_fit = "低"
    else:
        structure_fit = "中"

    abs_amp = abs(gap_amplitude)
    if abs_amp > 3.0:
        gap_fill_risk = "高"
    elif abs_amp < 0.5:
        gap_fill_risk = "低"
    elif percentile < 30 and gap_amplitude > 0:
        gap_fill_risk = "低"
    elif percentile > 70 and gap_amplitude > 0:
        gap_fill_risk = "高"
    else:
        gap_fill_risk = "中"

    open_price = stock_data.get("open", 0)
    current_price = stock_data.get("price", 0)
    if volume > 0 and current_price > open_price:
        intraday_continuity = "高"
    elif current_price >= open_price * 0.995:
        intraday_continuity = "中"
    else:
        intraday_continuity = "低"

    score_map = {"高": 3, "中": 2, "低": 1}
    total_score = score_map.get(event_support, 2) + score_map.get(structure_fit, 2) + \
                  (4 - score_map.get(gap_fill_risk, 2)) + score_map.get(intraday_continuity, 2)

    if total_score >= 10:
        overall = "A（优质缺口）"
    elif total_score >= 7:
        overall = "B（良好缺口）"
    elif total_score >= 5:
        overall = "C（一般缺口）"
    else:
        overall = "D（风险缺口）"

    return {
        "event_support": event_support,
        "structure_fit": structure_fit,
        "gap_fill_risk": gap_fill_risk,
        "intraday_continuity": intraday_continuity,
        "total_score": total_score,
        "max_score": 12,
        "overall": overall,
    }


def _generate_observation(gap_type: dict, quality_score: dict,
                          gap_amplitude: float, gap_direction: str,
                          position_data: dict, event_data: dict,
                          stock_data: dict) -> dict:
    """观察框架生成"""
    abs_amp = abs(gap_amplitude)
    overall = quality_score.get("overall", "C（一般缺口）")
    event_type = event_data.get("event_type", "未知")
    position_level = position_data.get("position_level", "中位区间(30%-70%)")
    percentile = position_data.get("percentile", 50)

    confirm_signals = []
    if gap_direction == "高开":
        confirm_signals.append("开盘后30分钟内股价站稳开盘价上方，确认跳空有效")
        confirm_signals.append("成交量较前日放大50%以上，资金入场意愿强")
        confirm_signals.append("所属板块同步走强，形成板块共振")
    else:
        confirm_signals.append("开盘后30分钟内股价未进一步下探，企稳迹象")
        confirm_signals.append("成交量萎缩，卖压衰竭信号")
        confirm_signals.append("所属板块未同步走弱")

    if "事件" in gap_type.get("type", ""):
        confirm_signals.append("事件催化持续发酵，后续有更多利好跟进")

    weak_signals = []
    if gap_direction == "高开":
        weak_signals.append("开盘冲高后持续回落，回补当日跳空缺口")
        weak_signals.append("成交量放大但股价走低，资金出货迹象")
        weak_signals.append("次日跳空低开，确认缺口无效")
    else:
        weak_signals.append("开盘后持续走低，跌幅扩大至3%以上")
        weak_signals.append("成交量放大伴随下跌，恐慌抛售")
        weak_signals.append("次日跳空低开，缺口加速")

    if "情绪" in gap_type.get("type", "") or overall.startswith("D"):
        weak_signals.append("追高风险较大，建议等待回调确认")

    if gap_direction == "高开":
        if overall.startswith("A") or overall.startswith("B"):
            if percentile < 30:
                conclusion = f"低位高开{abs_amp}%，事件驱动明确，结构配合良好，属于优质跳空缺口，有望开启新一轮上涨行情"
            elif percentile < 70:
                conclusion = f"中位高开{abs_amp}%，事件+结构配合度中等，需观察后续量能确认"
            else:
                conclusion = f"高位高开{abs_amp}%，追高风险偏大，需警惕冲高回落"
        else:
            conclusion = f"高开{abs_amp}%但缺乏事件和结构支撑，情绪成分偏大，谨慎观望为宜"
    else:
        if overall.startswith("A") or overall.startswith("B"):
            conclusion = f"低开{abs_amp}%有事件驱动配合，但结构偏弱，需等待企稳信号"
        else:
            conclusion = f"低开{abs_amp}%且无支撑，弱势格局明显，建议回避"

    return {
        "confirm_signals": confirm_signals,
        "weak_signals": weak_signals,
        "conclusion": conclusion,
    }