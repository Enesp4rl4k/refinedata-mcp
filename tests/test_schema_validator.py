import json

import pytest

pytest.importorskip("duckdb")

from refinedata_mcp.logic.schema_validator import validate_data_schema


def test_valid_schema_passes(dirty_csv):
    schema = {"id": "int", "price": "float", "volume": "int", "comment": "str", "email": "str"}
    result = json.loads(validate_data_schema(dirty_csv, schema))
    assert result["status"] == "success"
    assert result["valid"] is True
    assert result["missing_columns"] == []
    assert result["type_mismatches"] == []


def test_missing_column_detected(dirty_csv):
    schema = {"id": "int", "nonexistent_col": "str"}
    result = json.loads(validate_data_schema(dirty_csv, schema))
    assert result["valid"] is False
    assert "nonexistent_col" in result["missing_columns"]


def test_type_mismatch_detected(dirty_csv):
    # "comment" is a string column, not int
    schema = {"comment": "int"}
    result = json.loads(validate_data_schema(dirty_csv, schema))
    assert result["valid"] is False
    assert any(m["column"] == "comment" for m in result["type_mismatches"])


def test_strict_mode_flags_extra_columns(dirty_csv):
    # Only declare one column — strict mode should flag the other 4
    schema = {"id": "int"}
    result = json.loads(validate_data_schema(dirty_csv, schema, strict=True))
    assert result["valid"] is False
    assert len(result["unexpected_columns"]) == 4


def test_non_strict_ignores_extra_columns(dirty_csv):
    schema = {"id": "int"}
    result = json.loads(validate_data_schema(dirty_csv, schema, strict=False))
    assert result["valid"] is True
    assert "unexpected_columns" not in result


def test_empty_schema_returns_error(dirty_csv):
    result = json.loads(validate_data_schema(dirty_csv, {}))
    assert "error" in result


def test_missing_file_returns_error(tmp_path):
    result = json.loads(validate_data_schema(str(tmp_path / "nope.csv"), {"id": "int"}))
    assert "error" in result
