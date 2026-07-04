import json

import pytest

duckdb = pytest.importorskip("duckdb")

from refinedata_mcp.logic.db_connector import query_database


def test_query_csv_to_parquet(dirty_csv, tmp_path):
    out = str(tmp_path / "out.parquet")
    query = f"SELECT id, volume FROM read_csv_auto('{dirty_csv}') WHERE id < 4"
    result = json.loads(query_database("local-files", query, out))
    assert result["status"] == "success"
    assert result["rows_extracted"] == 4

    con = duckdb.connect(":memory:")
    try:
        count = con.execute(f"SELECT COUNT(*) FROM '{out}'").fetchone()[0]
    finally:
        con.close()
    assert count == 4


def test_query_to_csv(dirty_csv, tmp_path):
    out = str(tmp_path / "out.csv")
    query = f"SELECT * FROM read_csv_auto('{dirty_csv}')"
    result = json.loads(query_database("local-files", query, out))
    assert result["status"] == "success"
    assert result["rows_extracted"] == 20


def test_bad_query_returns_error(dirty_csv, tmp_path):
    out = str(tmp_path / "out.parquet")
    result = json.loads(query_database("local-files", "SELECT * FROM nonexistent_xyz", out))
    assert "error" in result
