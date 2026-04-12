import struct
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional, Iterator
import logging

from .base import BaseReader
from .models import DayBar
from ..core.constants import DAILY_FILE_STRUCT, DAILY_RECORD_SIZE
from ..core.exceptions import DataSourceError

logger = logging.getLogger(__name__)


class DayFileReader(BaseReader):
    def __init__(self, tdx_path: str):
        super().__init__(tdx_path)

    def read(self, code: str) -> List[DayBar]:
        market = self._get_market_from_code(code)
        if not market:
            logger.error(f"无法识别的股票代码: {code}")
            return []

        file_path = self._get_file_path(code, market, "day")
        if not file_path or not file_path.exists():
            logger.warning(f"文件不存在: {file_path}")
            return []

        return self._parse_file(file_path, code)

    def read_range(
        self,
        code: str,
        start: Optional[date] = None,
        end: Optional[date] = None,
    ) -> List[DayBar]:
        all_bars = self.read(code)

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
        self, market: Optional[str] = None
    ) -> Iterator[tuple]:
        markets = [market] if market else ["sh", "sz"]

        for m in markets:
            for file_path in self._list_files(m, "day"):
                code = file_path.stem
                bars = self._parse_file(file_path, code)
                yield code, bars

    def _parse_file(self, file_path: Path, code: str) -> List[DayBar]:
        bars = []

        try:
            with open(file_path, "rb") as f:
                buffer = f.read()

            size = len(buffer)
            for i in range(0, size, DAILY_RECORD_SIZE):
                if i + DAILY_RECORD_SIZE > size:
                    break

                row = struct.unpack(
                    DAILY_FILE_STRUCT, buffer[i : i + DAILY_RECORD_SIZE]
                )

                try:
                    trade_date = datetime.strptime(str(row[0]), "%Y%m%d").date()
                except ValueError:
                    logger.warning(f"无效日期: {row[0]} in {file_path}")
                    continue

                bars.append(
                    DayBar(
                        code=code,
                        date=trade_date,
                        open=row[1] / 100.0,
                        high=row[2] / 100.0,
                        low=row[3] / 100.0,
                        close=row[4] / 100.0,
                        amount=int(row[5]),  # amount 存储为 float，实际为整数
                        volume=row[6],
                        prev_close=0.0,  # 文件中存储的值不准确，从前一日收盘价获取
                    )
                )

        except (OSError, struct.error) as e:
            logger.error(f"解析文件失败 {file_path}: {e}")
            raise DataSourceError(f"无法读取文件: {file_path}") from e

        # 修正 prev_close：从文件读取的值不准确，使用前一行的收盘价
        # 使用不可变模式：创建新的 DayBar 列表而不是修改现有对象
        adjusted_bars = [
            DayBar(
                code=bar.code,
                date=bar.date,
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                volume=bar.volume,
                amount=bar.amount,
                prev_close=bars[i - 1].close if i > 0 else bar.prev_close,
                adjustment_type=bar.adjustment_type,
            )
            for i, bar in enumerate(bars)
        ]

        return adjusted_bars

    def get_latest_date(self, code: str) -> Optional[date]:
        bars = self.read(code)
        if not bars:
            return None
        return max(bar.date for bar in bars)

    def get_earliest_date(self, code: str) -> Optional[date]:
        bars = self.read(code)
        if not bars:
            return None
        return min(bar.date for bar in bars)

    def get_data_count(self, code: str) -> int:
        return len(self.read(code))
