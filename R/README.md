# tdxR: Tidyverse Market Data Analysis for R

R 语言 tidyverse 市场数据处理模块，与 tdx_local_pro SQLite 数据库无缝集成。

## 安装

```r
# 安装依赖包
install.packages(c("dplyr", "tidyr", "purrr", "ggplot2", "dbplyr",
                   "RSQLite", "lubridate", "slider", "TTR", "jsonlite",
                   "tibble", "broom", "patchwork"))

# 加载包
devtools::load_all("R/")
# 或
source("R/01_connect.R")
source("R/02_load_data.R")
# ... 其他文件
```

## 快速开始

```r
# 连接数据库
con <- connect_tdx("tdx_local_pro.db")

# 加载日线数据
df <- load_daily(con, codes = c("sh600000", "sh600036"), start_date = "2024-01-01")

# 计算收益率和指标
result <- df |>
  calculate_returns(type = "log") |>
  calculate_indicators(c("sma20", "sma60", "macd", "rsi"))

# 可视化
plot_price_indicators(result, indicators = c("close", "sma20", "sma60"))

# 断开连接
disconnect_tdx(con)
```

## 核心函数

### 数据加载
- `connect_tdx(db_path)` - 连接数据库
- `load_daily(con, codes, start_date, end_date, adjustment_type)` - 加载日线
- `load_minute(con, codes, period, start_date, end_date)` - 加载分钟线
- `load_securities(con, market, product_type)` - 加载证券列表

### 数据转换
- `calculate_returns(.data, type)` - 计算收益率
- `resample_period(.data, period)` - 重采样
- `pivot_ohlc_long(.data)` - 转换为长格式

### 技术指标
- `calculate_sma(.data, n)` - 简单移动平均
- `calculate_ema(.data, n)` - 指数移动平均
- `calculate_macd(.data, fast_n, slow_n, signal_n)` - MACD
- `calculate_rsi(.data, n)` - RSI
- `calculate_bollinger(.data, n, k)` - 布林带
- `calculate_atr(.data, n)` - ATR
- `calculate_indicators(.data, indicators)` - 一键计算所有指标

### 统计函数
- `summarize_stats(.data, cols, group_cols)` - 描述统计
- `rolling_correlation(.data, x, y, window)` - 滚动相关性
- `cumulative_return(.data)` - 累计收益
- `calculate_drawdown(.data, col)` - 回撤

### 可视化
- `plot_candlestick(.data, code)` - K线图
- `plot_price_indicators(.data, indicators)` - 价格+指标图
- `plot_returns_dist(.data, group_var)` - 收益分布
- `plot_correlation_heatmap(returns_df)` - 相关性热图

### 导出
- `save_indicators_to_db(con, .data, indicator_name, params)` - 保存到数据库
- `to_json(.data)` - 导出为 JSON
- `to_arrow(.data, path)` - 导出为 Arrow 格式

## Tidy Data 原则

本包严格遵循 Hadley Wickham 的 tidy data 原则：

1. **每个变量构成一列** - 每列是一个字段（open, high, low, close, volume）
2. **每个观测构成一行** - 每行是一个时间点的数据
3. **每个值占据一格** - 每个单元格只有一个值

## Python 集成

### rpy2 接口（交互式）
```python
from R.inst.python.r_interface import TdxRInterface

r = TdxRInterface("./tdx_local_pro.db")
df = r.load_daily(codes=["sh600000"], start="2024-01-01")
df_with_indicators = r.calculate_indicators(df)
r.close()
```

### Subprocess（生产环境）
```python
from R.inst.python.subprocess_runner import RSubprocessRunner

runner = RSubprocessRunner(r_script_dir="R/inst", db_path="./tdx_local_pro.db")
result = runner.run_r_script("analyze_market", {
    "codes": "sh600000,sh600036",
    "start": "2024-01-01",
    "indicators": "sma,ema,macd"
})
```

## 数据库架构

本包使用 SQLite 数据库，包含以下表：

- `securities` - 证券列表
- `daily_bars` - 日线数据
- `minute_bars` - 分钟数据
- `quote_cache` - 行情缓存
- `xdxr_info` - 除权除息信息
- `r_indicators` - R 计算的指标缓存
- `r_analysis_results` - R 分析结果缓存
