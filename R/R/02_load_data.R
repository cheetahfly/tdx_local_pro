#' @title Load daily bars as tidy tibble
#' @description Loads daily OHLCV data from the SQLite database and returns
#' a tidy tibble where each row is one observation (one date for one security).
#' @param con DBIConnection from connect_tdx
#' @param codes Character vector of security codes (NULL for all)
#' @param start_date Start date (YYYY-MM-DD string or Date)
#' @param end_date End date
#' @param adjustment_type "NONE", "FORWARD", or "BACKWARD"
#' @return tibble with columns: code, date, open, high, low, close, volume, amount, prev_close
#' @export
#' @examples
#' con <- connect_tdx()
#' df <- load_daily(con, codes = c("sh600000", "sh600036"), start_date = "2024-01-01")
#' head(df)
#' disconnect_tdx(con)
load_daily <- function(con, codes = NULL, start_date = NULL, end_date = NULL,
                       adjustment_type = c("NONE", "FORWARD", "BACKWARD")) {

  adjustment_type <- match.arg(adjustment_type)

  # Build query using dbplyr for lazy evaluation
  daily_tbl <- dplyr::tbl(con, "daily_bars") |>
    dplyr::inner_join(dplyr::tbl(con, "securities"), by = c("security_id" = "id"))

  # Apply filters lazily
  if (!is.null(codes)) {
    daily_tbl <- daily_tbl |> dplyr::filter(code %in% !!codes)
  }
  if (!is.null(start_date)) {
    daily_tbl <- daily_tbl |> dplyr::filter(trade_date >= !!start_date)
  }
  if (!is.null(end_date)) {
    daily_tbl <- daily_tbl |> dplyr::filter(trade_date <= !!end_date)
  }
  if (!is.null(adjustment_type)) {
    daily_tbl <- daily_tbl |> dplyr::filter(adjustment_type == !!adjustment_type)
  }

  # Collect and convert to tidy tibble
  result <- daily_tbl |>
    dplyr::select(
      code,
      date = trade_date,
      open,
      high,
      low,
      close,
      volume,
      amount,
      prev_close
    ) |>
    dplyr::collect() |>
    tibble::as_tibble() |>
    dplyr::mutate(date = as.Date(date)) |>
    dplyr::arrange(code, date)

  return(result)
}

#' @title Load minute bars as tidy tibble
#' @description Loads minute OHLCV data from the SQLite database.
#' @param con DBIConnection
#' @param codes Character vector of security codes
#' @param period Data frequency ("1min", "5min", "15min", "30min", "60min")
#' @param start_date Start date
#' @param end_date End date
#' @return tibble with columns: code, date, time, period, open, high, low, close, volume, amount
#' @export
load_minute <- function(con, codes = NULL, period = c("1min", "5min", "15min", "30min", "60min"),
                         start_date = NULL, end_date = NULL) {

  period <- match.arg(period)

  minute_tbl <- dplyr::tbl(con, "minute_bars") |>
    dplyr::inner_join(dplyr::tbl(con, "securities"), by = c("security_id" = "id"))

  if (!is.null(codes)) {
    minute_tbl <- minute_tbl |> dplyr::filter(code %in% !!codes)
  }
  minute_tbl <- minute_tbl |> dplyr::filter(.data$period == !!period)

  if (!is.null(start_date)) {
    minute_tbl <- minute_tbl |> dplyr::filter(trade_date >= !!start_date)
  }
  if (!is.null(end_date)) {
    minute_tbl <- minute_tbl |> dplyr::filter(trade_date <= !!end_date)
  }

  result <- minute_tbl |>
    dplyr::select(
      code,
      date = trade_date,
      time = trade_time,
      period,
      open,
      high,
      low,
      close,
      volume,
      amount
    ) |>
    dplyr::collect() |>
    tibble::as_tibble() |>
    dplyr::mutate(date = as.Date(date)) |>
    dplyr::arrange(code, date, time)

  return(result)
}

#' @title Load securities metadata
#' @description Loads securities master data from the database.
#' @param con DBIConnection
#' @param market Filter by market ("SH", "SZ", NULL for all)
#' @param product_type Filter by product type
#' @return tibble of securities
#' @export
load_securities <- function(con, market = NULL, product_type = NULL) {

  sec_tbl <- dplyr::tbl(con, "securities")

  if (!is.null(market)) {
    sec_tbl <- sec_tbl |> dplyr::filter(market == !!market)
  }
  if (!is.null(product_type)) {
    sec_tbl <- sec_tbl |> dplyr::filter(product_type == !!product_type)
  }

  result <- sec_tbl |>
    dplyr::collect() |>
    tibble::as_tibble()

  return(result)
}

#' @title Load XDXR (dividend/split) information
#' @description Loads ex-rights data from the database.
#' @param con DBIConnection
#' @param codes Character vector of codes (NULL for all)
#' @return tibble with columns: code, date, dividend_total, rights_issue_price, etc.
#' @export
load_xdxr <- function(con, codes = NULL) {

  xdxr_tbl <- dplyr::tbl(con, "xdxr_info") |>
    dplyr::inner_join(dplyr::tbl(con, "securities"), by = c("security_id" = "id"))

  if (!is.null(codes)) {
    xdxr_tbl <- xdxr_tbl |> dplyr::filter(code %in% !!codes)
  }

  result <- xdxr_tbl |>
    dplyr::select(
      code,
      date = xdxr_date,
      dividend_total = 分红总额,
      rights_issue_price = 配股价格,
      rights_issue_ratio = 配股比例,
      transfer_ratio = 送转股数,
      float_ratio = 流通股份变动比例,
      adjustment_factor = 复权因子
    ) |>
    dplyr::collect() |>
    tibble::as_tibble() |>
    dplyr::mutate(date = as.Date(date)) |>
    dplyr::arrange(code, date)

  return(result)
}
