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


def test_unsupported_plot_type_raises(dirty_csv):
    with pytest.raises(ValueError):
        visualize_data(dirty_csv, "nonsense", x_column="id")


def test_scatter_requires_both_columns(dirty_csv):
    with pytest.raises(ValueError):
        visualize_data(dirty_csv, "scatter", x_column="id")
