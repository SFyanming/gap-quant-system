"""
主入口脚本
接收股票代码，执行完整分析流程，生成HTML报告

用法：
    python scripts/run_all.py 600000
    python scripts/run_all.py 600000 --mock   # 使用模拟数据

示例：
    python scripts/run_all.py 600000
    python scripts/run_all.py sz000001
    python scripts/run_all.py 600000 --mock
"""
import sys
import os
import logging

# 确保项目根目录在sys.path中
_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("run_all")


def run_analysis(code: str, use_mock: bool = False) -> str:
    """
    执行完整分析流程

    Args:
        code: 股票代码，如 "600000"、"sh600000"、"sz000001"
        use_mock: 是否使用模拟数据

    Returns:
        生成的HTML报告路径
    """
    # 标准化代码
    clean_code = code.strip()
    # 移除 sh/sz 前缀用于内部处理，但保留原始输入
    raw_code = clean_code
    for prefix in ["sh", "sz"]:
        if clean_code.startswith(prefix):
            clean_code = clean_code[len(prefix):]
            break

    logger.info(f"开始分析: {raw_code} (内部代码: {clean_code})")

    # ========== 第一步：获取数据 ==========
    if use_mock:
        logger.info("使用模拟数据...")
        from scripts.mock_data import generate_mock_data
        all_data = generate_mock_data(clean_code)
    else:
        logger.info("从实时数据源获取数据...")
        from scripts.datahub import DataHub
        hub = DataHub(timeout=5)
        all_data = hub.get_data("all", raw_code)

    if not all_data.get("success"):
        logger.error(f"数据获取失败: {all_data.get('error', '未知错误')}")
        # 自动降级到模拟数据
        logger.info("自动降级到模拟数据...")
        from scripts.mock_data import generate_mock_data
        all_data = generate_mock_data(clean_code)

    quote = all_data.get("quote", {})
    news_data = all_data.get("news", {})
    board_data = all_data.get("board", {})

    logger.info(f"股票: {quote.get('name', '未知')} | 开盘: {quote.get('open', 0)} | 昨收: {quote.get('pre_close', 0)}")

    # ========== 第二步：位置分析 ==========
    from scripts.indicators.position_judge import get_position_detail
    position_data = get_position_detail(
        current_price=quote.get("price", 0),
        high_60d=quote.get("high_60d", quote.get("high", 0) * 1.2),
        low_60d=quote.get("low_60d", quote.get("low", 0) * 0.8),
        ma5=quote.get("ma5", 0),
        ma10=quote.get("ma10", 0),
        ma20=quote.get("ma20", 0),
    )
    logger.info(f"位置分析: {position_data.get('summary', '')}")

    # ========== 第三步：事件关联 ==========
    from scripts.indicators.event_matcher import match_event_type
    event_data = match_event_type(news_data.get("news", []))
    logger.info(f"事件关联: {event_data.get('event_type', '未知')}")

    # ========== 第四步：核心分析 ==========
    from scripts.analyze_gap import analyze
    analysis_result = analyze(
        stock_data=quote,
        position_data=position_data,
        event_data=event_data,
        board_data=board_data,
    )
    logger.info(f"分析完成: 跳空类型={analysis_result['gap_type']['type']}, 评分={analysis_result['quality_score']['overall']}")

    # ========== 第五步：生成报告 ==========
    from scripts.generate_report import generate_html
    # 计算输出目录（相对于项目根目录）
    output_dir = os.path.join(_project_root, "output")
    report_path = generate_html(analysis_result, raw_code, output_dir=output_dir)
    logger.info(f"报告已生成: {report_path}")

    return report_path


def main():
    """命令行入口"""
    if len(sys.argv) < 2:
        print("用法: python run_all.py <股票代码> [--mock]")
        print("示例: python run_all.py 600000")
        print("      python run_all.py sz000001 --mock")
        sys.exit(1)

    code = sys.argv[1]
    use_mock = "--mock" in sys.argv

    try:
        report_path = run_analysis(code, use_mock=use_mock)
        print(f"\n✅ 分析完成！")
        print(f"📄 报告路径: {report_path}")
    except Exception as e:
        logger.exception(f"分析过程出错: {e}")
        print(f"\n❌ 分析失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()