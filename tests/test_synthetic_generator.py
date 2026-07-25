import json
import os

import pytest

pytest.importorskip("polars")

from refinedata_mcp.logic.synthetic_generator import generate_synthetic


def test_basic_generation(tmp_path):
    schema = {"id": "int:0:100", "score": "float:0.0:1.0", "label": "str", "active": "bool"}
    out = str(tmp_path / "synth.csv")
    result = json.loads(generate_synthetic(schema, n_rows=50, output_path=out, seed=42))
    assert result["status"] == "success"
    assert result["rows_generated"] == 50
    assert set(result["columns"]) == {"id", "score", "label", "active"}
    assert os.path.exists(out)


def test_parquet_output(tmp_path):
    schema = {"x": "int:1:10"}
    out = str(tmp_path / "synth.parquet")
    result = json.loads(generate_synthetic(schema, n_rows=100, output_path=out))
    assert result["status"] == "success"
    assert os.path.exists(out)


def test_date_column(tmp_path):
    schema = {"created_at": "date"}
    out = str(tmp_path / "synth.csv")
    result = json.loads(generate_synthetic(schema, n_rows=10, output_path=out))
    assert result["status"] == "success"


def test_datetime_column(tmp_path):
    schema = {"ts": "datetime"}
    out = str(tmp_path / "synth.csv")
    result = json.loads(generate_synthetic(schema, n_rows=10, output_path=out))
    assert result["status"] == "success"


def test_seed_reproducibility(tmp_path):
    schema = {"val": "int:0:1000"}
    out1 = str(tmp_path / "s1.csv")
    out2 = str(tmp_path / "s2.csv")
    generate_synthetic(schema, n_rows=20, output_path=out1, seed=7)
    generate_synthetic(schema, n_rows=20, output_path=out2, seed=7)
    with open(out1) as f1, open(out2) as f2:
        assert f1.read() == f2.read()


def test_invalid_type_returns_error(tmp_path):
    schema = {"col": "imaginary_type"}
    out = str(tmp_path / "synth.csv")
    result = json.loads(generate_synthetic(schema, n_rows=10, output_path=out))
    assert "error" in result


def test_zero_rows_returns_error(tmp_path):
    schema = {"col": "int"}
    out = str(tmp_path / "synth.csv")
    result = json.loads(generate_synthetic(schema, n_rows=0, output_path=out))
    assert "error" in result


def test_empty_schema_returns_error(tmp_path):
    out = str(tmp_path / "synth.csv")
    result = json.loads(generate_synthetic({}, n_rows=10, output_path=out))
    assert "error" in result
