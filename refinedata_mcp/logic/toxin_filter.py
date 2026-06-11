from detoxify import Detoxify
import polars as pl
import json
import os

_detoxifier = None

def _get_detoxifier():
    global _detoxifier
    if _detoxifier is None:
        # Load the original model which is relatively lightweight
        _detoxifier = Detoxify('original')
    return _detoxifier

def filter_toxicity(file_path: str, output_path: str, text_column: str, threshold: float = 0.8) -> str:
    """
    Scans a text column for toxicity and removes rows exceeding the threshold.
    """
    if not os.path.exists(file_path):
        return json.dumps({"error": f"File not found: {file_path}"})
        
    try:
        model = _get_detoxifier()
        
        if file_path.endswith('.csv'):
            df = pl.read_csv(file_path)
        elif file_path.endswith('.parquet'):
            df = pl.read_parquet(file_path)
        else:
            return json.dumps({"error": "Unsupported file format."})
            
        if text_column not in df.columns:
            return json.dumps({"error": f"Column {text_column} not found."})
            
        initial_rows = df.height
        
        texts = df[text_column].fill_null("").to_list()
        
        # detoxify handles batching internally, but we can do simple iteration to avoid OOM for very large datasets
        is_safe = []
        for text in texts:
            if not text:
                is_safe.append(True)
                continue
            res = model.predict(text)
            if res['toxicity'] > threshold:
                is_safe.append(False)
            else:
                is_safe.append(True)
                
        df = df.with_columns(pl.Series(name="is_safe", values=is_safe))
        filtered_df = df.filter(pl.col("is_safe"))
        filtered_df = filtered_df.drop("is_safe")
        
        final_rows = filtered_df.height
        
        if output_path.endswith('.csv'):
            filtered_df.write_csv(output_path)
        elif output_path.endswith('.parquet'):
            filtered_df.write_parquet(output_path)
            
        return json.dumps({
            "status": "success",
            "initial_rows": initial_rows,
            "final_rows": final_rows,
            "removed_toxic_rows": initial_rows - final_rows,
            "output_file": output_path
        })
        
    except Exception as e:
        return json.dumps({"error": str(e)})
