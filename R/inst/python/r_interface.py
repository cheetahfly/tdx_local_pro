"""
R Tidyverse Interface using rpy2

Provides Python interface to R tidyverse functions for market data analysis.
Requires rpy2 package: pip install rpy2

Usage:
    from R.inst.python.r_interface import TdxRInterface

    # Connect and load data
    r = TdxRInterface("./tdx_local_pro.db")
    df = r.load_daily(codes=["sh600000", "sh600036"], start="2024-01-01")

    # Calculate indicators
    df_with_indicators = r.calculate_indicators(df, indicators=["sma20", "macd", "rsi"])

    # Close connection
    r.close()
"""

import os
from pathlib import Path
from typing import List, Optional, Union
from datetime import date, datetime

# Type hints for pandas (optional)
try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False
    pd = None

# RPY2 imports
try:
    import rpy2.robjects as ro
    from rpy2.robjects import pandas2ri
    from rpy2.robjects.packages import importr
    from rpy2.robjects.vectors import StrVector, DateVector, FloatVector, NULL
    HAS_RPY2 = True
except ImportError:
    HAS_RPY2 = False


class TdxRInterface:
    """
    Python interface to R tidyverse functions using rpy2.

    This class provides seamless data passing between Python (pandas)
    and R (tidyverse) for market data analysis.
    """

    _instance = None
    _initialized = False

    def __new__(cls, *args, **kwargs):
        """Singleton pattern - only one R session should exist."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, db_path: str = "./tdx_local_pro.db"):
        """
        Initialize R session and connect to database.

        Args:
            db_path: Path to SQLite database file
        """
        if not HAS_RPY2:
            raise ImportError(
                "rpy2 is required. Install with: pip install rpy2"
            )

        if TdxRInterface._initialized:
            return

        self.db_path = str(Path(db_path).absolute())
        self.r_script_dir = str(Path(__file__).parent.parent)

        # Activate pandas <-> R conversion
        pandas2ri.activate()

        # Source R scripts
        self._source_r_scripts()

        # Connect to database
        self.con = ro.globalenv['connect_tdx'](self.db_path)

        TdxRInterface._initialized = True

    def _source_r_scripts(self) -> None:
        """Source all R script files."""
        r_script_dir = Path(self.r_script_dir) / "R" / "R"

        scripts = [
            "01_connect.R",
            "02_load_data.R",
            "03_tidy_transform.R",
            "04_indicators.R",
            "05_statistics.R",
            "06_visualization.R",
            "07_export.R",
        ]

        for script in scripts:
            script_path = r_script_dir / script
            if script_path.exists():
                ro.r(f'source("{str(script_path).replace(chr(92), "/")}")')

    def _to_r(self, df: 'pd.DataFrame') -> ro.DataFrame:
        """Convert pandas DataFrame to R data.frame."""
        if not HAS_PANDAS:
            raise ImportError("pandas is required")
        return pandas2ri.py2rpy(df)

    def _to_python(self, r_obj) -> 'pd.DataFrame':
        """Convert R object to pandas DataFrame."""
        if not HAS_PANDAS:
            raise ImportError("pandas is required")
        return pandas2ri.rpy2py(r_obj)

    def _to_r_null(self, obj) -> Union[NULL, type(None)]:
        """Convert Python None to R NULL."""
        if obj is None:
            return NULL
        return obj

    def _to_r_vector(self, obj: List[str]) -> Union[StrVector, NULL]:
        """Convert Python list to R character vector."""
        if obj is None or (isinstance(obj, list) and len(obj) == 0):
            return NULL
        return StrVector(obj)

    def _to_r_date(self, obj: Optional[Union[str, date, datetime]]) -> Union[DateVector, NULL, type(None)]:
        """Convert Python date to R Date."""
        if obj is None:
            return NULL
        if isinstance(obj, str):
            obj = datetime.strptime(obj, "%Y-%m-%d").date()
        elif isinstance(obj, datetime):
            obj = obj.date()
        return ro.DateVector([obj])

    def load_daily(
        self,
        codes: Optional[List[str]] = None,
        start: Optional[Union[str, date]] = None,
        end: Optional[Union[str, date]] = None,
        adjustment: str = "NONE"
    ) -> 'pd.DataFrame':
        """
        Load daily bars using R tidyverse pipeline.

        Args:
            codes: List of security codes (None for all)
            start: Start date YYYY-MM-DD
            end: End date YYYY-MM-DD
            adjustment: "NONE", "FORWARD", or "BACKWARD"

        Returns:
            pandas DataFrame in tidy format
        """
        r_codes = self._to_r_vector(codes)
        r_start = self._to_r_date(start)
        r_end = self._to_r_date(end)

        result = ro.globalenv['load_daily'](
            self.con, r_codes, r_start, r_end, adjustment
        )

        return self._to_python(result)

    def load_minute(
        self,
        codes: Optional[List[str]] = None,
        period: str = "1min",
        start: Optional[Union[str, date]] = None,
        end: Optional[Union[str, date]] = None
    ) -> 'pd.DataFrame':
        """
        Load minute bars via R.

        Args:
            codes: List of security codes (None for all)
            period: "1min", "5min", "15min", "30min", "60min"
            start: Start date
            end: End date

        Returns:
            pandas DataFrame in tidy format
        """
        r_codes = self._to_r_vector(codes)
        r_start = self._to_r_date(start)
        r_end = self._to_r_date(end)

        result = ro.globalenv['load_minute'](
            self.con, r_codes, period, r_start, r_end
        )

        return self._to_python(result)

    def load_securities(
        self,
        market: Optional[str] = None,
        product_type: Optional[str] = None
    ) -> 'pd.DataFrame':
        """
        Load securities metadata.

        Args:
            market: "SH", "SZ", or None for all
            product_type: Product type filter

        Returns:
            pandas DataFrame of securities
        """
        result = ro.globalenv['load_securities'](
            self.con,
            self._to_r_null(market),
            self._to_r_null(product_type)
        )

        return self._to_python(result)

    def calculate_returns(
        self,
        df: 'pd.DataFrame',
        type: str = "log"
    ) -> 'pd.DataFrame':
        """
        Calculate returns using R tidyverse.

        Args:
            df: DataFrame with code, date, close columns
            type: "log" or "simple"

        Returns:
            DataFrame with return column added
        """
        r_df = self._to_r(df)
        result = ro.globalenv['calculate_returns'](r_df, type)
        return self._to_python(result)

    def calculate_indicators(
        self,
        df: 'pd.DataFrame',
        indicators: Optional[List[str]] = None
    ) -> 'pd.DataFrame':
        """
        Calculate technical indicators using R tidyverse.

        Args:
            df: DataFrame with code, date, OHLCV columns
            indicators: List of indicators to calculate
                       (sma, ema, macd, rsi, bollinger, atr, kdj, obv)

        Returns:
            DataFrame with indicator columns added
        """
        if indicators is None:
            indicators = ["sma", "ema", "macd", "rsi", "bollinger"]

        r_df = self._to_r(df)
        r_indicators = StrVector(indicators)

        result = ro.globalenv['calculate_indicators'](r_df, r_indicators)
        return self._to_python(result)

    def resample_period(
        self,
        df: 'pd.DataFrame',
        period: str = "month",
        aggr_fn: str = "last"
    ) -> 'pd.DataFrame':
        """
        Resample data to different period.

        Args:
            df: DataFrame with OHLCV columns
            period: "week", "month", "quarter", "year"
            aggr_fn: "last", "mean", "sum"

        Returns:
            Resampled DataFrame
        """
        r_df = self._to_r(df)
        result = ro.globalenv['resample_period'](r_df, period, aggr_fn)
        return self._to_python(result)

    def cumulative_return(self, df: 'pd.DataFrame') -> 'pd.DataFrame':
        """
        Calculate cumulative returns.

        Args:
            df: DataFrame with return_log column

        Returns:
            DataFrame with cum_return column
        """
        r_df = self._to_r(df)
        result = ro.globalenv['cumulative_return'](r_df)
        return self._to_python(result)

    def calculate_drawdown(self, df: 'pd.DataFrame') -> 'pd.DataFrame':
        """
        Calculate drawdown.

        Args:
            df: DataFrame with close column

        Returns:
            DataFrame with drawdown column
        """
        r_df = self._to_r(df)
        result = ro.globalenv['calculate_drawdown'](r_df)
        return self._to_python(result)

    def summarize_stats(
        self,
        df: 'pd.DataFrame',
        group_cols: str = "code"
    ) -> 'pd.DataFrame':
        """
        Calculate descriptive statistics.

        Args:
            df: DataFrame with numeric columns
            group_cols: Column to group by

        Returns:
            Summary statistics DataFrame
        """
        r_df = self._to_r(df)
        result = ro.globalenv['summarize_stats'](r_df)
        return self._to_python(result)

    def to_json(self, df: 'pd.DataFrame') -> str:
        """
        Export DataFrame to JSON.

        Args:
            df: DataFrame to export

        Returns:
            JSON string
        """
        r_df = self._to_r(df)
        result = ro.globalenv['to_json'](r_df)
        return str(result)

    def save_indicators_to_db(
        self,
        df: 'pd.DataFrame',
        indicator_name: str,
        params: Optional[dict] = None
    ) -> None:
        """
        Save indicators back to SQLite database.

        Args:
            df: DataFrame with indicator columns
            indicator_name: Name for the indicator
            params: Additional parameters dict
        """
        if params is None:
            params = {}

        r_df = self._to_r(df)
        r_params = ro.ListVector(params) if params else NULL

        ro.globalenv['save_indicators_to_db'](
            self.con, r_df, indicator_name, r_params
        )

    def close(self) -> None:
        """Close database connection and cleanup R session."""
        if hasattr(self, 'con') and self.con is not None:
            ro.globalenv['disconnect_tdx'](self.con)
            self.con = None
            TdxRInterface._initialized = False

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()

    def __del__(self):
        """Destructor to ensure cleanup."""
        try:
            self.close()
        except:
            pass


def main():
    """Example usage."""
    print("=" * 60)
    print("tdxR Python Interface Example")
    print("=" * 60)

    db_path = "./tdx_local_pro.db"
    if not os.path.exists(db_path):
        print(f"Database not found at {db_path}")
        print("Please ensure the database exists before running this example.")
        return

    try:
        with TdxRInterface(db_path) as r:
            # Load daily data
            print("\n1. Loading daily data for sh600000...")
            df = r.load_daily(codes=["sh600000"], start="2024-01-01")
            print(f"   Loaded {len(df)} rows")
            print(f"   Columns: {list(df.columns)}")
            print(f"   Date range: {df['date'].min()} to {df['date'].max()}")

            # Calculate returns
            print("\n2. Calculating returns...")
            df = r.calculate_returns(df, type="log")
            print(f"   Return column added: {df['return_log'].head()}")

            # Calculate indicators
            print("\n3. Calculating indicators...")
            df = r.calculate_indicators(df, indicators=["sma20", "sma60", "macd", "rsi"])
            indicator_cols = [c for c in df.columns if c in [
                'sma20', 'sma60', 'macd', 'signal', 'histogram', 'rsi'
            ]]
            print(f"   Indicators calculated: {indicator_cols}")

            # Summary stats
            print("\n4. Calculating summary statistics...")
            stats = r.summarize_stats(df)
            print(f"   Summary statistics computed")

            # Export to JSON
            print("\n5. Exporting to JSON...")
            json_str = r.to_json(df.head(10))
            print(f"   JSON length: {len(json_str)} characters")

            print("\n" + "=" * 60)
            print("All operations completed successfully!")
            print("=" * 60)

    except ImportError as e:
        print(f"Import error: {e}")
        print("\nTo use this interface, please install the required packages:")
        print("  pip install rpy2 pandas")
        print("\nAnd ensure R packages are installed:")
        print('  Rscript -e "install.packages(c(\'dplyr\', \'tidyr\', \'purrr\', \'ggplot2\', \'dbplyr\', \'RSQLite\', \'lubridate\', \'slider\', \'TTR\', \'jsonlite\'))"')
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
