"""
模拟数据生成器
生成合理的模拟行情数据用于测试和DEMO
"""
import random
from datetime import datetime, timedelta


def generate_mock_data(code: str) -> dict:
    """
    生成一组模拟的行情数据

    返回格式与 DataHub._get_all 一致：
    {
        "success": True,
        "code": str,
        "quote": {...},
        "news": {...},
        "board": {...},
    }
    """
    # 根据股票代码后缀生成不同的模拟场景
    code_suffix = code[-3:] if len(code) >= 3 else code
    seed = int(code_suffix) % 5

    # 场景配置：高开场景、低开场景、平开场景
    scenarios = [
        # 场景0：利好高开，低位突破
        {
            "name": "浦发银行",
            "pre_close": 8.50,
            "open": 8.72,      # 高开2.59%
            "price": 8.75,
            "high": 8.82,
            "low": 8.68,
            "volume": 38500000,
            "high_60d": 10.20,
            "low_60d": 7.80,
            "ma5": 8.42,
            "ma10": 8.35,
            "ma20": 8.28,
            "news_scenario": "利好",
            "board_scenario": 0,
        },
        # 场景1：利好高开，高位放量
        {
            "name": "贵州茅台",
            "pre_close": 1680.00,
            "open": 1715.00,    # 高开2.08%
            "price": 1720.00,
            "high": 1735.00,
            "low": 1710.00,
            "volume": 5200000,
            "high_60d": 1780.00,
            "low_60d": 1480.00,
            "ma5": 1690.00,
            "ma10": 1670.00,
            "ma20": 1650.00,
            "news_scenario": "利好",
            "board_scenario": 1,
        },
        # 场景2：利好高开，技术突破
        {
            "name": "宁德时代",
            "pre_close": 185.00,
            "open": 190.50,     # 高开2.97%
            "price": 192.00,
            "high": 195.00,
            "low": 189.50,
            "volume": 28000000,
            "high_60d": 200.00,
            "low_60d": 160.00,
            "ma5": 183.00,
            "ma10": 180.00,
            "ma20": 178.00,
            "news_scenario": "利好",
            "board_scenario": 2,
        },
        # 场景3：低开，弱势
        {
            "name": "中信证券",
            "pre_close": 22.00,
            "open": 21.56,      # 低开2.0%
            "price": 21.50,
            "high": 21.80,
            "low": 21.30,
            "volume": 45000000,
            "high_60d": 25.00,
            "low_60d": 20.00,
            "ma5": 22.20,
            "ma10": 22.50,
            "ma20": 22.80,
            "news_scenario": "利空",
            "board_scenario": 3,
        },
        # 场景4：高开，多空交织
        {
            "name": "中国平安",
            "pre_close": 45.00,
            "open": 45.68,      # 高开1.51%
            "price": 45.60,
            "high": 46.20,
            "low": 45.30,
            "volume": 32000000,
            "high_60d": 52.00,
            "low_60d": 40.00,
            "ma5": 45.20,
            "ma10": 44.80,
            "ma20": 44.50,
            "news_scenario": "多空交织",
            "board_scenario": 4,
        },
    ]

    scenario = scenarios[seed]

    today = datetime.now().strftime("%Y-%m-%d")
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    # 构建新闻数据
    news_map = {
        "利好": [
            {"title": f"{scenario['name']}发布2024年年度报告：业绩超预期增长", "date": yesterday, "type": "公告", "keywords": ["业绩增长", "年报", "超预期"]},
            {"title": f"{scenario['name']}获多家机构增持评级", "date": today, "type": "研报", "keywords": ["增持", "评级上调", "机构看好"]},
            {"title": f"板块迎来政策利好，{scenario['name']}受益明显", "date": today, "type": "新闻", "keywords": ["政策利好", "板块受益"]},
            {"title": f"{scenario['name']}北向资金净买入超1.5亿元", "date": today, "type": "新闻", "keywords": ["北向资金", "净买入"]},
            {"title": f"行业景气度回升，{scenario['name']}市场份额持续提升", "date": yesterday, "type": "新闻", "keywords": ["景气度回升", "市场份额"]},
        ],
        "利空": [
            {"title": f"{scenario['name']}2024年净利润同比下降15%", "date": yesterday, "type": "公告", "keywords": ["业绩下滑", "净利润下降"]},
            {"title": f"多家机构下调{scenario['name']}评级至「中性」", "date": today, "type": "研报", "keywords": ["评级下调", "中性"]},
            {"title": f"板块资金流出明显，{scenario['name']}遭主力减持", "date": today, "type": "新闻", "keywords": ["资金流出", "主力减持"]},
            {"title": f"行业监管政策收紧，{scenario['name']}业务受影响", "date": yesterday, "type": "新闻", "keywords": ["政策收紧", "监管"]},
        ],
        "多空交织": [
            {"title": f"{scenario['name']}发布2024年年度报告：净利润同比增长5%", "date": yesterday, "type": "公告", "keywords": ["业绩增长", "年报"]},
            {"title": f"{scenario['name']}创新业务取得突破", "date": yesterday, "type": "新闻", "keywords": ["创新业务", "技术突破"]},
            {"title": f"板块整体走弱，{scenario['name']}承压", "date": today, "type": "新闻", "keywords": ["板块走弱", "承压"]},
            {"title": f"机构对{scenario['name']}后市分歧加大", "date": today, "type": "研报", "keywords": ["后市分歧", "多空"]},
        ],
    }

    return {
        "success": True,
        "code": code,
        "quote": {
            "success": True,
            "code": code,
            "name": scenario["name"],
            "open": scenario["open"],
            "pre_close": scenario["pre_close"],
            "price": scenario["price"],
            "high": scenario["high"],
            "low": scenario["low"],
            "volume": scenario["volume"],
            "source": "mock",
            "high_60d": scenario["high_60d"],
            "low_60d": scenario["low_60d"],
            "ma5": scenario["ma5"],
            "ma10": scenario["ma10"],
            "ma20": scenario["ma20"],
        },
        "news": {
            "success": True,
            "code": code,
            "stock_name": scenario["name"],
            "news": news_map[scenario["news_scenario"]][:5],
        },
        "board": {
            "success": True,
            "code": code,
            "boards": [
                {"name": "金融板块", "change_pct": 1.2, "hot_level": "中"},
                {"name": "沪深300", "change_pct": 0.8, "hot_level": "低"},
            ],
        },
    }