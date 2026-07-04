import json

import pytest

from refinedata_mcp.logic.web_scraper import scrape_web


def test_blocks_ssrf_before_any_network(tmp_path):
    # No requests dependency needed: the SSRF guard rejects the URL first.
    out = str(tmp_path / "o.csv")
    result = json.loads(scrape_web("http://127.0.0.1/data", out))
    assert "error" in result


def test_bad_output_format_errors(tmp_path):
    out = str(tmp_path / "o.txt")
    result = json.loads(scrape_web("https://example.com", out))
    assert "error" in result


def test_scrape_table_success(tmp_path, monkeypatch):
    pytest.importorskip("requests")
    pytest.importorskip("bs4")
    pytest.importorskip("pandas")
    pytest.importorskip("lxml")
    pytest.importorskip("polars")
    import requests

    html = (
        "<html><body><table>"
        "<tr><th>Col A</th><th>Col B</th></tr>"
        "<tr><td>1</td><td>2</td></tr>"
        "<tr><td>3</td><td>4</td></tr>"
        "</table></body></html>"
    )

    class _Resp:
        text = html

        def raise_for_status(self):
            pass

    monkeypatch.setattr(requests, "get", lambda *a, **k: _Resp())
    out = str(tmp_path / "scraped.csv")
    result = json.loads(scrape_web("https://example.com/data", out))
    assert result["status"] == "success"
    assert result["rows_extracted"] == 2
    assert result["columns_extracted"] == 2
