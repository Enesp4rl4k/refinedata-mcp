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


def _get_engines():
    """Return (BatchAnalyzerEngine, BatchAnonymizerEngine).

    The batch engines feed spaCy's ``nlp.pipe`` (via
    ``nlp_engine.process_batch``) instead of tokenizing one cell at a time,
    which is the actual source of the speedup over per-cell ``.analyze()``.
    """
    global _batch_analyzer, _batch_anonymizer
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


@tool_result
def anonymize_pii(file_path: str, output_path: str, text_columns: list) -> dict:
    """
    Scans the specified text columns for PII and masks them using Presidio NLP.
    Runs in batches (REFINEDATA_PII_BATCH_SIZE) so spaCy tokenizes many cells
    per pipe() call instead of one at a time.
    The scan language is configurable via REFINEDATA_PII_LANGUAGE (default: en).
    """
    validate_output_path(output_path)
    batch_analyzer, batch_anonymizer = _get_engines()
    df = load_frame(file_path)

    total_anonymized = 0

    for col in text_columns:
        if col not in df.columns:
            continue

        raw_values = df[col].to_list()
        # Non-string/null cells are scanned as "" (untouched) but restored below.
        texts = [v if isinstance(v, str) else "" for v in raw_values]

        # entities=None scans for ALL supported PII types (an empty list
        # would match no recognizers and silently detect nothing).
        analyzer_results = batch_analyzer.analyze_iterator(
            texts=texts,
            language=config.PII_LANGUAGE,
            entities=None,
            batch_size=config.PII_BATCH_SIZE,
        )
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
    return {"anonymized_entities": total_anonymized, "output_file": output_path}
