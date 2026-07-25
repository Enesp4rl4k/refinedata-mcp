"""Logging helper and audit log writer.

MCP uses stdout for the protocol stream, so all logs go to stderr.
The optional audit log writes JSONL records to REFINEDATA_AUDIT_LOG (if set).
"""
import json
import logging
import sys
import threading
from datetime import datetime, timezone
from typing import Any

from refinedata_mcp import config

_CONFIGURED = False
_AUDIT_LOCK = threading.Lock()


def get_logger(name: str = "refinedata_mcp") -> logging.Logger:
    global _CONFIGURED
    logger = logging.getLogger(name)
    if not _CONFIGURED:
        root = logging.getLogger("refinedata_mcp")
        if not root.handlers:
            handler = logging.StreamHandler(sys.stderr)
            handler.setFormatter(
                logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
            )
            root.addHandler(handler)
            root.propagate = False
        root.setLevel(config.LOG_LEVEL.upper())
        _CONFIGURED = True
    return logger


def audit(
    tool_name: str,
    status: str,
    *,
    args: dict[str, Any] | None = None,
    error: str | None = None,
    duration_ms: float | None = None,
) -> None:
    """Append a JSONL audit record to REFINEDATA_AUDIT_LOG (no-op if unset).

    Each record contains:
    - timestamp (ISO 8601 UTC)
    - tool_name
    - status: "success" | "error"
    - args: sanitised argument dict (file paths, no data content)
    - error: error message on failure
    - duration_ms: wall-clock time in milliseconds
    """
    if not config.AUDIT_LOG_PATH:
        return

    record: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "tool": tool_name,
        "status": status,
    }
    if args:
        # Sanitise: keep only primitive values (no DataFrames, no raw data)
        record["args"] = {
            k: v for k, v in args.items()
            if isinstance(v, (str, int, float, bool, list, type(None)))
        }
    if error:
        record["error"] = error
    if duration_ms is not None:
        record["duration_ms"] = round(duration_ms, 2)

    line = json.dumps(record, default=str) + "\n"
    try:
        with _AUDIT_LOCK:
            with open(config.AUDIT_LOG_PATH, "a", encoding="utf-8") as fh:
                fh.write(line)
    except OSError as exc:
        # Never let audit logging crash the tool itself
        get_logger(__name__).warning("Audit log write failed: %s", exc)
