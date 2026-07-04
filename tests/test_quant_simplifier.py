import json

import pytest

pytest.importorskip("polars")

from refinedata_mcp.logic.quant_simplifier import simplify_quantitative_data


def test_distributions_and_correlations(dirty_csv):
    result = json.loads(simplify_quantitative_data(dirty_csv))
    assert result["status"] == "success"
    assert "price" in result["distributions"]
    assert "volume" in result["distributions"]
    assert set(result["distributions"]["volume"]) == {"p25", "p50_median", "p75", "skewness"}


def test_no_numeric_columns_errors(tmp_path):
    import csv

    path = tmp_path / "text.csv"
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["name", "city"])
        writer.writerow(["a", "ankara"])
    result = json.loads(simplify_quantitative_data(str(path)))
    assert "error" in result
