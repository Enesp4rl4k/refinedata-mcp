import json

import pytest

pytest.importorskip("polars")

from refinedata_mcp.logic.processor import process_and_filter_data


def test_drop_strategy(dirty_csv, tmp_path):
    out = str(tmp_path / "o.csv")
    result = json.loads(process_and_filter_data(dirty_csv, out, "drop"))
    assert result["status"] == "success"
    assert result["final_rows"] <= result["initial_rows"]
    assert result["output_file"] == out


def test_mean_strategy(dirty_csv, tmp_path):
    out = str(tmp_path / "o.parquet")
    result = json.loads(process_and_filter_data(dirty_csv, out, "mean"))
    assert result["status"] == "success"


def test_unknown_strategy_errors(dirty_csv, tmp_path):
    out = str(tmp_path / "o.csv")
    result = json.loads(process_and_filter_data(dirty_csv, out, "bogus"))
    assert "error" in result


def test_bad_output_format_errors(dirty_csv, tmp_path):
    out = str(tmp_path / "o.txt")
    result = json.loads(process_and_filter_data(dirty_csv, out, "drop"))
    assert "error" in result
