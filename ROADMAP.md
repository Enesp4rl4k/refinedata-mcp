# RefineData MCP — Roadmap

Status legend: ✅ done · 🚧 in progress · ⏳ planned

## Phase 0 — Hygiene ✅
- ✅ `pyproject.toml` as the packaging source of truth
- ✅ `LICENSE` (MIT)
- ✅ Pin Python (`>=3.11,<3.13` — heavy deps lack 3.13/3.14 wheels)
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
- ⏳ `anonymize_data`: presidio `BatchAnalyzerEngine` + chunked streaming
  (currently per-cell; correct but not yet batched)

## Phase 3 — Observability, config, guard-rails ✅
- ✅ `config.py` (env-driven) + `logging_utils.py` (logs to stderr)
- ✅ Input size guard-rail for in-memory tools (`REFINEDATA_MAX_FILE_SIZE_MB`)
- ✅ Configurable PII language, detoxify model, batch size, timeouts

## Phase 4 — Security hardening ✅
- ✅ SSRF guard in the web scraper (`net_utils.validate_url`)
- ✅ Optional filesystem sandbox (`REFINEDATA_WORKDIR`)
- ✅ DB attached read-only by default + best-effort query timeout
- ⏳ Per-tool allow-lists for production multi-tenant exposure

## Phase 5 — Tests & CI ✅
- ✅ `pytest` suite under `tests/` covering all tools (extras `importorskip`-ed)
- ✅ GitHub Actions: ruff + pytest on Python 3.11 / 3.12
- ⏳ Coverage gate, integration tests against a real sqlite/postgres

## Phase 6 — Packaging & adoption ✅ (foundation)
- ✅ Optional dependency extras: `[pii] [toxicity] [scraping] [viz] [all]`
- ✅ Lazy imports so missing extras give an actionable install hint
- ✅ Console entry point (`refinedata-mcp`) + `python -m refinedata_mcp`
- ⏳ Publish to PyPI; `uvx refinedata-mcp` zero-setup run

## Phase 7 — Capability growth ⏳
- ⏳ Dataset-handle / session registry (avoid re-parsing files between steps)
- ⏳ New tools: schema validation, data profiling report, format conversion,
  smart sampling, outlier detection
- ⏳ Documentation site + examples, CHANGELOG discipline
