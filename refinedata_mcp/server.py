"""RefineData MCP server — tool registration with per-tool allow-list support.

Set REFINEDATA_ENABLED_TOOLS=analyze_data,query_db (comma-separated) to expose
only a subset of tools. Defaults to "all" (every tool enabled).
"""
from mcp.server.fastmcp import FastMCP, Image

from refinedata_mcp import config
from refinedata_mcp.logging_utils import get_logger
from refinedata_mcp.logic.anonymizer import anonymize_pii
from refinedata_mcp.logic.bigdata_analyzer import analyze_big_data
from refinedata_mcp.logic.converter import convert_data_format
from refinedata_mcp.logic.db_connector import query_database
from refinedata_mcp.logic.merger import merge_data
from refinedata_mcp.logic.outlier_detector import detect_data_outliers
from refinedata_mcp.logic.processor import process_and_filter_data
from refinedata_mcp.logic.profiler import profile_data as _profile_data
from refinedata_mcp.logic.quant_simplifier import simplify_quantitative_data
from refinedata_mcp.logic.sampler import sample_data as _sample_data
from refinedata_mcp.logic.schema_validator import validate_data_schema
from refinedata_mcp.logic.session import (
    list_loaded_datasets,
    load_dataset as _load_dataset,
    release_dataset as _release_dataset,
)
from refinedata_mcp.logic.synthetic_generator import generate_synthetic
from refinedata_mcp.logic.toxin_filter import filter_toxicity
from refinedata_mcp.logic.visualizer import visualize_data

logger = get_logger(__name__)
mcp = FastMCP("RefineData MCP")


def _enabled(name: str) -> bool:
    """Return True if this tool should be registered."""
    if config.ENABLED_TOOLS is None:
        return True
    return name in config.ENABLED_TOOLS


# ---------------------------------------------------------------------------
# Core analysis & query tools
# ---------------------------------------------------------------------------

if _enabled("analyze_data"):
    @mcp.tool()
    def analyze_data(file_path: str) -> str:
        """Analyzes a large CSV/Parquet file using DuckDB to extract row counts,
        schema, and numeric statistics. Streams out-of-core — scales beyond RAM.

        Args:
            file_path: Path to a .csv or .parquet file.
        """
        return analyze_big_data(file_path)

if _enabled("profile_data"):
    @mcp.tool()
    def profile_data(file_path: str) -> str:
        """Generates a detailed per-column profile: null rates, unique counts,
        min/max, sample values, and date ranges. Uses DuckDB out-of-core.

        Use this before cleaning to understand the shape and quality of a dataset.

        Args:
            file_path: Path to a .csv or .parquet file.
        """
        return _profile_data(file_path)

if _enabled("sample_data"):
    @mcp.tool()
    def sample_data(
        file_path: str,
        n: int = 10,
        strategy: str = "head",
        stratify_column: str | None = None,
    ) -> str:
        """Returns a JSON preview of N rows from a dataset without loading it all.

        Strategies: "head" (first N), "tail" (last N), "random" (random N),
        "stratified" (equal N per category in stratify_column).

        Args:
            file_path: Path to a .csv or .parquet file.
            n: Number of rows to return (default: 10).
            strategy: Sampling strategy — head | tail | random | stratified.
            stratify_column: Column to stratify on (required for stratified strategy).
        """
        return _sample_data(file_path, n, strategy, stratify_column)

if _enabled("query_db"):
    @mcp.tool()
    def query_db(
        connection_string: str,
        query: str,
        output_path: str = "db_output.parquet",
    ) -> str:
        """Connects to a PostgreSQL or SQLite database using DuckDB and executes
        a SQL query, streaming results directly to a file out-of-core.

        Args:
            connection_string: PostgreSQL DSN or path to a .db/.sqlite file.
            query: SQL SELECT statement to execute.
            output_path: Output .csv or .parquet path (default: db_output.parquet).
        """
        return query_database(connection_string, query, output_path)

# ---------------------------------------------------------------------------
# Data cleaning & transformation tools
# ---------------------------------------------------------------------------

if _enabled("process_data"):
    @mcp.tool()
    def process_data(
        file_path: str,
        output_path: str,
        handle_missing: str = "drop",
    ) -> str:
        """Cleans structural issues: removes exact duplicates and handles missing
        values. Uses Polars lazy+streaming for memory efficiency.

        Args:
            file_path: Path to a .csv or .parquet file.
            output_path: Where to write the cleaned file (.csv or .parquet).
            handle_missing: Strategy — "drop" (remove rows), "ffill" (forward fill),
                "mean" (fill numeric nulls with column mean).
        """
        return process_and_filter_data(file_path, output_path, handle_missing)

if _enabled("convert_format"):
    @mcp.tool()
    def convert_format(
        input_path: str,
        output_path: str,
        compression: str = "none",
    ) -> str:
        """Converts a dataset between file formats: csv ↔ parquet ↔ jsonl.

        Args:
            input_path: Source file (.csv, .parquet, or .jsonl).
            output_path: Destination file (.csv, .parquet, or .jsonl).
            compression: Parquet compression — "none", "snappy", "zstd", "gzip".
        """
        return convert_data_format(input_path, output_path, compression)

if _enabled("merge_datasets"):
    @mcp.tool()
    def merge_datasets(
        left_path: str,
        right_path: str,
        output_path: str,
        on: str | list[str],
        how: str = "inner",
    ) -> str:
        """Joins two datasets on one or more key columns using DuckDB out-of-core.

        Args:
            left_path: Path to the left dataset (.csv or .parquet).
            right_path: Path to the right dataset (.csv or .parquet).
            output_path: Output file path (.csv or .parquet).
            on: Column name or list of column names to join on.
            how: Join type — "inner", "left", "right", "outer".
        """
        return merge_data(left_path, right_path, output_path, on, how)

# ---------------------------------------------------------------------------
# Statistical & quality tools
# ---------------------------------------------------------------------------

if _enabled("simplify_quant_data"):
    @mcp.tool()
    def simplify_quant_data(file_path: str) -> str:
        """Simplifies quantitative data (percentiles, skewness, correlations) to
        prevent LLM hallucinations. Returns statistical moments instead of raw rows.

        Args:
            file_path: Path to a .csv or .parquet file.
        """
        return simplify_quantitative_data(file_path)

if _enabled("validate_schema"):
    @mcp.tool()
    def validate_schema(
        file_path: str,
        expected_schema: dict[str, str],
        strict: bool = False,
    ) -> str:
        """Validates a file's schema against an expected column→type mapping.

        Args:
            file_path: Path to a .csv or .parquet file.
            expected_schema: Dict of {"column_name": "expected_type"} pairs.
                Type strings are matched case-insensitively (e.g. "int", "float", "str").
            strict: If True, extra columns not in expected_schema are also reported.
        """
        return validate_data_schema(file_path, expected_schema, strict)

if _enabled("detect_outliers"):
    @mcp.tool()
    def detect_outliers(
        file_path: str,
        output_path: str,
        columns: list[str] | None = None,
        method: str = "iqr",
        threshold: float = 1.5,
    ) -> str:
        """Detects and extracts outlier rows from numeric columns.

        Args:
            file_path: Path to a .csv or .parquet file.
            output_path: Path to write the outlier rows (.csv or .parquet).
            columns: Numeric columns to check (None = all numeric columns).
            method: Detection method — "iqr" (IQR multiplier) or "zscore".
            threshold: IQR multiplier (default 1.5) or z-score cutoff (e.g. 3.0).
        """
        return detect_data_outliers(file_path, output_path, columns, method, threshold)

# ---------------------------------------------------------------------------
# ML / NLP tools
# ---------------------------------------------------------------------------

if _enabled("anonymize_data"):
    @mcp.tool()
    def anonymize_data(
        file_path: str,
        output_path: str,
        text_columns: list[str],
    ) -> str:
        """Scans and masks PII in specified text columns using Presidio NLP (batched).

        Requires: pip install "refinedata-mcp[pii]" + python -m spacy download en_core_web_sm

        Args:
            file_path: Path to a .csv or .parquet file.
            output_path: Output file path (.csv or .parquet).
            text_columns: List of column names containing free-text to scan.
        """
        return anonymize_pii(file_path, output_path, text_columns)

if _enabled("filter_toxic_data"):
    @mcp.tool()
    def filter_toxic_data(
        file_path: str,
        output_path: str,
        text_column: str,
        threshold: float = 0.8,
    ) -> str:
        """Filters out toxic rows using batched Detoxify model inference.

        Requires: pip install "refinedata-mcp[toxicity]"

        Args:
            file_path: Path to a .csv or .parquet file.
            output_path: Output file path (.csv or .parquet).
            text_column: Column containing text to evaluate.
            threshold: Toxicity score cutoff (0–1). Rows above this are removed.
        """
        return filter_toxicity(file_path, output_path, text_column, threshold)

# ---------------------------------------------------------------------------
# Synthetic data generation
# ---------------------------------------------------------------------------

if _enabled("generate_synthetic_data"):
    @mcp.tool()
    def generate_synthetic_data(
        schema: dict[str, str],
        n_rows: int = 1000,
        output_path: str = "synthetic.csv",
        seed: int | None = None,
    ) -> str:
        """Generates a synthetic dataset from a schema definition using statistical
        distributions. No ML dependencies required.

        Args:
            schema: Dict of {"column_name": "type"} where type is one of:
                "int", "float", "str", "bool", "date", "datetime".
                Append ":low:high" for numeric ranges, e.g. "int:0:100".
            n_rows: Number of rows to generate (default: 1000).
            output_path: Output file path (.csv or .parquet).
            seed: Random seed for reproducibility.
        """
        return generate_synthetic(schema, n_rows, output_path, seed)

# ---------------------------------------------------------------------------
# Dataset session / handle tools
# ---------------------------------------------------------------------------

if _enabled("load_dataset"):
    @mcp.tool()
    def load_dataset(file_path: str) -> str:
        """Loads a dataset into the in-process session cache and returns a handle.

        Use the returned handle with other tools' dataset_handle parameter to
        avoid re-reading the file on every step of a multi-tool pipeline.

        Args:
            file_path: Path to a .csv or .parquet file.
        """
        return _load_dataset(file_path)

if _enabled("release_dataset"):
    @mcp.tool()
    def release_dataset(handle: str) -> str:
        """Releases a cached dataset from the session registry to free memory.

        Args:
            handle: The handle returned by load_dataset.
        """
        return _release_dataset(handle)

if _enabled("list_datasets"):
    @mcp.tool()
    def list_datasets() -> str:
        """Lists all currently loaded dataset handles and their metadata."""
        return list_loaded_datasets()

# ---------------------------------------------------------------------------
# Visualization
# ---------------------------------------------------------------------------

if _enabled("visualize_dataset"):
    @mcp.tool()
    def visualize_dataset(
        file_path: str,
        plot_type: str,
        x_column: str | None = None,
        y_column: str | None = None,
        output_format: str = "image",
    ) -> Image | str:
        """Generates a statistical plot and returns it as an image or interactive HTML.

        Requires: pip install "refinedata-mcp[viz]"
        For interactive HTML output (Plotly): also pip install plotly

        Args:
            file_path: Path to a .csv or .parquet file.
            plot_type: One of "scatter", "boxplot", "heatmap", "bar", "histogram".
            x_column: Column for the x-axis (required for scatter, bar, histogram).
            y_column: Column for the y-axis (required for scatter; optional for others).
            output_format: "image" (default, PNG via Seaborn) or "html" (interactive Plotly).
        """
        return visualize_data(file_path, plot_type, x_column, y_column, output_format)

# ---------------------------------------------------------------------------
# Web scraping
# ---------------------------------------------------------------------------

if _enabled("scrape_web_data"):
    from refinedata_mcp.logic.web_scraper import scrape_web

    @mcp.tool()
    def scrape_web_data(url: str, output_path: str = "scraped_data.csv") -> str:
        """Connects to a URL, extracts the largest HTML table, and saves it.

        Requires: pip install "refinedata-mcp[scraping]"
        Private/loopback IPs are blocked by default (SSRF guard).

        Args:
            url: The web page URL to scrape.
            output_path: Output file path (.csv or .parquet).
        """
        return scrape_web(url, output_path)


def main() -> None:
    """Console entry point (refinedata-mcp / python -m refinedata_mcp)."""
    enabled = "all" if config.ENABLED_TOOLS is None else ", ".join(sorted(config.ENABLED_TOOLS))
    logger.info("Starting RefineData MCP — enabled tools: %s", enabled)
    mcp.run()


if __name__ == "__main__":
    main()
