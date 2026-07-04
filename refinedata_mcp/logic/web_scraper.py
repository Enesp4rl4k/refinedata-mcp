from io import StringIO

from refinedata_mcp import config
from refinedata_mcp.logic.io_utils import ToolError, tool_result, validate_output_path, write_frame
from refinedata_mcp.logic.net_utils import validate_url

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
)


@tool_result
def scrape_web(url: str, output_path: str = "scraped_data.csv") -> dict:
    """
    Connects to a URL, strips ads/scripts, extracts the largest HTML table,
    converts it to a structured DataFrame, and saves it. Requests to private/
    internal addresses are blocked (SSRF guard).
    """
    validate_output_path(output_path)
    validate_url(url)

    try:
        import requests
        from bs4 import BeautifulSoup
    except ImportError as exc:
        raise ToolError(
            'Web scraping needs the optional "scraping" dependencies. '
            'Install with: pip install "refinedata-mcp[scraping]"'
        ) from exc

    response = requests.get(
        url, headers={"User-Agent": _USER_AGENT}, timeout=config.HTTP_TIMEOUT
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()

    tables = soup.find_all("table")
    if not tables:
        text = soup.get_text(separator=" ", strip=True)
        return {
            "status": "partial_success",
            "message": "No tables found. Extracted raw text.",
            "raw_text_snippet": text[:500] + "...",
        }

    largest_table = max(tables, key=lambda t: len(t.find_all("tr")))

    import pandas as pd
    import polars as pl

    dfs = pd.read_html(StringIO(str(largest_table)))
    if not dfs:
        raise ToolError("Failed to parse the HTML table.")

    pdf = dfs[0]
    pdf.columns = pdf.columns.astype(str)
    df = pl.from_pandas(pdf)
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

    write_frame(df, output_path)
    return {
        "source_url": url,
        "rows_extracted": df.height,
        "columns_extracted": df.width,
        "output_file": output_path,
    }
