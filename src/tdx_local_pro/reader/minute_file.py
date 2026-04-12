import struct
from datetime import date
from pathlib import Path
from typing import List, Optional, Iterator
import logging

from .base import BaseReader
from .models import MinuteBar
from ..core.constants import MINUTE_FILE_STRUCT, MINUTE_RECORD_SIZE
from ..core.exceptions import DataSourceError

logger = logging.getLogger(__name__)


class MinuteFileReader(BaseReader):
    PERIOD_MAP = {
        "lc1": "1min",
        "lc5": "5min",
        "lc15": "15min",
        "lc30": "30min",
        "lc60": "60min",
    }

    def __init__(self, tdx_path: str):
        super().__init__(tdx_path)

    def read(self, code: str, period: str = "1min") -> List[MinuteBar]:
        market = self._get_market_from_code(code)
        if not market:
            logger.error(f"无法识别的股票代码: {code}")
            return []

        file_ext = self._get_minute_extension(period)
        file_path = self._get_minute_file_path(code, market, file_ext)

        if not file_path or not file_path.exists():
            logger.warning(f"文件不存在: {file_path}")
            return []

        return self._parse_file(file_path, code, period)

    def read_range(
        self,
        code: str,
        start: Optional[date] = None,
        end: Optional[date] = None,
        period: str = "1min",
    ) -> List[MinuteBar]:
        all_bars = self.read(code, period)

        if not start and not end:
            return all_bars

        filtered_bars = []
        for bar in all_bars:
            if start and bar.date < start:
                continue
            if end and bar.date > end:
                continue
            filtered_bars.append(bar)

        return filtered_bars

    def iter_all(
        self, market: Optional[str] = None, period: str = "1min"
    ) -> Iterator[tuple]:
        markets = [market] if market else ["sh", "sz"]
        file_ext = self._get_minute_extension(period)

        for m in markets:
            base_path = self.tdx_path / f"vipdoc/{m}/minline"
            if not base_path.exists():
                continue

            for file_path in base_path.glob(f"*.{file_ext}"):
                code = file_path.stem
                bars = self._parse_file(file_path, code, period)
                yield code, bars

    def _get_minute_extension(self, period: str) -> str:
        period_map = {
            "1min": "lc1",
            "5min": "lc5",
            "15min": "lc15",
            "30min": "lc30",
            "60min": "lc60",
        }
        return period_map.get(period, "lc1")

    def _get_minute_file_path(
        self, code: str, market: str, file_ext: str
    ) -> Optional[Path]:
        base_path = self.tdx_path / f"vipdoc/{market}/minline"
        file_name = f"{code.lower()}.{file_ext}"
        return base_path / file_name

    def _parse_file(
        self, file_path: Path, code: str, period: str
    ) -> List[MinuteBar]:
        bars = []

        try:
            with open(file_path, "rb") as f:
                buffer = f.read()

            size = len(buffer)
            for i in range(0, size, MINUTE_RECORD_SIZE):
                if i + MINUTE_RECORD_SIZE > size:
                    break

                row = struct.unpack(
                    MINUTE_FILE_STRUCT, buffer[i : i + MINUTE_RECORD_SIZE]
                )

                try:
                    # 新格式: date(H) + time(H) + open(f) + high(f) + low(f) + close(f) + vol(I) + amount(I) + unknown(I)
                    # date编码: year = num // 2048 + 2004, month = (num % 2048) // 100, day = num % 100
                    date_num = row[0]
                    year = date_num // 2048 + 2004
                    month = (date_num % 2048) // 100
                    day = date_num % 2048 % 100
                    trade_date = date(year, month, day)
                except ValueError:
                    logger.warning(f"无效日期: date_num={date_num} in {file_path}")
                    continue

                # time编码: 分钟数 (从0开始)
                time_num = row[1]
                hour = time_num // 60
                minute = time_num % 60
                trade_time = f"{hour:02d}:{minute:02d}"

                bars.append(
                    MinuteBar(
                        code=code,
                        date=trade_date,
                        time=trade_time,
                        period=period,
                        open=row[2],
                        high=row[3],
                        low=row[4],
                        close=row[5],
                        volume=row[6],
                        amount=row[7],
                    )
                )

        except (OSError, struct.error) as e:
            logger.error(f"解析文件失败 {file_path}: {e}")
            raise DataSourceError(f"无法读取文件: {file_path}") from e

        return bars

    def list_available_periods(self, code: str) -> List[str]:
        market = self._get_market_from_code(code)
        if not market:
            return []

        base_path = self.tdx_path / f"vipdoc/{market}/minline"
        if not base_path.exists():
            return []

        periods = []
        for file_path in base_path.glob(f"{code.lower()}.*"):
            ext = file_path.suffix[1:]
            period = self.PERIOD_MAP.get(ext, ext)
            if period not in periods:
                periods.append(period)

        return periods
