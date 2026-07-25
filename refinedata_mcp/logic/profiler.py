"""Data profiling tool — per-column quality metrics using DuckDB out-of-core.

Streams the file without loading it into memory, making it safe for large datasets.
"""
import os

import duckdb

from refinedata_mcp.logic.io_utils import ToolError, ensure_input, tool_result

_NUMERIC_KEYWORDS = ("INT", "DOUBLE", "FLOAT", "DECIMAL", "NUMERIC", "REAL", "BIGINT",
                     "SMALLINT", "TINYINT", "UBIGINT", "UINTEGER", "HUGEINT")
_DATE_KEYWORDS = ("DATE", "TIMESTAMP", "TIME")
_FLOAT_KEYWORDS = ("DOUBLE", "FLOAT", "REAL")


def _table_ref(file_path: str, ext: str) -> str:
    safe = file_path.replace("'", "''")
    return f"read_csv_auto('{safe}')" if ext == ".csv" else f"read_parquet('{safe}')"


def _quoted(col: str) -> str:
    return '"' + col.replace('"', '""') + '"'


@tool_result
def profile_data(file_path: str) -> dict:
    """Generates a detailed per-column profile of a CSV or Parquet file.

    For each column reports:
    - null_count / null_pct
    - unique_count, is_likely_id (unique == total rows)
    - numeric columns: mean, std, min, max, p25, p50, p75
    - string columns: avg_length, max_length, sample_values (up to 5 unique)
    - date/timestamp columns: min_date, max_date

    DuckDB streams the file out-of-core — safe for datasets larger than RAM.
    """
    ensure_input(file_path)
    ext = os.path.splitext(file_path)[1].lower()
    if ext not in (".csv", ".parquet"):
        raise ToolError(f"Unsupported file type: '{ext}'. Use .csv or .parquet")

    ref = _table_ref(file_path, ext)
    con = duckdb.connect(database=":memory:")

    try:
        # --- row count & schema -------------------------------------------
        row_count = con.execute(f"SELECT COUNT(*) FROM {ref}").fetchone()[0]
        schema_rows = con.execute(f"DESCRIBE SELECT * FROM {ref}").fetchall()
        columns = [{"name": r[0], "type": r[1]} for r in schema_rows]

        profile: list[dict] = []

        for col_info in columns:
            col = col_info["name"]
            dtype = col_info["type"].upper()
            qcol = _quoted(col)
            col_profile: dict = {"column": col, "type": col_info["type"]}

            # --- null stats -----------------------------------------------
            null_count = con.execute(
                f"SELECT COUNT(*) FROM {ref} WHERE {qcol} IS NULL"
            ).fetchone()[0]
            col_profile["null_count"] = null_count
            col_profile["null_pct"] = (
                round(null_count / row_count * 100, 2) if row_count else 0.0
            )

            # --- unique count ---------------------------------------------
            unique_count = con.execute(
                f"SELECT COUNT(DISTINCT {qcol}) FROM {ref}"
            ).fetchone()[0]
            col_profile["unique_count"] = unique_count
            col_profile["is_likely_id"] = (unique_count == row_count and row_count > 0)

            # --- type-specific stats --------------------------------------
            is_numeric = any(kw in dtype for kw in _NUMERIC_KEYWORDS)
            is_float = any(kw in dtype for kw in _FLOAT_KEYWORDS)
            is_date = any(kw in dtype for kw in _DATE_KEYWORDS)

            if is_numeric:
                safe = (
                    f"CASE WHEN isnan({qcol}) THEN NULL ELSE {qcol} END"
                    if is_float else qcol
                )
                row = con.execute(
                    f"SELECT AVG({safe}), STDDEV({safe}), MIN({safe}), MAX({safe}), "
                    f"APPROX_QUANTILE({safe}, 0.25), APPROX_QUANTILE({safe}, 0.50), "
                    f"APPROX_QUANTILE({safe}, 0.75) FROM {ref}"
                ).fetchone()
                labels = ("mean", "std", "min", "max", "p25", "p50", "p75")
                col_profile.update({
                    k: (round(float(v), 6) if v is not None else None)
                    for k, v in zip(labels, row, strict=True)
                })

            elif is_date:
                row = con.execute(
                    f"SELECT MIN({qcol}), MAX({qcol}) FROM {ref}"
                ).fetchone()
                col_profile["min_date"] = str(row[0]) if row[0] is not None else None
                col_profile["max_date"] = str(row[1]) if row[1] is not None else None

            else:
                # string / other — length stats + sample values
                row = con.execute(
                    f"SELECT AVG(LENGTH(CAST({qcol} AS VARCHAR))), "
                    f"MAX(LENGTH(CAST({qcol} AS VARCHAR))) FROM {ref}"
                ).fetchone()
                col_profile["avg_length"] = round(float(row[0]), 2) if row[0] else None
                col_profile["max_length"] = int(row[1]) if row[1] else None

                samples = con.execute(
                    f"SELECT DISTINCT CAST({qcol} AS VARCHAR) FROM {ref} "
                    f"WHERE {qcol} IS NOT NULL LIMIT 5"
                ).fetchall()
                col_profile["sample_values"] = [r[0] for r in samples]

            profile.append(col_profile)

        return {
            "file": file_path,
            "row_count": row_count,
            "column_count": len(columns),
            "columns": profile,
        }

    finally:
        con.close()
