import sqlite3
from contextlib import contextmanager
from datetime import datetime, date
from pathlib import Path
from typing import List, Optional, Iterator, Generator
import logging

from ..reader.models import DayBar, MinuteBar, Quote, Security, ProductType, XdxrInfo, AdjustmentType
from ..core.exceptions import DatabaseError

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, db_path: str = "./tdx_local_pro.db"):
        self.db_path = db_path
        self._init_db()

    @contextmanager
    def get_conn(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        try:
            with self.get_conn() as conn:
                cursor = conn.cursor()

                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS securities (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        code TEXT NOT NULL UNIQUE,
                        name TEXT,
                        market TEXT NOT NULL,
                        product_type TEXT NOT NULL,
                        list_date TEXT,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                    )
                """)

                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS daily_bars (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        security_id INTEGER NOT NULL,
                        trade_date TEXT NOT NULL,
                        open REAL NOT NULL,
                        high REAL NOT NULL,
                        low REAL NOT NULL,
                        close REAL NOT NULL,
                        volume INTEGER NOT NULL,
                        amount REAL NOT NULL,
                        prev_close REAL,
                        adjustment_type TEXT DEFAULT 'NONE',
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (security_id) REFERENCES securities(id),
                        UNIQUE(security_id, trade_date, adjustment_type)
                    )
                """)

                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS minute_bars (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        security_id INTEGER NOT NULL,
                        trade_date TEXT NOT NULL,
                        trade_time TEXT NOT NULL,
                        period TEXT NOT NULL,
                        open REAL NOT NULL,
                        high REAL NOT NULL,
                        low REAL NOT NULL,
                        close REAL NOT NULL,
                        volume INTEGER NOT NULL,
                        amount REAL NOT NULL,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (security_id) REFERENCES securities(id),
                        UNIQUE(security_id, trade_date, trade_time, period)
                    )
                """)

                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS quote_cache (
                        security_id INTEGER PRIMARY KEY,
                        last_price REAL,
                        open_price REAL,
                        high_price REAL,
                        low_price REAL,
                        prev_close REAL,
                        volume INTEGER,
                        amount REAL,
                        bid1_vol INTEGER,
                        bid1_price REAL,
                        ask1_vol INTEGER,
                        ask1_price REAL,
                        quote_time TEXT,
                        updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (security_id) REFERENCES securities(id)
                    )
                """)

                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_daily_security_date
                    ON daily_bars(security_id, trade_date)
                """)

                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_minute_security_datetime
                    ON minute_bars(security_id, trade_date, trade_time)
                """)

                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_securities_market_type
                    ON securities(market, product_type)
                """)

                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS xdxr_info (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        security_id INTEGER NOT NULL,
                        xdxr_date TEXT NOT NULL,
                        分红总额 REAL DEFAULT 0,
                        配股价格 REAL DEFAULT 0,
                        配股比例 REAL DEFAULT 0,
                        送转股数 REAL DEFAULT 0,
                        流通股份变动比例 REAL DEFAULT 1.0,
                        复权因子 REAL DEFAULT 1.0,
                        每股资本公积金 REAL DEFAULT 0,
                        每股未分配利润 REAL DEFAULT 0,
                        每股净资产 REAL DEFAULT 0,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (security_id) REFERENCES securities(id),
                        UNIQUE(security_id, xdxr_date)
                    )
                """)

                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_xdxr_security_date
                    ON xdxr_info(security_id, xdxr_date)
                """)

                conn.commit()
                logger.info(f"数据库初始化完成: {self.db_path}")

        except sqlite3.Error as e:
            logger.error(f"数据库初始化失败: {e}")
            raise DatabaseError(f"数据库初始化失败: {e}")

    def get_or_create_security(
        self,
        code: str,
        name: Optional[str] = None,
        market: Optional[str] = None,
        product_type: str = "STOCK",
    ) -> int:
        if market is None:
            code_lower = code.lower()
            if code_lower.startswith("sh") or code.startswith("6"):
                market = "SH"
            elif code_lower.startswith("sz") or code.startswith(("0", "3")):
                market = "SZ"
            else:
                market = "UNKNOWN"

        with self.get_conn() as conn:
            cursor = conn.cursor()

            cursor.execute("SELECT id FROM securities WHERE code = ?", (code,))
            row = cursor.fetchone()

            if row:
                return row["id"]

            cursor.execute(
                """
                INSERT INTO securities (code, name, market, product_type)
                VALUES (?, ?, ?, ?)
            """,
                (code, name, market, product_type),
            )
            conn.commit()
            return cursor.lastrowid

    def save_security(self, security: Security) -> int:
        return self.get_or_create_security(
            code=security.code,
            name=security.name,
            market=security.market,
            product_type=security.product_type.value,
        )

    def get_security(self, code: str) -> Optional[Security]:
        with self.get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM securities WHERE code = ?", (code,))
            row = cursor.fetchone()

            if not row:
                return None

            return Security(
                code=row["code"],
                name=row["name"],
                market=row["market"],
                product_type=ProductType(row["product_type"]),
                list_date=row["list_date"],
            )

    def list_securities(
        self,
        market: Optional[str] = None,
        product_type: Optional[str] = None,
    ) -> List[Security]:
        with self.get_conn() as conn:
            cursor = conn.cursor()

            query = "SELECT * FROM securities WHERE 1=1"
            params = []

            if market:
                query += " AND market = ?"
                params.append(market)

            if product_type:
                query += " AND product_type = ?"
                params.append(product_type)

            cursor.execute(query, params)

            securities = []
            for row in cursor.fetchall():
                securities.append(
                    Security(
                        code=row["code"],
                        name=row["name"],
                        market=row["market"],
                        product_type=ProductType(row["product_type"]),
                        list_date=row["list_date"],
                    )
                )

            return securities

    def save_daily_bars(self, code: str, bars: List[DayBar]) -> int:
        if not bars:
            return 0

        security_id = self.get_or_create_security(code)

        with self.get_conn() as conn:
            cursor = conn.cursor()
            count = 0

            for bar in bars:
                cursor.execute(
                    """
                    INSERT OR REPLACE INTO daily_bars
                    (security_id, trade_date, open, high, low, close, volume, amount, prev_close)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        security_id,
                        bar.date.isoformat(),
                        bar.open,
                        bar.high,
                        bar.low,
                        bar.close,
                        bar.volume,
                        bar.amount,
                        bar.prev_close,
                    ),
                )
                count += 1

            conn.commit()
            logger.info(f"保存 {code} {count} 条日线数据")
            return count

    def get_daily_bars(
        self,
        code: str,
        start: Optional[date] = None,
        end: Optional[date] = None,
    ) -> List[DayBar]:
        with self.get_conn() as conn:
            cursor = conn.cursor()

            query = """
                SELECT d.*, s.code as security_code
                FROM daily_bars d
                JOIN securities s ON d.security_id = s.id
                WHERE s.code = ?
            """
            params = [code]

            if start:
                query += " AND d.trade_date >= ?"
                params.append(start.isoformat())

            if end:
                query += " AND d.trade_date <= ?"
                params.append(end.isoformat())

            query += " ORDER BY d.trade_date"

            cursor.execute(query, params)

            bars = []
            for row in cursor.fetchall():
                bars.append(
                    DayBar(
                        code=row["security_code"],
                        date=datetime.strptime(row["trade_date"], "%Y-%m-%d").date(),
                        open=row["open"],
                        high=row["high"],
                        low=row["low"],
                        close=row["close"],
                        volume=row["volume"],
                        amount=row["amount"],
                        prev_close=row["prev_close"],
                    )
                )

            return bars

    def save_minute_bars(
        self, code: str, bars: List[MinuteBar]
    ) -> int:
        if not bars:
            return 0

        security_id = self.get_or_create_security(code)

        with self.get_conn() as conn:
            cursor = conn.cursor()
            count = 0

            for bar in bars:
                cursor.execute(
                    """
                    INSERT OR REPLACE INTO minute_bars
                    (security_id, trade_date, trade_time, period, open, high, low, close, volume, amount)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        security_id,
                        bar.date.isoformat(),
                        bar.time,
                        bar.period,
                        bar.open,
                        bar.high,
                        bar.low,
                        bar.close,
                        bar.volume,
                        bar.amount,
                    ),
                )
                count += 1

            conn.commit()
            logger.info(f"保存 {code} {count} 条分钟数据")
            return count

    def get_minute_bars(
        self,
        code: str,
        period: str = "1min",
        start: Optional[date] = None,
        end: Optional[date] = None,
    ) -> List[MinuteBar]:
        with self.get_conn() as conn:
            cursor = conn.cursor()

            query = """
                SELECT m.*, s.code as security_code
                FROM minute_bars m
                JOIN securities s ON m.security_id = s.id
                WHERE s.code = ? AND m.period = ?
            """
            params = [code, period]

            if start:
                query += " AND m.trade_date >= ?"
                params.append(start.isoformat())

            if end:
                query += " AND m.trade_date <= ?"
                params.append(end.isoformat())

            query += " ORDER BY m.trade_date, m.trade_time"

            cursor.execute(query, params)

            bars = []
            for row in cursor.fetchall():
                bars.append(
                    MinuteBar(
                        code=row["security_code"],
                        date=datetime.strptime(row["trade_date"], "%Y-%m-%d").date(),
                        time=row["trade_time"],
                        period=row["period"],
                        open=row["open"],
                        high=row["high"],
                        low=row["low"],
                        close=row["close"],
                        volume=row["volume"],
                        amount=row["amount"],
                    )
                )

            return bars

    def save_quote(self, code: str, quote: Quote) -> None:
        security_id = self.get_or_create_security(code)

        with self.get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT OR REPLACE INTO quote_cache
                (security_id, last_price, open_price, high_price, low_price, prev_close,
                 volume, amount, bid1_vol, bid1_price, ask1_vol, ask1_price, quote_time, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """,
                (
                    security_id,
                    quote.last_price,
                    quote.open,
                    quote.high,
                    quote.low,
                    quote.prev_close,
                    quote.volume,
                    quote.amount,
                    quote.bid1_vol,
                    quote.bid1_price,
                    quote.ask1_vol,
                    quote.ask1_price,
                    quote.quote_time.isoformat() if quote.quote_time else None,
                ),
            )
            conn.commit()

    def get_quote(self, code: str) -> Optional[Quote]:
        with self.get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT q.*, s.code as security_code, s.market
                FROM quote_cache q
                JOIN securities s ON q.security_id = s.id
                WHERE s.code = ?
            """,
                (code,),
            )
            row = cursor.fetchone()

            if not row:
                return None

            return Quote(
                code=row["security_code"],
                market=row["market"],
                last_price=row["last_price"],
                open=row["open_price"],
                high=row["high_price"],
                low=row["low_price"],
                prev_close=row["prev_close"],
                volume=row["volume"],
                amount=row["amount"],
                bid1_vol=row["bid1_vol"],
                bid1_price=row["bid1_price"],
                ask1_vol=row["ask1_vol"],
                ask1_price=row["ask1_price"],
                quote_time=datetime.fromisoformat(row["quote_time"]) if row["quote_time"] else None,
            )

    def save_xdxr_info(self, code: str, xdxr_list: List[XdxrInfo]) -> int:
        if not xdxr_list:
            return 0

        security_id = self.get_or_create_security(code)

        with self.get_conn() as conn:
            cursor = conn.cursor()
            count = 0

            for xdxr in xdxr_list:
                cursor.execute(
                    """
                    INSERT OR REPLACE INTO xdxr_info
                    (security_id, xdxr_date, 分红总额, 配股价格, 配股比例, 送转股数,
                     流通股份变动比例, 复权因子, 每股资本公积金, 每股未分配利润, 每股净资产)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        security_id,
                        xdxr.date.isoformat() if isinstance(xdxr.date, date) else xdxr.date,
                        xdxr.分红总额,
                        xdxr.配股价格,
                        xdxr.配股比例,
                        xdxr.送转股数,
                        xdxr.流通股份变动比例,
                        xdxr.复权因子,
                        xdxr.每股资本公积金,
                        xdxr.每股未分配利润,
                        xdxr.每股净资产,
                    ),
                )
                count += 1

            conn.commit()
            logger.info(f"保存 {code} {count} 条除权除息数据")
            return count

    def get_xdxr_info(self, code: str) -> List[XdxrInfo]:
        with self.get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT x.*, s.code as security_code, s.market
                FROM xdxr_info x
                JOIN securities s ON x.security_id = s.id
                WHERE s.code = ?
                ORDER BY x.xdxr_date
            """,
                (code,),
            )

            xdxr_list = []
            for row in cursor.fetchall():
                xdxr_list.append(
                    XdxrInfo(
                        code=row["security_code"],
                        market=row["market"],
                        date=datetime.strptime(row["xdxr_date"], "%Y-%m-%d").date(),
                        分红总额=row["分红总额"],
                        配股价格=row["配股价格"],
                        配股比例=row["配股比例"],
                        送转股数=row["送转股数"],
                        流通股份变动比例=row["流通股份变动比例"],
                        复权因子=row["复权因子"],
                        每股资本公积金=row["每股资本公积金"],
                        每股未分配利润=row["每股未分配利润"],
                        每股净资产=row["每股净资产"],
                    )
                )

            return xdxr_list

    def close(self) -> None:
        logger.info("数据库连接已关闭")
