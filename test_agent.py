import polars as pl
import os
import json
import numpy as np

from refinedata_mcp.logic.bigdata_analyzer import analyze_big_data
from refinedata_mcp.logic.processor import process_and_filter_data
from refinedata_mcp.logic.anonymizer import anonymize_pii
from refinedata_mcp.logic.toxin_filter import filter_toxicity
from refinedata_mcp.logic.quant_simplifier import simplify_quantitative_data

def create_dirty_data(filepath="test_data.csv"):
    print("--- 1. CREATING DIRTY DUMMY DATA ---")
    
    np.random.seed(42)
    # Generate somewhat realistic but skewed financial data
    prices = np.random.lognormal(mean=2.0, sigma=0.5, size=100)
    volumes = prices * np.random.uniform(10, 100, size=100)
    
    # Introduce NaNs (missing values)
    prices[10] = float('nan')
    prices[25] = float('nan')
    
    # PII and Text
    emails = ["john.doe@example.com" if i % 10 == 0 else "user@test.com" for i in range(100)]
    comments = ["Great service! The price is fine." for _ in range(100)]
    comments[5] = "I will kill you, you stupid idiot! I hate this!" # Toxic comment
    comments[15] = "Call me at 555-123-4567 or email john.doe@example.com" # PII comment
    
    df = pl.DataFrame({
        "id": range(100),
        "price": prices,
        "volume": volumes,
        "email": emails,
        "comment": comments
    })
    
    df.write_csv(filepath)
    print(f"Created {filepath} with 100 rows containing missing values, PII, and toxic text.")
    return filepath

def run_tests():
    test_file = create_dirty_data()
    
    print("\n--- 2. TESTING BIG DATA ANALYZER (DuckDB) ---")
    res1 = analyze_big_data(test_file)
    print("Result:", json.dumps(json.loads(res1), indent=2)[:300] + "...\n(Truncated for readability)")
    
    print("\n--- 3. TESTING QUANTITATIVE SIMPLIFIER (Percentiles & Correlation) ---")
    res2 = simplify_quantitative_data(test_file)
    print("Result:", json.dumps(json.loads(res2), indent=2))
    
    print("\n--- 4. TESTING PROCESSOR (Handling Missing Values) ---")
    clean_file = "clean_data.csv"
    res3 = process_and_filter_data(test_file, clean_file, handle_missing="mean")
    print("Result:", json.dumps(json.loads(res3), indent=2))
    
    print("\n--- 5. TESTING PII ANONYMIZER (Presidio NLP) ---")
    anon_file = "anon_data.csv"
    res4 = anonymize_pii(clean_file, anon_file, text_columns=["email", "comment"])
    print("Result:", json.dumps(json.loads(res4), indent=2))
    
    print("\n--- 6. TESTING TOXICITY FILTER (Detoxify HuggingFace) ---")
    safe_file = "safe_data.csv"
    res5 = filter_toxicity(anon_file, safe_file, text_column="comment", threshold=0.8)
    print("Result:", json.dumps(json.loads(res5), indent=2))
    
    print("\n--- FINAL CLEAN DATA PREVIEW (Rows 4-7 to see the filtered toxicity & masked PII) ---")
    final_df = pl.read_csv(safe_file)
    # Print a slice of the data to show that the toxic row (index 5) is gone, 
    # and PII (emails/phone numbers) are masked.
    print(json.dumps(final_df.slice(3, 5).to_dicts(), indent=2))

if __name__ == "__main__":
    run_tests()
