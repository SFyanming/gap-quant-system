"""
腾讯财经行情数据源（主数据源）
接口：qt.gtimg.cn/q=sh600000
返回格式：字段间用~分隔，第4字段为昨收，第2字段为最新价
"""
import requests


def _to_gtcode(code: str) -> str:
    """将股票代码转为腾讯接口格式，如 600000 -> sh600000, 000001 -> sz000001"""
    code = code.strip()
    if code.startswith("sh") or code.startswith("sz"):
        return code
    if code.startswith("6"):
        return f"sh{code}"
    return f"sz{code}"


def get_stock_quote(code: str, timeout: int = 5) -> dict:
    """
    获取个股实时行情（主数据源）
    返回标准化字典：
    {
        "success": bool,
        "code": str,
        "name": str,
        "open": float,
        "pre_close": float,
        "price": float,
        "high": float,
        "low": float,
        "volume": int,
        "source": "tencent"
    }
    """
    gtcode = _to_gtcode(code)
    url = f"https://qt.gtimg.cn/q={gtcode}"
    try:
        resp = requests.get(url, timeout=timeout)
        resp.encoding = "gbk"
        text = resp.text.strip()

        # 腾讯返回格式: v_sh600000="1~股票名~最新价~...~昨收~..."
        if not text or "=" not in text:
            return {"success": False, "code": code, "source": "tencent", "error": "空响应"}

        # 提取引号内的内容
        raw = text.split("=", 1)[1].strip().strip('"').strip(";")
        fields = raw.split("~")

        # 字段索引说明（腾讯接口）
        # 1: 股票名, 2: 最新价, 4: 昨收, 5: 开盘价, 6: 成交量(手)
        # 33: 最高, 34: 最低
        if len(fields) < 40:
            return {"success": False, "code": code, "source": "tencent", "error": f"字段数不足: {len(fields)}"}

        name = fields[1]
        price = float(fields[3]) if fields[3] else 0.0
        pre_close = float(fields[4]) if fields[4] else 0.0
        open_price = float(fields[5]) if fields[5] else 0.0
        volume = int(fields[6]) if fields[6] else 0
        high = float(fields[33]) if fields[33] else 0.0
        low = float(fields[34]) if fields[34] else 0.0

        return {
            "success": True,
            "code": code,
            "name": name,
            "open": open_price,
            "pre_close": pre_close,
            "price": price,
            "high": high,
            "low": low,
            "volume": volume,
            "source": "tencent",
        }
    except Exception as e:
        return {"success": False, "code": code, "source": "tencent", "error": str(e)}