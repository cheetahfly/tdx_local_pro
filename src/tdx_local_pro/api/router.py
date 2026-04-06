from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query, Path, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional, List
from datetime import date
from enum import Enum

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


class AppResources:
    """应用级资源管理器 - 替代全局变量"""
    db: Optional[Database] = None
    day_reader: Optional[DayFileReader] = None
    minute_reader: Optional[MinuteFileReader] = None
    network_client: Optional[NetworkClient] = None
    config = None


resources = AppResources()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理 - 初始化和清理资源"""
    config = get_config()
    resources.config = config
    resources.db = Database(config.database_path)
    resources.day_reader = DayFileReader(config.tdx_path)
    resources.minute_reader = MinuteFileReader(config.tdx_path)
    resources.network_client = NetworkClient(
        hq_hosts=config.hq_hosts,
        exhq_hosts=config.exhq_hosts,
        timeout=config.network_timeout,
    )
    app.state.resources = resources
    yield
    # 清理资源 (如果需要)


app = FastAPI(
    title="tdx_local_pro",
    description="通达信本地数据提取工具 - 支持A股日线/分钟数据读取及全产品网络行情",
    version="1.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AdjustmentTypeEnum(str, Enum):
    NONE = "NONE"
    FORWARD = "FORWARD"
    BACKWARD = "BACKWARD"


class DataSourceEnum(str, Enum):
    AUTO = "auto"
    LOCAL = "local"
    NETWORK = "network"


def get_resources(request: Request) -> AppResources:
    """依赖注入: 获取应用资源"""
    return request.app.state.resources


@app.get("/api/v1/health", response_model=HealthResponse)
async def health_check(resources: AppResources = Depends(get_resources)):
    return HealthResponse(
        version="1.1.0",
        tdx_path=resources.config.tdx_path,
        database_path=resources.config.database_path,
    )


@app.get("/api/v1/network/health")
async def network_health_check(resources: AppResources = Depends(get_resources)):
    client = resources.network_client
    health = client.health_check()
    connected_hosts = client.get_connected_host()

    return {
        "status": health["status"],
        "hq_connected": health["hq_connected"],
        "exhq_connected": health["exhq_connected"],
        "hq_host": connected_hosts.get("hq"),
        "exhq_host": connected_hosts.get("exhq"),
        "cache_size": health["cache_size"],
    }


@app.get("/api/v1/securities", response_model=SecurityListResponse)
async def list_securities(
    market: Optional[str] = Query(None, description="市场过滤 (SH/SZ)"),
    product_type: Optional[str] = Query(None, description="产品类型过滤"),
    resources: AppResources = Depends(get_resources),
):
    securities = resources.db.list_securities(market=market, product_type=product_type)

    return SecurityListResponse(
        securities=[SecurityInfo(**s.to_dict()) for s in securities],
        total=len(securities),
    )


@app.get("/api/v1/securities/{code}", response_model=SecurityInfo)
async def get_security(
    code: str = Path(..., description="证券代码"),
    resources: AppResources = Depends(get_resources),
):
    security = resources.db.get_security(code)

    if not security:
        raise HTTPException(status_code=404, detail=f"证券 {code} 不存在")

    return SecurityInfo(**security.to_dict())


@app.get("/api/v1/securities/{code}/daily", response_model=DailyBarResponse)
async def get_daily_bars(
    code: str = Path(..., description="证券代码"),
    start: Optional[date] = Query(None, description="开始日期"),
    end: Optional[date] = Query(None, description="结束日期"),
    source: DataSourceEnum = Query("auto", description="数据源: auto/local/network"),
    adjustment: AdjustmentTypeEnum = Query("NONE", description="复权类型: NONE/FORWARD/BACKWARD"),
    resources: AppResources = Depends(get_resources),
):
    adj_type = AdjustmentType(adjustment.value)

    if source == DataSourceEnum.LOCAL:
        bars = resources.day_reader.read_range(code, start, end)
        source_type = "local"
    elif source == DataSourceEnum.NETWORK:
        bars = resources.db.get_daily_bars(code, start, end, adjustment_type=adjustment.value)
        if not bars:
            bars = resources.network_client.get_daily_bars(code)
        source_type = "network"
    else:
        bars = resources.day_reader.read_range(code, start, end)

        if not bars:
            bars = resources.db.get_daily_bars(code, start, end, adjustment_type=adjustment.value)

        if not bars:
            bars = resources.network_client.get_daily_bars(code)
            source_type = "network"
        else:
            source_type = "local"

    if adj_type != AdjustmentType.NONE:
        xdxr_list = resources.db.get_xdxr_info(code)
        if xdxr_list:
            bars = adjust_daily_bars(bars, xdxr_list, adj_type)
        else:
            xdxr_list = resources.network_client.get_xdxr_info(code)
            if xdxr_list:
                resources.db.save_xdxr_info(code, xdxr_list)
                bars = adjust_daily_bars(bars, xdxr_list, adj_type)

    security = resources.db.get_security(code)

    return DailyBarResponse(
        code=code,
        name=security.name if security else None,
        market=security.market if security else None,
        product_type=security.product_type.value if security else None,
        bars=[DayBarInfo(**bar.to_dict()) for bar in bars],
        total=len(bars),
        source=source_type,
    )


@app.get("/api/v1/securities/{code}/daily/paginated")
async def get_daily_bars_paginated(
    code: str = Path(..., description="证券代码"),
    start: Optional[date] = Query(None, description="开始日期"),
    end: Optional[date] = Query(None, description="结束日期"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(100, ge=1, le=1000, description="每页条数"),
    adjustment: AdjustmentTypeEnum = Query("NONE", description="复权类型: NONE/FORWARD/BACKWARD"),
    resources: AppResources = Depends(get_resources),
):
    result = resources.db.get_daily_bars_paginated(
        code=code,
        start=start,
        end=end,
        page=page,
        page_size=page_size,
        adjustment_type=adjustment.value,
    )

    security = resources.db.get_security(code)

    return {
        "code": code,
        "name": security.name if security else None,
        "market": security.market if security else None,
        "bars": [DayBarInfo(**bar.to_dict()) for bar in result["bars"]],
        "pagination": result["pagination"],
        "adjustment": adjustment.value,
    }


@app.get("/api/v1/securities/{code}/minute", response_model=MinuteBarResponse)
async def get_minute_bars(
    code: str = Path(..., description="证券代码"),
    period: str = Query("1min", description="周期: 1min/5min/15min/30min/60min"),
    start: Optional[date] = Query(None, description="开始日期"),
    end: Optional[date] = Query(None, description="结束日期"),
    resources: AppResources = Depends(get_resources),
):
    valid_periods = ["1min", "5min", "15min", "30min", "60min"]
    if period not in valid_periods:
        raise HTTPException(
            status_code=400,
            detail=f"无效的周期: {period}，可选值: {valid_periods}"
        )

    bars = resources.minute_reader.read_range(code, start, end, period)

    return MinuteBarResponse(
        code=code,
        period=period,
        bars=[MinuteBarInfo(**bar.to_dict()) for bar in bars],
        total=len(bars),
        source="local",
    )


@app.get("/api/v1/securities/{code}/quote", response_model=QuoteResponse)
async def get_quote(
    code: str = Path(..., description="证券代码"),
    resources: AppResources = Depends(get_resources),
):
    quote = resources.network_client.get_quote(code)

    if not quote:
        quote = resources.db.get_quote(code)
        source = "cache"
    else:
        resources.db.save_quote(code, quote)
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
async def get_xdxr_info(
    code: str = Path(..., description="证券代码"),
    force_refresh: bool = Query(False, description="强制从网络刷新"),
    resources: AppResources = Depends(get_resources),
):
    if not force_refresh:
        xdxr_list = resources.db.get_xdxr_info(code)
        cache_meta = resources.db.get_xdxr_cache_meta(code)

        if xdxr_list:
            return {
                "code": code,
                "xdxr_list": [XdxrInfoSchema(**x.to_dict()).model_dump() for x in xdxr_list],
                "total": len(xdxr_list),
                "cached": True,
                "cache_meta": cache_meta,
            }

    xdxr_list = resources.network_client.get_xdxr_info(code)

    if xdxr_list:
        resources.db.save_xdxr_info(code, xdxr_list, source="network")

    if not xdxr_list:
        raise HTTPException(status_code=404, detail=f"无法获取 {code} 的除权除息数据")

    return {
        "code": code,
        "xdxr_list": [XdxrInfoSchema(**x.to_dict()).model_dump() for x in xdxr_list],
        "total": len(xdxr_list),
        "cached": False,
        "cache_meta": None,
    }


@app.get("/api/v1/securities/{code}/validate")
async def validate_security_data(
    code: str = Path(..., description="证券代码"),
    resources: AppResources = Depends(get_resources),
):
    result = resources.db.validate_daily_bars(code)

    resources.db.log_validation(
        code=code,
        validation_type="daily_bars",
        status=result["status"],
        details=f"errors: {result['error_count']}, warnings: {result['warning_count']}"
    )

    return result


@app.get("/api/v1/securities/local/codes")
async def list_local_codes(
    market: Optional[str] = Query(None, description="市场过滤 (sh/sz)"),
    resources: AppResources = Depends(get_resources),
):
    codes = resources.day_reader.list_available_codes(market)

    return {"codes": codes, "total": len(codes)}


@app.get("/api/v1/database/summary")
async def get_database_summary(resources: AppResources = Depends(get_resources)):
    summary = resources.db.get_data_summary()

    return {
        "securities": summary["securities"],
        "daily_bars": summary["daily_bars"],
        "forward_adjusted_bars": summary["forward_adjusted_bars"],
        "backward_adjusted_bars": summary["backward_adjusted_bars"],
        "minute_bars": summary["minute_bars"],
        "xdxr_records": summary["xdxr_records"],
        "xdxr_securities": summary["xdxr_securities"],
    }


@app.get("/api/v1/validation/history")
async def get_validation_history(
    code: Optional[str] = Query(None, description="证券代码过滤"),
    limit: int = Query(100, ge=1, le=1000, description="返回条数"),
    resources: AppResources = Depends(get_resources),
):
    history = resources.db.get_validation_history(code=code, limit=limit)

    return {"validations": history, "total": len(history)}


@app.post("/api/v1/sync/import", response_model=SyncResponse)
async def sync_import(
    codes: Optional[List[str]] = Query(None, description="指定代码，不指定则导入全部"),
    resources: AppResources = Depends(get_resources),
):
    if codes:
        target_codes = codes
    else:
        target_codes = resources.day_reader.list_available_codes()

    imported = 0
    for code in target_codes:
        bars = resources.day_reader.read(code)
        if bars:
            resources.db.save_daily_bars(code, bars)
            imported += 1

    return SyncResponse(
        imported_codes=imported,
        total_codes=len(target_codes),
        message=f"成功导入 {imported}/{len(target_codes)} 只证券",
    )


@app.delete("/api/v1/cache/xdxr")
async def clear_xdxr_cache(
    code: Optional[str] = Query(None, description="指定代码，不指定则清除全部"),
    resources: AppResources = Depends(get_resources),
):
    resources.network_client.invalidate_xdxr_cache(code)

    return {
        "message": f"除权缓存已清除: {code if code else '全部'}",
        "code": code,
    }