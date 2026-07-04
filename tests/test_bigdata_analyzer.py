import json

import pytest

duckdb = pytest.importorskip("duckdb")

from refinedata_mcp.logic.bigdata_analyzer import analyze_big_data


def test_analyze_success(dirty_csv):
    result = json.loads(analyze_big_data(dirty_csv))
    assert result["status"] == "success"
    assert result["row_count"] == 20
    assert result["column_count"] == 5


def test_analyze_handles_nan_in_stddev(dirty_csv):
    # Regression: DuckDB STDDEV raised "out of range" on NaN floats.
    result = json.loads(analyze_big_data(dirty_csv))
    price_stats = result["numeric_statistics"]["price"]
    assert price_stats["stddev"] is not None
    assert price_stats["mean"] is not None


def test_analyze_missing_file():
    assert "error" in json.loads(analyze_big_data("nope_missing.csv"))


def test_analyze_unsupported_extension(tmp_path):
    bad = tmp_path / "x.txt"
    bad.write_text("hello")
    assert "error" in json.loads(analyze_big_data(str(bad)))
