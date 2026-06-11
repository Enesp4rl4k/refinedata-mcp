import polars as pl
import json
import os

def process_and_filter_data(file_path: str, output_path: str, handle_missing: str = "drop") -> str:
    """
    Cleans structural issues in a dataset using Polars for high performance.
    Handles missing values based on the strategy.
    """
    if not os.path.exists(file_path):
        return json.dumps({"error": f"File not found: {file_path}"})
        
    try:
        if file_path.endswith('.csv'):
            df = pl.read_csv(file_path)
        elif file_path.endswith('.parquet'):
            df = pl.read_parquet(file_path)
        else:
            return json.dumps({"error": "Unsupported file format. Use .csv or .parquet"})
            
        initial_rows = df.height
        
        # Remove perfect duplicates
        df = df.unique()
        
        # Handle missing data
        if handle_missing == "drop":
            df = df.drop_nulls()
        elif handle_missing == "ffill":
            df = df.fill_null(strategy="forward")
        elif handle_missing == "mean":
            # Only fill numeric columns with mean
            for col in df.columns:
                if df[col].dtype in pl.NUMERIC_DTYPES:
                    mean_val = df[col].mean()
                    df = df.with_columns(df[col].fill_null(mean_val))
                    
        final_rows = df.height
        
        # Save processed data
        if output_path.endswith('.csv'):
            df.write_csv(output_path)
        elif output_path.endswith('.parquet'):
            df.write_parquet(output_path)
            
        return json.dumps({
            "status": "success",
            "initial_rows": initial_rows,
            "final_rows": final_rows,
            "removed_rows": initial_rows - final_rows,
            "output_file": output_path
        })
    except Exception as e:
        return json.dumps({"error": str(e)})
