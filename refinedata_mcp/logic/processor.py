import polars as pl

from refinedata_mcp.logic.io_utils import (
    ToolError,
    collect_streaming,
    count_rows,
    load_frame,
    tool_result,
    validate_output_path,
    write_frame,
)

_VALID_STRATEGIES = ("drop", "ffill", "mean")


@tool_result
def process_and_filter_data(
    file_path: str,
    output_path: str,
    handle_missing: str = "drop",
) -> dict:
    """
    Cleans structural issues in a dataset using Polars (lazy + streaming).
    Removes exact duplicates and handles missing values via the chosen strategy.
    """
    if handle_missing not in _VALID_STRATEGIES:
        raise ToolError(
            f"Unknown handle_missing '{handle_missing}'. Use one of {_VALID_STRATEGIES}."
        )
    validate_output_path(output_path)

    initial_rows = count_rows(file_path)
    lf = load_frame(file_path, lazy=True).unique()

    if handle_missing == "drop":
        lf = lf.drop_nulls()
    elif handle_missing == "ffill":
        lf = lf.fill_null(strategy="forward")
    elif handle_missing == "mean":
        numeric_cols = [
            name for name, dtype in lf.collect_schema().items() if dtype.is_numeric()
        ]
        if numeric_cols:
            lf = lf.with_columns(
                [pl.col(c).fill_null(pl.col(c).mean()) for c in numeric_cols]
            )

    result = collect_streaming(lf)
    write_frame(result, output_path)
    final_rows = result.height

    return {
        "initial_rows": initial_rows,
        "final_rows": final_rows,
        "removed_rows": initial_rows - final_rows,
        "output_file": output_path,
    }
