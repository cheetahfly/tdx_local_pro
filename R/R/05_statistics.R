#' @title Calculate descriptive statistics
#' @description Calculates descriptive statistics by group using dplyr::across.
#' @param .data tibble with numeric columns
#' @param cols Columns to summarize (tidyselect)
#' @param group_cols Grouping columns (default code)
#' @return summary tibble
#' @export
summarize_stats <- function(.data,
                              cols = where(is.numeric),
                              group_cols = code) {
  result <- .data |>
    dplyr::group_by({{ group_cols }}) |>
    dplyr::summarize(
      n = dplyr::n(),
      dplyr::across({{ cols }}, list(
        mean = ~mean(.x, na.rm = TRUE),
        sd = ~sd(.x, na.rm = TRUE),
        min = ~min(.x, na.rm = TRUE),
        max = ~max(.x, na.rm = TRUE),
        median = ~median(.x, na.rm = TRUE)
      ), .names = "{.col}_{.fn}"),
      .groups = "drop"
    )

  return(result)
}

#' @title Calculate rolling correlation
#' @description Calculates rolling correlation between two series.
#' @param .data tibble
#' @param x First column (unquoted)
#' @param y Second column (unquoted)
#' @param window Rolling window
#' @return tibble with rolling_corr column
#' @export
rolling_correlation <- function(.data, x, y, window = 20) {
  x_name <- dplyr::enquo(x) |> rlang::as_name()
  y_name <- dplyr::enquo(y) |> rlang::as_name()

  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      rolling_corr = slider::slide2_dbl(
        .x = !!rlang::sym(x_name),
        .y = !!rlang::sym(y_name),
        .f = ~ cor(.x, .y, use = "complete.obs"),
        .before = window - 1,
        .complete = FALSE
      )
    ) |>
    dplyr::ungroup()

  return(result)
}

#' @title Calculate cumulative returns
#' @description Calculates cumulative returns from log returns.
#' @param .data tibble with code, date, return_log column
#' @return tibble with cum_return and cum_return_pct columns
#' @export
cumulative_return <- function(.data) {
  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      cum_return = cumsum(return_log),
      cum_return_pct = (exp(cum_return) - 1) * 100
    ) |>
    dplyr::ungroup()

  return(result)
}

#' @title Calculate drawdown series
#' @description Calculates drawdown from price or cumulative return.
#' @param .data tibble with code, date, close or cum_return column
#' @param col Price or cumulative return column (unquoted)
#' @return tibble with running_max and drawdown columns
#' @export
calculate_drawdown <- function(.data, col = close) {
  col_name <- dplyr::enquo(col) |> rlang::as_name()

  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      running_max = cummax(!!rlang::sym(col_name)),
      drawdown = (!!rlang::sym(col_name) - running_max) / running_max * 100
    ) |>
    dplyr::ungroup()

  return(result)
}

#' @title Rolling quantile
#' @description Calculates rolling quantile.
#' @param .data tibble
#' @param col Column (unquoted)
#' @param window Window size
#' @param prob Probability (0-1)
#' @return tibble with rolling_quantile column
#' @export
rolling_quantile <- function(.data, col, window = 20, prob = 0.5) {
  col_name <- dplyr::enquo(col) |> rlang::as_name()

  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      rolling_quantile = slider::slide_dbl(
        !!rlang::sym(col_name),
        ~ quantile(.x, probs = prob, na.rm = TRUE),
        .before = window - 1,
        .complete = FALSE
      )
    ) |>
    dplyr::ungroup()

  return(result)
}

#' @title Rolling skewness and kurtosis
#' @description Calculates rolling skewness and kurtosis.
#' @param .data tibble
#' @param window Window size
#' @return tibble with skewness and kurtosis columns
#' @export
rolling_moments <- function(.data, window = 20) {
  result <- .data |>
    dplyr::group_by(code) |>
    dplyr::arrange(date) |>
    dplyr::mutate(
      rolling_mean = slider::slide_dbl(
        return_log,
        ~ mean(.x, na.rm = TRUE),
        .before = window - 1,
        .complete = FALSE
      ),
      rolling_sd = slider::slide_dbl(
        return_log,
        ~ sd(.x, na.rm = TRUE),
        .before = window - 1,
        .complete = FALSE
      ),
      rolling_skew = slider::slide_dbl(
        return_log,
        ~ e1071::skewness(.x, na.rm = TRUE),
        .before = window - 1,
        .complete = FALSE
      ),
      rolling_kurtosis = slider::slide_dbl(
        return_log,
        ~ e1071::kurtosis(.x, na.rm = TRUE),
        .before = window - 1,
        .complete = FALSE
      )
    ) |>
    dplyr::ungroup() |>
    dplyr::select(-rolling_mean, -rolling_sd)

  return(result)
}
