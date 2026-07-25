import json
import os

import pytest

pytest.importorskip("polars")

from refinedata_mcp.logic.converter import convert_data_format


def test_csv_to_parquet(dirty_csv, tmp_path):
    out = str(tmp_path / "out.parquet")
    result = json.loads(convert_data_format(dirty_csv, out))
    assert result["status"] == "success"
    assert result["rows_written"] == 20
    assert os.path.exists(out)


def test_parquet_to_csv(dirty_csv, tmp_path):
    # First convert to parquet, then back to CSV
    parquet = str(tmp_path / "mid.parquet")
    convert_data_format(dirty_csv, parquet)
    out_csv = str(tmp_path / "out.csv")
    result = json.loads(convert_data_format(parquet, out_csv))
    assert result["status"] == "success"
    assert result["rows_written"] == 20


def test_csv_to_jsonl(dirty_csv, tmp_path):
    out = str(tmp_path / "out.jsonl")
    result = json.loads(convert_data_format(dirty_csv, out))
    assert result["status"] == "success"
    assert result["rows_written"] == 20
    assert os.path.exists(out)


def test_same_format_returns_error(dirty_csv, tmp_path):
    out = str(tmp_path / "out.csv")
    result = json.loads(convert_data_format(dirty_csv, out))
    assert "error" in result


def test_unsupported_input_format_returns_error(tmp_path):
    f = tmp_path / "data.txt"
    f.write_text("hello")
    out = str(tmp_path / "out.parquet")
    result = json.loads(convert_data_format(str(f), out))
    assert "error" in result


def test_unsupported_output_format_returns_error(dirty_csv, tmp_path):
    out = str(tmp_path / "out.xlsx")
    result = json.loads(convert_data_format(dirty_csv, out))
    assert "error" in result


def test_invalid_compression_returns_error(dirty_csv, tmp_path):
    out = str(tmp_path / "out.parquet")
    result = json.loads(convert_data_format(dirty_csv, out, compression="bz2"))
    assert "error" in result


def test_snappy_compression(dirty_csv, tmp_path):
    out = str(tmp_path / "out.parquet")
    result = json.loads(convert_data_format(dirty_csv, out, compression="snappy"))
    assert result["status"] == "success"
    assert result["compression"] == "snappy"
