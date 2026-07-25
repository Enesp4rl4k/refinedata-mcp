"""In-process dataset session registry.

Stores loaded DataFrames in memory under a string handle so multi-step
pipelines can avoid re-reading the same file on every tool call.

Thread-safety: all mutations go through _SESSION_LOCK.
"""
import threading
import uuid
from datetime import datetime, timezone

import polars as pl

from refinedata_mcp.logic.io_utils import ToolError, load_frame, tool_result
from refinedata_mcp.logging_utils import get_logger

logger = get_logger(__name__)

# Registry: handle → {"df": pl.DataFrame, "file": str, "loaded_at": str, "rows": int, "cols": int}
_SESSIONS: dict[str, dict] = {}
_SESSION_LOCK = threading.Lock()


def _new_handle() -> str:
    return "ds_" + uuid.uuid4().hex[:12]


# ---------------------------------------------------------------------------
# Internal helpers (used by other logic modules that accept dataset_handle)
# ---------------------------------------------------------------------------

def get_cached(handle: str) -> pl.DataFrame:
    """Return a cached DataFrame by handle, raising ToolError if not found."""
    with _SESSION_LOCK:
        entry = _SESSIONS.get(handle)
    if entry is None:
        raise ToolError(
            f"Dataset handle '{handle}' not found. "
            "Use load_dataset first, or pass a file_path directly."
        )
    return entry["df"]


def put_cached(df: pl.DataFrame, file_path: str) -> str:
    """Store a DataFrame in the registry and return its handle."""
    handle = _new_handle()
    entry = {
        "df": df,
        "file": file_path,
        "loaded_at": datetime.now(timezone.utc).isoformat(),
        "rows": df.height,
        "cols": df.width,
    }
    with _SESSION_LOCK:
        _SESSIONS[handle] = entry
    logger.debug("Session registered: %s (%d rows, %d cols)", handle, df.height, df.width)
    return handle


# ---------------------------------------------------------------------------
# MCP-facing tool functions
# ---------------------------------------------------------------------------

@tool_result
def load_dataset(file_path: str) -> dict:
    """Loads a CSV or Parquet file into the in-process session cache.

    Returns a handle string that can be passed to other tools' dataset_handle
    parameter to skip re-reading the file on each step of a pipeline.

    Args:
        file_path: Path to a .csv or .parquet file.
    """
    df = load_frame(file_path)
    handle = put_cached(df, file_path)
    return {
        "handle": handle,
        "file": file_path,
        "rows": df.height,
        "columns": df.width,
        "column_names": df.columns,
        "message": f"Dataset loaded. Use handle '{handle}' to reference it in subsequent tools.",
    }


@tool_result
def release_dataset(handle: str) -> dict:
    """Releases a cached dataset from the session registry to free memory.

    Args:
        handle: The handle string returned by load_dataset.
    """
    with _SESSION_LOCK:
        entry = _SESSIONS.pop(handle, None)
    if entry is None:
        raise ToolError(f"Handle '{handle}' not found in session registry.")
    logger.debug("Session released: %s", handle)
    return {
        "handle": handle,
        "file": entry["file"],
        "message": f"Dataset '{handle}' released from memory.",
    }


@tool_result
def list_loaded_datasets() -> dict:
    """Lists all currently loaded dataset handles with their metadata."""
    with _SESSION_LOCK:
        snapshot = {
            h: {k: v for k, v in e.items() if k != "df"}
            for h, e in _SESSIONS.items()
        }
    return {
        "active_sessions": len(snapshot),
        "datasets": [
            {
                "handle": h,
                "file": meta["file"],
                "rows": meta["rows"],
                "cols": meta["cols"],
                "loaded_at": meta["loaded_at"],
            }
            for h, meta in snapshot.items()
        ],
    }
