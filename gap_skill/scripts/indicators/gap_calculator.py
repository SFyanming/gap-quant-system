"""
跳空计算模块
计算跳空幅度、分类跳空类型
"""


def calc_gap(open_price: float, pre_close: float) -> float:
    """
    计算跳空幅度（百分比）

    Args:
        open_price: 开盘价
        pre_close: 昨收价

    Returns:
        跳空幅度百分比（正数=高开，负数=低开，0=平开）
    """
    if pre_close == 0:
        return 0.0
    return round((open_price - pre_close) / pre_close * 100, 2)


def classify_gap_level(amplitude: float) -> str:
    """
    分类跳空等级

    Args:
        amplitude: 跳空幅度(%)

    Returns:
        str: "显著高开" / "中等高开" / "微弱高开" / "平开" / "微弱低开" / "中等低开" / "显著低开"
    """
    abs_amp = abs(amplitude)

    if amplitude > 0:
        if abs_amp >= 2.0:
            return "显著高开"
        elif abs_amp >= 0.5:
            return "中等高开"
        else:
            return "微弱高开"
    elif amplitude < 0:
        if abs_amp >= 2.0:
            return "显著低开"
        elif abs_amp >= 0.5:
            return "中等低开"
        else:
            return "微弱低开"
    else:
        return "平开"


def get_gap_direction(open_price: float, pre_close: float) -> str:
    """
    判断跳空方向

    Args:
        open_price: 开盘价
        pre_close: 昨收价

    Returns:
        "高开" / "低开" / "平开"
    """
    if open_price > pre_close:
        return "高开"
    elif open_price < pre_close:
        return "低开"
    return "平开"