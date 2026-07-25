"""Smart dataset sampling — head, tail, random, stratified.

Uses DuckDB (head/tail/random) or Polars lazy (stratified) so large files
are never fully loaded into memory.
"""
import json
import os

import duckdb

from refinedata_mcp.logic.io_utils import ToolError, ensure_input, tool_result

_VALID_STRATEGIES = ("head", "tail", "random", "stratified")


def _table_ref(file_path: str, ext: str) -> str:
    safe = file_path.replace("'", "''")
    return f"read_csv_auto('{safe}')" if ext == ".csv" else f"read_parquet('{safe}')"


@tool_result
def sample_data(
    file_path: str,
    n: int = 10,
    strategy: str = "head",
    stratify_column: str | None = None,
) -> dict:
    """Returns a JSON preview of N rows from a dataset without loading the whole file.

    Strategies:
    - "head": first N rows (DuckDB LIMIT)
    - "tail": last N rows (DuckDB ORDER BY rowid DESC LIMIT)
    - "random": random N rows (DuckDB TABLESAMPLE or ORDER BY random())
    - "stratified": equal N rows per unique value in stratify_column

    Args:
        file_path: Path to a .csv or .parquet file.
        n: Number of rows to return per stratum (or total for non-stratified).
        strategy: Sampling strategy — head | tail | random | stratified.
        stratify_column: Required when strategy="stratified".
    """
    if strategy not in _VALID_STRATEGIES:
        raise ToolError(
            f"Unknown strategy '{strategy}'. Use one of {_VALID_STRATEGIES}."
        )
    if strategy == "stratified" and not stratify_column:
        raise ToolError("stratify_column is required when strategy='stratified'.")
    if n < 1:
        raise ToolError("n must be >= 1.")

    ensure_input(file_path)
    ext = os.path.splitext(file_path)[1].lower()
    if ext not in (".csv", ".parquet"):
        raise ToolError(f"Unsupported file type: '{ext}'. Use .csv or .parquet")

    ref = _table_ref(file_path, ext)
    con = duckdb.connect(database=":memory:")

    try:
        if strategy == "head":
            rows = con.execute(f"SELECT * FROM {ref} LIMIT {n}").fetchall()
            cols = [d[0] for d in con.description]

        elif strategy == "tail":
            # DuckDB doesn't expose rowid for CSV/Parquet; use a subquery with ROW_NUMBER
            rows = con.execute(
                f"SELECT * FROM (SELECT *, ROW_NUMBER() OVER () AS _rn FROM {ref}) t "
                f"ORDER BY _rn DESC LIMIT {n}"
            ).fetchall()
            # Strip the internal _rn column
            desc = [d[0] for d in con.description]
            rn_idx = desc.index("_rn")
            cols = [c for c in desc if c != "_rn"]
            rows = [tuple(v for i, v in enumerate(r) if i != rn_idx) for r in rows]

        elif strategy == "random":
            total = con.execute(f"SELECT COUNT(*) FROM {ref}").fetchone()[0]
            # TABLESAMPLE is fast for Parquet; fall back to ORDER BY random() for CSV
            if ext == ".parquet":
                pct = min(100.0, n / max(total, 1) * 100 * 2)  # oversample then limit
                rows = con.execute(
                    f"SELECT * FROM {ref} TABLESAMPLE BERNOULLI({pct:.4f} PERCENT) LIMIT {n}"
                ).fetchall()
            else:
                rows = con.execute(
                    f"SELECT * FROM {ref} ORDER BY random() LIMIT {n}"
                ).fetchall()
            cols = [d[0] for d in con.description]

        else:  # stratified
            qcol = '"' + stratify_column.replace('"', '""') + '"'
            # Verify column exists
            schema = con.execute(f"DESCRIBE SELECT * FROM {ref}").fetchall()
            col_names = [r[0] for r in schema]
            if stratify_column not in col_names:
                raise ToolError(
                    f"Column '{stratify_column}' not found. "
                    f"Available columns: {col_names}"
                )
            # Use ROW_NUMBER() partitioned by the stratum column
            rows = con.execute(
                f"SELECT * EXCLUDE (_rn) FROM ("
                f"  SELECT *, ROW_NUMBER() OVER (PARTITION BY {qcol} ORDER BY random()) AS _rn "
                f"  FROM {ref}"
                f") WHERE _rn <= {n}"
            ).fetchall()
            cols = [d[0] for d in con.description]

        records = [dict(zip(cols, row, strict=True)) for row in rows]
        # Convert non-serialisable types (dates, Decimals, etc.) to strings
        safe_records = json.loads(json.dumps(records, default=str))

        return {
            "file": file_path,
            "strategy": strategy,
            "rows_returned": len(safe_records),
            "columns": cols,
            "data": safe_records,
        }

    finally:
        con.close()
