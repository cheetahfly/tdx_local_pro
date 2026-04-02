import click
import sys
import logging
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

from .core.config import init_config, get_config
from .reader.day_file import DayFileReader
from .reader.minute_file import MinuteFileReader
from .storage.database import Database
from .network.client import NetworkClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@click.group()
@click.option("--config", "-c", help="配置文件路径")
@click.pass_context
def cli(ctx, config):
    ctx.ensure_object(dict)
    if config:
        init_config(config)
    else:
        init_config()


@cli.command()
@click.option("--tdx-path", required=True, help="通达信安装路径")
@click.option("--db", default="./tdx_local_pro.db", help="数据库路径")
def init(tdx_path, db):
    click.echo(f"初始化数据库: {db}")
    click.echo(f"通达信路径: {tdx_path}")

    config = get_config()
    config._config.set("tdx", "path", tdx_path)
    config._config.set("database", "path", db)

    db_instance = Database(db)
    reader = DayFileReader(tdx_path)

    codes = reader.list_available_codes()
    click.echo(f"发现 {len(codes)} 只证券")

    imported = 0
    for i, code in enumerate(codes):
        bars = reader.read(code)
        if bars:
            db_instance.save_daily_bars(code, bars)
            imported += 1

        if (i + 1) % 100 == 0:
            click.echo(f"已处理 {i+1}/{len(codes)}")

    click.echo(f"导入完成: {imported}/{len(codes)} 只证券")


@cli.command()
@click.option("--market", default="all", help="市场过滤 (sh/sz/all)")
def list_codes(market):
    config = get_config()
    reader = DayFileReader(config.tdx_path)

    mkt = None if market == "all" else market
    codes = reader.list_available_codes(mkt)

    for code in codes:
        click.echo(code)

    click.echo(f"\n共 {len(codes)} 只证券")


@cli.command()
@click.argument("code")
@click.option("--start", help="开始日期 YYYY-MM-DD")
@click.option("--end", help="结束日期 YYYY-MM-DD")
@click.option("--db", default="./tdx_local_pro.db", help="数据库路径")
def query(code, start, end, db):
    config = get_config()

    if start:
        start_date = datetime.strptime(start, "%Y-%m-%d").date()
    else:
        start_date = None

    if end:
        end_date = datetime.strptime(end, "%Y-%m-%d").date()
    else:
        end_date = None

    db = Database(config.database_path)
    bars = db.get_daily_bars(code, start_date, end_date)

    if not bars:
        reader = DayFileReader(config.tdx_path)
        bars = reader.read_range(code, start_date, end_date)

    if not bars:
        click.echo(f"未找到 {code} 的数据")
        return

    click.echo(f"{'日期':<12} {'开盘':>10} {'最高':>10} {'最低':>10} {'收盘':>10} {'成交量':>14} {'成交额':>16}")
    click.echo("-" * 90)

    for bar in bars:
        click.echo(
            f"{str(bar.date):<12} "
            f"{bar.open:>10.2f} "
            f"{bar.high:>10.2f} "
            f"{bar.low:>10.2f} "
            f"{bar.close:>10.2f} "
            f"{bar.volume:>14,} "
            f"{bar.amount:>16,.2f}"
        )

    click.echo(f"\n共 {len(bars)} 条记录")


@cli.command()
@click.option("--host", default="0.0.0.0", help="监听地址")
@click.option("--port", default=8000, help="监听端口")
@click.option("--reload", is_flag=True, help="热重载")
def serve(host, port, reload):
    try:
        import uvicorn
        from .api.router import app

        click.echo(f"启动 API 服务: http://{host}:{port}")
        click.echo(f"API 文档: http://{host}:{port}/docs")

        uvicorn.run(
            "tdx_local_pro.api.router:app",
            host=host,
            port=port,
            reload=reload,
        )
    except ImportError:
        click.echo("错误: uvicorn 未安装")
        click.echo("请运行: pip install uvicorn")


@cli.command()
@click.argument("code")
@click.option("--period", default="1min", help="周期: 1min/5min/15min/30min/60min")
def minute(code, period):
    config = get_config()
    reader = MinuteFileReader(config.tdx_path)

    bars = reader.read(code, period)

    if not bars:
        click.echo(f"未找到 {code} 的分钟数据 (周期: {period})")
        return

    click.echo(f"{'日期':<12} {'时间':<10} {'开盘':>10} {'最高':>10} {'最低':>10} {'收盘':>10}")
    click.echo("-" * 70)

    for bar in bars[:100]:
        click.echo(
            f"{str(bar.date):<12} "
            f"{bar.time:<10} "
            f"{bar.open:>10.2f} "
            f"{bar.high:>10.2f} "
            f"{bar.low:>10.2f} "
            f"{bar.close:>10.2f}"
        )

    click.echo(f"\n共 {len(bars)} 条记录 (显示前100条)")


@cli.command()
@click.argument("code")
def quote(code):
    config = get_config()
    network = NetworkClient(
        hq_hosts=config.hq_hosts,
        exhq_hosts=config.exhq_hosts,
        timeout=config.network_timeout,
    )

    q = network.get_quote(code)

    if not q:
        click.echo(f"无法获取 {code} 的行情")
        return

    click.echo(f"证券代码: {q.code}")
    click.echo(f"市场: {'上海' if q.market == 1 else '深圳'}")
    click.echo(f"最新价: {q.last_price:.2f}")
    click.echo(f"开盘价: {q.open:.2f}")
    click.echo(f"最高价: {q.high:.2f}")
    click.echo(f"最低价: {q.low:.2f}")
    click.echo(f"昨收价: {q.prev_close:.2f}")
    click.echo(f"成交量: {q.volume:,}")
    click.echo(f"成交额: {q.amount:,.2f}")
    click.echo(f"报价时间: {q.quote_time}")


def main():
    cli(obj={})


if __name__ == "__main__":
    main()
