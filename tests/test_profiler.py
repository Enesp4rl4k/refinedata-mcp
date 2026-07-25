import json

import pytest

pytest.importorskip("duckdb")

from refinedata_mcp.logic.profiler import profile_data


def test_profile_returns_all_columns(dirty_csv):
    result = json.loads(profile_data(dirty_csv))
    assert result["status"] == "success"
    assert result["row_count"] == 20
    assert result["column_count"] == 5
    col_names = [c["column"] for c in result["columns"]]
    assert set(col_names) == {"id", "price", "volume", "comment", "email"}


def test_profile_null_stats(dirty_csv):
    result = json.loads(profile_data(dirty_csv))
    price_col = next(c for c in result["columns"] if c["column"] == "price")
    # Row 7 has empty price → null_count >= 1
    assert price_col["null_count"] >= 1
    assert price_col["null_pct"] > 0


def test_profile_numeric_has_stats(dirty_csv):
    result = json.loads(profile_data(dirty_csv))
    id_col = next(c for c in result["columns"] if c["column"] == "id")
    assert "mean" in id_col
    assert "min" in id_col
    assert "max" in id_col
    assert id_col["min"] == 0.0
    assert id_col["max"] == 19.0


def test_profile_string_has_sample_values(dirty_csv):
    result = json.loads(profile_data(dirty_csv))
    email_col = next(c for c in result["columns"] if c["column"] == "email")
    assert "sample_values" in email_col
    assert isinstance(email_col["sample_values"], list)


def test_profile_likely_id_detection(dirty_csv):
    result = json.loads(profile_data(dirty_csv))
    id_col = next(c for c in result["columns"] if c["column"] == "id")
    assert id_col["is_likely_id"] is True


def test_profile_missing_file_returns_error(tmp_path):
    result = json.loads(profile_data(str(tmp_path / "nope.csv")))
    assert "error" in result


def test_profile_unsupported_format_returns_error(tmp_path):
    f = tmp_path / "data.txt"
    f.write_text("hello")
    result = json.loads(profile_data(str(f)))
    assert "error" in result
