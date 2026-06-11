import polars as pl
import matplotlib.pyplot as plt
import seaborn as sns
import io
import json
import os
from mcp.server.fastmcp import Image

def visualize_data(file_path: str, plot_type: str, x_column: str = None, y_column: str = None) -> Image:
    """
    Generates a statistical plot (heatmap, scatter, boxplot, bar) using Seaborn.
    Returns the plot directly as an MCP Image object so it renders in Claude/Cursor UI.
    """
    if not os.path.exists(file_path):
        raise ValueError(f"File not found: {file_path}")
        
    try:
        if file_path.endswith('.csv'):
            df = pl.read_csv(file_path)
        elif file_path.endswith('.parquet'):
            df = pl.read_parquet(file_path)
        else:
            raise ValueError("Unsupported file format.")
            
        pdf = df.to_pandas()
        
        plt.figure(figsize=(10, 6))
        sns.set_theme(style="whitegrid")
        
        if plot_type == "scatter":
            if not x_column or not y_column:
                raise ValueError("x_column and y_column are required for scatter plot.")
            sns.scatterplot(data=pdf, x=x_column, y=y_column)
            plt.title(f"Scatter Plot: {x_column} vs {y_column}")
            
        elif plot_type == "boxplot":
            sns.boxplot(data=pdf, x=x_column, y=y_column)
            plt.title(f"Boxplot of {x_column}" + (f" by {y_column}" if y_column else ""))
            
        elif plot_type == "heatmap":
            numeric_pdf = pdf.select_dtypes(include=['number'])
            corr = numeric_pdf.corr()
            sns.heatmap(corr, annot=True, cmap="coolwarm", fmt=".2f")
            plt.title("Correlation Heatmap")
            
        elif plot_type == "bar":
            if not x_column:
                raise ValueError("x_column is required for bar plot.")
            if not y_column:
                val_counts = pdf[x_column].value_counts().reset_index()
                val_counts.columns = [x_column, 'count']
                sns.barplot(data=val_counts, x=x_column, y='count')
                plt.title(f"Distribution of {x_column}")
            else:
                sns.barplot(data=pdf, x=x_column, y=y_column)
                plt.title(f"Bar Plot: {x_column} vs {y_column}")
        else:
            raise ValueError(f"Unsupported plot type: {plot_type}. Use scatter, boxplot, heatmap, or bar.")
            
        plt.tight_layout()
        
        # Save to memory buffer
        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=150)
        plt.close()
        
        buf.seek(0)
        image_bytes = buf.read()
        
        # Return as MCP Image Object
        return Image(data=image_bytes, format="png")
        
    except Exception as e:
        raise ValueError(f"Visualization failed: {str(e)}")
