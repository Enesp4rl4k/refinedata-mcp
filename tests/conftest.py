import csv

import pytest


@pytest.fixture
def dirty_csv(tmp_path):
    """A CSV with numeric columns (incl. a literal NaN and a null), text, PII
    and a toxic comment — written with the stdlib so duckdb-only tests don't
    need polars installed."""
    path = tmp_path / "data.csv"
    rows = []
    for i in range(20):
        if i == 5:
            price = "NaN"          # literal NaN -> DuckDB reads a NaN float
        elif i == 7:
            price = ""             # missing -> NULL
        else:
            price = round(1.0 + i * 0.5, 2)
        comment = "great service" if i != 3 else "i will kill you, you idiot"
        email = "john.doe@example.com" if i == 0 else "user@test.com"
        rows.append(
            {"id": i, "price": price, "volume": i * 10, "comment": comment, "email": email}
        )
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["id", "price", "volume", "comment", "email"]
        )
        writer.writeheader()
        writer.writerows(rows)
    return str(path)


@pytest.fixture
def out_csv(tmp_path):
    return str(tmp_path / "out.csv")
