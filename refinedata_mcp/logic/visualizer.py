"""Visualization tool — Seaborn/Matplotlib (Image) or Plotly (HTML string).

Supports plot types: scatter, boxplot, heatmap, bar, histogram.
Default output_format="image" returns an MCP Image (PNG).
Set output_format="html" to get an interactive Plotly chart as an HTML string
(requires: pip install "refinedata-mcp[viz]" + plotly).
"""
import io
import json

from mcp.server.fastmcp import Image

from refinedata_mcp.logic.io_utils import ToolError, load_frame
from refinedata_mcp.logging_utils import get_logger

logger = get_logger(__name__)

_VALID_PLOT_TYPES = ("scatter", "boxplot", "heatmap", "bar", "histogram")
_VALID_FORMATS = ("image", "html")


def visualize_data(
    file_path: str,
    plot_type: str,
    x_column: str | None = None,
    y_column: str | None = None,
    output_format: str = "image",
) -> Image | str:
    """Generates a statistical plot and returns it as an image or interactive HTML.

    Use this tool when you want to visually inspect a dataset's distribution or
    relationships between columns.

    Args:
        file_path: Path to a .csv or .parquet file.
        plot_type: One of "scatter", "boxplot", "heatmap", "bar", "histogram".
        x_column: Column for the x-axis (required for scatter, boxplot, bar, histogram).
        y_column: Column for the y-axis (optional; required for scatter).
        output_format: "image" (PNG via Seaborn, default) or "html" (interactive Plotly).

    Returns:
        An MCP Image on success (image mode), an HTML string (html mode),
        or a JSON error string on failure.
    """
    try:
        return _render_plot(file_path, plot_type, x_column, y_column, output_format)
    except ToolError as exc:
        logger.warning("visualize_data: %s", exc)
        return json.dumps({"error": str(exc)})
    except Exception as exc:
        logger.exception("visualize_data failed")
        return json.dumps({"error": str(exc)})


def _render_plot(
    file_path: str,
    plot_type: str,
    x_column: str | None,
    y_column: str | None,
    output_format: str,
) -> Image | str:
    """Inner renderer — raises ToolError on validation failures."""
    if plot_type not in _VALID_PLOT_TYPES:
        raise ToolError(
            f"Unsupported plot type '{plot_type}'. Use one of {_VALID_PLOT_TYPES}."
        )
    if output_format not in _VALID_FORMATS:
        raise ToolError(
            f"Unknown output_format '{output_format}'. Use 'image' or 'html'."
        )

    df = load_frame(file_path)

    if output_format == "html":
        return _render_plotly(df, plot_type, x_column, y_column)
    return _render_seaborn(df, plot_type, x_column, y_column)


# ---------------------------------------------------------------------------
# Seaborn / Matplotlib renderer — returns MCP Image (PNG)
# ---------------------------------------------------------------------------

def _render_seaborn(df, plot_type: str, x_column: str | None, y_column: str | None) -> Image:
    try:
        import matplotlib
        matplotlib.use("Agg")  # headless backend: the MCP server has no display
        import matplotlib.pyplot as plt
        import seaborn as sns
    except ImportError as exc:
        raise ToolError(
            'Visualization needs the optional "viz" dependencies. '
            'Install with: pip install "refinedata-mcp[viz]"'
        ) from exc

    pdf = df.to_pandas()
    plt.figure(figsize=(10, 6))
    sns.set_theme(style="whitegrid")

    try:
        if plot_type == "scatter":
            if not x_column or not y_column:
                raise ToolError("x_column and y_column are required for scatter plot.")
            sns.scatterplot(data=pdf, x=x_column, y=y_column)
            plt.title(f"Scatter Plot: {x_column} vs {y_column}")

        elif plot_type == "boxplot":
            if not x_column:
                raise ToolError("x_column is required for boxplot.")
            sns.boxplot(data=pdf, x=x_column, y=y_column)
            plt.title(f"Boxplot of {x_column}" + (f" by {y_column}" if y_column else ""))

        elif plot_type == "heatmap":
            numeric_pdf = pdf.select_dtypes(include=["number"])
            if numeric_pdf.empty:
                raise ToolError("No numeric columns found for heatmap.")
            sns.heatmap(numeric_pdf.corr(), annot=True, cmap="coolwarm", fmt=".2f")
            plt.title("Correlation Heatmap")

        elif plot_type == "bar":
            if not x_column:
                raise ToolError("x_column is required for bar plot.")
            if not y_column:
                val_counts = pdf[x_column].value_counts().reset_index()
                val_counts.columns = [x_column, "count"]
                sns.barplot(data=val_counts, x=x_column, y="count")
                plt.title(f"Distribution of {x_column}")
            else:
                sns.barplot(data=pdf, x=x_column, y=y_column)
                plt.title(f"Bar Plot: {x_column} vs {y_column}")

        elif plot_type == "histogram":
            if not x_column:
                raise ToolError("x_column is required for histogram.")
            sns.histplot(data=pdf, x=x_column, kde=True)
            plt.title(f"Histogram of {x_column}")

        plt.tight_layout()
        buf = io.BytesIO()
        plt.savefig(buf, format="png", dpi=150)
        plt.close()
        buf.seek(0)
        return Image(data=buf.read(), format="png")

    except ToolError:
        plt.close("all")
        raise
    except Exception as exc:
        plt.close("all")
        raise ToolError(f"Visualization failed: {exc}") from exc


# ---------------------------------------------------------------------------
# Plotly renderer — returns interactive HTML string
# ---------------------------------------------------------------------------

def _render_plotly(df, plot_type: str, x_column: str | None, y_column: str | None) -> str:
    try:
        import plotly.express as px
    except ImportError as exc:
        raise ToolError(
            'Interactive HTML plots require plotly. '
            'Install with: pip install plotly'
        ) from exc

    pdf = df.to_pandas()

    if plot_type == "scatter":
        if not x_column or not y_column:
            raise ToolError("x_column and y_column are required for scatter plot.")
        fig = px.scatter(pdf, x=x_column, y=y_column,
                         title=f"Scatter: {x_column} vs {y_column}")

    elif plot_type == "boxplot":
        if not x_column:
            raise ToolError("x_column is required for boxplot.")
        fig = px.box(pdf, x=x_column, y=y_column,
                     title=f"Boxplot of {x_column}")

    elif plot_type == "heatmap":
        import plotly.graph_objects as go
        numeric_pdf = pdf.select_dtypes(include=["number"])
        if numeric_pdf.empty:
            raise ToolError("No numeric columns found for heatmap.")
        corr = numeric_pdf.corr()
        fig = go.Figure(data=go.Heatmap(
            z=corr.values.tolist(),
            x=corr.columns.tolist(),
            y=corr.index.tolist(),
            colorscale="RdBu",
            zmid=0,
        ))
        fig.update_layout(title="Correlation Heatmap")

    elif plot_type == "bar":
        if not x_column:
            raise ToolError("x_column is required for bar plot.")
        if not y_column:
            val_counts = pdf[x_column].value_counts().reset_index()
            val_counts.columns = [x_column, "count"]
            fig = px.bar(val_counts, x=x_column, y="count",
                         title=f"Distribution of {x_column}")
        else:
            fig = px.bar(pdf, x=x_column, y=y_column,
                         title=f"Bar: {x_column} vs {y_column}")

    elif plot_type == "histogram":
        if not x_column:
            raise ToolError("x_column is required for histogram.")
        fig = px.histogram(pdf, x=x_column, marginal="box",
                           title=f"Histogram of {x_column}")

    else:
        raise ToolError(f"Unsupported plot type '{plot_type}'.")

    return fig.to_html(full_html=False, include_plotlyjs="cdn")
