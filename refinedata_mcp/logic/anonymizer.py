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
_analyzer = None
_anonymizer = None


def _get_engines():
    global _analyzer, _anonymizer
    if _analyzer is None or _anonymizer is None:
        try:
            from presidio_analyzer import AnalyzerEngine
            from presidio_anonymizer import AnonymizerEngine
        except ImportError as exc:
            raise ToolError(
                'PII anonymization needs the optional "pii" dependencies. '
                'Install with: pip install "refinedata-mcp[pii]"'
            ) from exc
        _analyzer = AnalyzerEngine()
        _anonymizer = AnonymizerEngine()
    return _analyzer, _anonymizer


@tool_result
def anonymize_pii(file_path: str, output_path: str, text_columns: list) -> dict:
    """
    Scans the specified text columns for PII and masks them using Presidio NLP.
    The scan language is configurable via REFINEDATA_PII_LANGUAGE (default: en).
    """
    validate_output_path(output_path)
    analyzer, anonymizer = _get_engines()
    df = load_frame(file_path)

    total_anonymized = 0

    for col in text_columns:
        if col not in df.columns:
            continue

        def anonymize_text(text):
            nonlocal total_anonymized
            if not text or not isinstance(text, str):
                return text
            # entities=None scans for ALL supported PII types (an empty list
            # would match no recognizers and silently detect nothing).
            results = analyzer.analyze(
                text=text, entities=None, language=config.PII_LANGUAGE
            )
            if not results:
                return text
            total_anonymized += len(results)
            return anonymizer.anonymize(text=text, analyzer_results=results).text

        df = df.with_columns(
            pl.col(col).map_elements(anonymize_text, return_dtype=pl.Utf8)
        )

    write_frame(df, output_path)
    return {"anonymized_entities": total_anonymized, "output_file": output_path}
