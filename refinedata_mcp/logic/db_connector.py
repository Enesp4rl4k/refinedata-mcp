import threading

import duckdb

from refinedata_mcp import config
from refinedata_mcp.logic.io_utils import enforce_sandbox, tool_result, validate_output_path


@tool_result
def query_database(
    connection_string: str,
    query: str,
    output_path: str = "db_output.parquet",
) -> dict:
    """
    Connects to a PostgreSQL or SQLite database using DuckDB and streams the
    query result directly to a Parquet/CSV file out-of-core. External databases
    are attached read-only by default (REFINEDATA_DB_READ_ONLY).
    """
    validate_output_path(output_path)

    con = duckdb.connect(database=":memory:")
    timer = None
    try:
        read_only = ", READ_ONLY" if config.DB_READ_ONLY else ""
        lowered = connection_string.lower()
        if "postgres" in lowered or "postgresql" in lowered:
            con.execute("INSTALL postgres; LOAD postgres;")
            con.execute(
                f"ATTACH '{connection_string}' AS external_db (TYPE POSTGRES{read_only});"
            )
        elif connection_string.endswith((".db", ".sqlite")):
            enforce_sandbox(connection_string)
            con.execute("INSTALL sqlite; LOAD sqlite;")
            con.execute(
                f"ATTACH '{connection_string}' AS external_db (TYPE SQLITE{read_only});"
            )

        if output_path.endswith(".csv"):
            copy_query = f"COPY ({query}) TO '{output_path}' (HEADER, DELIMITER ',');"
        else:
            copy_query = f"COPY ({query}) TO '{output_path}' (FORMAT PARQUET);"

        # Best-effort query timeout: interrupt the connection if it runs too long.
        if config.DB_QUERY_TIMEOUT:
            timer = threading.Timer(config.DB_QUERY_TIMEOUT, con.interrupt)
            timer.start()

        con.execute(copy_query)

        if timer:
            timer.cancel()
            timer = None

        row_count = con.execute(f"SELECT COUNT(*) FROM '{output_path}'").fetchone()[0]

        return {
            "message": "Query executed and data extracted out-of-core.",
            "rows_extracted": row_count,
            "output_file": output_path,
        }
    finally:
        if timer:
            timer.cancel()
        con.close()
