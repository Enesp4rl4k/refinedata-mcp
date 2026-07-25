import json
import os

import pytest

pytest.importorskip("duckdb")

from refinedata_mcp.logic.outlier_detector import detect_data_outliers


def test_iqr_method_runs(dirty_csv, tmp_path):
    out = str(tmp_path / "outliers.csv")
    result = json.loads(detect_data_outliers(dirty_csv, out, method="iqr"))
    assert result["status"] == "success"
    assert result["total_rows"] == 20
    assert "outlier_rows" in result
    assert "outlier_pct" in result
    assert os.path.exists(out)


def test_zscore_method_runs(dirty_csv, tmp_path):
    out = str(tmp_path / "outliers.parquet")
    result = json.loads(detect_data_outliers(dirty_csv, out, method="zscore", threshold=3.0))
    assert result["status"] == "success"
    assert result["total_rows"] == 20


def test_specific_columns(dirty_csv, tmp_path):
    out = str(tmp_path / "outliers.csv")
    result = json.loads(detect_data_outliers(dirty_csv, out, columns=["id"]))
    assert result["status"] == "success"
    assert any(s["column"] == "id" for s in result["column_summary"])


def test_unknown_method_returns_error(dirty_csv, tmp_path):
    out = str(tmp_path / "out.csv")
    result = json.loads(detect_data_outliers(dirty_csv, out, method="magic"))
    assert "error" in result


def test_invalid_threshold_returns_error(dirty_csv, tmp_path):
    out = str(tmp_path / "out.csv")
    result = json.loads(detect_data_outliers(dirty_csv, out, threshold=-1.0))
    assert "error" in result


def test_nonexistent_column_returns_error(dirty_csv, tmp_path):
    out = str(tmp_path / "out.csv")
    result = json.loads(detect_data_outliers(dirty_csv, out, columns=["ghost_col"]))
    assert "error" in result


def test_non_numeric_column_returns_error(dirty_csv, tmp_path):
    out = str(tmp_path / "out.csv")
    result = json.loads(detect_data_outliers(dirty_csv, out, columns=["comment"]))
    assert "error" in result
