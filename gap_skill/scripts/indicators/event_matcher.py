"""
事件关联模块（P1）
基于关键词匹配判断事件类型，预留真实接口位置

真实接口参考（东方财富公告API）：
    https://np-anotice-stock.eastmoney.com/api/security/ann
"""


def match_event_type(news_list: list) -> dict:
    """
    基于新闻/公告关联匹配事件类型

    Args:
        news_list: 新闻列表，每项含 title, keywords 等字段

    Returns:
        {
            "event_type": str,          # 事件类型
            "event_type_detail": str,    # 事件类型说明
            "confidence": str,           # 置信度: 高/中/低
            "matched_keywords": [str],   # 匹配到的关键词
            "event_strength": str,       # 事件强度: 强/中/弱
        }
    """
    # 事件类型关键词映射
    event_keywords = {
        "业绩利好": ["业绩增长", "净利润", "营收增长", "扭亏为盈", "业绩超预期", "利润大增"],
        "业绩利空": ["业绩亏损", "净利润下滑", "营收下降", "业绩不及预期", "亏损扩大"],
        "政策利好": ["政策利好", "政策支持", "利好政策", "国务院", "央行", "降准", "降息", "减税"],
        "政策利空": ["政策收紧", "监管加强", "利空政策", "调控", "限制"],
        "技术突破": ["技术突破", "研发", "创新", "专利", "新产品", "新技术"],
        "订单利好": ["订单", "中标", "合同", "签约", "大单"],
        "资金流入": ["北向资金", "净买入", "增持", "加仓", "资金流入"],
        "资金流出": ["北向资金净卖出", "减持", "减仓", "资金流出", "主力流出"],
        "行业利好": ["行业回暖", "景气度回升", "需求旺盛", "行业利好", "板块上涨"],
        "行业利空": ["行业下滑", "景气度下降", "需求疲软", "产能过剩"],
        "评级上调": ["买入", "增持", "评级上调", "目标价上调", "推荐"],
        "评级下调": ["卖出", "减持", "评级下调", "目标价下调", "谨慎"],
        "分红利好": ["分红", "送股", "转增", "派息", "股息"],
        "其他利好": ["利好", "积极", "增长", "突破", "领先"],
        "其他利空": ["利空", "风险", "下跌", "损失", "诉讼"],
    }

    # 汇总所有标题和关键词
    all_text = ""
    all_keywords = []
    for item in news_list:
        title = item.get("title", "")
        all_text += title + " "
        all_keywords.extend(item.get("keywords", []))

    # 匹配事件类型
    matched_types = []
    for event_type, keywords in event_keywords.items():
        for kw in keywords:
            if kw in all_text or kw in all_keywords:
                matched_types.append(event_type)
                break

    # 如果没有匹配到，返回"未知"
    if not matched_types:
        return {
            "event_type": "未知",
            "event_type_detail": "未匹配到明显的事件驱动信号",
            "confidence": "低",
            "matched_keywords": [],
            "event_strength": "弱",
        }

    # 判断事件类型（取第一个匹配的，去重后组合）
    unique_types = list(dict.fromkeys(matched_types))

    # 判断利好/利空
    positive_types = [t for t in unique_types if "利好" in t or "技术突破" in t or "订单" in t or "资金流入" in t or "评级上调" in t or "分红" in t]
    negative_types = [t for t in unique_types if "利空" in t or "资金流出" in t or "评级下调" in t]

    if positive_types and not negative_types:
        event_strength = "强" if len(positive_types) >= 2 else "中"
        event_type = "事件驱动利好"
        confidence = "高" if len(unique_types) >= 3 else "中"
    elif negative_types and not positive_types:
        event_strength = "强" if len(negative_types) >= 2 else "中"
        event_type = "事件驱动利空"
        confidence = "高" if len(unique_types) >= 3 else "中"
    else:
        event_strength = "中"
        event_type = "多空交织"
        confidence = "中"

    return {
        "event_type": event_type,
        "event_type_detail": f"匹配到事件类型: {', '.join(unique_types)}",
        "confidence": confidence,
        "matched_keywords": unique_types,
        "event_strength": event_strength,
    }