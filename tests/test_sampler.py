import json

import pytest

pytest.importorskip("duckdb")

from refinedata_mcp.logic.sampler import sample_data


def test_head_strategy(dirty_csv):
    result = json.loads(sample_data(dirty_csv, n=5, strategy="head"))
    assert result["status"] == "success"
    assert result["rows_returned"] == 5
    assert result["strategy"] == "head"


def test_tail_strategy(dirty_csv):
    result = json.loads(sample_data(dirty_csv, n=3, strategy="tail"))
    assert result["status"] == "success"
    assert result["rows_returned"] == 3


def test_random_strategy(dirty_csv):
    result = json.loads(sample_data(dirty_csv, n=5, strategy="random"))
    assert result["status"] == "success"
    assert result["rows_returned"] <= 5


def test_stratified_strategy(dirty_csv):
    result = json.loads(sample_data(dirty_csv, n=1, strategy="stratified", stratify_column="comment"))
    assert result["status"] == "success"
    # Should have one row per unique comment value
    assert result["rows_returned"] >= 1


def test_stratified_missing_column_returns_error(dirty_csv):
    result = json.loads(sample_data(dirty_csv, n=1, strategy="stratified", stratify_column="nonexistent"))
    assert "error" in result


def test_stratified_requires_column(dirty_csv):
    result = json.loads(sample_data(dirty_csv, n=1, strategy="stratified"))
    assert "error" in result


def test_unknown_strategy_returns_error(dirty_csv):
    result = json.loads(sample_data(dirty_csv, n=5, strategy="bogus"))
    assert "error" in result


def test_n_less_than_one_returns_error(dirty_csv):
    result = json.loads(sample_data(dirty_csv, n=0))
    assert "error" in result


def test_data_contains_expected_columns(dirty_csv):
    result = json.loads(sample_data(dirty_csv, n=2))
    assert "id" in result["columns"]
    assert len(result["data"]) == 2
