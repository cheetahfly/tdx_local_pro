#' @title Save indicators to SQLite database
#' @description Writes calculated indicators back to the database.
#' @param con DBIConnection
#' @param .data tibble with code, date, indicator columns
#' @param indicator_name Name for the indicator
#' @param params List of indicator parameters
#' @return invisible number of rows written
#' @export
save_indicators_to_db <- function(con, .data, indicator_name, params = list()) {

  # Get all indicator columns (numeric columns that aren't standard OHLCV)
  standard_cols <- c("code", "date", "open", "high", "low", "close", "volume",
                     "amount", "prev_close", "period", "time", "return_log",
                     "return_simple", "cum_return", "cum_return_pct", "drawdown",
                     "running_max")

  indicator_cols <- setdiff(names(.data), standard_cols)

  # Get securities table for joining
  securities <- dplyr::tbl(con, "securities") |>
    dplyr::collect()

  # Process each indicator column
  for (col in indicator_cols) {
    indicators_long <- .data |>
      dplyr::select(code, date, value = dplyr::all_of(col)) |>
      dplyr::mutate(
        indicator_name = !!indicator_name,
        params = jsonlite::toJSON(c(params, list(column = col))),
        date = as.character(date)
      ) |>
      dplyr::inner_join(securities, by = "code") |>
      dplyr::select(security_id, date, indicator_name, value, params)

    # Write to database using DBI
    DBI::dbWriteTable(con, "r_indicators", indicators_long, append = TRUE)
  }

  invisible(nrow(.data))
}

#' @title Save analysis results to SQLite
#' @description Writes analysis results as JSON to the database.
#' @param con DBIConnection
#' @param .data tibble with results
#' @param analysis_type Type of analysis (e.g., "return_stats", "correlation")
#' @param start_date Start date of analysis
#' @param end_date End date of analysis
#' @param codes Codes included in analysis
#' @return invisible NULL
#' @export
save_analysis_results <- function(con, .data, analysis_type, start_date, end_date, codes = NULL) {

  # Serialize data as JSON
  result_json <- .data |>
    dplyr::mutate(dplyr::across(lubridate::is.Date, as.character)) |>
    jsonlite::toJSON(dataframe = "tidy", pretty = TRUE)

  # Get first security_id if codes provided
  security_id <- NULL
  if (!is.null(codes) && length(codes) > 0) {
    securities <- dplyr::tbl(con, "securities") |>
      dplyr::filter(code %in% !!codes[1]) |>
      dplyr::select(id) |>
      dplyr::collect()
    if (nrow(securities) > 0) {
      security_id <- securities$id[1]
    }
  }

  result_row <- tibble::tibble(
    security_id = security_id,
    analysis_type = analysis_type,
    start_date = as.character(start_date),
    end_date = as.character(end_date),
    result_json = result_json
  )

  DBI::dbWriteTable(con, "r_analysis_results", result_row, append = TRUE)

  invisible(NULL)
}

#' @title Export to JSON
#' @description Converts tibble to JSON string.
#' @param .data tibble to export
#' @param pretty Whether to pretty-print JSON
#' @return JSON string
#' @export
to_json <- function(.data, pretty = TRUE) {
  result <- .data |>
    dplyr::mutate(dplyr::across(lubridate::is.Date, as.character)) |>
    jsonlite::toJSON(dataframe = "tidy", pretty = pretty)

  return(result)
}

#' @title Export to Arrow format
#' @description Saves tibble as Arrow IPC format for efficient Python interop.
#' @param .data tibble to export
#' @param path File path for Arrow IPC format
#' @return invisible NULL
#' @export
to_arrow <- function(.data, path) {
  if (!requireNamespace("arrow", quietly = TRUE)) {
    stop("arrow package required: install with install.packages('arrow')")
  }

  arrow::write_feather(.data, path)
  invisible(NULL)
}

#' @title Import from Arrow format
#' @description Reads tibble from Arrow IPC format.
#' @param path File path
#' @return tibble
#' @export
from_arrow <- function(path) {
  if (!requireNamespace("arrow", quietly = TRUE)) {
    stop("arrow package required: install.packages('arrow')")
  }

  result <- arrow::read_feather(path) |>
    tibble::as_tibble()

  return(result)
}

#' @title Export to CSV
#' @description Saves tibble as CSV file.
#' @param .data tibble to export
#' @param path File path
#' @param ... Additional arguments to readr::write_csv
#' @return invisible NULL
#' @export
to_csv <- function(.data, path, ...) {
  readr::write_csv(.data, path, ...)
  invisible(NULL)
}
