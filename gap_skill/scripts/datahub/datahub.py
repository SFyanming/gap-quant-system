"""
DataHub 统一数据接入层
管理数据源注册和路由，数据标准化输出
"""
import logging
from .fallback_chain import build_quote_fallback_chain
from .source_news import get_news
from .source_board import get_board_info

logger = logging.getLogger("gap_analysis.datahub")


class DataHub:
    """
    统一数据接入层

    用法：
        hub = DataHub()
        result = hub.get_data("quote", "600000")
    """

    def __init__(self, timeout: int = 5):
        self.timeout = timeout
        # 行情数据降级链
        self.quote_chain = build_quote_fallback_chain(timeout=timeout)

    def get_data(self, data_type: str, code: str) -> dict:
        """
        按类型获取数据，自动路由到对应数据源

        Args:
            data_type: 数据类型
                - "quote": 实时行情
                - "news": 新闻/公告
                - "board": 板块行情
                - "all": 全部数据
            code: 股票代码

        Returns:
            标准化数据字典
        """
        if data_type == "quote":
            return self._get_quote(code)
        elif data_type == "news":
            return self._get_news(code)
        elif data_type == "board":
            return self._get_board(code)
        elif data_type == "all":
            return self._get_all(code)
        else:
            return {"success": False, "error": f"未知数据类型: {data_type}"}

    def _get_quote(self, code: str) -> dict:
        """获取实时行情（走降级链）"""
        logger.info(f"获取行情数据: {code}")
        result = self.quote_chain.execute(code)
        return result

    def _get_news(self, code: str) -> dict:
        """获取新闻/公告"""
        logger.info(f"获取新闻数据: {code}")
        result = get_news(code)
        return result

    def _get_board(self, code: str) -> dict:
        """获取板块行情"""
        logger.info(f"获取板块数据: {code}")
        result = get_board_info(code)
        return result

    def _get_all(self, code: str) -> dict:
        """获取全部数据"""
        result = {
            "success": True,
            "code": code,
            "quote": self._get_quote(code),
            "news": self._get_news(code),
            "board": self._get_board(code),
        }
        # 如果行情数据获取失败，整体标记为失败
        if not result["quote"].get("success"):
            result["success"] = False
            result["error"] = "行情数据获取失败"
        return result