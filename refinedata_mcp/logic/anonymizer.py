from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine
import polars as pl
import json
import os

# Initialize engines globally to load models only once
# We load these lazily to avoid heavy startup times if PII tool is not used
_analyzer = None
_anonymizer = None

def _get_engines():
    global _analyzer, _anonymizer
    if _analyzer is None:
        _analyzer = AnalyzerEngine()
    if _anonymizer is None:
        _anonymizer = AnonymizerEngine()
    return _analyzer, _anonymizer

def anonymize_pii(file_path: str, output_path: str, text_columns: list) -> str:
    """
    Scans specified text columns for PII (Personally Identifiable Information)
    and masks them using Presidio NLP. Supports chunking via Polars.
    """
    if not os.path.exists(file_path):
        return json.dumps({"error": f"File not found: {file_path}"})
        
    try:
        analyzer, anonymizer = _get_engines()
        
        if file_path.endswith('.csv'):
            df = pl.read_csv(file_path)
        elif file_path.endswith('.parquet'):
            df = pl.read_parquet(file_path)
        else:
            return json.dumps({"error": "Unsupported file format."})
            
        total_anonymized_items = 0
        
        # Process each requested column
        for col in text_columns:
            if col not in df.columns:
                continue
                
            def anonymize_text(text):
                nonlocal total_anonymized_items
                if not text or not isinstance(text, str):
                    return text
                    
                results = analyzer.analyze(text=text, entities=[], language='en')
                if not results:
                    return text
                    
                total_anonymized_items += len(results)
                anonymized_result = anonymizer.anonymize(text=text, analyzer_results=results)
                return anonymized_result.text
            
            # Apply anonymization map
            df = df.with_columns(
                pl.col(col).map_elements(anonymize_text, return_dtype=pl.Utf8)
            )
            
        if output_path.endswith('.csv'):
            df.write_csv(output_path)
        elif output_path.endswith('.parquet'):
            df.write_parquet(output_path)
            
        return json.dumps({
            "status": "success",
            "anonymized_entities": total_anonymized_items,
            "output_file": output_path
        })
        
    except Exception as e:
        return json.dumps({"error": str(e)})
