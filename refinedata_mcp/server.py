from mcp.server.fastmcp import FastMCP
from refinedata_mcp.logic.bigdata_analyzer import analyze_big_data
from refinedata_mcp.logic.processor import process_and_filter_data
from refinedata_mcp.logic.anonymizer import anonymize_pii
from refinedata_mcp.logic.toxin_filter import filter_toxicity
from refinedata_mcp.logic.quant_simplifier import simplify_quantitative_data

mcp = FastMCP("RefineData MCP")

@mcp.tool()
def analyze_data(file_path: str) -> str:
    """Analyzes a large CSV/Parquet file using DuckDB and Polars to extract stats."""
    return analyze_big_data(file_path)

@mcp.tool()
def process_data(file_path: str, output_path: str, handle_missing: str = "drop") -> str:
    """Cleans structural issues and handles missing data (drop, ffill, mean)."""
    return process_and_filter_data(file_path, output_path, handle_missing)

@mcp.tool()
def anonymize_data(file_path: str, output_path: str, text_columns: list[str]) -> str:
    """Scans and masks PII in specified text columns using Presidio NLP."""
    return anonymize_pii(file_path, output_path, text_columns)

@mcp.tool()
def filter_toxic_data(file_path: str, output_path: str, text_column: str, threshold: float = 0.8) -> str:
    """Filters out toxic rows based on the text column."""
    return filter_toxicity(file_path, output_path, text_column, threshold)

@mcp.tool()
def simplify_quant_data(file_path: str) -> str:
    """Simplifies quantitative data (percentiles, skewness, correlation) to prevent LLM hallucinations."""
    return simplify_quantitative_data(file_path)

if __name__ == "__main__":
    mcp.run()
