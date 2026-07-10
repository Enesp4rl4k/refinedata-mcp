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
- ⏳ Per-tool allow-lists for production multi-tenant exposure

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

## Phase 7 — Capability growth ⏳
- ⏳ Dataset-handle / session registry (avoid re-parsing files between steps)
- ⏳ New tools: schema validation, data profiling report, format conversion,
  smart sampling, outlier detection
- ⏳ Documentation site + examples, CHANGELOG discipline
