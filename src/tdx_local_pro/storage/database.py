import sqlite3
from contextlib import contextmanager
from datetime import datetime, date
from pathlib import Path
from typing import List, Optional, Iterator, Generator, Dict, Any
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
                    CREATE TABLE IF NOT EXISTS xdxr_cache_meta (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        security_id INTEGER NOT NULL,
                        source TEXT DEFAULT 'network',
                        last_updated TEXT DEFAULT CURRENT_TIMESTAMP,
                        record_count INTEGER DEFAULT 0,
                        FOREIGN KEY (security_id) REFERENCES securities(id),
                        UNIQUE(security_id)
                    )
                """)

                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS data_validation_log (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        security_id INTEGER NOT NULL,
                        validation_type TEXT NOT NULL,
                        status TEXT NOT NULL,
                        details TEXT,
                        validated_at TEXT DEFAULT CURRENT_TIMESTAMP,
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
                    CREATE INDEX IF NOT EXISTS idx_xdxr_security_date
                    ON xdxr_info(security_id, xdxr_date)
                """)

                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_validation_security_type
                    ON data_validation_log(security_id, validation_type)
                """)

                # 缺失的索引
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_quote_cache_updated
                    ON quote_cache(updated_at)
                """)

                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_daily_date
                    ON daily_bars(trade_date)
                """)

                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_daily_adjustment
                    ON daily_bars(adjustment_type)
                """)

                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_minute_period
                    ON minute_bars(period)
                """)

                # R tidyverse 模块的表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS r_indicators (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        security_id INTEGER NOT NULL,
                        indicator_name TEXT NOT NULL,
                        trade_date TEXT NOT NULL,
                        value REAL NOT NULL,
                        params TEXT,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (security_id) REFERENCES securities(id),
                        UNIQUE(security_id, indicator_name, trade_date, params)
                    )
                """)

                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS r_analysis_results (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        security_id INTEGER,
                        analysis_type TEXT NOT NULL,
                        start_date TEXT NOT NULL,
                        end_date TEXT NOT NULL,
                        result_json TEXT NOT NULL,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (security_id) REFERENCES securities(id)
                    )
                """)

                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_r_indicators_security_date
                    ON r_indicators(security_id, trade_date)
                """)

                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_r_indicators_name
                    ON r_indicators(indicator_name)
                """)

                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_r_analysis_security_dates
                    ON r_analysis_results(security_id, start_date, end_date)
                """)

                self._migrate_tables(cursor)

                conn.commit()
                logger.info(f"数据库初始化完成: {self.db_path}")

        except sqlite3.Error as e:
            logger.error(f"数据库初始化失败: {e}")
            raise DatabaseError(f"数据库初始化失败: {e}")

    def _migrate_tables(self, cursor: sqlite3.Cursor) -> None:
        try:
            # 迁移 daily_bars 表
            cursor.execute("PRAGMA table_info(daily_bars)")
            columns = {row[1] for row in cursor.fetchall()}

            if "adjustment_type" not in columns:
                cursor.execute("ALTER TABLE daily_bars ADD COLUMN adjustment_type TEXT DEFAULT 'NONE'")
                logger.info("迁移: 添加 adjustment_type 列到 daily_bars")

            # 迁移 xdxr_cache_meta 表
            cursor.execute("PRAGMA table_info(xdxr_cache_meta)")
            meta_columns = {row[1] for row in cursor.fetchall()}

            if "source" not in meta_columns:
                cursor.execute("ALTER TABLE xdxr_cache_meta ADD COLUMN source TEXT DEFAULT 'network'")
                logger.info("迁移: 添加 source 列到 xdxr_cache_meta")

            if "record_count" not in meta_columns:
                cursor.execute("ALTER TABLE xdxr_cache_meta ADD COLUMN record_count INTEGER DEFAULT 0")
                logger.info("迁移: 添加 record_count 列到 xdxr_cache_meta")

        except sqlite3.Error as e:
            logger.warning(f"表迁移检查失败: {e}")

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

    def save_daily_bars(self, code: str, bars: List[DayBar], adjustment_type: str = "NONE") -> int:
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
                    (security_id, trade_date, open, high, low, close, volume, amount, prev_close, adjustment_type)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                        adjustment_type,
                    ),
                )
                count += 1

            conn.commit()
            logger.info(f"保存 {code} {count} 条日线数据 (adjustment_type={adjustment_type})")
            return count

    def get_daily_bars(
        self,
        code: str,
        start: Optional[date] = None,
        end: Optional[date] = None,
        adjustment_type: str = "NONE",
    ) -> List[DayBar]:
        with self.get_conn() as conn:
            cursor = conn.cursor()

            query = """
                SELECT d.*, s.code as security_code
                FROM daily_bars d
                JOIN securities s ON d.security_id = s.id
                WHERE s.code = ? AND d.adjustment_type = ?
            """
            params = [code, adjustment_type]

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

    def get_daily_bars_paginated(
        self,
        code: str,
        start: Optional[date] = None,
        end: Optional[date] = None,
        page: int = 1,
        page_size: int = 100,
        adjustment_type: str = "NONE",
    ) -> Dict[str, Any]:
        with self.get_conn() as conn:
            cursor = conn.cursor()

            count_query = """
                SELECT COUNT(*) as total
                FROM daily_bars d
                JOIN securities s ON d.security_id = s.id
                WHERE s.code = ? AND d.adjustment_type = ?
            """
            count_params = [code, adjustment_type]

            if start:
                count_query += " AND d.trade_date >= ?"
                count_params.append(start.isoformat())

            if end:
                count_query += " AND d.trade_date <= ?"
                count_params.append(end.isoformat())

            cursor.execute(count_query, count_params)
            total = cursor.fetchone()["total"]

            offset = (page - 1) * page_size
            data_query = """
                SELECT d.*, s.code as security_code
                FROM daily_bars d
                JOIN securities s ON d.security_id = s.id
                WHERE s.code = ? AND d.adjustment_type = ?
            """
            data_params = [code, adjustment_type]

            if start:
                data_query += " AND d.trade_date >= ?"
                data_params.append(start.isoformat())

            if end:
                data_query += " AND d.trade_date <= ?"
                data_params.append(end.isoformat())

            data_query += " ORDER BY d.trade_date LIMIT ? OFFSET ?"
            data_params.extend([page_size, offset])

            cursor.execute(data_query, data_params)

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

            total_pages = (total + page_size - 1) // page_size

            return {
                "bars": bars,
                "pagination": {
                    "page": page,
                    "page_size": page_size,
                    "total": total,
                    "total_pages": total_pages,
                    "has_next": page < total_pages,
                    "has_prev": page > 1,
                }
            }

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

    def save_xdxr_info(self, code: str, xdxr_list: List[XdxrInfo], source: str = "network") -> int:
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

            cursor.execute(
                """
                INSERT OR REPLACE INTO xdxr_cache_meta
                (security_id, source, last_updated, record_count)
                VALUES (?, ?, CURRENT_TIMESTAMP, ?)
            """,
                (security_id, source, count),
            )

            conn.commit()
            logger.info(f"保存 {code} {count} 条除权除息数据 (source={source})")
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

    def get_xdxr_cache_meta(self, code: str) -> Optional[Dict[str, Any]]:
        with self.get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT m.*, s.code
                FROM xdxr_cache_meta m
                JOIN securities s ON m.security_id = s.id
                WHERE s.code = ?
            """,
                (code,),
            )
            row = cursor.fetchone()

            if not row:
                return None

            return {
                "code": row["code"],
                "source": row["source"],
                "last_updated": row["last_updated"],
                "record_count": row["record_count"],
            }

    def validate_daily_bars(self, code: str) -> Dict[str, Any]:
        bars = self.get_daily_bars(code)

        if not bars:
            return {
                "code": code,
                "status": "empty",
                "total_bars": 0,
                "errors": [],
            }

        errors = []
        warnings = []

        for i, bar in enumerate(bars):
            if bar.high < bar.low:
                errors.append(f"第{i+1}条: 高价({bar.high}) < 低价({bar.low})")
            if bar.high < bar.close:
                warnings.append(f"第{i+1}条: 高价({bar.high}) < 收盘价({bar.close})")
            if bar.high < bar.open:
                warnings.append(f"第{i+1}条: 高价({bar.high}) < 开盘价({bar.open})")
            if bar.low > bar.close:
                warnings.append(f"第{i+1}条: 低价({bar.low}) > 收盘价({bar.close})")
            if bar.low > bar.open:
                warnings.append(f"第{i+1}条: 低价({bar.low}) > 开盘价({bar.open})")

            if i > 0:
                prev_bar = bars[i - 1]
                if bar.prev_close != prev_bar.close:
                    warnings.append(f"第{i+1}条: prev_close({bar.prev_close}) != 前日收盘({prev_bar.close})")

        status = "valid" if not errors else "invalid"
        if not errors and warnings:
            status = "warning"

        return {
            "code": code,
            "status": status,
            "total_bars": len(bars),
            "error_count": len(errors),
            "warning_count": len(warnings),
            "errors": errors[:10],
            "warnings": warnings[:10],
        }

    def log_validation(
        self, code: str, validation_type: str, status: str, details: Optional[str] = None
    ) -> None:
        security_id = self.get_or_create_security(code)

        with self.get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO data_validation_log
                (security_id, validation_type, status, details)
                VALUES (?, ?, ?, ?)
            """,
                (security_id, validation_type, status, details),
            )
            conn.commit()

    def get_validation_history(
        self, code: Optional[str] = None, limit: int = 100
    ) -> List[Dict[str, Any]]:
        with self.get_conn() as conn:
            cursor = conn.cursor()

            if code:
                cursor.execute(
                    """
                    SELECT v.*, s.code
                    FROM data_validation_log v
                    JOIN securities s ON v.security_id = s.id
                    WHERE s.code = ?
                    ORDER BY v.validated_at DESC
                    LIMIT ?
                """,
                    (code, limit),
                )
            else:
                cursor.execute(
                    """
                    SELECT v.*, s.code
                    FROM data_validation_log v
                    JOIN securities s ON v.security_id = s.id
                    ORDER BY v.validated_at DESC
                    LIMIT ?
                """,
                    (limit,),
                )

            results = []
            for row in cursor.fetchall():
                results.append({
                    "code": row["code"],
                    "validation_type": row["validation_type"],
                    "status": row["status"],
                    "details": row["details"],
                    "validated_at": row["validated_at"],
                })

            return results

    def get_data_summary(self) -> Dict[str, Any]:
        with self.get_conn() as conn:
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) as count FROM securities")
            securities_count = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(*) as count FROM daily_bars WHERE adjustment_type = 'NONE'")
            daily_bars_count = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(*) as count FROM daily_bars WHERE adjustment_type = 'FORWARD'")
            forward_adjusted_count = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(*) as count FROM daily_bars WHERE adjustment_type = 'BACKWARD'")
            backward_adjusted_count = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(*) as count FROM minute_bars")
            minute_bars_count = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(*) as count FROM xdxr_info")
            xdxr_count = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(DISTINCT security_id) as count FROM xdxr_cache_meta")
            xdxr_securities_count = cursor.fetchone()["count"]

            return {
                "securities": securities_count,
                "daily_bars": daily_bars_count,
                "forward_adjusted_bars": forward_adjusted_count,
                "backward_adjusted_bars": backward_adjusted_count,
                "minute_bars": minute_bars_count,
                "xdxr_records": xdxr_count,
                "xdxr_securities": xdxr_securities_count,
            }

    def close(self) -> None:
        logger.info("数据库连接已关闭")