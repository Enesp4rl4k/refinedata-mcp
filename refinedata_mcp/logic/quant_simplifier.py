import polars as pl

from refinedata_mcp.logic.io_utils import (
    ToolError,
    collect_streaming,
    load_frame,
    tool_result,
)


@tool_result
def simplify_quantitative_data(file_path: str) -> dict:
    """
    Simplifies quantitative data for LLMs to prevent hallucinations.
    Instead of raw numbers, returns percentiles, distribution shape, and a
    correlation matrix. Only numeric columns are scanned (streamed via Polars).
    """
    lf = load_frame(file_path, lazy=True)
    numeric_cols = [
        name for name, dtype in lf.collect_schema().items() if dtype.is_numeric()
    ]
    if not numeric_cols:
        raise ToolError("No numeric columns found for quantitative analysis.")

    # Materialize only the numeric columns (smaller), streamed in chunks.
    df = collect_streaming(lf.select(numeric_cols).drop_nulls())

    distributions = {}
    for col in numeric_cols:
        distributions[col] = {
            "p25": df[col].quantile(0.25),
            "p50_median": df[col].quantile(0.50),
            "p75": df[col].quantile(0.75),
            "skewness": df[col].skew(),
        }

    correlations: dict = {}
    if len(numeric_cols) > 1:
        for i, col1 in enumerate(numeric_cols):
            col_corrs: dict = {}
            for j, col2 in enumerate(numeric_cols):
                if i < j:  # upper triangle only, to save context window
                    corr = df.select(pl.corr(col1, col2)).item()
                    if corr is not None:
                        col_corrs[col2] = round(corr, 3)
            if col_corrs:  # skip columns with no computed correlations (avoids empty {})
                correlations[col1] = col_corrs

    return {
        "file": file_path,
        "distributions": distributions,
        "significant_correlations": correlations,
        "message": (
            "Quantitative data simplified. Provide these moments and correlations "
            "to the LLM instead of raw rows."
        ),
    }
