"""
降级链管理模块
管理主→备→兜底的数据获取链路，按顺序尝试，第一个成功返回
"""
import logging
import time

logger = logging.getLogger("gap_analysis.fallback")


class FallbackChain:
    """
    降级链：按优先级依次尝试多个数据源，第一个成功返回

    用法：
        chain = FallbackChain([
            ("tencent", source_tencent.get_stock_quote),
            ("sina", source_sina.get_stock_quote),
        ])
        result = chain.execute("600000")
    """

    def __init__(self, sources: list, timeout: int = 5):
        """
        初始化降级链

        Args:
            sources: [(name, callable), ...] 按优先级排序的数据源列表
            timeout: 每个数据源的超时时间(秒)
        """
        self.sources = sources
        self.timeout = timeout

    def execute(self, code: str) -> dict:
        """
        按顺序执行数据源，第一个成功返回

        Args:
            code: 股票代码

        Returns:
            标准化数据字典（含 source 字段标记实际来源）
        """
        errors = []
        for name, source_func in self.sources:
            try:
                result = source_func(code, timeout=self.timeout)
                if result.get("success"):
                    logger.info(f"[{name}] 数据获取成功: {code}")
                    return result
                else:
                    error_msg = result.get("error", "未知错误")
                    logger.warning(f"[{name}] 数据获取失败: {error_msg}")
                    errors.append(f"{name}: {error_msg}")
            except Exception as e:
                logger.error(f"[{name}] 执行异常: {e}")
                errors.append(f"{name}: {e}")

        # 所有数据源均失败
        return {
            "success": False,
            "code": code,
            "errors": errors,
            "source": "none",
        }


def build_quote_fallback_chain(timeout: int = 5) -> FallbackChain:
    """构建行情数据获取的降级链：腾讯主 → 新浪备"""
    from . import source_tencent, source_sina

    return FallbackChain(
        sources=[
            ("tencent", source_tencent.get_stock_quote),
            ("sina", source_sina.get_stock_quote),
        ],
        timeout=timeout,
    )