"""Outlier detection — IQR and z-score methods using DuckDB out-of-core."""
import os

import duckdb

from refinedata_mcp.logic.io_utils import ToolError, ensure_input, tool_result, validate_output_path

_VALID_METHODS = ("iqr", "zscore")


def _table_ref(file_path: str, ext: str) -> str:
    safe = file_path.replace("'", "''")
    return f"read_csv_auto('{safe}')" if ext == ".csv" else f"read_parquet('{safe}')"


def _quoted(col: str) -> str:
    return '"' + col.replace('"', '""') + '"'


@tool_result
def detect_data_outliers(
    file_path: str,
    output_path: str,
    columns: list | None = None,
    method: str = "iqr",
    threshold: float = 1.5,
) -> dict:
    """Detects outlier rows in numeric columns and writes them to a separate file.

    Methods:
    - "iqr": flags rows where value < Q1 - threshold*IQR or > Q3 + threshold*IQR.
      Default threshold=1.5 (standard Tukey fences).
    - "zscore": flags rows where |z-score| > threshold.
      Recommended threshold=3.0 for z-score.

    All outlier conditions are OR-ed: a row is flagged if ANY of the checked
    columns is an outlier. Both the outlier rows and a per-column summary are
    returned.

    Args:
        file_path: Path to a .csv or .parquet file.
        output_path: Path to write the outlier rows (.csv or .parquet).
        columns: Numeric columns to check (None = all numeric columns).
        method: Detection method — "iqr" or "zscore".
        threshold: IQR multiplier (default 1.5) or z-score cutoff (e.g. 3.0).
    """
    ensure_input(file_path)
    validate_output_path(output_path)

    if method not in _VALID_METHODS:
        raise ToolError(f"Unknown method '{method}'. Use one of {_VALID_METHODS}.")
    if threshold <= 0:
        raise ToolError("threshold must be > 0.")

    ext = os.path.splitext(file_path)[1].lower()
    if ext not in (".csv", ".parquet"):
        raise ToolError(f"Unsupported file type: '{ext}'. Use .csv or .parquet")

    ref = _table_ref(file_path, ext)
    con = duckdb.connect(database=":memory:")

    try:
        # Discover numeric columns
        schema_rows = con.execute(f"DESCRIBE SELECT * FROM {ref}").fetchall()
        _NUMERIC_KW = ("INT", "DOUBLE", "FLOAT", "DECIMAL", "NUMERIC", "REAL",
                       "BIGINT", "SMALLINT", "TINYINT", "UBIGINT", "UINTEGER", "HUGEINT")
        all_numeric = [
            r[0] for r in schema_rows
            if any(kw in r[1].upper() for kw in _NUMERIC_KW)
        ]

        if not all_numeric:
            raise ToolError("No numeric columns found in the file.")

        # Resolve requested columns
        check_cols = columns if columns else all_numeric
        invalid = [c for c in check_cols if c not in [r[0] for r in schema_rows]]
        if invalid:
            raise ToolError(f"Columns not found: {invalid}")
        not_numeric = [c for c in check_cols if c not in all_numeric]
        if not_numeric:
            raise ToolError(f"Non-numeric columns cannot be checked for outliers: {not_numeric}")

        total_rows = con.execute(f"SELECT COUNT(*) FROM {ref}").fetchone()[0]

        # Build per-column outlier flag expressions
        flag_exprs: list[str] = []
        column_summary: list[dict] = []

        for col in check_cols:
            qcol = _quoted(col)

            if method == "iqr":
                stats = con.execute(
                    f"SELECT APPROX_QUANTILE({qcol}, 0.25), APPROX_QUANTILE({qcol}, 0.75) "
                    f"FROM {ref}"
                ).fetchone()
                q1, q3 = stats
                if q1 is None or q3 is None:
                    continue
                iqr = q3 - q1
                lower = q1 - threshold * iqr
                upper = q3 + threshold * iqr
                flag_exprs.append(f"({qcol} < {lower} OR {qcol} > {upper})")
                column_summary.append({
                    "column": col,
                    "method": "iqr",
                    "q1": round(float(q1), 6),
                    "q3": round(float(q3), 6),
                    "iqr": round(float(iqr), 6),
                    "lower_fence": round(float(lower), 6),
                    "upper_fence": round(float(upper), 6),
                })

            else:  # zscore
                # Replace NaN with NULL for float columns so STDDEV doesn't raise
                _FLOAT_KW = ("FLOAT", "DOUBLE", "REAL")
                col_type = next(
                    (r[1] for r in schema_rows if r[0] == col), ""
                ).upper()
                is_float_col = any(kw in col_type for kw in _FLOAT_KW)
                safe_col = (
                    f"CASE WHEN isnan({qcol}) THEN NULL ELSE {qcol} END"
                    if is_float_col else qcol
                )
                stats = con.execute(
                    f"SELECT AVG({safe_col}), STDDEV({safe_col}) FROM {ref}"
                ).fetchone()
                mean, std = stats
                if mean is None or std is None or float(std) == 0:
                    continue
                flag_exprs.append(
                    f"(ABS(({safe_col} - {mean}) / NULLIF({std}, 0)) > {threshold})"
                )
                column_summary.append({
                    "column": col,
                    "method": "zscore",
                    "mean": round(float(mean), 6),
                    "std": round(float(std), 6),
                    "threshold": threshold,
                })

        if not flag_exprs:
            return {
                "file": file_path,
                "method": method,
                "outlier_rows": 0,
                "total_rows": total_rows,
                "message": "No outlier flag expressions could be built (all-null columns?).",
                "column_summary": column_summary,
                "output_file": output_path,
            }

        where_clause = " OR ".join(flag_exprs)
        out_ext = os.path.splitext(output_path)[1].lower()
        safe_out = output_path.replace("'", "''")

        if out_ext == ".csv":
            copy_sql = (
                f"COPY (SELECT * FROM {ref} WHERE {where_clause}) "
                f"TO '{safe_out}' (HEADER, DELIMITER ',')"
            )
        else:
            copy_sql = (
                f"COPY (SELECT * FROM {ref} WHERE {where_clause}) "
                f"TO '{safe_out}' (FORMAT PARQUET)"
            )

        con.execute(copy_sql)
        outlier_count = con.execute(
            f"SELECT COUNT(*) FROM '{safe_out}'"
        ).fetchone()[0]

        return {
            "file": file_path,
            "method": method,
            "threshold": threshold,
            "total_rows": total_rows,
            "outlier_rows": outlier_count,
            "outlier_pct": round(outlier_count / max(total_rows, 1) * 100, 2),
            "column_summary": column_summary,
            "output_file": output_path,
        }

    finally:
        con.close()
