"""Synthetic data generator — schema-driven, no ML dependencies.

Supports type specs: int, float, str, bool, date, datetime.
Numeric types accept optional range: "int:0:100", "float:-1.0:1.0".
"""
import os
import random
import string
from datetime import date, datetime, timedelta

from refinedata_mcp.logic.io_utils import ToolError, tool_result, validate_output_path

# Epoch bounds for date/datetime generation
_DATE_EPOCH = date(2000, 1, 1)
_DATE_RANGE_DAYS = 365 * 25  # 25-year window
_DATETIME_EPOCH = datetime(2000, 1, 1)


def _random_str(rng: random.Random, length: int = 8) -> str:
    return "".join(rng.choices(string.ascii_lowercase, k=length))


def _parse_type_spec(spec: str) -> tuple[str, float | None, float | None]:
    """Parse "type" or "type:low:high" → (type, low, high)."""
    parts = spec.strip().split(":")
    base = parts[0].lower()
    low = float(parts[1]) if len(parts) > 1 else None
    high = float(parts[2]) if len(parts) > 2 else None
    return base, low, high


def _generate_column(
    base_type: str,
    low: float | None,
    high: float | None,
    n: int,
    rng: random.Random,
) -> list:
    if base_type in ("int", "integer"):
        lo = int(low) if low is not None else 0
        hi = int(high) if high is not None else 1_000
        return [rng.randint(lo, hi) for _ in range(n)]

    if base_type in ("float", "double", "decimal"):
        lo = low if low is not None else 0.0
        hi = high if high is not None else 1.0
        return [round(rng.uniform(lo, hi), 6) for _ in range(n)]

    if base_type in ("str", "string", "varchar", "text"):
        length = int(low) if low is not None else 8
        return [_random_str(rng, length) for _ in range(n)]

    if base_type in ("bool", "boolean"):
        return [rng.choice([True, False]) for _ in range(n)]

    if base_type == "date":
        return [
            (_DATE_EPOCH + timedelta(days=rng.randint(0, _DATE_RANGE_DAYS))).isoformat()
            for _ in range(n)
        ]

    if base_type in ("datetime", "timestamp"):
        return [
            (
                _DATETIME_EPOCH
                + timedelta(seconds=rng.randint(0, _DATE_RANGE_DAYS * 86400))
            ).isoformat()
            for _ in range(n)
        ]

    raise ToolError(
        f"Unknown column type '{base_type}'. Supported: int, float, str, bool, date, datetime."
    )


@tool_result
def generate_synthetic(
    schema: dict,
    n_rows: int = 1000,
    output_path: str = "synthetic.csv",
    seed: int | None = None,
) -> dict:
    """Generates a synthetic dataset from a schema definition.

    Schema format:
        {"column_name": "type"}           e.g. {"age": "int"}
        {"column_name": "type:low:high"}  e.g. {"age": "int:18:90"}

    Supported types: int, float, str, bool, date, datetime.
    For str, the optional range sets string length: "str:4:4" → 4-char strings.

    No ML or external dependencies — uses Python's random module only.
    """
    validate_output_path(output_path)

    if not isinstance(schema, dict) or not schema:
        raise ToolError("schema must be a non-empty dict of {column_name: type_spec}.")
    if n_rows < 1:
        raise ToolError("n_rows must be >= 1.")

    import polars as pl

    rng = random.Random(seed)
    data: dict[str, list] = {}

    for col_name, type_spec in schema.items():
        base_type, low, high = _parse_type_spec(str(type_spec))
        data[col_name] = _generate_column(base_type, low, high, n_rows, rng)

    df = pl.DataFrame(data)

    # Ensure output directory exists
    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    ext = os.path.splitext(output_path)[1].lower()
    if ext == ".csv":
        df.write_csv(output_path)
    else:
        df.write_parquet(output_path)

    return {
        "output_file": output_path,
        "rows_generated": n_rows,
        "columns": list(schema.keys()),
        "seed": seed,
    }
