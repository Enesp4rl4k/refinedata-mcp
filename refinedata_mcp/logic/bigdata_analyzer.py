import polars as pl
import duckdb
import json
import os

def analyze_big_data(file_path: str) -> str:
    """
    Analyzes a large CSV or Parquet file using DuckDB (for memory efficiency) and Polars.
    Extracts row counts, column types, and basic statistics for numeric columns.
    """
    if not os.path.exists(file_path):
        return json.dumps({"error": f"File not found: {file_path}"})
    
    file_ext = os.path.splitext(file_path)[1].lower()
    
    try:
        con = duckdb.connect(database=':memory:')
        
        # Build the table reference based on file type
        if file_ext == '.csv':
            table_ref = f"read_csv_auto('{file_path}')"
        elif file_ext == '.parquet':
            table_ref = f"read_parquet('{file_path}')"
        else:
            return json.dumps({"error": f"Unsupported file type: {file_ext}. Use .csv or .parquet"})
        
        # 1. Get Row Count
        count_res = con.execute(f"SELECT COUNT(*) FROM {table_ref}").fetchone()
        row_count = count_res[0] if count_res else 0
        
        # 2. Get Column Schema
        schema_res = con.execute(f"DESCRIBE SELECT * FROM {table_ref}").fetchall()
        columns = [{"name": row[0], "type": row[1]} for row in schema_res]
        
        numeric_cols = [col["name"] for col in columns if "INT" in col["type"].upper() or "DOUBLE" in col["type"].upper() or "FLOAT" in col["type"].upper()]
        
        stats = {}
        
        # 3. Calculate advanced stats for numeric columns using DuckDB
        if numeric_cols:
            select_clauses = []
            for col in numeric_cols:
                select_clauses.append(f"AVG({col}) AS avg_{col}")
                select_clauses.append(f"MIN({col}) AS min_{col}")
                select_clauses.append(f"MAX({col}) AS max_{col}")
                select_clauses.append(f"STDDEV({col}) AS std_{col}")
                # Skewness approximate calculation could be done, but for simplicity and safety across duckdb versions, we stick to basic moments.
            
            if select_clauses:
                stats_query = f"SELECT {', '.join(select_clauses)} FROM {table_ref}"
                stats_res = con.execute(stats_query).fetchone()
                
                # Format the results
                idx = 0
                for col in numeric_cols:
                    stats[col] = {
                        "mean": float(stats_res[idx]) if stats_res[idx] is not None else None,
                        "min": float(stats_res[idx+1]) if stats_res[idx+1] is not None else None,
                        "max": float(stats_res[idx+2]) if stats_res[idx+2] is not None else None,
                        "stddev": float(stats_res[idx+3]) if stats_res[idx+3] is not None else None,
                    }
                    idx += 4
                    
        result = {
            "status": "success",
            "file": file_path,
            "row_count": row_count,
            "column_count": len(columns),
            "schema": columns,
            "numeric_statistics": stats
        }
        
        return json.dumps(result, indent=2)
        
    except Exception as e:
        return json.dumps({"error": str(e)})

# Example usage (for local testing):
# if __name__ == "__main__":
#     print(analyze_big_data("sample.csv"))
