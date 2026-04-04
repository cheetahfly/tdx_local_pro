import logging
import time
from typing import List, Optional, Dict, Any, Callable
from datetime import datetime, date
from functools import wraps
from threading import Lock

from ..reader.models import Quote, DayBar, XdxrInfo
from ..core.constants import MARKET_SH_CODES, MARKET_SZ_CODES, NETWORK_DEFAULT_HOSTS
from ..core.exceptions import NetworkError

logger = logging.getLogger(__name__)


def retry_on_failure(max_retries: int = 3, delay: float = 1.0, backoff: float = 2.0):
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            current_delay = delay
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_retries - 1:
                        logger.warning(f"{func.__name__} 失败 (尝试 {attempt + 1}/{max_retries}): {e}")
                        time.sleep(current_delay)
                        current_delay *= backoff
                    else:
                        logger.error(f"{func.__name__} 最终失败 after {max_retries} 次尝试")
            raise last_exception
        return wrapper
    return decorator


class ConnectionPool:
    def __init__(self, factory: Callable, pool_size: int = 3):
        self.factory = factory
        self.pool_size = pool_size
        self._pool: List[Any] = []
        self._lock = Lock()
        self._active_count = 0

    def get_connection(self):
        with self._lock:
            if self._pool:
                return self._pool.pop()
            if self._active_count < self.pool_size:
                self._active_count += 1
                return self.factory()
            raise NetworkError("连接池已满，无法创建新连接")

    def return_connection(self, conn):
        with self._lock:
            if len(self._pool) < self.pool_size:
                self._pool.append(conn)
            else:
                self._active_count -= 1
                try:
                    if hasattr(conn, 'disconnect'):
                        conn.disconnect()
                except Exception:
                    pass

    def close_all(self):
        with self._lock:
            for conn in self._pool:
                try:
                    if hasattr(conn, 'disconnect'):
                        conn.disconnect()
                except Exception:
                    pass
            self._pool.clear()
            self._active_count = 0


class NetworkClient:
    DEFAULT_TIMEOUT = 30
    DEFAULT_MAX_RETRIES = 3
    DEFAULT_RETRY_DELAY = 1.0
    DEFAULT_BACKOFF = 2.0

    def __init__(
        self,
        hq_hosts: Optional[List[tuple]] = None,
        exhq_hosts: Optional[List[tuple]] = None,
        timeout: int = 30,
        max_retries: int = 3,
        retry_delay: float = 1.0,
        backoff: float = 2.0,
        enable_pool: bool = True,
    ):
        self.hq_hosts = hq_hosts or NETWORK_DEFAULT_HOSTS["hq"]
        self.exhq_hosts = exhq_hosts or NETWORK_DEFAULT_HOSTS["exhq"]
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.backoff = backoff
        self.enable_pool = enable_pool

        self._hq_client = None
        self._exhq_client = None
        self._hq_pool: Optional[ConnectionPool] = None
        self._exhq_pool: Optional[ConnectionPool] = None
        self._lock = Lock()
        self._connected_hosts: Dict[str, tuple] = {}

        self._xdxr_cache: Dict[str, tuple] = {}
        self._xdxr_cache_ttl = 86400

    def _create_hq_client(self):
        from pytdx.hq import TdxHq_API
        client = TdxHq_API()
        connected = False
        last_error = None

        for host, port in self.hq_hosts:
            try:
                client.connect(host, port, time_out=self.timeout)
                logger.info(f"成功连接到行情服务器: {host}:{port}")
                self._connected_hosts['hq'] = (host, port)
                connected = True
                break
            except Exception as e:
                logger.warning(f"连接失败 {host}:{port}: {e}")
                last_error = e
                continue

        if not connected:
            raise NetworkError(f"无法连接到任何行情服务器: {last_error}")

        return client

    def _create_exhq_client(self):
        from pytdx.exhq import TdxExHq_API
        client = TdxExHq_API()
        connected = False
        last_error = None

        for host, port in self.exhq_hosts:
            try:
                client.connect(host, port, time_out=self.timeout)
                logger.info(f"成功连接到扩展行情服务器: {host}:{port}")
                self._connected_hosts['exhq'] = (host, port)
                connected = True
                break
            except Exception as e:
                logger.warning(f"连接失败 {host}:{port}: {e}")
                last_error = e
                continue

        if not connected:
            raise NetworkError(f"无法连接到任何扩展行情服务器: {last_error}")

        return client

    def _get_hq_client(self):
        if self._hq_client is not None:
            try:
                return self._hq_client
            except Exception:
                self._hq_client = None

        self._hq_client = self._create_hq_client()
        return self._hq_client

    def _get_exhq_client(self):
        if self._exhq_client is not None:
            try:
                return self._exhq_client
            except Exception:
                self._exhq_client = None

        self._exhq_client = self._create_exhq_client()
        return self._exhq_client

    def _is_cache_valid(self, cache_entry: tuple) -> bool:
        if cache_entry is None:
            return False
        _, timestamp = cache_entry
        return (datetime.now() - timestamp).total_seconds() < self._xdxr_cache_ttl

    def _get_cached_xdxr(self, code: str) -> Optional[List[XdxrInfo]]:
        if code in self._xdxr_cache:
            cached_data, timestamp = self._xdxr_cache[code]
            if self._is_cache_valid((cached_data, timestamp)):
                logger.debug(f"使用缓存的除权数据: {code}")
                return cached_data
        return None

    def _set_cached_xdxr(self, code: str, xdxr_list: List[XdxrInfo]):
        self._xdxr_cache[code] = (xdxr_list, datetime.now())
        logger.debug(f"缓存除权数据: {code}, 条数: {len(xdxr_list)}")

    def _get_market_code(self, code: str) -> int:
        code_str = str(code)
        if code_str.startswith("6") or code_str.lower().startswith("sh"):
            return 1
        return 0

    @retry_on_failure(max_retries=3, delay=1.0, backoff=2.0)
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
            self._hq_client = None
            raise

    @retry_on_failure(max_retries=3, delay=1.0, backoff=2.0)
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
            self._hq_client = None
            raise

    def get_minute_bars(
        self, code: str, market: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        try:
            client = self._get_hq_client()
            result = client.get_minute_time_data(market or self._get_market_code(code), code)
            return result
        except Exception as e:
            logger.error(f"获取分钟数据失败 {code}: {e}")
            self._hq_client = None
            return []

    def get_history_minute_bars(
        self, code: str, date: int, market: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        try:
            client = self._get_hq_client()
            result = client.get_history_minute_time_data(market or self._get_market_code(code), code, date)
            return result
        except Exception as e:
            logger.error(f"获取历史分钟数据失败 {code}: {e}")
            self._hq_client = None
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
            self._hq_client = None
            return []

    def get_security_count(self, market: int) -> int:
        try:
            client = self._get_hq_client()
            return client.get_security_count(market)
        except Exception as e:
            logger.error(f"获取证券数量失败 market={market}: {e}")
            self._hq_client = None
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
            self._exhq_client = None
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
            self._exhq_client = None
            return []

    def get_xdxr_info(self, code: str, market: Optional[int] = None, use_cache: bool = True) -> List[XdxrInfo]:
        if use_cache:
            cached = self._get_cached_xdxr(code)
            if cached is not None:
                return cached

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

            if xdxr_list and use_cache:
                self._set_cached_xdxr(code, xdxr_list)

            return xdxr_list

        except Exception as e:
            logger.error(f"获取除权除息信息失败 {code}: {e}")
            self._hq_client = None
            return []

    def invalidate_xdxr_cache(self, code: Optional[str] = None):
        if code:
            self._xdxr_cache.pop(code, None)
            logger.debug(f"清除除权缓存: {code}")
        else:
            self._xdxr_cache.clear()
            logger.debug("清除全部除权缓存")

    def get_connected_host(self) -> Dict[str, Optional[tuple]]:
        return {
            "hq": self._connected_hosts.get('hq'),
            "exhq": self._connected_hosts.get('exhq'),
        }

    def health_check(self) -> Dict[str, Any]:
        result = {
            "status": "unknown",
            "hq_connected": False,
            "exhq_connected": False,
            "hq_host": None,
            "exhq_host": None,
            "cache_size": len(self._xdxr_cache),
        }

        try:
            client = self._get_hq_client()
            result["hq_connected"] = True
            result["hq_host"] = self._connected_hosts.get('hq')
        except Exception:
            pass

        try:
            client = self._get_exhq_client()
            result["exhq_connected"] = True
            result["exhq_host"] = self._connected_hosts.get('exhq')
        except Exception:
            pass

        result["status"] = "healthy" if result["hq_connected"] else "degraded"
        return result

    def close(self) -> None:
        with self._lock:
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

            if self._hq_pool:
                self._hq_pool.close_all()
                self._hq_pool = None

            if self._exhq_pool:
                self._exhq_pool.close_all()
                self._exhq_pool = None

            self._xdxr_cache.clear()
            self._connected_hosts.clear()
            logger.info("网络客户端已关闭")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()