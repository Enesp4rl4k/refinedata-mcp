import requests
from bs4 import BeautifulSoup
import polars as pl
import json
import os

def scrape_web(url: str, output_path: str = "scraped_data.csv") -> str:
    """
    Connects to a URL, strips ads/scripts, extracts the largest HTML table, 
    converts it to a structured DataFrame, and saves it.
    """
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Remove scripts and styles
        for script in soup(["script", "style", "nav", "footer", "header"]):
            script.decompose()
            
        # Find all tables
        tables = soup.find_all('table')
        if not tables:
            # Fallback to pure text extraction
            text = soup.get_text(separator=' ', strip=True)
            return json.dumps({
                "status": "partial_success",
                "message": "No tables found. Extracted raw text.",
                "raw_text_snippet": text[:500] + "..."
            })
            
        # Find the largest table (presumably the main data table)
        largest_table = max(tables, key=lambda t: len(t.find_all('tr')))
        
        # Parse table using Pandas (easier for HTML tables) and convert to Polars
        import pandas as pd
        from io import StringIO
        
        dfs = pd.read_html(StringIO(str(largest_table)))
        if not dfs:
            return json.dumps({"error": "Failed to parse the HTML table."})
            
        pdf = dfs[0]
        pdf.columns = pdf.columns.astype(str)
        df = pl.from_pandas(pdf)
        
        # Clean column names
        new_cols = [c.strip().lower().replace(" ", "_") for c in df.columns]
        df.columns = new_cols
        
        if output_path.endswith('.csv'):
            df.write_csv(output_path)
        elif output_path.endswith('.parquet'):
            df.write_parquet(output_path)
            
        return json.dumps({
            "status": "success",
            "source_url": url,
            "rows_extracted": df.height,
            "columns_extracted": df.width,
            "output_file": output_path
        })
        
    except Exception as e:
        return json.dumps({"error": f"Failed to scrape {url}: {str(e)}"})
