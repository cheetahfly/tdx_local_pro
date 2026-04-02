import logging
from typing import List, Optional, Dict, Any
from datetime import datetime

from ..reader.models import Quote, DayBar, XdxrInfo
from ..core.constants import MARKET_SH_CODES, MARKET_SZ_CODES, NETWORK_DEFAULT_HOSTS
from ..core.exceptions import NetworkError

logger = logging.getLogger(__name__)


class NetworkClient:
    def __init__(
        self,
        hq_hosts: Optional[List[tuple]] = None,
        exhq_hosts: Optional[List[tuple]] = None,
        timeout: int = 30,
    ):
        self.hq_hosts = hq_hosts or NETWORK_DEFAULT_HOSTS["hq"]
        self.exhq_hosts = exhq_hosts or NETWORK_DEFAULT_HOSTS["exhq"]
        self.timeout = timeout
        self._hq_client = None
        self._exhq_client = None

    def _get_hq_client(self):
        try:
            from pytdx.hq import TdxHq_API
        except ImportError:
            raise NetworkError("pytdx 未安装，请运行: pip install pytdx")

        if self._hq_client is None:
            self._hq_client = TdxHq_API()
            for host, port in self.hq_hosts:
                try:
                    self._hq_client.connect(host, port, time_out=self.timeout)
                    logger.info(f"成功连接到行情服务器: {host}:{port}")
                    break
                except Exception as e:
                    logger.warning(f"连接失败 {host}:{port}: {e}")
                    continue

        return self._hq_client

    def _get_exhq_client(self):
        try:
            from pytdx.exhq import TdxExHq_API
        except ImportError:
            raise NetworkError("pytdx 未安装，请运行: pip install pytdx")

        if self._exhq_client is None:
            self._exhq_client = TdxExHq_API()
            for host, port in self.exhq_hosts:
                try:
                    self._exhq_client.connect(host, port, time_out=self.timeout)
                    logger.info(f"成功连接到扩展行情服务器: {host}:{port}")
                    break
                except Exception as e:
                    logger.warning(f"连接失败 {host}:{port}: {e}")
                    continue

        return self._exhq_client

    def _get_market_code(self, code: str) -> int:
        code_str = str(code)
        if code_str.startswith("6") or code_str.lower().startswith("sh"):
            return 1
        return 0

    def get_quote(self, code: str, market: Optional[int] = None) -> Optional[Quote]:
        if market is None:
            market = self._get_market_code(code)

        try:
            client = self._get_hq_client()
            result = client.get_security_quotes([(market, code)])

            if not result or len(result) == 0:
                return None

            q = result[0]
            return Quote(
                code=code,
                market=market,
                last_price=float(q.get("price", 0)),
                open=float(q.get("open", 0)),
                high=float(q.get("high", 0)),
                low=float(q.get("low", 0)),
                prev_close=float(q.get("close", 0)),
                volume=int(q.get("vol", 0)),
                amount=float(q.get("amount", 0)),
                bid1_vol=int(q.get("bid1_vol", 0)),
                bid1_price=float(q.get("bid1_price", 0)),
                ask1_vol=int(q.get("ask1_vol", 0)),
                ask1_price=float(q.get("ask1_price", 0)),
                quote_time=datetime.now(),
            )

        except Exception as e:
            logger.error(f"获取行情失败 {code}: {e}")
            return None

    def get_daily_bars(
        self,
        code: str,
        market: Optional[int] = None,
        start: int = 0,
        count: int = 800,
    ) -> List[DayBar]:
        if market is None:
            market = self._get_market_code(code)

        try:
            client = self._get_hq_client()
            result = client.get_security_bars(9, market, code, start, count)

            bars = []
            for item in result:
                try:
                    trade_date = datetime.strptime(
                        str(item.get("datetime", ""))[:10], "%Y-%m-%d"
                    ).date()
                except (ValueError, TypeError):
                    continue

                bars.append(
                    DayBar(
                        code=code,
                        date=trade_date,
                        open=float(item.get("open", 0)),
                        high=float(item.get("high", 0)),
                        low=float(item.get("low", 0)),
                        close=float(item.get("close", 0)),
                        volume=int(item.get("vol", 0)),
                        amount=float(item.get("amount", 0)),
                        prev_close=float(item.get("close", 0)),
                    )
                )

            return bars

        except Exception as e:
            logger.error(f"获取日K线失败 {code}: {e}")
            return []

    def get_minute_bars(
        self, code: str, market: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        if market is None:
            market = self._get_market_code(code)

        try:
            client = self._get_hq_client()
            result = client.get_minute_time_data(market, code)
            return result

        except Exception as e:
            logger.error(f"获取分钟数据失败 {code}: {e}")
            return []

    def get_history_minute_bars(
        self, code: str, date: int, market: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        if market is None:
            market = self._get_market_code(code)

        try:
            client = self._get_hq_client()
            result = client.get_history_minute_time_data(market, code, date)
            return result

        except Exception as e:
            logger.error(f"获取历史分钟数据失败 {code}: {e}")
            return []

    def get_security_list(
        self, market: int, start: int = 0, count: int = 100
    ) -> List[Dict[str, Any]]:
        try:
            client = self._get_hq_client()
            result = client.get_security_list(market, start)
            return result

        except Exception as e:
            logger.error(f"获取证券列表失败 market={market}: {e}")
            return []

    def get_security_count(self, market: int) -> int:
        try:
            client = self._get_hq_client()
            return client.get_security_count(market)

        except Exception as e:
            logger.error(f"获取证券数量失败 market={market}: {e}")
            return 0

    def get_instrument_quote(
        self, market: int, code: str
    ) -> Optional[Quote]:
        try:
            client = self._get_exhq_client()
            result = client.get_instrument_quote(market, code)

            if not result:
                return None

            return Quote(
                code=code,
                market=market,
                last_price=float(result.get("price", 0)),
                open=float(result.get("open", 0)),
                high=float(result.get("high", 0)),
                low=float(result.get("low", 0)),
                prev_close=float(result.get("close", 0)),
                volume=int(result.get("vol", 0)),
                amount=float(result.get("amount", 0)),
                quote_time=datetime.now(),
            )

        except Exception as e:
            logger.error(f"获取期货/期权行情失败 {code}: {e}")
            return None

    def get_instrument_bars(
        self,
        category: int,
        market: int,
        code: str,
        start: int = 0,
        count: int = 700,
    ) -> List[Dict[str, Any]]:
        try:
            client = self._get_exhq_client()
            result = client.get_instrument_bars(category, market, code, start, count)
            return result

        except Exception as e:
            logger.error(f"获取期货/期权K线失败 {code}: {e}")
            return []

    def get_xdxr_info(self, code: str, market: Optional[int] = None) -> List[XdxrInfo]:
        if market is None:
            market = self._get_market_code(code)

        try:
            client = self._get_hq_client()
            result = client.get_xdxr_info(market, code)

            if result is None:
                logger.warning(f"除权除息数据为空 {code}")
                return []

            xdxr_list = []
            for item in result:
                try:
                    xdxr = XdxrInfo.from_pytdx(code, market, item)
                    xdxr_list.append(xdxr)
                except Exception as e:
                    logger.warning(f"解析除权除息数据失败: {e}")
                    continue

            return xdxr_list

        except Exception as e:
            logger.error(f"获取除权除息信息失败 {code}: {e}")
            return []

    def close(self) -> None:
        if self._hq_client:
            try:
                self._hq_client.disconnect()
            except Exception:
                pass
            self._hq_client = None

        if self._exhq_client:
            try:
                self._exhq_client.disconnect()
            except Exception:
                pass
            self._exhq_client = None

        logger.info("网络客户端已关闭")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
