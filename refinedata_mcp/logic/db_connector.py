import duckdb
import json
import os

def query_database(connection_string: str, query: str, output_path: str = "db_output.parquet") -> str:
    """
    Connects to a PostgreSQL or SQLite database using DuckDB.
    Executes a query and streams the result directly to a Parquet/CSV file out-of-core.
    """
    try:
        con = duckdb.connect(database=':memory:')
        
        # Handle postgres connection
        if "postgres" in connection_string.lower() or "postgresql" in connection_string.lower():
            con.execute("INSTALL postgres; LOAD postgres;")
            con.execute(f"ATTACH '{connection_string}' AS external_db (TYPE POSTGRES);")
        # Handle sqlite connection
        elif connection_string.endswith('.db') or connection_string.endswith('.sqlite'):
            con.execute("INSTALL sqlite; LOAD sqlite;")
            con.execute(f"ATTACH '{connection_string}' AS external_db (TYPE SQLITE);")
            
        # Extract to file directly
        if output_path.endswith('.csv'):
            copy_query = f"COPY ({query}) TO '{output_path}' (HEADER, DELIMITER ',');"
        else:
            copy_query = f"COPY ({query}) TO '{output_path}' (FORMAT PARQUET);"
            
        con.execute(copy_query)
        
        count_query = f"SELECT COUNT(*) FROM '{output_path}'"
        row_count = con.execute(count_query).fetchone()[0]
        
        return json.dumps({
            "status": "success",
            "message": "Query executed and data extracted out-of-core.",
            "rows_extracted": row_count,
            "output_file": output_path
        })
        
    except Exception as e:
        return json.dumps({"error": f"Database query failed: {str(e)}"})
