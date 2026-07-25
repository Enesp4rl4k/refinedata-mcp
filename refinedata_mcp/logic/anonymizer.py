import threading

import polars as pl

from refinedata_mcp import config
from refinedata_mcp.logic.io_utils import (
    ToolError,
    load_frame,
    tool_result,
    validate_output_path,
    write_frame,
)

# Engines are heavy; load lazily and only once.
_batch_analyzer = None
_batch_anonymizer = None
_engine_lock = threading.Lock()


def _get_engines():
    """Return (BatchAnalyzerEngine, BatchAnonymizerEngine).

    The batch engines feed spaCy's ``nlp.pipe`` (via
    ``nlp_engine.process_batch``) instead of tokenizing one cell at a time,
    which is the actual source of the speedup over per-cell ``.analyze()``.
    Thread-safe: the lock prevents double-initialisation if two calls race
    during the first load (e.g. under a future async/concurrent transport).
    """
    global _batch_analyzer, _batch_anonymizer
    if _batch_analyzer is not None and _batch_anonymizer is not None:
        return _batch_analyzer, _batch_anonymizer
    with _engine_lock:
        # Double-checked locking: re-test inside the lock.
        if _batch_analyzer is None or _batch_anonymizer is None:
            try:
                from presidio_analyzer import AnalyzerEngine
                from presidio_analyzer.batch_analyzer_engine import BatchAnalyzerEngine
                from presidio_anonymizer import AnonymizerEngine
                from presidio_anonymizer.batch_anonymizer_engine import (
                    BatchAnonymizerEngine,
                )
            except ImportError as exc:
                raise ToolError(
                    'PII anonymization needs the optional "pii" dependencies. '
                    'Install with: pip install "refinedata-mcp[pii]"'
                ) from exc
            _batch_analyzer = BatchAnalyzerEngine(analyzer_engine=AnalyzerEngine())
            _batch_anonymizer = BatchAnonymizerEngine(anonymizer_engine=AnonymizerEngine())
    return _batch_analyzer, _batch_anonymizer


def _merge_analyzer_results(
    results_per_lang: list[list],
) -> list[list]:
    """Merge per-language analyzer result lists by union (keep highest-score hit per span)."""
    if len(results_per_lang) == 1:
        return results_per_lang[0]

    n = len(results_per_lang[0])
    merged: list[list] = [[] for _ in range(n)]
    seen: list[set] = [set() for _ in range(n)]

    for lang_results in results_per_lang:
        for i, cell_results in enumerate(lang_results):
            for hit in cell_results:
                key = (hit.start, hit.end, hit.entity_type)
                if key not in seen[i]:
                    seen[i].add(key)
                    merged[i].append(hit)
    return merged


@tool_result
def anonymize_pii(file_path: str, output_path: str, text_columns: list) -> dict:
    """Scans the specified text columns for PII and masks them using Presidio NLP.

    Runs in batches (REFINEDATA_PII_BATCH_SIZE) so spaCy tokenizes many cells
    per pipe() call instead of one at a time.

    Multi-language support: set REFINEDATA_PII_LANGUAGE to a comma-separated
    list (e.g. "en,tr,de") to scan each cell against all listed languages and
    anonymise the union of detected entities.
    """
    validate_output_path(output_path)
    batch_analyzer, batch_anonymizer = _get_engines()
    df = load_frame(file_path)

    total_anonymized = 0
    languages = config.PII_LANGUAGES  # list[str], e.g. ["en"] or ["en", "tr"]

    for col in text_columns:
        if col not in df.columns:
            continue

        raw_values = df[col].to_list()
        # Non-string/null cells are scanned as "" (untouched) but restored below.
        texts = [v if isinstance(v, str) else "" for v in raw_values]

        # Scan each language and merge results (union of detected entities).
        per_lang_results: list[list] = []
        for lang in languages:
            # entities=None scans for ALL supported PII types (an empty list
            # would match no recognizers and silently detect nothing).
            lang_results = list(batch_analyzer.analyze_iterator(
                texts=texts,
                language=lang,
                entities=None,
                batch_size=config.PII_BATCH_SIZE,
            ))
            per_lang_results.append(lang_results)

        analyzer_results = _merge_analyzer_results(per_lang_results)
        total_anonymized += sum(len(r) for r in analyzer_results)

        anonymized_texts = batch_anonymizer.anonymize_list(texts, analyzer_results)

        final_values = [
            anonymized if isinstance(original, str) else original
            for original, anonymized in zip(
                raw_values, anonymized_texts, strict=True
            )
        ]
        df = df.with_columns(pl.Series(col, final_values))

    write_frame(df, output_path)
    return {
        "anonymized_entities": total_anonymized,
        "languages_scanned": languages,
        "output_file": output_path,
    }
