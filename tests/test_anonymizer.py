import json

import pytest

pytest.importorskip("polars")

from refinedata_mcp.logic import anonymizer


class _FakeAnalyzer:
    """Flags any cell containing '@' as a single EMAIL entity."""

    def analyze(self, text, entities, language):
        assert entities is None  # must scan ALL entity types, not an empty list
        return ["EMAIL"] if "@" in text else []


class _FakeAnonymizer:
    def anonymize(self, text, analyzer_results):
        class _R:
            pass

        result = _R()
        result.text = "<MASKED>"
        return result


def test_anonymize_masks_and_counts(dirty_csv, tmp_path, monkeypatch):
    monkeypatch.setattr(
        anonymizer, "_get_engines", lambda: (_FakeAnalyzer(), _FakeAnonymizer())
    )
    out = str(tmp_path / "anon.csv")
    result = json.loads(anonymizer.anonymize_pii(dirty_csv, out, ["email"]))
    assert result["status"] == "success"
    assert result["anonymized_entities"] >= 1  # at least the john.doe@example.com row


def test_bad_output_format_errors(dirty_csv, tmp_path, monkeypatch):
    monkeypatch.setattr(
        anonymizer, "_get_engines", lambda: (_FakeAnalyzer(), _FakeAnonymizer())
    )
    result = json.loads(
        anonymizer.anonymize_pii(dirty_csv, str(tmp_path / "x.txt"), ["email"])
    )
    assert "error" in result
