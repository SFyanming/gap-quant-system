"""
新浪财经行情数据源（备用数据源）
接口：hq.sinajs.cn/list=sh600000
返回格式：逗号分隔字段
"""
import requests


def _to_sinacode(code: str) -> str:
    """将股票代码转为新浪接口格式"""
    code = code.strip()
    if code.startswith("sh") or code.startswith("sz"):
        return code
    if code.startswith("6"):
        return f"sh{code}"
    return f"sz{code}"


def get_stock_quote(code: str, timeout: int = 5) -> dict:
    """
    获取个股实时行情（备用数据源）
    返回标准化字典（与腾讯源格式一致）
    """
    sinacode = _to_sinacode(code)
    url = f"https://hq.sinajs.cn/list={sinacode}"
    headers = {
        "Referer": "https://finance.sina.com.cn",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    }
    try:
        resp = requests.get(url, timeout=timeout, headers=headers)
        resp.encoding = "gbk"
        text = resp.text.strip()

        if not text or "=" not in text:
            return {"success": False, "code": code, "source": "sina", "error": "空响应"}

        # 新浪返回格式: var hq_str_sh600000="浦发银行,最新价,涨跌幅,涨跌额,买一价,...,昨收,开盘,最高,最低,...";
        raw = text.split("=", 1)[1].strip().strip('"').strip(";")
        fields = raw.split(",")

        if len(fields) < 32:
            return {"success": False, "code": code, "source": "sina", "error": f"字段数不足: {len(fields)}"}

        # 新浪字段索引: 0=股票名, 1=开盘, 2=昨收, 3=最新价, 4=最高, 5=最低, 6=买一价, 7=卖一价
        # 8=成交量(手), 9=成交额
        name = fields[0]
        open_price = float(fields[1]) if fields[1] else 0.0
        pre_close = float(fields[2]) if fields[2] else 0.0
        price = float(fields[3]) if fields[3] else 0.0
        high = float(fields[4]) if fields[4] else 0.0
        low = float(fields[5]) if fields[5] else 0.0
        volume = int(fields[8]) if fields[8] else 0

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
            "source": "sina",
        }
    except Exception as e:
        return {"success": False, "code": code, "source": "sina", "error": str(e)}