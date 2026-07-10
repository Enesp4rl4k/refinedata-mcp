"""Wiring tests: each @mcp.tool() must delegate to the right logic function
with the right arguments, in the right order. No extras required — the
underlying logic functions are monkeypatched out entirely.
"""
import pytest

pytest.importorskip("mcp")

from refinedata_mcp import server


def test_analyze_data_delegates(monkeypatch):
    calls = []
    monkeypatch.setattr(server, "analyze_big_data", lambda *a: calls.append(a))
    server.analyze_data("in.csv")
    assert calls == [("in.csv",)]


def test_process_data_delegates(monkeypatch):
    calls = []
    monkeypatch.setattr(
        server, "process_and_filter_data", lambda *a: calls.append(a)
    )
    server.process_data("in.csv", "out.csv", "ffill")
    assert calls == [("in.csv", "out.csv", "ffill")]


def test_anonymize_data_delegates(monkeypatch):
    calls = []
    monkeypatch.setattr(server, "anonymize_pii", lambda *a: calls.append(a))
    server.anonymize_data("in.csv", "out.csv", ["email"])
    assert calls == [("in.csv", "out.csv", ["email"])]


def test_filter_toxic_data_delegates(monkeypatch):
    calls = []
    monkeypatch.setattr(server, "filter_toxicity", lambda *a: calls.append(a))
    server.filter_toxic_data("in.csv", "out.csv", "comment", 0.5)
    assert calls == [("in.csv", "out.csv", "comment", 0.5)]


def test_simplify_quant_data_delegates(monkeypatch):
    calls = []
    monkeypatch.setattr(
        server, "simplify_quantitative_data", lambda *a: calls.append(a)
    )
    server.simplify_quant_data("in.csv")
    assert calls == [("in.csv",)]


def test_scrape_web_data_delegates(monkeypatch):
    calls = []
    monkeypatch.setattr(server, "scrape_web", lambda *a: calls.append(a))
    server.scrape_web_data("https://example.com", "out.csv")
    assert calls == [("https://example.com", "out.csv")]


def test_query_db_delegates(monkeypatch):
    calls = []
    monkeypatch.setattr(server, "query_database", lambda *a: calls.append(a))
    server.query_db("conn", "SELECT 1", "out.parquet")
    assert calls == [("conn", "SELECT 1", "out.parquet")]


def test_visualize_dataset_delegates(monkeypatch):
    calls = []
    monkeypatch.setattr(server, "visualize_data", lambda *a: calls.append(a))
    server.visualize_dataset("in.csv", "scatter", "x", "y")
    assert calls == [("in.csv", "scatter", "x", "y")]
