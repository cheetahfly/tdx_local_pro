from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional, List
from datetime import date

from .schemas import (
    SecurityInfo,
    SecurityListResponse,
    DailyBarResponse,
    DayBarInfo,
    MinuteBarResponse,
    MinuteBarInfo,
    QuoteResponse,
    QuoteInfo,
    HealthResponse,
    SyncResponse,
    XdxrInfoSchema,
)
from ..reader.day_file import DayFileReader
from ..reader.minute_file import MinuteFileReader
from ..reader.adjustment import adjust_daily_bars
from ..reader.models import AdjustmentType
from ..storage.database import Database
from ..network.client import NetworkClient
from ..core.config import get_config

app = FastAPI(
    title="tdx_local_pro",
    description="通达信本地数据提取工具",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_db: Optional[Database] = None
_local_day_reader: Optional[DayFileReader] = None
_local_minute_reader: Optional[MinuteFileReader] = None
_network_client: Optional[NetworkClient] = None
_config = get_config()


def get_db() -> Database:
    global _db
    if _db is None:
        _db = Database(_config.database_path)
    return _db


def get_day_reader() -> DayFileReader:
    global _local_day_reader
    if _local_day_reader is None:
        _local_day_reader = DayFileReader(_config.tdx_path)
    return _local_day_reader


def get_minute_reader() -> MinuteFileReader:
    global _local_minute_reader
    if _local_minute_reader is None:
        _local_minute_reader = MinuteFileReader(_config.tdx_path)
    return _local_minute_reader


def get_network_client() -> NetworkClient:
    global _network_client
    if _network_client is None:
        _network_client = NetworkClient(
            hq_hosts=_config.hq_hosts,
            exhq_hosts=_config.exhq_hosts,
            timeout=_config.network_timeout,
        )
    return _network_client


@app.get("/api/v1/health", response_model=HealthResponse)
async def health_check():
    return HealthResponse(
        version="1.0.0",
        tdx_path=_config.tdx_path,
        database_path=_config.database_path,
    )


@app.get("/api/v1/securities", response_model=SecurityListResponse)
async def list_securities(
    market: Optional[str] = Query(None, description="市场过滤 (SH/SZ)"),
    product_type: Optional[str] = Query(None, description="产品类型过滤"),
):
    db = get_db()
    securities = db.list_securities(market=market, product_type=product_type)

    return SecurityListResponse(
        securities=[SecurityInfo(**s.to_dict()) for s in securities],
        total=len(securities),
    )


@app.get("/api/v1/securities/{code}", response_model=SecurityInfo)
async def get_security(code: str):
    db = get_db()
    security = db.get_security(code)

    if not security:
        raise HTTPException(status_code=404, detail=f"证券 {code} 不存在")

    return SecurityInfo(**security.to_dict())


@app.get("/api/v1/securities/{code}/daily", response_model=DailyBarResponse)
async def get_daily_bars(
    code: str,
    start: Optional[date] = Query(None, description="开始日期"),
    end: Optional[date] = Query(None, description="结束日期"),
    source: str = Query("auto", description="数据源: auto/local/network"),
    adjustment: str = Query("none", description="复权类型: none/forward/backward"),
):
    adj_type = AdjustmentType(adjustment.upper())

    if source == "local":
        reader = get_day_reader()
        bars = reader.read_range(code, start, end)
        source_type = "local"
    elif source == "network":
        db = get_db()
        bars = db.get_daily_bars(code, start, end)
        if not bars:
            network = get_network_client()
            bars = network.get_daily_bars(code)
        source_type = "network"
    else:
        reader = get_day_reader()
        bars = reader.read_range(code, start, end)

        if not bars:
            db = get_db()
            bars = db.get_daily_bars(code, start, end)

        if not bars:
            network = get_network_client()
            bars = network.get_daily_bars(code)
            source_type = "network"
        else:
            source_type = "local"

    if adj_type != AdjustmentType.NONE:
        db = get_db()
        xdxr_list = db.get_xdxr_info(code)
        if xdxr_list:
            bars = adjust_daily_bars(bars, xdxr_list, adj_type)
        else:
            network = get_network_client()
            xdxr_list = network.get_xdxr_info(code)
            if xdxr_list:
                db.save_xdxr_info(code, xdxr_list)
                bars = adjust_daily_bars(bars, xdxr_list, adj_type)

    db = get_db()
    security = db.get_security(code)

    return DailyBarResponse(
        code=code,
        name=security.name if security else None,
        market=security.market if security else None,
        product_type=security.product_type.value if security else None,
        bars=[DayBarInfo(**bar.to_dict()) for bar in bars],
        total=len(bars),
        source=source_type,
    )


@app.get("/api/v1/securities/{code}/minute", response_model=MinuteBarResponse)
async def get_minute_bars(
    code: str,
    period: str = Query("1min", description="周期: 1min/5min/15min/30min/60min"),
    start: Optional[date] = Query(None, description="开始日期"),
    end: Optional[date] = Query(None, description="结束日期"),
):
    reader = get_minute_reader()
    bars = reader.read_range(code, start, end, period)

    return MinuteBarResponse(
        code=code,
        period=period,
        bars=[MinuteBarInfo(**bar.to_dict()) for bar in bars],
        total=len(bars),
        source="local",
    )


@app.get("/api/v1/securities/{code}/quote", response_model=QuoteResponse)
async def get_quote(code: str):
    network = get_network_client()
    quote = network.get_quote(code)

    if not quote:
        db = get_db()
        quote = db.get_quote(code)
        source = "cache"
    else:
        db = get_db()
        db.save_quote(code, quote)
        source = "network"

    if not quote:
        raise HTTPException(status_code=404, detail=f"无法获取 {code} 的行情")

    return QuoteResponse(
        code=quote.code,
        market=quote.market,
        last_price=quote.last_price,
        open=quote.open,
        high=quote.high,
        low=quote.low,
        prev_close=quote.prev_close,
        volume=quote.volume,
        amount=quote.amount,
        source=source,
    )


@app.get("/api/v1/securities/{code}/xdxr")
async def get_xdxr_info(code: str):
    db = get_db()
    xdxr_list = db.get_xdxr_info(code)

    if not xdxr_list:
        network = get_network_client()
        xdxr_list = network.get_xdxr_info(code)
        if xdxr_list:
            db.save_xdxr_info(code, xdxr_list)

    if not xdxr_list:
        raise HTTPException(status_code=404, detail=f"无法获取 {code} 的除权除息数据")

    return {
        "code": code,
        "xdxr_list": [XdxrInfoSchema(**x.to_dict()).model_dump() for x in xdxr_list],
        "total": len(xdxr_list),
    }


@app.get("/api/v1/securities/local/codes")
async def list_local_codes(
    market: Optional[str] = Query(None, description="市场过滤 (sh/sz)"),
):
    reader = get_day_reader()
    codes = reader.list_available_codes(market)

    return {"codes": codes, "total": len(codes)}


@app.post("/api/v1/sync/import", response_model=SyncResponse)
async def sync_import(
    codes: Optional[List[str]] = Query(None, description="指定代码，不指定则导入全部"),
):
    reader = get_day_reader()
    db = get_db()

    if codes:
        target_codes = codes
    else:
        target_codes = reader.list_available_codes()

    imported = 0
    for code in target_codes:
        bars = reader.read(code)
        if bars:
            db.save_daily_bars(code, bars)
            imported += 1

    return SyncResponse(
        imported_codes=imported,
        total_codes=len(target_codes),
        message=f"成功导入 {imported}/{len(target_codes)} 只证券",
    )
