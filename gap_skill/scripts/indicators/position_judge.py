"""
位置判断模块
计算股价在60日高低点中的百分位位置，结合均线偏离度辅助判断
"""


def judge_position(current_price: float, high_60d: float, low_60d: float) -> float:
    """
    计算股价在60日区间内的百分位位置

    Args:
        current_price: 当前价格
        high_60d: 60日最高价
        low_60d: 60日最低价

    Returns:
        百分位 (0~100)，0=最低点，100=最高点
    """
    if high_60d == low_60d:
        return 50.0
    percentile = (current_price - low_60d) / (high_60d - low_60d) * 100
    return round(min(max(percentile, 0), 100), 1)


def classify_position(percentile: float) -> str:
    """
    分类位置区间

    Args:
        percentile: 百分位 (0~100)

    Returns:
        "高位区间(>70%)" / "中位区间(30%-70%)" / "低位区间(<30%)"
    """
    if percentile >= 70:
        return "高位区间(>70%)"
    elif percentile >= 30:
        return "中位区间(30%-70%)"
    else:
        return "低位区间(<30%)"


def calc_ma_deviation(current_price: float, ma_value: float) -> float:
    """
    计算股价相对于均线的偏离度

    Args:
        current_price: 当前价格
        ma_value: 均线值

    Returns:
        偏离度百分比（正数=股价在均线上方，负数=下方）
    """
    if ma_value == 0:
        return 0.0
    return round((current_price - ma_value) / ma_value * 100, 2)


def get_position_detail(current_price: float, high_60d: float, low_60d: float,
                        ma5: float = 0, ma10: float = 0, ma20: float = 0) -> dict:
    """
    获取完整位置分析结果

    Args:
        current_price: 当前价格
        high_60d: 60日最高价
        low_60d: 60日最低价
        ma5: 5日均线（可选）
        ma10: 10日均线（可选）
        ma20: 20日均线（可选）

    Returns:
        {
            "percentile": float,       # 百分位
            "position_level": str,     # 位置等级
            "ma5_deviation": float,    # 5日线偏离度
            "ma10_deviation": float,   # 10日线偏离度
            "ma20_deviation": float,   # 20日线偏离度
            "summary": str             # 一句话总结
        }
    """
    percentile = judge_position(current_price, high_60d, low_60d)
    level = classify_position(percentile)

    result = {
        "percentile": percentile,
        "position_level": level,
        "ma5_deviation": calc_ma_deviation(current_price, ma5) if ma5 else 0,
        "ma10_deviation": calc_ma_deviation(current_price, ma10) if ma10 else 0,
        "ma20_deviation": calc_ma_deviation(current_price, ma20) if ma20 else 0,
    }

    # 生成一句话总结
    if percentile < 30:
        result["summary"] = f"股价处于60日周期低位(百分位{percentile}%)，跳空突破空间充分"
    elif percentile > 70:
        result["summary"] = f"股价处于60日周期高位(百分位{percentile}%)，追高风险较大"
    else:
        result["summary"] = f"股价处于60日周期中位(百分位{percentile}%)，位置适中"

    return result