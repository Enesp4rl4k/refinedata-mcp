import json
import os
import sqlite3

import pytest

duckdb = pytest.importorskip("duckdb")

from refinedata_mcp.logic.db_connector import query_database


@pytest.fixture
def sqlite_db(tmp_path):
    """A real SQLite file, exercising the ATTACH ... TYPE SQLITE path."""
    path = tmp_path / "app.sqlite"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE users (id INTEGER, name TEXT)")
    conn.executemany(
        "INSERT INTO users VALUES (?, ?)", [(1, "alice"), (2, "bob"), (3, "carol")]
    )
    conn.commit()
    conn.close()
    return str(path)


def test_query_real_sqlite_db(sqlite_db, tmp_path):
    # DuckDB's sqlite extension is downloaded on first use; skip offline.
    try:
        probe = duckdb.connect(":memory:")
        probe.execute("INSTALL sqlite; LOAD sqlite;")
        probe.close()
    except duckdb.Error as exc:
        pytest.skip(f"duckdb sqlite extension unavailable: {exc}")

    out = str(tmp_path / "users.parquet")
    result = json.loads(
        query_database(sqlite_db, "SELECT * FROM external_db.users WHERE id >= 2", out)
    )
    assert result["status"] == "success"
    assert result["rows_extracted"] == 2

    con = duckdb.connect(":memory:")
    try:
        names = con.execute(f"SELECT name FROM '{out}' ORDER BY name").fetchall()
    finally:
        con.close()
    assert names == [("bob",), ("carol",)]


def test_query_real_postgres_db(tmp_path):
    """Exercises the ATTACH ... TYPE POSTGRES path against a real server.

    Skipped unless REFINEDATA_TEST_POSTGRES_DSN is set (CI runs a postgres
    service container; local dev without one just skips this test).
    """
    dsn = os.environ.get("REFINEDATA_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("REFINEDATA_TEST_POSTGRES_DSN not set")

    try:
        setup = duckdb.connect(":memory:")
        setup.execute("INSTALL postgres; LOAD postgres;")
        setup.execute(f"ATTACH '{dsn}' AS pg_setup (TYPE POSTGRES);")
        setup.execute("DROP TABLE IF EXISTS pg_setup.people;")
        setup.execute("CREATE TABLE pg_setup.people (id INTEGER, name TEXT);")
        setup.execute(
            "INSERT INTO pg_setup.people VALUES (1, 'alice'), (2, 'bob'), (3, 'carol');"
        )
        setup.close()
    except duckdb.Error as exc:
        pytest.skip(f"duckdb postgres extension unavailable or DB unreachable: {exc}")

    out = str(tmp_path / "people.parquet")
    result = json.loads(
        query_database(dsn, "SELECT * FROM external_db.people WHERE id >= 2", out)
    )
    assert result["status"] == "success"
    assert result["rows_extracted"] == 2

    con = duckdb.connect(":memory:")
    try:
        names = con.execute(f"SELECT name FROM '{out}' ORDER BY name").fetchall()
    finally:
        con.close()
    assert names == [("bob",), ("carol",)]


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
