import csv
import json
import os

import pytest

pytest.importorskip("duckdb")

from refinedata_mcp.logic.merger import merge_data


@pytest.fixture
def two_csvs(tmp_path):
    """Two CSVs sharing an 'id' column for join tests."""
    left = tmp_path / "left.csv"
    right = tmp_path / "right.csv"
    with open(left, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "name"])
        w.writeheader()
        w.writerows([{"id": i, "name": f"user_{i}"} for i in range(5)])
    with open(right, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "score"])
        w.writeheader()
        w.writerows([{"id": i, "score": i * 10} for i in range(3, 8)])
    return str(left), str(right)


def test_inner_join(two_csvs, tmp_path):
    left, right = two_csvs
    out = str(tmp_path / "merged.csv")
    result = json.loads(merge_data(left, right, out, on="id", how="inner"))
    assert result["status"] == "success"
    # ids 3 and 4 are in both
    assert result["rows_written"] == 2
    assert os.path.exists(out)


def test_left_join(two_csvs, tmp_path):
    left, right = two_csvs
    out = str(tmp_path / "merged.csv")
    result = json.loads(merge_data(left, right, out, on="id", how="left"))
    assert result["status"] == "success"
    assert result["rows_written"] == 5  # all left rows preserved


def test_outer_join(two_csvs, tmp_path):
    left, right = two_csvs
    out = str(tmp_path / "merged.parquet")
    result = json.loads(merge_data(left, right, out, on="id", how="outer"))
    assert result["status"] == "success"
    assert result["rows_written"] >= 5  # all rows from both


def test_missing_join_key_returns_error(two_csvs, tmp_path):
    left, right = two_csvs
    out = str(tmp_path / "merged.csv")
    result = json.loads(merge_data(left, right, out, on="nonexistent"))
    assert "error" in result


def test_invalid_join_type_returns_error(two_csvs, tmp_path):
    left, right = two_csvs
    out = str(tmp_path / "merged.csv")
    result = json.loads(merge_data(left, right, out, on="id", how="weird"))
    assert "error" in result


def test_missing_file_returns_error(tmp_path):
    out = str(tmp_path / "merged.csv")
    result = json.loads(merge_data(
        str(tmp_path / "nope.csv"),
        str(tmp_path / "also_nope.csv"),
        out, on="id"
    ))
    assert "error" in result
