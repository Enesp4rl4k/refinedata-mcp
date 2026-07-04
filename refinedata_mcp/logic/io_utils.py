"""Shared I/O helpers and the standard tool-result contract.

This module is intentionally free of heavy imports at load time: polars is
imported lazily inside the frame helpers so the duckdb-only tools and the
optional-extra tools stay importable without pulling polars in.
"""
import functools
import importlib
import json
import os

from refinedata_mcp import config
from refinedata_mcp.logging_utils import get_logger

logger = get_logger(__name__)

SUPPORTED_FORMATS = (".csv", ".parquet")


class ToolError(Exception):
    """Domain error that maps to a clean ``{"error": ...}`` tool response."""


def tool_result(func):
    """Wrap a tool so it returns a JSON string with a uniform contract.

    The wrapped function returns a ``dict`` on success ("status": "success"
    is added if absent). ``ToolError`` and any unexpected exception become
    ``{"error": ...}``.
    """

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            result = func(*args, **kwargs)
            if isinstance(result, dict) and "error" not in result:
                result.setdefault("status", "success")
            return json.dumps(result, indent=2, default=str)
        except ToolError as exc:
            logger.warning("%s: %s", func.__name__, exc)
            return json.dumps({"error": str(exc)})
        except Exception as exc:  # surface unexpected failures as structured errors
            logger.exception("%s failed", func.__name__)
            return json.dumps({"error": str(exc)})

    return wrapper


def require_extra(module_name: str, extra: str):
    """Import an optional dependency, or raise a helpful ToolError."""
    try:
        return importlib.import_module(module_name)
    except ImportError as exc:
        raise ToolError(
            f"This tool requires the optional '{extra}' dependencies. "
            f'Install them with: pip install "refinedata-mcp[{extra}]"'
        ) from exc


def _ext(path) -> str:
    return os.path.splitext(str(path))[1].lower()


def enforce_sandbox(path) -> None:
    """If REFINEDATA_WORKDIR is set, refuse paths that escape it."""
    if not config.WORKDIR:
        return
    base = os.path.realpath(config.WORKDIR)
    target = os.path.realpath(path)
    if target != base and not target.startswith(base + os.sep):
        raise ToolError(f"Access denied: '{path}' is outside the allowed workdir.")


def ensure_input(path) -> None:
    enforce_sandbox(path)
    if not os.path.exists(path):
        raise ToolError(f"File not found: {path}")


def validate_output_path(path) -> None:
    enforce_sandbox(path)
    if _ext(path) not in SUPPORTED_FORMATS:
        raise ToolError("Unsupported output format. Use .csv or .parquet")


def _check_size(path) -> None:
    limit = config.MAX_FILE_SIZE_MB
    if limit and os.path.getsize(path) > limit * 1024 * 1024:
        raise ToolError(
            f"File exceeds the {limit} MB limit for in-memory tools. "
            "Raise REFINEDATA_MAX_FILE_SIZE_MB, or use analyze_data/query_db "
            "(both stream out-of-core via DuckDB)."
        )


def load_frame(path, *, lazy: bool = False):
    """Load a CSV/Parquet file into a polars (Lazy)Frame with guard-rails."""
    import polars as pl

    ensure_input(path)
    ext = _ext(path)
    if ext not in SUPPORTED_FORMATS:
        raise ToolError(f"Unsupported input format '{ext}'. Use .csv or .parquet")
    if not lazy:
        _check_size(path)
    if ext == ".csv":
        return pl.scan_csv(path) if lazy else pl.read_csv(path)
    return pl.scan_parquet(path) if lazy else pl.read_parquet(path)


def write_frame(frame, path) -> None:
    """Write a polars DataFrame or LazyFrame to CSV/Parquet (streamed for Lazy)."""
    import polars as pl

    validate_output_path(path)
    ext = _ext(path)
    if isinstance(frame, pl.LazyFrame):
        if ext == ".csv":
            frame.sink_csv(path)
        else:
            frame.sink_parquet(path)
    elif ext == ".csv":
        frame.write_csv(path)
    else:
        frame.write_parquet(path)


def count_rows(path) -> int:
    """Cheaply count rows of a CSV/Parquet file without materializing it."""
    import polars as pl

    return int(load_frame(path, lazy=True).select(pl.len()).collect().item())


def collect_streaming(lazy_frame):
    """Collect a LazyFrame using the streaming engine, across polars versions.

    Newer polars uses ``collect(engine="streaming")``; older ones use
    ``collect(streaming=True)``. Streaming processes data in chunks so memory
    stays bounded for the streamable parts of the plan.
    """
    try:
        return lazy_frame.collect(engine="streaming")
    except TypeError:
        return lazy_frame.collect(streaming=True)
