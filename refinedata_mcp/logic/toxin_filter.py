import polars as pl

from refinedata_mcp import config
from refinedata_mcp.logic.io_utils import (
    ToolError,
    load_frame,
    tool_result,
    validate_output_path,
    write_frame,
)

_detoxifier = None


def _get_detoxifier():
    global _detoxifier
    if _detoxifier is None:
        try:
            from detoxify import Detoxify
        except ImportError as exc:
            raise ToolError(
                'Toxicity filtering needs the optional "toxicity" dependencies. '
                'Install with: pip install "refinedata-mcp[toxicity]"'
            ) from exc
        _detoxifier = Detoxify(config.DETOXIFY_MODEL)
    return _detoxifier


def _score_toxicity(model, texts, batch_size):
    """Run the model in batches (Detoxify processes a list in one forward pass)."""
    scores = []
    for start in range(0, len(texts), batch_size):
        batch = texts[start:start + batch_size]
        toxicity = model.predict(batch)["toxicity"]
        if not isinstance(toxicity, (list, tuple)):
            toxicity = [toxicity]  # single-item batch returns a scalar
        scores.extend(float(score) for score in toxicity)
    return scores


@tool_result
def filter_toxicity(
    file_path: str,
    output_path: str,
    text_column: str,
    threshold: float = 0.8,
) -> dict:
    """
    Scans a text column for toxicity and removes rows exceeding the threshold.
    Inference runs in batches (REFINEDATA_TOXICITY_BATCH_SIZE).
    """
    validate_output_path(output_path)
    model = _get_detoxifier()
    df = load_frame(file_path)

    if text_column not in df.columns:
        raise ToolError(f"Column {text_column} not found.")

    initial_rows = df.height
    texts = df[text_column].fill_null("").to_list()
    scores = _score_toxicity(model, texts, config.TOXICITY_BATCH_SIZE)
    is_safe = [
        (not text) or (score <= threshold)
        for text, score in zip(texts, scores, strict=True)
    ]

    filtered = df.filter(pl.Series("is_safe", is_safe, dtype=pl.Boolean))
    write_frame(filtered, output_path)
    final_rows = filtered.height

    return {
        "initial_rows": initial_rows,
        "final_rows": final_rows,
        "removed_toxic_rows": initial_rows - final_rows,
        "output_file": output_path,
    }
