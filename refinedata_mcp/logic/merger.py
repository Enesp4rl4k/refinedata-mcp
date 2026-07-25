"""Dataset merge/join tool — DuckDB out-of-core join between two files."""
import os

import duckdb

from refinedata_mcp.logic.io_utils import ToolError, ensure_input, tool_result, validate_output_path

_VALID_JOIN_TYPES = ("inner", "left", "right", "outer", "full", "cross")


def _table_ref(file_path: str, ext: str, alias: str) -> str:
    safe = file_path.replace("'", "''")
    ref = f"read_csv_auto('{safe}')" if ext == ".csv" else f"read_parquet('{safe}')"
    return f"{ref} AS {alias}"


@tool_result
def merge_data(
    left_path: str,
    right_path: str,
    output_path: str,
    on: str | list,
    how: str = "inner",
) -> dict:
    """Joins two datasets on one or more key columns using DuckDB out-of-core.

    The result is streamed directly to the output file without loading both
    datasets into memory simultaneously.

    Args:
        left_path: Path to the left dataset (.csv or .parquet).
        right_path: Path to the right dataset (.csv or .parquet).
        output_path: Output file path (.csv or .parquet).
        on: Column name (str) or list of column names to join on.
            All join-key columns must exist in both datasets.
        how: Join type — "inner", "left", "right", "outer" (= full outer), "cross".
    """
    ensure_input(left_path)
    ensure_input(right_path)
    validate_output_path(output_path)

    how_lower = how.lower()
    if how_lower not in _VALID_JOIN_TYPES:
        raise ToolError(f"Unknown join type '{how}'. Use one of {_VALID_JOIN_TYPES}.")

    left_ext = os.path.splitext(left_path)[1].lower()
    right_ext = os.path.splitext(right_path)[1].lower()
    out_ext = os.path.splitext(output_path)[1].lower()

    for path, ext in [(left_path, left_ext), (right_path, right_ext)]:
        if ext not in (".csv", ".parquet"):
            raise ToolError(f"Unsupported file type '{ext}' for '{path}'. Use .csv or .parquet")

    # Normalise join keys
    if isinstance(on, str):
        join_keys: list[str] = [on]
    else:
        join_keys = list(on)
    if not join_keys:
        raise ToolError("'on' must specify at least one join key column.")

    safe_left = left_path.replace("'", "''")
    safe_right = right_path.replace("'", "''")
    safe_out = output_path.replace("'", "''")

    left_ref = (
        f"read_csv_auto('{safe_left}')"
        if left_ext == ".csv"
        else f"read_parquet('{safe_left}')"
    )
    right_ref = (
        f"read_csv_auto('{safe_right}')"
        if right_ext == ".csv"
        else f"read_parquet('{safe_right}')"
    )

    # Verify join keys exist in both datasets
    con = duckdb.connect(database=":memory:")
    try:
        left_cols = [r[0] for r in con.execute(
            f"DESCRIBE SELECT * FROM {left_ref}"
        ).fetchall()]
        right_cols = [r[0] for r in con.execute(
            f"DESCRIBE SELECT * FROM {right_ref}"
        ).fetchall()]

        missing_left = [k for k in join_keys if k not in left_cols]
        missing_right = [k for k in join_keys if k not in right_cols]
        if missing_left:
            raise ToolError(f"Join key(s) not found in left dataset: {missing_left}")
        if missing_right:
            raise ToolError(f"Join key(s) not found in right dataset: {missing_right}")

        # Build USING clause
        using_clause = ", ".join(
            '"' + k.replace('"', '""') + '"' for k in join_keys
        )

        # "outer" is an alias for "full outer" in DuckDB
        sql_join_type = "FULL OUTER" if how_lower == "outer" else how_lower.upper()

        join_query = (
            f"SELECT * FROM {left_ref} l "
            f"{sql_join_type} JOIN {right_ref} r USING ({using_clause})"
        )

        if out_ext == ".csv":
            copy_sql = f"COPY ({join_query}) TO '{safe_out}' (HEADER, DELIMITER ',')"
        else:
            copy_sql = f"COPY ({join_query}) TO '{safe_out}' (FORMAT PARQUET)"

        con.execute(copy_sql)

        row_count = con.execute(f"SELECT COUNT(*) FROM '{safe_out}'").fetchone()[0]

        return {
            "left_file": left_path,
            "right_file": right_path,
            "output_file": output_path,
            "join_type": how,
            "join_keys": join_keys,
            "rows_written": row_count,
        }

    finally:
        con.close()
