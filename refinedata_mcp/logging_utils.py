"""Logging helper.

MCP uses stdout for the protocol stream, so all logs go to stderr.
"""
import logging
import sys

from refinedata_mcp import config

_CONFIGURED = False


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
