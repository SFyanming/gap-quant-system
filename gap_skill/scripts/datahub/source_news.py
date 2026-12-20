"""
新闻/公告获取模块（真实数据源 + 模拟数据兜底）

数据源优先级：
1. 同花顺新闻页面（stockpage.10jqka.com.cn）— 爬取
2. 东方财富公告页面（data.eastmoney.com）— 爬取
3. 模拟数据（兜底）
"""
import re
import json
from datetime import datetime, timedelta
import requests


def get_news(code: str, count: int = 5) -> dict:
    """
    获取股票相关新闻/公告

    真实数据源链路：
    1. 同花顺新闻页面 → 2. 东方财富公告页面 → 3. 模拟数据

    Args:
        code: 股票代码，如 "601318"
        count: 获取新闻数量

    Returns:
        {
            "success": bool,
            "code": str,
            "stock_name": str,
            "news": [{"title", "date", "source", "type", "keywords"}, ...],
            "source": "thsi" / "eastmoney" / "mock"
        }
    """
    clean_code = code.strip()
    for prefix in ["sh", "sz"]:
        if clean_code.startswith(prefix):
            clean_code = clean_code[len(prefix):]
            break

    # 尝试1：同花顺新闻页面
    result = _try_thsi_news(clean_code, count)
    if result["success"]:
        return result

    # 尝试2：东方财富公告页面
    result = _try_eastmoney_news(clean_code, count)
    if result["success"]:
        return result

    # 兜底：模拟数据
    return _mock_news(clean_code, count)


def _try_thsi_news(code: str, count: int) -> dict:
    """尝试从同花顺股票新闻页获取新闻"""
    try:
        url = f"https://stockpage.10jqka.com.cn/{code}/news/"
        resp = requests.get(url, timeout=5, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        })
        resp.encoding = "utf-8"
        html = resp.text
        news_items = []

        # 模式1：提取 Next.js 页面中的 __NEXT_DATA__ JSON
        next_data_match = re.search(r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.DOTALL)
        if next_data_match:
            try:
                data = json.loads(next_data_match.group(1))
                # 遍历 props 寻找新闻数据
                props = data.get("props", {}).get("pageProps", {})
                # 递归搜索新闻列表
                news_list = _find_news_in_dict(props)
                if news_list:
                    for item in news_list[:count]:
                        title = item.get("title", item.get("name", ""))
                        if title and len(title) > 5:
                            news_items.append({
                                "title": title,
                                "date": item.get("date", item.get("time", item.get("createTime", datetime.now().strftime("%Y-%m-%d"))))[:10],
                                "source": "同花顺",
                                "type": "新闻",
                                "keywords": _extract_keywords(title),
                            })
            except (json.JSONDecodeError, KeyError):
                pass

        # 模式2：查找页面中可见的新闻标题（非JS渲染部分）
        if not news_items:
            # 提取title标签中的内容
            title_match = re.search(r'<title>([^<]+)</title>', html)
            page_title = title_match.group(1) if title_match else ""

            # 从页面文本中提取新闻
            # 移除script和style标签
            clean_html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL)
            clean_html = re.sub(r'<style[^>]*>.*?</style>', '', clean_html, flags=re.DOTALL)
            # 提取文本块
            text_blocks = re.findall(r'>([^<]{10,})<', clean_html)
            seen = set()
            for block in text_blocks:
                block = block.strip()
                if block not in seen and len(block) > 10 and len(block) < 100:
                    seen.add(block)
                    # 只保留看起来像新闻标题的文本（含常见新闻关键词）
                    if any(kw in block for kw in ["公告", "报告", "发布", "增长", "下跌", "评级", "资金", "政策", "板块", "业绩", "签约", "中标", "订单", "突破", "创新", "合作", "投资", "融资", "分红", "回购", "增持", "减持"]):
                        news_items.append({
                            "title": block,
                            "date": datetime.now().strftime("%Y-%m-%d"),
                            "source": "同花顺",
                            "type": "新闻",
                            "keywords": _extract_keywords(block),
                        })
                        if len(news_items) >= count:
                            break

        if news_items:
            return {
                "success": True,
                "code": code,
                "stock_name": "",
                "news": news_items[:count],
                "source": "thsi",
            }

        return {"success": False, "code": code, "error": "未提取到新闻"}

    except Exception as e:
        return {"success": False, "code": code, "error": str(e)}


def _find_news_in_dict(obj, depth=0):
    """递归搜索字典中的新闻列表"""
    if depth > 5:
        return None
    if isinstance(obj, dict):
        # 检查是否有新闻列表特征
        if "title" in obj and "date" in obj:
            return [obj]
        if "list" in obj and isinstance(obj["list"], list):
            return obj["list"]
        if "news" in obj and isinstance(obj["news"], list):
            return obj["news"]
        if "items" in obj and isinstance(obj["items"], list):
            return obj["items"]
        if "data" in obj and isinstance(obj["data"], list):
            return obj["data"]
        # 递归搜索
        for key, val in obj.items():
            if isinstance(val, (dict, list)):
                result = _find_news_in_dict(val, depth + 1)
                if result:
                    return result
    elif isinstance(obj, list):
        if len(obj) > 0 and isinstance(obj[0], dict) and "title" in obj[0]:
            return obj
        for item in obj[:10]:
            if isinstance(item, (dict, list)):
                result = _find_news_in_dict(item, depth + 1)
                if result:
                    return result
    return None


def _try_eastmoney_news(code: str, count: int) -> dict:
    """尝试从东方财富公告页面获取新闻"""
    try:
        url = f"https://data.eastmoney.com/notices/detail/{code}.html"
        resp = requests.get(url, timeout=5, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        })
        resp.encoding = "gbk"
        html = resp.text

        # 验证页面是否包含有效内容（检查是否包含常见中文字符）
        if not html or len(html) < 1000:
            return {"success": False, "code": code, "error": "页面内容过短"}

        # 检查是否包含乱码（大量非中文ASCII字符）
        chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', html))
        total_chars = len(html)
        chinese_ratio = chinese_chars / total_chars if total_chars > 0 else 0
        if chinese_ratio < 0.05:
            return {"success": False, "code": code, "error": f"内容异常(中文占比{chinese_ratio:.1%})"}

        news_items = []

        # 提取公告标题 - 查找<a>标签中的公告
        anchors = re.findall(r'<a[^>]*href="([^"]*)"[^>]*title="([^"]*)"[^>]*>', html)
        seen = set()
        for url, title in anchors:
            title = title.strip()
            if title not in seen and len(title) > 5 and chinese_ratio > 0.3:
                # 检查是否包含有效中文
                if re.search(r'[\u4e00-\u9fff]', title):
                    seen.add(title)
                    news_items.append({
                        "title": title,
                        "date": datetime.now().strftime("%Y-%m-%d"),
                        "source": "东方财富",
                        "type": "公告",
                        "keywords": _extract_keywords(title),
                    })
                    if len(news_items) >= count:
                        break

        if news_items:
            return {
                "success": True,
                "code": code,
                "stock_name": "",
                "news": news_items[:count],
                "source": "eastmoney",
            }

        return {"success": False, "code": code, "error": "未提取到有效公告"}

    except Exception as e:
        return {"success": False, "code": code, "error": str(e)}


def _extract_keywords(title: str) -> list:
    """从标题中提取关键词"""
    keyword_map = {
        "业绩": ["业绩增长", "净利润", "营收", "扭亏为盈", "超预期", "利润大增", "利润"],
        "政策": ["政策利好", "政策支持", "国务院", "央行", "降准", "降息", "减税", "监管"],
        "技术": ["技术突破", "研发", "创新", "专利", "新产品", "突破"],
        "订单": ["订单", "中标", "合同", "签约", "大单", "订单"],
        "资金": ["北向资金", "净买入", "增持", "减持", "资金流入", "资金流出"],
        "评级": ["买入评级", "增持评级", "减持", "评级上调", "目标价"],
        "分红": ["分红", "送股", "转增", "派息", "股息"],
        "行业": ["景气度", "回暖", "需求旺盛", "产能", "板块"],
        "风险": ["风险警示", "下跌", "亏损", "诉讼", "风险提示"],
    }

    matched = []
    for category, words in keyword_map.items():
        for word in words:
            if word in title:
                matched.append(word)
                break

    return matched if matched else ["其他"]


def _mock_news(code: str, count: int) -> dict:
    """模拟数据兜底"""
    today = datetime.now().strftime("%Y-%m-%d")
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    code_suffix = code[-3:] if len(code) >= 3 else code
    seed = int(code_suffix) % 5

    news_templates = [
        {
            "stock_name": "浦发银行",
            "items": [
                {"title": "浦发银行发布2024年年度报告：净利润同比增长8.5%", "date": yesterday, "type": "公告", "keywords": ["业绩增长", "年报", "净利润"]},
                {"title": "浦发银行数字化转型加速，AI金融产品上线", "date": yesterday, "type": "新闻", "keywords": ["数字化转型", "AI金融"]},
                {"title": "浦发银行获北向资金净买入2.3亿元", "date": today, "type": "新闻", "keywords": ["北向资金", "净买入"]},
                {"title": "银行业板块整体回暖，政策利好持续释放", "date": today, "type": "新闻", "keywords": ["银行板块", "政策利好"]},
            ]
        },
        {
            "stock_name": "贵州茅台",
            "items": [
                {"title": "贵州茅台2024年营收突破1500亿元", "date": yesterday, "type": "公告", "keywords": ["营收增长", "年报"]},
                {"title": "飞天茅台批发价小幅回升，经销商库存下降", "date": yesterday, "type": "新闻", "keywords": ["飞天茅台", "批发价", "库存下降"]},
                {"title": "白酒板块获资金关注，北向资金持续加仓", "date": today, "type": "新闻", "keywords": ["白酒板块", "资金关注"]},
                {"title": "中信证券：白酒行业景气度有望触底回升", "date": today, "type": "研报", "keywords": ["景气度", "触底回升"]},
            ]
        },
        {
            "stock_name": "宁德时代",
            "items": [
                {"title": "宁德时代发布新一代钠离子电池，能量密度提升20%", "date": yesterday, "type": "公告", "keywords": ["钠离子电池", "技术突破", "能量密度"]},
                {"title": "新能源汽车销量再创新高，动力电池需求旺盛", "date": today, "type": "新闻", "keywords": ["新能源汽车", "动力电池", "需求旺盛"]},
                {"title": "宁德时代获海外车企大额订单，出海战略加速", "date": yesterday, "type": "新闻", "keywords": ["海外订单", "出海"]},
                {"title": "多家机构上调宁德时代目标价，看好长期增长", "date": today, "type": "研报", "keywords": ["目标价上调", "机构看好"]},
            ]
        },
        {
            "stock_name": "中信证券",
            "items": [
                {"title": "券商板块迎政策利好，行业整合加速", "date": today, "type": "新闻", "keywords": ["券商板块", "政策利好", "行业整合"]},
                {"title": "中信证券投行业务市场份额持续提升", "date": yesterday, "type": "新闻", "keywords": ["投行业务", "市场份额"]},
                {"title": "市场成交额放大，券商经纪业务收入有望增长", "date": today, "type": "新闻", "keywords": ["市场成交额", "经纪业务"]},
            ]
        },
        {
            "stock_name": "中国平安",
            "items": [
                {"title": "中国平安保险业务结构优化，寿险新业务价值增长", "date": yesterday, "type": "公告", "keywords": ["保险业务", "结构优化", "新业务价值"]},
                {"title": "保险板块估值处于历史低位，机构建议增持", "date": today, "type": "研报", "keywords": ["保险板块", "估值低位", "增持"]},
                {"title": "中国平安科技创新持续发力，金融科技布局领先", "date": yesterday, "type": "新闻", "keywords": ["金融科技", "科技创新"]},
            ]
        },
    ]

    template = news_templates[seed]

    return {
        "success": True,
        "code": code,
        "stock_name": template["stock_name"],
        "news": template["items"][:count],
        "source": "mock",
    }