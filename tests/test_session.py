import json

import pytest

pytest.importorskip("polars")

from refinedata_mcp.logic.session import (
    list_loaded_datasets,
    load_dataset,
    release_dataset,
)


def test_load_returns_handle(dirty_csv):
    result = json.loads(load_dataset(dirty_csv))
    assert result["status"] == "success"
    assert result["handle"].startswith("ds_")
    assert result["rows"] == 20
    assert result["columns"] == 5


def test_list_shows_loaded_dataset(dirty_csv):
    load_result = json.loads(load_dataset(dirty_csv))
    handle = load_result["handle"]
    list_result = json.loads(list_loaded_datasets())
    assert list_result["status"] == "success"
    handles = [d["handle"] for d in list_result["datasets"]]
    assert handle in handles


def test_release_removes_from_registry(dirty_csv):
    handle = json.loads(load_dataset(dirty_csv))["handle"]
    release_result = json.loads(release_dataset(handle))
    assert release_result["status"] == "success"
    # After release, handle should be gone from list
    list_result = json.loads(list_loaded_datasets())
    handles = [d["handle"] for d in list_result["datasets"]]
    assert handle not in handles


def test_release_unknown_handle_returns_error():
    result = json.loads(release_dataset("ds_doesnotexist"))
    assert "error" in result


def test_multiple_datasets_tracked_independently(dirty_csv):
    h1 = json.loads(load_dataset(dirty_csv))["handle"]
    h2 = json.loads(load_dataset(dirty_csv))["handle"]
    assert h1 != h2
    list_result = json.loads(list_loaded_datasets())
    handles = [d["handle"] for d in list_result["datasets"]]
    assert h1 in handles
    assert h2 in handles
    # Clean up
    release_dataset(h1)
    release_dataset(h2)


def test_load_missing_file_returns_error(tmp_path):
    result = json.loads(load_dataset(str(tmp_path / "nope.csv")))
    assert "error" in result


def test_list_empty_when_no_sessions():
    # Release any leftover handles from other tests (best-effort)
    import refinedata_mcp.logic.session as sess
    with sess._SESSION_LOCK:
        sess._SESSIONS.clear()
    result = json.loads(list_loaded_datasets())
    assert result["active_sessions"] == 0
    assert result["datasets"] == []
