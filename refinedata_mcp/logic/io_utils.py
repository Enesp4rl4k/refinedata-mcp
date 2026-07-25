"""Shared I/O helpers and the standard tool-result contract.

This module is intentionally free of heavy imports at load time: polars is
imported lazily inside the frame helpers so the duckdb-only tools and the
optional-extra tools stay importable without pulling polars in.
"""
import functools
import importlib
import json
import os
import threading
import time

from refinedata_mcp import config
from refinedata_mcp.logging_utils import audit, get_logger

logger = get_logger(__name__)

# Semaphore for MAX_CONCURRENT rate limiting (None = unlimited).
_SEMAPHORE: threading.Semaphore | None = (
    threading.Semaphore(config.MAX_CONCURRENT) if config.MAX_CONCURRENT > 0 else None
)

SUPPORTED_FORMATS = (".csv", ".parquet")


class ToolError(Exception):
    """Domain error that maps to a clean ``{"error": ...}`` tool response."""


def tool_result(func):
    """Wrap a tool so it returns a JSON string with a uniform contract.

    - On success: adds ``"status": "success"`` if absent, then JSON-serialises.
    - On ToolError or unexpected exception: returns ``{"error": ...}``.
    - Enforces MAX_CONCURRENT semaphore when configured.
    - Appends a record to the audit log when REFINEDATA_AUDIT_LOG is set.
    """

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        tool_name = func.__name__
        # Build a sanitised args dict for audit logging
        audit_args: dict = {}
        try:
            import inspect
            sig = inspect.signature(func)
            bound = sig.bind(*args, **kwargs)
            bound.apply_defaults()
            audit_args = dict(bound.arguments)
        except Exception:
            pass  # audit logging is best-effort

        start = time.monotonic()
        acquired = False

        try:
            if _SEMAPHORE is not None:
                if not _SEMAPHORE.acquire(timeout=30):
                    err = "Server is busy (max concurrent tool calls reached). Retry shortly."
                    audit(tool_name, "error", args=audit_args, error=err)
                    return json.dumps({"error": err})
                acquired = True

            result = func(*args, **kwargs)
            if isinstance(result, dict) and "error" not in result:
                result.setdefault("status", "success")
            duration_ms = (time.monotonic() - start) * 1000
            audit(tool_name, "success", args=audit_args, duration_ms=duration_ms)
            return json.dumps(result, indent=2, default=str)

        except ToolError as exc:
            duration_ms = (time.monotonic() - start) * 1000
            logger.warning("%s: %s", tool_name, exc)
            audit(tool_name, "error", args=audit_args, error=str(exc), duration_ms=duration_ms)
            return json.dumps({"error": str(exc)})

        except Exception as exc:  # surface unexpected failures as structured errors
            duration_ms = (time.monotonic() - start) * 1000
            logger.exception("%s failed", tool_name)
            audit(tool_name, "error", args=audit_args, error=str(exc), duration_ms=duration_ms)
            return json.dumps({"error": str(exc)})

        finally:
            if acquired and _SEMAPHORE is not None:
                _SEMAPHORE.release()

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
