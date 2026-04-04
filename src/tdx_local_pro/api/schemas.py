from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class SecurityInfo(BaseModel):
    code: str
    name: Optional[str] = None
    market: Optional[str] = None
    product_type: str = "STOCK"
    list_date: Optional[str] = None


class XdxrInfoSchema(BaseModel):
    code: str
    market: int
    date: str
    分红总额: float = 0.0
    配股价格: float = 0.0
    配股比例: float = 0.0
    送转股数: float = 0.0
    流通股份变动比例: float = 1.0
    复权因子: float = 1.0


class DayBarInfo(BaseModel):
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int
    amount: float
    prev_close: float
    adjustment_type: str = "NONE"


class MinuteBarInfo(BaseModel):
    date: str
    time: str
    period: str
    open: float
    high: float
    low: float
    close: float
    volume: int
    amount: float


class QuoteInfo(BaseModel):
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
    quote_time: Optional[str] = None


class DailyBarResponse(BaseModel):
    code: str
    name: Optional[str] = None
    market: Optional[str] = None
    product_type: Optional[str] = None
    bars: List[DayBarInfo]
    total: int
    source: str = "local"


class MinuteBarResponse(BaseModel):
    code: str
    period: str = "1min"
    bars: List[MinuteBarInfo]
    total: int
    source: str = "local"


class QuoteResponse(BaseModel):
    code: str
    market: int
    last_price: float
    open: float
    high: float
    low: float
    prev_close: float
    volume: int
    amount: float
    source: str = "network"


class SecurityListResponse(BaseModel):
    securities: List[SecurityInfo]
    total: int


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str
    tdx_path: str
    database_path: str


class PaginationInfo(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int
    has_next: bool
    has_prev: bool


class SyncResponse(BaseModel):
    imported_codes: int
    total_codes: int
    message: str
