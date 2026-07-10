import json

import pytest

pytest.importorskip("polars")

from refinedata_mcp.logic import anonymizer


class _FakeBatchAnalyzer:
    """Flags any text containing '@' as a single EMAIL entity."""

    def analyze_iterator(self, texts, language, entities=None, **kwargs):
        assert entities is None  # must scan ALL entity types, not an empty list
        return [["EMAIL"] if "@" in t else [] for t in texts]


class _FakeBatchAnonymizer:
    def anonymize_list(self, texts, recognizer_results_list, **kwargs):
        return [
            "<MASKED>" if results else text
            for text, results in zip(texts, recognizer_results_list, strict=True)
        ]


def test_anonymize_masks_and_counts(dirty_csv, tmp_path, monkeypatch):
    monkeypatch.setattr(
        anonymizer,
        "_get_engines",
        lambda: (_FakeBatchAnalyzer(), _FakeBatchAnonymizer()),
    )
    out = str(tmp_path / "anon.csv")
    result = json.loads(anonymizer.anonymize_pii(dirty_csv, out, ["email"]))
    assert result["status"] == "success"
    assert result["anonymized_entities"] >= 1  # at least the john.doe@example.com row


def test_bad_output_format_errors(dirty_csv, tmp_path, monkeypatch):
    monkeypatch.setattr(
        anonymizer,
        "_get_engines",
        lambda: (_FakeBatchAnalyzer(), _FakeBatchAnonymizer()),
    )
    result = json.loads(
        anonymizer.anonymize_pii(dirty_csv, str(tmp_path / "x.txt"), ["email"])
    )
    assert "error" in result
