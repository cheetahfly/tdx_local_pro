#' @title Connect to tdx_local_pro SQLite database
#' @description Creates a connection to the tdx_local_pro SQLite database.
#' @param db_path Path to SQLite database file. Defaults to "tdx_local_pro.db"
#' @return DBIConnection object
#' @export
#' @examples
#' con <- connect_tdx("tdx_local_pro.db")
#' disconnect_tdx(con)
connect_tdx <- function(db_path = "tdx_local_pro.db") {
  con <- DBI::dbConnect(RSQLite::SQLite(), db_path)
  return(con)
}

#' @title Disconnect from tdx_local_pro database
#' @description Closes the database connection.
#' @param con DBIConnection from connect_tdx
#' @return invisible(NULL)
#' @export
disconnect_tdx <- function(con) {
  DBI::dbDisconnect(con)
  invisible(NULL)
}

#' @title Create a dplyr src_sqlite source
#' @description Creates a dbplyr source from an existing DBIConnection.
#' This enables lazy SQL operations through dplyr.
#' @param con DBIConnection
#' @param auto_connect Whether to auto-connect (default TRUE)
#' @return dbplyr source object
#' @export
src_tdx <- function(con, auto_connect = TRUE) {
  dplyr::src_sqlite(con, auto_connect = auto_connect)
}

#' @title Verify tidy data principles
#' @description Checks if a tibble follows tidy data principles.
#' @param .data A data frame or tibble
#' @param .description Description for reporting
#' @return tibble with verification results
#' @export
verify_tidy_data <- function(.data, .description = "data") {
  stopifnot(is.data.frame(.data))

  n_unique_per_col <- vapply(.data, function(x) length(unique(x)), integer(1))
  n_unique_same_as_rows <- sum(n_unique_per_col == nrow(.data))
  list_cols <- sum(vapply(.data, is.list, logical(1)))

  tibble::tibble(
    description = .description,
    n_rows = nrow(.data),
    n_cols = ncol(.data),
    n_flat_cols = n_unique_same_as_rows,
    n_list_cols = list_cols,
    is_tidy = (n_unique_same_as_rows == ncol(.data)) && (list_cols == 0)
  )
}
