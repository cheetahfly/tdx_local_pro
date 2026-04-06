#' @title Create candlestick chart
#' @description Creates a candlestick (OHLC) chart using ggplot2.
#' @param .data tibble with date, open, high, low, close
#' @param code Optional code to filter
#' @param interactive Whether to create interactive plot (requires plotly)
#' @return ggplot object
#' @export
plot_candlestick <- function(.data, code = NULL, interactive = FALSE) {

  if (!is.null(code)) {
    .data <- .data |> dplyr::filter(code == !!code)
  }

  p <- .data |>
    ggplot2::ggplot(ggplot2::aes(x = date)) +
    ggplot2::geom_segment(
      ggplot2::aes(y = low, yend = high, color = "range"),
      linewidth = 0.5
    ) +
    ggplot2::geom_rect(
      ggplot2::aes(
        ymin = pmin(open, close),
        ymax = pmax(open, close),
        fill = dplyr::case_when(
          close > open ~ "up",
          TRUE ~ "down"
        )
      ),
      alpha = 0.8
    ) +
    ggplot2::scale_fill_manual(values = c(up = "#00aa00", down = "#ff0000")) +
    ggplot2::scale_color_manual(values = c(range = "#333333")) +
    ggplot2::theme_minimal() +
    ggplot2::labs(x = "Date", y = "Price", title = "Candlestick Chart") +
    ggplot2::theme(legend.position = "none")

  if (interactive && requireNamespace("plotly", quietly = TRUE)) {
    p <- plotly::ggplotly(p)
  }

  return(p)
}

#' @title Plot price with technical indicators
#' @description Creates a multi-panel price and indicator chart.
#' @param .data tibble with price and indicator columns
#' @param indicators Vector of indicator column names to plot
#' @param code Optional code to filter
#' @return ggplot or patchwork object
#' @export
plot_price_indicators <- function(.data,
                                   indicators = c("close", "sma20", "sma60", "ema12"),
                                   code = NULL) {

  if (!is.null(code)) {
    .data <- .data |> dplyr::filter(code == !!code)
  }

  # Price panel
  price_layers <- list(ggplot2::aes(x = date))

  if ("close" %in% names(.data)) {
    price_layers <- append(price_layers, list(
      ggplot2::geom_line(ggplot2::aes(y = close, color = "close"), linewidth = 1)
    ))
  }

  if ("sma20" %in% names(.data)) {
    price_layers <- append(price_layers, list(
      ggplot2::geom_line(ggplot2::aes(y = sma20, color = "sma20"), linewidth = 0.7, linetype = "dashed")
    ))
  }

  if ("sma60" %in% names(.data)) {
    price_layers <- append(price_layers, list(
      ggplot2::geom_line(ggplot2::aes(y = sma60, color = "sma60"), linewidth = 0.7, linetype = "dashed")
    ))
  }

  if ("ema12" %in% names(.data)) {
    price_layers <- append(price_layers, list(
      ggplot2::geom_line(ggplot2::aes(y = ema12, color = "ema12"), linewidth = 0.7)
    ))
  }

  price_plot <- do.call(ggplot2::ggplot, c(list(data = .data), price_layers)) +
    ggplot2::theme_minimal() +
    ggplot2::scale_color_brewer(palette = "Set1") +
    ggplot2::labs(title = "Price with Indicators", y = "Price", x = "") +
    ggplot2::theme(legend.position = "bottom")

  # MACD panel if present
  panels <- list(price_plot)

  if ("macd" %in% names(.data)) {
    macd_panel <- .data |>
      ggplot2::ggplot(ggplot2::aes(x = date)) +
      ggplot2::geom_line(ggplot2::aes(y = macd, color = "macd"), linewidth = 0.7) +
      ggplot2::geom_line(ggplot2::aes(y = signal, color = "signal"), linewidth = 0.7) +
      ggplot2::geom_bar(ggplot2::aes(y = histogram, fill = dplyr::if_else(histogram >= 0, "pos", "neg"))) +
      ggplot2::scale_fill_manual(values = c(pos = "#00aa00", neg = "#ff0000")) +
      ggplot2::scale_color_brewer(palette = "Set2") +
      ggplot2::theme_minimal() +
      ggplot2::labs(y = "MACD", x = "") +
      ggplot2::theme(legend.position = "none")

    panels <- append(panels, list(macd_panel))
  }

  # RSI panel if present
  if ("rsi" %in% names(.data)) {
    rsi_panel <- .data |>
      ggplot2::ggplot(ggplot2::aes(x = date)) +
      ggplot2::geom_line(ggplot2::aes(y = rsi), linewidth = 0.7, color = "purple") +
      ggplot2::geom_hline(yintercept = c(30, 70), linetype = "dashed", color = "gray") +
      ggplot2::theme_minimal() +
      ggplot2::labs(y = "RSI", x = "") +
      ggplot2::ylim(0, 100)

    panels <- append(panels, list(rsi_panel))
  }

  # Combine panels using patchwork
  if (length(panels) > 1 && requireNamespace("patchwork", quietly = TRUE)) {
    result <- panels[[1]]
    for (i in 2:length(panels)) {
      result <- result / panels[[i]]
    }
  } else {
    result <- panels[[1]]
  }

  return(result)
}

#' @title Plot returns distribution
#' @description Creates a histogram of returns.
#' @param .data tibble with return_log column
#' @param group_var Optional grouping variable
#' @return ggplot object
#' @export
plot_returns_dist <- function(.data, group_var = code) {
  p <- .data |>
    ggplot2::ggplot(ggplot2::aes(x = return_log, fill = !!group_var)) +
    ggplot2::geom_histogram(bins = 100, alpha = 0.6, position = "identity") +
    ggplot2::theme_minimal() +
    ggplot2::labs(x = "Log Return", y = "Frequency", title = "Returns Distribution")

  return(p)
}

#' @title Plot correlation heatmap
#' @description Creates a correlation heatmap for multiple securities.
#' @param returns_df tibble with code, date, return_log columns (from pivot wider)
#' @return ggplot object
#' @export
plot_correlation_heatmap <- function(returns_df) {
  # Pivot to wide and compute correlation matrix
  returns_wide <- returns_df |>
    tidyr::pivot_wider(names_from = code, values_from = return_log) |>
    dplyr::select(-date)

  corr_matrix <- cor(returns_wide, use = "complete.obs")

  # Convert to tidy format for ggplot
  corr_tidy <- corr_matrix |>
    as.data.frame() |>
    tibble::rownames_to_column("var1") |>
    tidyr::pivot_longer(-var1, names_to = "var2", values_to = "correlation")

  p <- ggplot2::ggplot(corr_tidy, ggplot2::aes(x = var1, y = var2, fill = correlation)) +
    ggplot2::geom_tile() +
    ggplot2::scale_fill_gradient2(low = "#ff0000", mid = "#ffffff", high = "#00aa00") +
    ggplot2::theme_minimal() +
    ggplot2::theme(axis.text.x = ggplot2::element_text(angle = 45, hjust = 1)) +
    ggplot2::labs(title = "Correlation Heatmap", x = "", y = "")

  return(p)
}

#' @title Plot drawdown chart
#' @description Creates a drawdown chart.
#' @param .data tibble with code, date, drawdown column
#' @param code Optional code to filter
#' @return ggplot object
#' @export
plot_drawdown <- function(.data, code = NULL) {

  if (!is.null(code)) {
    .data <- .data |> dplyr::filter(code == !!code)
  }

  p <- .data |>
    ggplot2::ggplot(ggplot2::aes(x = date, y = drawdown)) +
    ggplot2::geom_area(fill = "#ff6666", alpha = 0.6) +
    ggplot2::geom_line(color = "#ff0000", linewidth = 0.5) +
    ggplot2::theme_minimal() +
    ggplot2::labs(title = "Drawdown", x = "Date", y = "Drawdown (%)")

  return(p)
}
