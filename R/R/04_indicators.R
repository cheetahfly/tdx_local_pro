#' @title Calculate Simple Moving Average
#' @description Calculates SMA using slider for rolling window.
#' @param .data tibble with code, date, close
#' @param n Period for moving average
#' @param col Column name for calculation (default close)
#' @return tibble with sma column
#' @export
calculate_sma <- function(.data, n = 20, col = close) {
  col_name <- dplyr::enquo(col) |> rlang::as_name()

  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      "{col_name}_sma{n}" := slider::slide_dbl(
        .x = !!rlang::sym(col_name),
        .f = ~ mean(.x, na.rm = TRUE),
        .before = n - 1,
        .complete = FALSE
      )
    ) |>
    dplyr::ungroup()

  return(result)
}

#' @title Calculate Exponential Moving Average
#' @description Calculates EMA using TTR package.
#' @param .data tibble with code, date, close
#' @param n Period for EMA
#' @return tibble with ema column
#' @export
calculate_ema <- function(.data, n = 12) {
  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      ema = TTR::EMA(close, n = n)
    ) |>
    dplyr::ungroup()

  return(result)
}

#' @title Calculate MACD
#' @description Calculates Moving Average Convergence Divergence.
#' @param .data tibble with code, date, close
#' @param fast_n Fast EMA period (default 12)
#' @param slow_n Slow EMA period (default 26)
#' @param signal_n Signal period (default 9)
#' @return tibble with macd, signal, histogram columns
#' @export
calculate_macd <- function(.data, fast_n = 12, slow_n = 26, signal_n = 9) {
  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      ema_fast = TTR::EMA(close, n = !!fast_n),
      ema_slow = TTR::EMA(close, n = !!slow_n),
      macd = ema_fast - ema_slow,
      signal = TTR::EMA(macd, n = !!signal_n),
      histogram = macd - signal
    ) |>
    dplyr::ungroup() |>
    dplyr::select(-ema_fast, -ema_slow)

  return(result)
}

#' @title Calculate RSI
#' @description Calculates Relative Strength Index.
#' @param .data tibble with code, date, close
#' @param n Period for RSI (default 14)
#' @return tibble with rsi column
#' @export
calculate_rsi <- function(.data, n = 14) {
  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      rsi = TTR::RSI(close, n = !!n)
    ) |>
    dplyr::ungroup()

  return(result)
}

#' @title Calculate Bollinger Bands
#' @description Calculates Bollinger Bands using rolling mean and standard deviation.
#' @param .data tibble with code, date, close
#' @param n Period (default 20)
#' @param k Number of standard deviations (default 2)
#' @return tibble with bb_upper, bb_middle, bb_lower columns
#' @export
calculate_bollinger <- function(.data, n = 20, k = 2) {
  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      bb_middle = slider::slide_dbl(
        close,
        ~ mean(.x, na.rm = TRUE),
        .before = n - 1,
        .complete = FALSE
      ),
      bb_sd = slider::slide_dbl(
        close,
        ~ sd(.x, na.rm = TRUE),
        .before = n - 1,
        .complete = FALSE
      ),
      bb_upper = bb_middle + !!k * bb_sd,
      bb_lower = bb_middle - !!k * bb_sd
    ) |>
    dplyr::ungroup() |>
    dplyr::select(-bb_sd)

  return(result)
}

#' @title Calculate ATR (Average True Range)
#' @description Calculates Average True Range for volatility measurement.
#' @param .data tibble with code, date, high, low, close
#' @param n Period (default 14)
#' @return tibble with atr column
#' @export
calculate_atr <- function(.data, n = 14) {
  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      tr = pmax(
        high - low,
        abs(high - dplyr::lag(close)),
        abs(low - dplyr::lag(close))
      ),
      atr = TTR::SMA(tr, n = !!n)
    ) |>
    dplyr::ungroup() |>
    dplyr::select(-tr)

  return(result)
}

#' @title Calculate rolling volatility (annualized)
#' @description Calculates annualized rolling volatility.
#' @param .data tibble with code, date, close
#' @param window Rolling window size (default 20)
#' @param scale Scale factor (252 for daily, 78 for weekly, 12 for monthly)
#' @return tibble with volatility column
#' @export
calculate_volatility <- function(.data, window = 20, scale = 252) {
  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      log_ret = log(close / dplyr::lag(close)),
      volatility = slider::slide_dbl(
        log_ret,
        ~ sd(.x, na.rm = TRUE) * sqrt(!!scale),
        .before = window - 1,
        .complete = FALSE
      )
    ) |>
    dplyr::ungroup() |>
    dplyr::select(-log_ret)

  return(result)
}

#' @title Calculate KDJ indicator
#' @description Calculates KDJ (Stochastic) indicator.
#' @param .data tibble with code, date, high, low, close
#' @param n Period for RSV (default 9)
#' @param k_n K smoothing period (default 3)
#' @param d_n D smoothing period (default 3)
#' @return tibble with k, d, j columns
#' @export
calculate_kdj <- function(.data, n = 9, k_n = 3, d_n = 3) {
  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      rsv = (close - slider::slide_dbl(low, min, .before = n - 1, .complete = FALSE)) /
            (slider::slide_dbl(high, max, .before = n - 1, .complete = FALSE) -
             slider::slide_dbl(low, min, .before = n - 1, .complete = FALSE)) * 100,
      k = TTR::SMA(rsv, n = !!k_n),
      d = TTR::SMA(k, n = !!d_n),
      j = 3 * k - 2 * d
    ) |>
    dplyr::ungroup() |>
    dplyr::select(-rsv)

  return(result)
}

#' @title Calculate OBV (On Balance Volume)
#' @description Calculates On Balance Volume indicator.
#' @param .data tibble with code, date, close, volume
#' @return tibble with obv column
#' @export
calculate_obv <- function(.data) {
  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      direction = dplyr::case_when(
        close > dplyr::lag(close) ~ 1,
        close < dplyr::lag(close) ~ -1,
        TRUE ~ 0
      ),
      obv = cumsum(direction * volume)
    ) |>
    dplyr::ungroup() |>
    dplyr::select(-direction)

  return(result)
}

#' @title Calculate all indicators at once
#' @description Applies multiple technical indicators using purrr::reduce.
#' @param .data tibble from load_daily
#' @param indicators Character vector of indicator names
#' @param ... Additional parameters passed to indicator functions
#' @return tibble with all calculated indicators
#' @export
calculate_indicators <- function(.data,
                                  indicators = c("sma", "ema", "macd", "rsi", "bollinger", "atr"),
                                  ...) {
  dots <- list(...)

  # Indicator configurations with their default parameters
  indicator_configs <- list(
    sma = list(fn = calculate_sma, params = list(n = 20)),
    ema = list(fn = calculate_ema, params = list(n = 12)),
    macd = list(fn = calculate_macd, params = list(fast_n = 12, slow_n = 26, signal_n = 9)),
    rsi = list(fn = calculate_rsi, params = list(n = 14)),
    bollinger = list(fn = calculate_bollinger, params = list(n = 20, k = 2)),
    atr = list(fn = calculate_atr, params = list(n = 14)),
    kdj = list(fn = calculate_kdj, params = list(n = 9, k_n = 3, d_n = 3)),
    obv = list(fn = calculate_obv, params = list()),
    volatility = list(fn = calculate_volatility, params = list(window = 20, scale = 252))
  )

  # Filter to requested indicators
  requested_configs <- indicator_configs[indicators]

  # Reduce over indicators
  result <- purrr::reduce(
    names(requested_configs),
    function(.x, .y) {
      config <- requested_configs[[.y]]
      if (!is.null(config) && !is.null(config$fn)) {
        do.call(config$fn, c(list(.data = .x), config$params))
      } else {
        .x
      }
    },
    .init = .data
  )

  return(result)
}
