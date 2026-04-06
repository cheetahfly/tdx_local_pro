#' @title Convert wide OHLC to long format (tidy)
#' @description Pivots OHLC columns from wide to long format for tidy analysis.
#' @param .data tibble with OHLC columns
#' @param include_volume Whether to include volume in the long format
#' @return long-format tibble with columns: code, date, variable, value
#' @export
pivot_ohlc_long <- function(.data, include_volume = FALSE) {

  if (include_volume) {
    .data <- .data |>
      tidyr::pivot_longer(
        cols = c(open, high, low, close, volume),
        names_to = "variable",
        values_to = "value"
      )
  } else {
    .data <- .data |>
      tidyr::pivot_longer(
        cols = c(open, high, low, close),
        names_to = "variable",
        values_to = "value"
      )
  }

  return(.data)
}

#' @title Calculate returns
#' @description Calculates simple or log returns using group_by.
#' @param .data tibble with code, date, close columns
#' @param type "log" or "simple"
#' @return tibble with new return column
#' @export
calculate_returns <- function(.data, type = c("log", "simple")) {
  type <- match.arg(type)

  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      prev_close = dplyr::lag(close, 1),
      return_simple = (close - prev_close) / prev_close,
      return_log = log(close / prev_close)
    ) |>
    dplyr::ungroup() |>
    dplyr::select(-prev_close) |>
    dplyr::relocate(dplyr::if(type == "log", return_log, return_simple), .after = date)

  return(result)
}

#' @title Resample to different frequency
#' @description Resamples daily data to weekly, monthly, quarterly, or yearly.
#' @param .data tibble with code, date, open, high, low, close, volume
#' @param period Resampling period ("week", "month", "quarter", "year")
#' @param aggr_fn Aggregation function for close ("last", "mean", "sum")
#' @return resampled tibble
#' @export
resample_period <- function(.data,
                           period = c("week", "month", "quarter", "year"),
                           aggr_fn = c("last", "mean", "sum")) {
  period <- match.arg(period)
  aggr_fn <- match.arg(aggr_fn)

  # Create period identifier
  .data <- .data |>
    dplyr::mutate(period_end = switch(EXPR = period,
      "week" = lubridate::floor_date(date, unit = "week"),
      "month" = lubridate::floor_date(date, unit = "month"),
      "quarter" = lubridate::floor_date(date, unit = "quarter"),
      "year" = lubridate::floor_date(date, unit = "year")
    ))

  # Aggregation function for close
  close_fn <- switch(EXPR = aggr_fn,
    "last" = function(x) x[length(x)],
    "mean" = function(x) mean(x, na.rm = TRUE),
    "sum" = function(x) sum(x, na.rm = TRUE)
  )

  # Resample using dplyr
  result <- .data |>
    dplyr::group_by(code, period_end) |>
    dplyr::summarize(
      open = dplyr::first(open[order(date)]),
      high = max(high, na.rm = TRUE),
      low = min(low, na.rm = TRUE),
      close = close_fn(close),
      volume = sum(volume, na.rm = TRUE),
      .groups = "drop"
    ) |>
    dplyr::rename(date = period_end) |>
    dplyr::arrange(code, date)

  return(result)
}

#' @title Handle missing values with forward/backward fill
#' @description Fills NA values using previous/next observation within each group.
#' @param .data tibble
#' @param cols Columns to fill (tidyselect)
#' @return tibble with filled values
#' @export
fill_missing <- function(.data, cols = dplyr::everything()) {
  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      dplyr::across({{ cols }}, ~ tidyr::fill(.x, .direction = "down")) |>
        tidyr::fill(.direction = "up")
    ) |>
    dplyr::ungroup()

  return(result)
}

#' @title Add time-based features
#' @description Extracts date components as new columns.
#' @param .data tibble with date column
#' @param date_col Name of date column (unquoted)
#' @return tibble with year, month, day, weekday columns
#' @export
add_date_features <- function(.data, date_col = date) {
  date_col <- dplyr::enquo(date_col)

  result <- .data |>
    dplyr::mutate(
      year = lubridate::year(!!date_col),
      month = lubridate::month(!!date_col),
      day = lubridate::day(!!date_col),
      weekday = lubridate::wday(!!date_col, label = TRUE),
      quarter = lubridate::quarter(!!date_col),
      yday = lubridate::yday(!!date_col)
    )

  return(result)
}

#' @title Lag/lead calculations
#' @description Adds lagged or lead values within groups.
#' @param .data tibble
#' @param col Column to lag/lead
#' @param n Number of periods
#' @param type "lag" or "lead"
#' @return tibble with new column
#' @export
add_lagged <- function(.data, col, n = 1, type = c("lag", "lead")) {
  type <- match.arg(type)
  col <- dplyr::enquo(col)
  col_name <- dplyr::enquo(col) |> rlang::as_name()

  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      "{col_name}_{type}{n}" := switch(EXPR = type,
        "lag" = dplyr::lag(!!col, n = n),
        "lead" = dplyr::lead(!!col, n = n)
      )
    ) |>
    dplyr::ungroup()

  return(result)
}
