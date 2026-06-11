import polars as pl
import json
import os

def simplify_quantitative_data(file_path: str) -> str:
    """
    Simplifies quantitative data for LLMs to prevent hallucinations.
    Instead of raw numbers, it returns percentiles, distributions, and a correlation matrix.
    """
    if not os.path.exists(file_path):
        return json.dumps({"error": f"File not found: {file_path}"})
        
    try:
        if file_path.endswith('.csv'):
            df = pl.read_csv(file_path)
        elif file_path.endswith('.parquet'):
            df = pl.read_parquet(file_path)
        else:
            return json.dumps({"error": "Unsupported file format."})
            
        # Select only numeric columns
        numeric_cols = [col for col in df.columns if df[col].dtype in pl.NUMERIC_DTYPES]
        if not numeric_cols:
            return json.dumps({"error": "No numeric columns found for quantitative analysis."})
            
        df_numeric = df.select(numeric_cols).drop_nulls()
        
        # 1. Calculate Percentiles (Distribution shape)
        percentiles_result = {}
        for col in numeric_cols:
            percentiles_result[col] = {
                "p25": df_numeric[col].quantile(0.25),
                "p50_median": df_numeric[col].quantile(0.50),
                "p75": df_numeric[col].quantile(0.75),
                "skewness": df_numeric[col].skew()
            }
            
        # 2. Correlation Matrix
        corr_matrix = {}
        if len(numeric_cols) > 1:
            for i, col1 in enumerate(numeric_cols):
                corr_matrix[col1] = {}
                for j, col2 in enumerate(numeric_cols):
                    if i < j: # Only upper triangle to save space and context window
                        corr = df_numeric.select(pl.corr(col1, col2)).item()
                        if corr is not None:
                            corr_matrix[col1][col2] = round(corr, 3)
                            
        return json.dumps({
            "status": "success",
            "file": file_path,
            "distributions": percentiles_result,
            "significant_correlations": corr_matrix,
            "message": "Quantitative data simplified. Provide these moments and correlations to the LLM instead of raw rows."
        }, indent=2)
        
    except Exception as e:
        return json.dumps({"error": str(e)})
