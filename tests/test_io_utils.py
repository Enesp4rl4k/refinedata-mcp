import json

import pytest

from refinedata_mcp import config
from refinedata_mcp.logic import io_utils
from refinedata_mcp.logic.io_utils import (
    ToolError,
    require_extra,
    tool_result,
    validate_output_path,
)


def test_tool_result_success_adds_status():
    @tool_result
    def f():
        return {"rows": 3}

    assert json.loads(f()) == {"rows": 3, "status": "success"}


def test_tool_result_preserves_explicit_status():
    @tool_result
    def f():
        return {"status": "partial_success", "note": "x"}

    assert json.loads(f())["status"] == "partial_success"


def test_tool_result_maps_toolerror():
    @tool_result
    def f():
        raise ToolError("bad input")

    assert json.loads(f()) == {"error": "bad input"}


def test_tool_result_maps_unexpected_exception():
    @tool_result
    def f():
        raise ValueError("boom")

    assert json.loads(f()) == {"error": "boom"}


@pytest.mark.parametrize("path", ["x.txt", "data.json", "noext"])
def test_validate_output_path_rejects_bad_ext(path):
    with pytest.raises(ToolError):
        validate_output_path(path)


@pytest.mark.parametrize("path", ["x.csv", "data.parquet"])
def test_validate_output_path_accepts_good_ext(path):
    validate_output_path(path)  # no raise


def test_require_extra_missing_gives_hint():
    with pytest.raises(ToolError) as exc:
        require_extra("definitely_missing_pkg_xyz", "pii")
    assert "refinedata-mcp[pii]" in str(exc.value)


def test_require_extra_present_returns_module():
    assert require_extra("json", "core") is not None


def test_sandbox_blocks_outside_path(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "WORKDIR", str(tmp_path))
    with pytest.raises(ToolError):
        io_utils.enforce_sandbox(str(tmp_path.parent / "escape.csv"))


def test_sandbox_allows_inside_path(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "WORKDIR", str(tmp_path))
    io_utils.enforce_sandbox(str(tmp_path / "ok.csv"))  # no raise


def test_load_frame_missing_file_raises():
    with pytest.raises(ToolError):
        io_utils.ensure_input("does_not_exist_12345.csv")
