# Changelog

All notable changes to this project are documented here.
Format loosely follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]
### Fixed
- `[viz]` extra was missing `pyarrow`, which Polars' `.to_pandas()` requires —
  `visualize_dataset` raised `ModuleNotFoundError` at runtime despite the
  extra being installed.
- Relaxed `requires-python` from `>=3.11,<3.13` to `>=3.11`. The upper bound
  only applies to the `[pii]`/`[toxicity]` extras (spaCy/PyTorch wheel
  availability); core, `[scraping]`, and `[viz]` run fine on 3.13+.
- CI now also runs on Python 3.13.

### Changed
- `anonymize_data` now uses Presidio's `BatchAnalyzerEngine` /
  `BatchAnonymizerEngine` instead of scanning one cell at a time — spaCy
  tokenizes cells via `nlp.pipe()` in batches of `REFINEDATA_PII_BATCH_SIZE`
  (default 256), which is materially faster on large text columns.

### Added
- `tests/test_server.py`: wiring tests asserting each `@mcp.tool()` function
  delegates to the right `logic.*` function with the right argument order
  (`server.py` was previously untested — 0% coverage).
- `tests/test_db_connector.py::test_query_real_sqlite_db`: integration test
  against a real SQLite file via DuckDB's `ATTACH ... TYPE SQLITE`, not just
  DuckDB's own `read_csv_auto`.
- `tests/test_db_connector.py::test_query_real_postgres_db`: integration test
  against a real Postgres via `ATTACH ... TYPE POSTGRES`. CI runs a
  `postgres:16` service container; skips locally unless
  `REFINEDATA_TEST_POSTGRES_DSN` is set.
- CI now enforces a coverage gate (`--cov-fail-under=75`).

## [2.1.0] — prior to changelog tracking
- Shared `logic/io_utils.py` core (`load_frame`, `write_frame`, streaming
  helpers, uniform `{status|error}` contract) used by all tools.
- Out-of-core / streaming execution for `process_data`, `simplify_quant_data`,
  `filter_toxic_data` (batched), `analyze_data`, and `query_db`.
- `config.py` + `logging_utils.py`: env-driven configuration, stderr logging.
- Security hardening: SSRF guard for the web scraper, optional filesystem
  sandbox (`REFINEDATA_WORKDIR`), read-only DB attachment with query timeout.
- `pytest` suite covering all tools with `importorskip` for optional extras;
  GitHub Actions CI (ruff + pytest).
- Optional dependency extras: `[pii]`, `[toxicity]`, `[scraping]`, `[viz]`,
  `[all]`, with lazy imports and actionable install-hint errors.
- Console entry point (`refinedata-mcp`) and `python -m refinedata_mcp`.

## [2.0.0]
- Added `scrape_web_data`, `query_db`, `visualize_dataset` tools.

## [1.0.0]
- Initial release: `analyze_data`, `process_data`, `anonymize_data`,
  `filter_toxic_data`, `simplify_quant_data`.
