"""Runtime configuration for RefineData MCP.

All settings are read from environment variables so the server can be tuned
per MCP client without code changes. Import this module wherever a knob is
needed; it has no heavy dependencies.
"""
import os


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


# --- Input guard-rails -------------------------------------------------------
# Reject eager (in-memory) loads above this size. 0 disables the check.
MAX_FILE_SIZE_MB = _int("REFINEDATA_MAX_FILE_SIZE_MB", 1024)

# Optional filesystem sandbox. When set, every read/write must stay inside it.
WORKDIR = os.environ.get("REFINEDATA_WORKDIR") or None

# --- Web scraper -------------------------------------------------------------
HTTP_TIMEOUT = _int("REFINEDATA_HTTP_TIMEOUT", 15)
# Allow scraping private/loopback/link-local addresses (off by default: SSRF guard).
ALLOW_PRIVATE_URLS = _bool("REFINEDATA_ALLOW_PRIVATE_URLS", False)

# --- Database ----------------------------------------------------------------
# Best-effort query timeout in seconds (0 disables). Enforced via con.interrupt().
DB_QUERY_TIMEOUT = _int("REFINEDATA_DB_TIMEOUT", 60)
# Attach external databases read-only by default.
DB_READ_ONLY = _bool("REFINEDATA_DB_READ_ONLY", True)

# --- PII / toxicity ----------------------------------------------------------
# Supports a comma-separated list of languages: e.g. "en,tr,de"
# When multiple languages are given, each text cell is scanned with ALL of them
# and the union of findings is anonymised (Presidio supports multi-language in
# a single BatchAnalyzerEngine by passing language per item).
_PII_LANGUAGE_RAW = os.environ.get("REFINEDATA_PII_LANGUAGE", "en")
PII_LANGUAGES: list[str] = [lang.strip() for lang in _PII_LANGUAGE_RAW.split(",") if lang.strip()]
# Back-compat alias used in older code paths
PII_LANGUAGE: str = PII_LANGUAGES[0] if PII_LANGUAGES else "en"
# Batch size for presidio's BatchAnalyzerEngine (spaCy nlp.pipe chunk size).
PII_BATCH_SIZE = _int("REFINEDATA_PII_BATCH_SIZE", 256)
DETOXIFY_MODEL = os.environ.get("REFINEDATA_DETOXIFY_MODEL", "original")
TOXICITY_BATCH_SIZE = _int("REFINEDATA_TOXICITY_BATCH_SIZE", 256)

# --- Logging -----------------------------------------------------------------
LOG_LEVEL = os.environ.get("REFINEDATA_LOG_LEVEL", "INFO")
# Path to a JSONL audit log file. When set, every tool invocation is appended.
AUDIT_LOG_PATH: str | None = os.environ.get("REFINEDATA_AUDIT_LOG") or None

# --- Tool access control -----------------------------------------------------
# Comma-separated list of tool names to enable, or "all" to enable everything.
# Example: REFINEDATA_ENABLED_TOOLS=analyze_data,query_db,process_data
_ENABLED_TOOLS_RAW = os.environ.get("REFINEDATA_ENABLED_TOOLS", "all").strip().lower()
ENABLED_TOOLS: set[str] | None = (
    None  # None means "all tools enabled"
    if _ENABLED_TOOLS_RAW == "all"
    else {t.strip() for t in _ENABLED_TOOLS_RAW.split(",") if t.strip()}
)

# --- Concurrency -------------------------------------------------------------
# Maximum number of tool calls allowed to run simultaneously (0 = unlimited).
MAX_CONCURRENT = _int("REFINEDATA_MAX_CONCURRENT", 0)
