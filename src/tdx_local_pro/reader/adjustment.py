from datetime import date
from typing import List, Dict
import logging

from .models import DayBar, XdxrInfo, AdjustmentType

logger = logging.getLogger(__name__)


class AdjustmentCalculator:
    def __init__(self, xdxr_list: List[XdxrInfo]):
        self.xdxr_list = sorted(xdxr_list, key=lambda x: x.date)
        self._factor_cache: Dict[str, float] = {}

    def get_adjustment_factor(self, target_date: date, adj_type: AdjustmentType) -> float:
        if adj_type == AdjustmentType.NONE:
            return 1.0

        if not self.xdxr_list:
            return 1.0

        cache_key = f"{target_date.isoformat()}_{adj_type.value}"
        if cache_key in self._factor_cache:
            return self._factor_cache[cache_key]

        base_factor = self.xdxr_list[0].复权因子 if self.xdxr_list else 1.0
        latest_factor = self.xdxr_list[-1].复权因子 if self.xdxr_list else 1.0

        relevant_xdxr = [x for x in self.xdxr_list if x.date <= target_date]

        if not relevant_xdxr:
            if adj_type == AdjustmentType.FORWARD:
                factor = latest_factor / 1.0
            else:
                factor = 1.0
        elif adj_type == AdjustmentType.FORWARD:
            current_factor = relevant_xdxr[-1].复权因子 if relevant_xdxr else 1.0
            factor = latest_factor / current_factor if current_factor != 0 else 1.0
        elif adj_type == AdjustmentType.BACKWARD:
            current_factor = relevant_xdxr[-1].复权因子 if relevant_xdxr else 1.0
            factor = current_factor / base_factor if base_factor != 0 else 1.0
        else:
            factor = 1.0

        self._factor_cache[cache_key] = factor
        return factor

    def apply_adjustment(
        self, bars: List[DayBar], adj_type: AdjustmentType
    ) -> List[DayBar]:
        if adj_type == AdjustmentType.NONE:
            return bars

        adjusted_bars = []
        prev_close = None

        for bar in bars:
            factor = self.get_adjustment_factor(bar.date, adj_type)

            adjusted_bar = DayBar(
                code=bar.code,
                date=bar.date,
                open=round(bar.open * factor, 2),
                high=round(bar.high * factor, 2),
                low=round(bar.low * factor, 2),
                close=round(bar.close * factor, 2),
                volume=bar.volume,
                amount=bar.amount * factor if adj_type == AdjustmentType.BACKWARD else bar.amount,
                prev_close=round(prev_close * factor, 2) if prev_close else round(bar.prev_close * factor, 2),
                adjustment_type=adj_type,
            )
            adjusted_bars.append(adjusted_bar)
            prev_close = bar.close

        return adjusted_bars

    def calculate_forward_adjustment(self, bars: List[DayBar]) -> List[DayBar]:
        return self.apply_adjustment(bars, AdjustmentType.FORWARD)

    def calculate_backward_adjustment(self, bars: List[DayBar]) -> List[DayBar]:
        return self.apply_adjustment(bars, AdjustmentType.BACKWARD)


def adjust_daily_bars(
    bars: List[DayBar], xdxr_list: List[XdxrInfo], adj_type: AdjustmentType
) -> List[DayBar]:
    if not bars or not xdxr_list or adj_type == AdjustmentType.NONE:
        return bars

    calculator = AdjustmentCalculator(xdxr_list)
    return calculator.apply_adjustment(bars, adj_type)


def get_adjustment_factors(
    xdxr_list: List[XdxrInfo], start_date: date, end_date: date
) -> Dict[date, float]:
    result = {}
    calculator = AdjustmentCalculator(xdxr_list)

    current = start_date
    while current <= end_date:
        for adj_type in [AdjustmentType.FORWARD, AdjustmentType.BACKWARD]:
            factor = calculator.get_adjustment_factor(current, adj_type)
            result[(current, adj_type)] = factor
        current = date(current.year, current.month, current.day + 1) if current.day < 28 else date(
            current.year + (1 if current.month == 12 else 0),
            (current.month % 12) + 1,
            1
        )

    return result