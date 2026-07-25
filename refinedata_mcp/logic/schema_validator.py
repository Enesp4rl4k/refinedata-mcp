"""Schema validation tool — checks a file's columns against an expected schema.

Uses DuckDB DESCRIBE so it's out-of-core and works on both CSV and Parquet.
"""
import os

import duckdb

from refinedata_mcp.logic.io_utils import ToolError, ensure_input, tool_result

# Mapping of user-friendly type aliases to DuckDB type keyword fragments.
# Keys are lower-cased before lookup.
_TYPE_ALIASES: dict[str, tuple[str, ...]] = {
    "int":       ("INT", "BIGINT", "SMALLINT", "TINYINT", "UBIGINT", "UINTEGER",
                  "HUGEINT", "INTEGER"),
    "integer":   ("INT", "BIGINT", "SMALLINT", "TINYINT", "UBIGINT", "UINTEGER",
                  "HUGEINT", "INTEGER"),
    "float":     ("FLOAT", "DOUBLE", "REAL", "DECIMAL", "NUMERIC"),
    "double":    ("DOUBLE", "FLOAT", "REAL"),
    "decimal":   ("DECIMAL", "NUMERIC"),
    "str":       ("VARCHAR", "TEXT", "CHAR", "STRING"),
    "string":    ("VARCHAR", "TEXT", "CHAR", "STRING"),
    "varchar":   ("VARCHAR", "TEXT", "CHAR", "STRING"),
    "bool":      ("BOOLEAN", "BOOL"),
    "boolean":   ("BOOLEAN", "BOOL"),
    "date":      ("DATE",),
    "datetime":  ("TIMESTAMP",),
    "timestamp": ("TIMESTAMP",),
    "time":      ("TIME",),
    "blob":      ("BLOB", "BYTEA"),
    "json":      ("JSON",),
}


def _type_matches(actual_type: str, expected_alias: str) -> bool:
    """Return True if actual_type (from DuckDB DESCRIBE) matches expected_alias."""
    upper_actual = actual_type.upper()
    keywords = _TYPE_ALIASES.get(expected_alias.lower())
    if keywords is None:
        # Fall back to direct case-insensitive substring match for raw DuckDB types
        return expected_alias.upper() in upper_actual
    return any(kw in upper_actual for kw in keywords)


@tool_result
def validate_data_schema(
    file_path: str,
    expected_schema: dict,
    strict: bool = False,
) -> dict:
    """Validates a file's columns against an expected schema mapping.

    Args:
        file_path: Path to a .csv or .parquet file.
        expected_schema: Dict of {column_name: type_string} pairs.
            Supported type aliases: int, float, str, bool, date, datetime,
            timestamp, decimal, varchar, blob, json — or raw DuckDB type strings.
        strict: If True, columns present in the file but absent from
            expected_schema are also reported as unexpected.

    Returns a dict with:
        - valid: bool — True if no issues found
        - missing_columns: columns in expected_schema but not in the file
        - type_mismatches: columns where the actual type doesn't match
        - unexpected_columns: (strict mode only) extra columns in the file
    """
    ensure_input(file_path)
    ext = os.path.splitext(file_path)[1].lower()
    if ext not in (".csv", ".parquet"):
        raise ToolError(f"Unsupported file type: '{ext}'. Use .csv or .parquet")
    if not isinstance(expected_schema, dict) or not expected_schema:
        raise ToolError("expected_schema must be a non-empty dict of {column: type}.")

    safe = file_path.replace("'", "''")
    ref = f"read_csv_auto('{safe}')" if ext == ".csv" else f"read_parquet('{safe}')"

    con = duckdb.connect(database=":memory:")
    try:
        schema_rows = con.execute(f"DESCRIBE SELECT * FROM {ref}").fetchall()
    finally:
        con.close()

    actual: dict[str, str] = {row[0]: row[1] for row in schema_rows}

    missing_columns: list[str] = []
    type_mismatches: list[dict] = []
    unexpected_columns: list[str] = []

    # Check expected columns are present and have the right type
    for col, expected_type in expected_schema.items():
        if col not in actual:
            missing_columns.append(col)
        elif not _type_matches(actual[col], expected_type):
            type_mismatches.append({
                "column": col,
                "expected": expected_type,
                "actual": actual[col],
            })

    # Strict mode: flag columns in the file that aren't in expected_schema
    if strict:
        unexpected_columns = [c for c in actual if c not in expected_schema]

    valid = not missing_columns and not type_mismatches and not unexpected_columns

    result: dict = {
        "file": file_path,
        "valid": valid,
        "checked_columns": len(expected_schema),
        "missing_columns": missing_columns,
        "type_mismatches": type_mismatches,
    }
    if strict:
        result["unexpected_columns"] = unexpected_columns

    if valid:
        result["message"] = "Schema validation passed."
    else:
        issues = []
        if missing_columns:
            issues.append(f"{len(missing_columns)} missing column(s)")
        if type_mismatches:
            issues.append(f"{len(type_mismatches)} type mismatch(es)")
        if unexpected_columns:
            issues.append(f"{len(unexpected_columns)} unexpected column(s)")
        result["message"] = "Schema validation failed: " + ", ".join(issues) + "."

    return result
