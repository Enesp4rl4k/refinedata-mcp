"""Format conversion tool — csv ↔ parquet ↔ jsonl using Polars lazy engine."""
import os

from refinedata_mcp.logic.io_utils import ToolError, ensure_input, tool_result

_SUPPORTED_INPUT = (".csv", ".parquet", ".jsonl")
_SUPPORTED_OUTPUT = (".csv", ".parquet", ".jsonl")
_VALID_COMPRESSIONS = ("none", "snappy", "zstd", "gzip", "lz4", "brotli")


@tool_result
def convert_data_format(
    input_path: str,
    output_path: str,
    compression: str = "none",
) -> dict:
    """Converts a dataset between file formats without loading it all into memory.

    Supported formats: .csv, .parquet, .jsonl (JSON Lines).
    Polars lazy scan + sink keeps memory usage bounded for large files.

    Args:
        input_path: Source file (.csv, .parquet, or .jsonl).
        output_path: Destination file (.csv, .parquet, or .jsonl).
        compression: Parquet compression codec — none | snappy | zstd | gzip |
            lz4 | brotli. Ignored for CSV and JSONL output.
    """
    import polars as pl

    ensure_input(input_path)

    in_ext = os.path.splitext(input_path)[1].lower()
    out_ext = os.path.splitext(output_path)[1].lower()

    if in_ext not in _SUPPORTED_INPUT:
        raise ToolError(
            f"Unsupported input format '{in_ext}'. Use one of {_SUPPORTED_INPUT}."
        )
    if out_ext not in _SUPPORTED_OUTPUT:
        raise ToolError(
            f"Unsupported output format '{out_ext}'. Use one of {_SUPPORTED_OUTPUT}."
        )
    if compression.lower() not in _VALID_COMPRESSIONS:
        raise ToolError(
            f"Unknown compression '{compression}'. Use one of {_VALID_COMPRESSIONS}."
        )
    if in_ext == out_ext:
        raise ToolError(
            f"Input and output formats are the same ('{in_ext}'). "
            "Nothing to convert."
        )

    # Ensure output directory exists
    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    # --- Read (lazy where possible) ----------------------------------------
    if in_ext == ".csv":
        lf = pl.scan_csv(input_path)
    elif in_ext == ".parquet":
        lf = pl.scan_parquet(input_path)
    else:  # .jsonl — Polars scan_ndjson
        lf = pl.scan_ndjson(input_path)

    # --- Write (sink for lazy; fallback to collect for jsonl output) --------
    codec = compression.lower() if compression.lower() != "none" else "uncompressed"

    if out_ext == ".parquet":
        lf.sink_parquet(output_path, compression=codec)
    elif out_ext == ".csv":
        lf.sink_csv(output_path)
    else:  # .jsonl — no lazy sink in Polars yet; collect first
        try:
            df = lf.collect(engine="streaming")
        except TypeError:
            df = lf.collect(streaming=True)
        df.write_ndjson(output_path)

    # Row count without reloading
    if out_ext == ".csv":
        row_count = int(pl.scan_csv(output_path).select(pl.len()).collect().item())
    elif out_ext == ".parquet":
        row_count = int(pl.scan_parquet(output_path).select(pl.len()).collect().item())
    else:
        row_count = int(pl.scan_ndjson(output_path).select(pl.len()).collect().item())

    return {
        "input_file": input_path,
        "output_file": output_path,
        "input_format": in_ext,
        "output_format": out_ext,
        "compression": compression,
        "rows_written": row_count,
    }
