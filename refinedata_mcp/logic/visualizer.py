import io

from mcp.server.fastmcp import Image

from refinedata_mcp.logic.io_utils import load_frame


def visualize_data(
    file_path: str,
    plot_type: str,
    x_column: str | None = None,
    y_column: str | None = None,
) -> Image:
    """
    Generates a statistical plot (heatmap, scatter, boxplot, bar) using Seaborn
    and returns it as an MCP Image so it renders directly in the client UI.
    """
    try:
        import matplotlib
        matplotlib.use("Agg")  # headless backend: the MCP server has no display
        import matplotlib.pyplot as plt
        import seaborn as sns
    except ImportError as exc:
        raise ValueError(
            'Visualization needs the optional "viz" dependencies. '
            'Install with: pip install "refinedata-mcp[viz]"'
        ) from exc

    df = load_frame(file_path)
    pdf = df.to_pandas()

    plt.figure(figsize=(10, 6))
    sns.set_theme(style="whitegrid")

    try:
        if plot_type == "scatter":
            if not x_column or not y_column:
                raise ValueError("x_column and y_column are required for scatter plot.")
            sns.scatterplot(data=pdf, x=x_column, y=y_column)
            plt.title(f"Scatter Plot: {x_column} vs {y_column}")

        elif plot_type == "boxplot":
            if not x_column:
                raise ValueError("x_column is required for boxplot.")
            sns.boxplot(data=pdf, x=x_column, y=y_column)
            plt.title(f"Boxplot of {x_column}" + (f" by {y_column}" if y_column else ""))

        elif plot_type == "heatmap":
            numeric_pdf = pdf.select_dtypes(include=["number"])
            sns.heatmap(numeric_pdf.corr(), annot=True, cmap="coolwarm", fmt=".2f")
            plt.title("Correlation Heatmap")

        elif plot_type == "bar":
            if not x_column:
                raise ValueError("x_column is required for bar plot.")
            if not y_column:
                val_counts = pdf[x_column].value_counts().reset_index()
                val_counts.columns = [x_column, "count"]
                sns.barplot(data=val_counts, x=x_column, y="count")
                plt.title(f"Distribution of {x_column}")
            else:
                sns.barplot(data=pdf, x=x_column, y=y_column)
                plt.title(f"Bar Plot: {x_column} vs {y_column}")
        else:
            raise ValueError(
                f"Unsupported plot type: {plot_type}. Use scatter, boxplot, heatmap, or bar."
            )

        plt.tight_layout()
        buf = io.BytesIO()
        plt.savefig(buf, format="png", dpi=150)
        plt.close()
        buf.seek(0)
        return Image(data=buf.read(), format="png")
    except Exception as exc:
        plt.close("all")  # avoid leaking the open figure when plotting fails
        raise ValueError(f"Visualization failed: {exc}") from exc
