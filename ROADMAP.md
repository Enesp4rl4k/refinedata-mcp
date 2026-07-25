# RefineData MCP — Roadmap

Status legend: ✅ done · 🚧 in progress · ⏳ planned

## Phase 0 — Hygiene ✅
- ✅ `pyproject.toml` as the packaging source of truth
- ✅ `LICENSE` (MIT)
- ✅ Python `>=3.11`; core/`[scraping]`/`[viz]` run on 3.13+, only the
  `[pii]`/`[toxicity]` ML extras are pinned by their own wheel availability
- ✅ Honest streaming/in-memory documentation (see README)
- ✅ Drop dead dependencies (`scipy`, `flatten_json` were never imported)

## Phase 1 — Shared core + consistent contract ✅
- ✅ `logic/io_utils.py`: `load_frame`, `write_frame`, `count_rows`,
  `collect_streaming`, `validate_output_path`, `tool_result` decorator,
  `ToolError`, `require_extra`
- ✅ All tools refactored onto the shared helpers (removed copy-pasted I/O)
- ✅ Uniform `{status|error}` JSON contract across the JSON tools

## Phase 2 — Real out-of-core / streaming ✅
- ✅ `process_data` & `simplify_quant_data`: lazy `scan_*` + streaming collect
- ✅ `filter_toxic_data`: batched model inference (was row-by-row)
- ✅ `analyze_data` & `query_db`: already DuckDB out-of-core
- ✅ `anonymize_data`: presidio `BatchAnalyzerEngine`/`BatchAnonymizerEngine`
  (spaCy `nlp.pipe()` batching instead of per-cell `.analyze()` calls)

## Phase 3 — Observability, config, guard-rails ✅
- ✅ `config.py` (env-driven) + `logging_utils.py` (logs to stderr)
- ✅ Input size guard-rail for in-memory tools (`REFINEDATA_MAX_FILE_SIZE_MB`)
- ✅ Configurable PII language, detoxify model, batch size, timeouts

## Phase 4 — Security hardening ✅
- ✅ SSRF guard in the web scraper (`net_utils.validate_url`)
- ✅ Optional filesystem sandbox (`REFINEDATA_WORKDIR`)
- ✅ DB attached read-only by default + best-effort query timeout
- ✅ Per-tool allow-list (`REFINEDATA_ENABLED_TOOLS`) for production
  multi-tenant exposure

## Phase 5 — Tests & CI ✅
- ✅ `pytest` suite under `tests/` covering all tools (extras `importorskip`-ed)
- ✅ GitHub Actions: ruff + pytest on Python 3.11 / 3.12 / 3.13
- ✅ Coverage gate (`pytest-cov`, CI `--cov-fail-under=75`)
- ✅ Integration test against a real SQLite file (`ATTACH ... TYPE SQLITE`)
- ✅ Integration test against a real Postgres (CI `postgres:16` service
  container; skips locally if `REFINEDATA_TEST_POSTGRES_DSN` isn't set)

## Phase 6 — Packaging & adoption ✅ (foundation)
- ✅ Optional dependency extras: `[pii] [toxicity] [scraping] [viz] [all]`
- ✅ Lazy imports so missing extras give an actionable install hint
- ✅ Console entry point (`refinedata-mcp`) + `python -m refinedata_mcp`
- ✅ Release workflow (`.github/workflows/release.yml`, PyPI trusted
  publishing on `v*.*.*` tag push) + `CHANGELOG.md` + `uvx` README docs
- ⏳ First tag push + PyPI trusted-publisher setup (manual, one-time,
  requires PyPI project ownership — see below)

## Phase 7 — Capability growth ✅ (core complete)

### New tools added
- ✅ `profile_data` — detailed per-column profiling (null rates, unique counts,
  sample values, date ranges) via DuckDB out-of-core
- ✅ `sample_data` — smart sampling: head / tail / random / stratified via DuckDB
- ✅ `validate_schema` — check columns and types against an expected schema mapping
- ✅ `convert_format` — CSV ↔ Parquet ↔ JSONL with compression options (Polars lazy)
- ✅ `merge_datasets` — out-of-core JOIN between two files via DuckDB
- ✅ `detect_outliers` — IQR and z-score outlier extraction via DuckDB (NaN-safe)
- ✅ `generate_synthetic_data` — schema-driven synthetic data, no ML dependencies

### Session registry
- ✅ `logic/session.py` — in-process dataset cache (thread-safe)
- ✅ `load_dataset` / `release_dataset` / `list_datasets` tools
- ✅ Avoids re-parsing the same file across multi-step agent pipelines

### Infrastructure
- ✅ `tool_result` decorator: semaphore-based `REFINEDATA_MAX_CONCURRENT` throttle
- ✅ Structured JSONL audit log (`REFINEDATA_AUDIT_LOG`) with tool name, status,
  args, and wall-clock duration
- ✅ `anonymizer.py`: double-checked locking for thread-safe singleton init
- ✅ `visualizer.py`: Image-aware error wrapper (errors return JSON, not exceptions)
- ✅ `db_connector.py`: `validate_output_path` guards output format
- ✅ `quant_simplifier.py`: empty correlation dicts filtered from output
- ✅ `.pre-commit-config.yaml`: ruff + mypy + fast pytest subset

### Test coverage
- ✅ 100 tests passing (19 skipped — ML extras not installed)
- ✅ New test files: `test_profiler`, `test_sampler`, `test_schema_validator`,
  `test_converter`, `test_outlier_detector`, `test_merger`,
  `test_synthetic_generator`, `test_session`
- ✅ `test_visualizer` updated: errors now assert JSON responses, not exceptions
- ✅ `test_server` updated: graceful skip on Pydantic/Image incompatibility +
  delegation tests for all new tools

## Phase 8 — Advanced features ⏳
- ⏳ Multi-language PII: `REFINEDATA_PII_LANGUAGE=en,tr,de` (comma-separated list)
- ⏳ Interactive/Plotly plot option for `visualize_dataset` (HTML output)
- ⏳ Histogram support in `analyze_data` / `profile_data` (DuckDB `APPROX_QUANTILE`)
- ⏳ First PyPI tag push + trusted-publisher setup
- ⏳ Documentation site (MkDocs) + pipeline examples
- ⏳ CHANGELOG automation (`git-cliff` or `commitizen`)
