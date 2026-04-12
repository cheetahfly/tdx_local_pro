from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional, List
from enum import Enum


class ProductType(str, Enum):
    STOCK = "STOCK"
    FUTURE = "FUTURE"
    OPTION = "OPTION"
    INDEX = "INDEX"
    ETF = "ETF"
    BOND = "BOND"


class AdjustmentType(str, Enum):
    NONE = "NONE"
    FORWARD = "FORWARD"
    BACKWARD = "BACKWARD"


@dataclass(frozen=True)
class DayBar:
    code: str
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: int
    amount: float
    prev_close: float
    adjustment_type: AdjustmentType = AdjustmentType.NONE

    def to_dict(self) -> dict:
        return {
            "date": self.date.isoformat(),
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "amount": self.amount,
            "prev_close": self.prev_close,
            "adjustment_type": self.adjustment_type.value,
        }


@dataclass(frozen=True)
class MinuteBar:
    code: str
    date: date
    time: str
    period: str
    open: float
    high: float
    low: float
    close: float
    volume: int
    amount: float

    def to_dict(self) -> dict:
        return {
            "date": self.date.isoformat(),
            "time": self.time,
            "period": self.period,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "amount": self.amount,
        }


@dataclass(frozen=True)
class Quote:
    code: str
    market: int
    last_price: float
    open: float
    high: float
    low: float
    prev_close: float
    volume: int
    amount: float
    bid1_vol: int = 0
    bid1_price: float = 0.0
    ask1_vol: int = 0
    ask1_price: float = 0.0
    quote_time: Optional[datetime] = None

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "market": self.market,
            "last_price": self.last_price,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "prev_close": self.prev_close,
            "volume": self.volume,
            "amount": self.amount,
            "bid1_vol": self.bid1_vol,
            "bid1_price": self.bid1_price,
            "ask1_vol": self.ask1_vol,
            "ask1_price": self.ask1_price,
            "quote_time": self.quote_time.isoformat() if self.quote_time else None,
        }


@dataclass(frozen=True)
class Security:
    code: str
    name: Optional[str] = None
    market: Optional[str] = None
    product_type: ProductType = ProductType.STOCK
    list_date: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "name": self.name,
            "market": self.market,
            "product_type": self.product_type.value,
            "list_date": self.list_date,
        }


@dataclass(frozen=True)
class XdxrInfo:
    code: str
    market: int
    date: date
    分红总额: float = 0.0
    配股价格: float = 0.0
    配股比例: float = 0.0
    送转股数: float = 0.0
    流通股份变动比例: float = 1.0
    复权因子: float = 1.0
    每股资本公积金: float = 0.0
    每股未分配利润: float = 0.0
    每股净资产: float = 0.0

    def __post_init__(self):
        if isinstance(self.date, int) and self.date > 19000000:
            object.__setattr__(self, 'date', datetime.strptime(str(self.date)[:8], "%Y%m%d").date())
        elif isinstance(self.date, str):
            try:
                if len(self.date) == 8:
                    object.__setattr__(self, 'date', datetime.strptime(self.date[:8], "%Y%m%d").date())
                else:
                    object.__setattr__(self, 'date', datetime.strptime(self.date[:10], "%Y-%m-%d").date())
            except ValueError:
                pass

    @classmethod
    def from_pytdx(cls, code: str, market: int, data: dict) -> "XdxrInfo":
        year_val = data.get("year", 0)
        if isinstance(year_val, int) and year_val > 19000000:
            date_str = str(year_val)[:8]
            parsed_date = datetime.strptime(date_str, "%Y%m%d").date()
        else:
            parsed_date = year_val

        return cls(
            code=code,
            market=market,
            date=parsed_date,
            分红总额=float(data.get("fh", 0)),
            配股价格=float(data.get("pg", 0)),
            配股比例=float(data.get("peigu", 0)),
            送转股数=float(data.get("songzhuangu", 0)),
            流通股份变动比例=float(data.get("suofuliu", 1.0)),
            复权因子=float(data.get("zongfund", 1.0)),
            每股资本公积金=float(data.get("gongjijin", 0.0)),
            每股未分配利润=float(data.get("weipai", 0.0)),
            每股净资产=float(data.get("mg净资产", 0.0)),
        )

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "market": self.market,
            "date": self.date.isoformat() if isinstance(self.date, date) else self.date,
            "分红总额": self.分红总额,
            "配股价格": self.配股价格,
            "配股比例": self.配股比例,
            "送转股数": self.送转股数,
            "流通股份变动比例": self.流通股份变动比例,
            "复权因子": self.复权因子,
        }


@dataclass(frozen=True)
class AdjustmentFactor:
    code: str
    date: date
    factor: float
    type: AdjustmentType

    @classmethod
    def calculate_factor(
        cls, code: str, xdxr_list: List[XdxrInfo], target_date: date, adj_type: AdjustmentType
    ) -> float:
        if adj_type == AdjustmentType.NONE:
            return 1.0

        relevant_xdxr = [x for x in xdxr_list if x.date <= target_date]

        if adj_type == AdjustmentType.FORWARD:
            if not relevant_xdxr:
                return 1.0
            return max(x.复权因子 for x in relevant_xdxr) / (relevant_xdxr[0].复权因子 if relevant_xdxr else 1.0)

        elif adj_type == AdjustmentType.BACKWARD:
            if not relevant_xdxr:
                return 1.0
            base_factor = relevant_xdxr[0].复权因子
            return (relevant_xdxr[-1].复权因子 if relevant_xdxr else 1.0) / base_factor * base_factor

        return 1.0
