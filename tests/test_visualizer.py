import json

import pytest

pytest.importorskip("matplotlib")
pytest.importorskip("seaborn")
pytest.importorskip("pandas")
pytest.importorskip("polars")
pytest.importorskip("pyarrow")

from mcp.server.fastmcp import Image

from refinedata_mcp.logic.visualizer import visualize_data


def test_heatmap_returns_image(dirty_csv):
    img = visualize_data(dirty_csv, "heatmap")
    assert isinstance(img, Image)


def test_bar_distribution_returns_image(dirty_csv):
    img = visualize_data(dirty_csv, "bar", x_column="id")
    assert isinstance(img, Image)


def test_scatter_returns_image(dirty_csv):
    img = visualize_data(dirty_csv, "scatter", x_column="id", y_column="price")
    assert isinstance(img, Image)


def test_boxplot_returns_image(dirty_csv):
    img = visualize_data(dirty_csv, "boxplot", x_column="price")
    assert isinstance(img, Image)


# After the A1 fix, errors return JSON strings instead of raising exceptions.

def test_unsupported_plot_type_returns_error(dirty_csv):
    result = visualize_data(dirty_csv, "nonsense", x_column="id")
    assert isinstance(result, str)
    parsed = json.loads(result)
    assert "error" in parsed


def test_scatter_missing_y_column_returns_error(dirty_csv):
    result = visualize_data(dirty_csv, "scatter", x_column="id")
    assert isinstance(result, str)
    parsed = json.loads(result)
    assert "error" in parsed


def test_bar_missing_x_column_returns_error(dirty_csv):
    result = visualize_data(dirty_csv, "bar")
    assert isinstance(result, str)
    parsed = json.loads(result)
    assert "error" in parsed


def test_histogram_returns_image(dirty_csv):
    img = visualize_data(dirty_csv, "histogram", x_column="price")
    assert isinstance(img, Image)


def test_histogram_missing_x_returns_error(dirty_csv):
    result = visualize_data(dirty_csv, "histogram")
    assert isinstance(result, str)
    parsed = json.loads(result)
    assert "error" in parsed


def test_invalid_output_format_returns_error(dirty_csv):
    result = visualize_data(dirty_csv, "bar", x_column="id", output_format="pdf")
    assert isinstance(result, str)
    parsed = json.loads(result)
    assert "error" in parsed


def test_missing_file_returns_error(tmp_path):
    result = visualize_data(str(tmp_path / "nonexistent.csv"), "heatmap")
    assert isinstance(result, str)
    parsed = json.loads(result)
    assert "error" in parsed
