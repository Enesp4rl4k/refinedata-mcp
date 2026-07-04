import json

import pytest

pytest.importorskip("polars")

from refinedata_mcp.logic import toxin_filter


class _FakeModel:
    """Marks any comment containing 'kill' as toxic — no torch needed."""

    def predict(self, texts):
        return {"toxicity": [0.99 if "kill" in t else 0.01 for t in texts]}


def test_score_batching_covers_all_rows():
    class M:
        def predict(self, texts):
            return {"toxicity": [0.5] * len(texts)}

    scores = toxin_filter._score_toxicity(M(), ["a", "b", "c", "d", "e"], batch_size=2)
    assert scores == [0.5] * 5


def test_filter_removes_toxic_row(dirty_csv, tmp_path, monkeypatch):
    monkeypatch.setattr(toxin_filter, "_get_detoxifier", lambda: _FakeModel())
    out = str(tmp_path / "safe.csv")
    result = json.loads(toxin_filter.filter_toxicity(dirty_csv, out, "comment", 0.8))
    assert result["status"] == "success"
    assert result["removed_toxic_rows"] == 1  # the "i will kill you" row


def test_missing_column_errors(dirty_csv, tmp_path, monkeypatch):
    monkeypatch.setattr(toxin_filter, "_get_detoxifier", lambda: _FakeModel())
    out = str(tmp_path / "safe.csv")
    result = json.loads(toxin_filter.filter_toxicity(dirty_csv, out, "nope", 0.8))
    assert "error" in result
