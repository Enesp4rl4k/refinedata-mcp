import os

import duckdb

from refinedata_mcp.logic.io_utils import ToolError, ensure_input, tool_result

_NUMERIC_KEYWORDS = ("INT", "DOUBLE", "FLOAT", "DECIMAL", "NUMERIC", "REAL")
# Only these floating types can hold NaN, which DuckDB's STDDEV rejects with an
# "out of range" error (NaN also poisons AVG/MIN/MAX). isnan() only accepts them.
_FLOAT_KEYWORDS = ("DOUBLE", "FLOAT", "REAL")


@tool_result
def analyze_big_data(file_path: str) -> dict:
    """
    Analyzes a large CSV or Parquet file using DuckDB for memory efficiency.
    Extracts row counts, column types, and basic statistics for numeric columns.
    DuckDB streams the file out-of-core, so it scales beyond available RAM.
    """
    ensure_input(file_path)
    file_ext = os.path.splitext(file_path)[1].lower()
    if file_ext not in (".csv", ".parquet"):
        raise ToolError(f"Unsupported file type: {file_ext}. Use .csv or .parquet")

    # Escape single quotes so the path can't break the SQL string literal.
    safe_path = file_path.replace("'", "''")
    table_ref = (
        f"read_csv_auto('{safe_path}')"
        if file_ext == ".csv"
        else f"read_parquet('{safe_path}')"
    )

    con = duckdb.connect(database=":memory:")
    try:
        count_res = con.execute(f"SELECT COUNT(*) FROM {table_ref}").fetchone()
        row_count = count_res[0] if count_res else 0

        schema_res = con.execute(f"DESCRIBE SELECT * FROM {table_ref}").fetchall()
        columns = [{"name": row[0], "type": row[1]} for row in schema_res]

        numeric_cols = [
            col["name"] for col in columns
            if any(kw in col["type"].upper() for kw in _NUMERIC_KEYWORDS)
        ]
        float_cols = {
            col["name"] for col in columns
            if any(kw in col["type"].upper() for kw in _FLOAT_KEYWORDS)
        }

        stats = {}
        if numeric_cols:
            select_clauses = []
            for col in numeric_cols:
                qcol = '"' + col.replace('"', '""') + '"'
                # For floats, replace NaN with NULL so aggregates ignore it.
                safe = (
                    f"CASE WHEN isnan({qcol}) THEN NULL ELSE {qcol} END"
                    if col in float_cols
                    else qcol
                )
                select_clauses.append(f"AVG({safe})")
                select_clauses.append(f"MIN({safe})")
                select_clauses.append(f"MAX({safe})")
                select_clauses.append(f"STDDEV({safe})")

            stats_query = f"SELECT {', '.join(select_clauses)} FROM {table_ref}"
            stats_res = con.execute(stats_query).fetchone()

            idx = 0
            for col in numeric_cols:
                stats[col] = {
                    "mean": float(stats_res[idx]) if stats_res[idx] is not None else None,
                    "min": float(stats_res[idx + 1]) if stats_res[idx + 1] is not None else None,
                    "max": float(stats_res[idx + 2]) if stats_res[idx + 2] is not None else None,
                    "stddev": float(stats_res[idx + 3]) if stats_res[idx + 3] is not None else None,
                }
                idx += 4

        return {
            "file": file_path,
            "row_count": row_count,
            "column_count": len(columns),
            "schema": columns,
            "numeric_statistics": stats,
        }
    finally:
        con.close()
