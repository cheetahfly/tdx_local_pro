from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Optional, Iterator
import logging

from ..core.constants import MARKET_PATHS, MARKET_MINUTE_PATHS
from ..core.exceptions import FileNotFoundError, MarketNotSupportedError

logger = logging.getLogger(__name__)


class BaseReader(ABC):
    def __init__(self, tdx_path: str):
        self.tdx_path = Path(tdx_path)
        self._validate_tdx_path()

    def _validate_tdx_path(self) -> None:
        if not self.tdx_path.exists():
            raise FileNotFoundError(f"通达信安装路径不存在: {self.tdx_path}")

    def _get_market_from_code(self, code: str) -> Optional[str]:
        code_lower = code.lower()

        if code_lower.startswith("sh"):
            return "sh"
        elif code_lower.startswith("sz"):
            return "sz"
        elif code_lower.startswith("bj"):
            return "bj"

        if code.startswith("6"):
            return "sh"
        elif code.startswith(("0", "3")):
            return "sz"
        elif code.startswith(("8", "9")):
            return "bj"

        return None

    def _get_file_path(
        self, code: str, market: str, data_type: str = "day"
    ) -> Optional[Path]:
        if market not in MARKET_PATHS:
            raise MarketNotSupportedError(f"不支持的市场: {market}")

        if data_type == "day":
            base_path = self.tdx_path / MARKET_PATHS[market]
        elif data_type == "minute":
            base_path = self.tdx_path / MARKET_MINUTE_PATHS.get(market, "")
        else:
            return None

        file_name = f"{code.lower()}.{data_type}" if not code.lower().endswith(f".{data_type}") else code.lower()
        return base_path / file_name

    def _list_files(self, market: str, data_type: str = "day") -> List[Path]:
        if market not in MARKET_PATHS:
            raise MarketNotSupportedError(f"不支持的市场: {market}")

        if data_type == "day":
            base_path = self.tdx_path / MARKET_PATHS[market]
        elif data_type == "minute":
            base_path = self.tdx_path / MARKET_MINUTE_PATHS.get(market, "")
        else:
            return []

        if not base_path.exists():
            logger.warning(f"数据路径不存在: {base_path}")
            return []

        return list(base_path.glob(f"*.{data_type}"))

    def _code_exists(self, code: str, market: str, data_type: str = "day") -> bool:
        path = self._get_file_path(code, market, data_type)
        return path is not None and path.exists()

    @abstractmethod
    def read(self, code: str) -> List:
        pass

    @abstractmethod
    def read_range(self, code: str, start=None, end=None) -> List:
        pass

    def list_available_codes(self, market: Optional[str] = None) -> List[str]:
        codes = []
        markets = [market] if market else ["sh", "sz"]

        for m in markets:
            for file_path in self._list_files(m, "day"):
                codes.append(file_path.stem)

        return codes
