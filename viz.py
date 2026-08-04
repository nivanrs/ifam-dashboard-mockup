"""Shared chart styling — one place for the palette so all ~30 charts stay
consistent. Values are the dataviz skill's validated reference palette
(references/palette.md), used as-is (already CVD-checked, worst adjacent
delta 24.2 >> the 12 floor).
"""
import plotly.graph_objects as go
import plotly.express as px

# Categorical, fixed order — never cycle/reassign per filter
CATEGORICAL = ["#2a78d6", "#1baf7a", "#eda100", "#008300", "#4a3aa7", "#e34948", "#e87ba4", "#eb6834"]

# Sequential blue ramp, 100->700, for heatmaps / magnitude
SEQUENTIAL_BLUE = [
    (0.0, "#cde2fb"), (0.15, "#b7d3f6"), (0.30, "#9ec5f4"), (0.45, "#86b6ef"),
    (0.55, "#6da7ec"), (0.65, "#5598e7"), (0.75, "#3987e5"), (0.82, "#2a78d6"),
    (0.90, "#256abf"), (0.95, "#1c5cab"), (1.0, "#0d366b"),
]

STATUS = {"good": "#0ca30c", "warning": "#fab219", "serious": "#ec835a", "critical": "#d03b3b"}

SURFACE = "#fcfcfb"
PAGE = "#f9f9f7"
INK_PRIMARY = "#0b0b0b"
INK_SECONDARY = "#52514e"
INK_MUTED = "#898781"
GRID = "#e1e0d9"
BASELINE = "#c3c2b7"

FONT_FAMILY = "system-ui, -apple-system, 'Segoe UI', sans-serif"

px.defaults.color_discrete_sequence = CATEGORICAL


def style(fig: go.Figure, *, height: int = 320, show_legend: bool | None = None) -> go.Figure:
    """Apply the shared chrome (surface, ink, gridlines, thin recessive axes)."""
    fig.update_layout(
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(family=FONT_FAMILY, color=INK_PRIMARY, size=13),
        margin=dict(l=8, r=8, t=36, b=8),
        height=height,
        hoverlabel=dict(bgcolor=SURFACE, font_color=INK_PRIMARY, bordercolor=BASELINE),
    )
    if show_legend is not None:
        fig.update_layout(showlegend=show_legend)
    fig.update_xaxes(gridcolor=GRID, linecolor=BASELINE, tickfont=dict(color=INK_MUTED))
    fig.update_yaxes(gridcolor=GRID, linecolor=BASELINE, tickfont=dict(color=INK_MUTED))
    return fig


def funnel(stages: list[str], values: list[float], title: str = "") -> go.Figure:
    fig = go.Figure(go.Funnel(
        y=stages, x=values,
        marker=dict(color=CATEGORICAL[0]),
        textinfo="value+percent initial",
        connector=dict(line=dict(color=GRID, width=1)),
    ))
    if title:
        fig.update_layout(title=dict(text=title, font=dict(size=14, color=INK_SECONDARY)))
    return style(fig, show_legend=False)


def sankey(labels: list[str], source: list[int], target: list[int], value: list[int]) -> go.Figure:
    node_colors = [CATEGORICAL[i % len(CATEGORICAL)] for i in range(len(labels))]
    # ponytail: Plotly's auto column-assignment can bunch nodes when a link
    # skips a level (e.g. Sleeper -> Deleted bypassing Dormant), causing label
    # overlap. Pin x to reading order (one node per label = one column) so
    # there's nothing left to overlap; y is left to Plotly's auto-spacing.
    n = len(labels)
    xs = [min(0.001 + i / (n - 1) * 0.998, 0.999) for i in range(n)]
    fig = go.Figure(go.Sankey(
        arrangement="fixed",  # "snap" ignores our x hints and re-bunches nodes
        node=dict(label=labels, color=node_colors, pad=22, thickness=16,
                  line=dict(color=BASELINE, width=0.5), x=xs,
                  y=[0.5] * n),
        link=dict(source=source, target=target, value=value, color="rgba(42,120,214,0.25)"),
    ))
    fig = style(fig, height=400, show_legend=False)
    fig.update_layout(font=dict(size=11))  # short labels still need the room at 7 columns
    return fig


def fmt_num(v: float) -> str:
    """12400 -> '12.4K', 1_240_000 -> '1.2M' (ponytail: one tiny abbreviator,
    not a formatting library, for KPI-tile readability)."""
    v = float(v)
    for divisor, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(v) >= divisor:
            return f"{v / divisor:,.1f}{suffix}"
    return f"{v:,.0f}"


def fmt_idr(v: float) -> str:
    return f"Rp {fmt_num(v)}"


def heatmap(df, title: str = "") -> go.Figure:
    fig = go.Figure(go.Heatmap(
        z=df.values, x=[str(c) for c in df.columns], y=[str(i) for i in df.index],
        colorscale=SEQUENTIAL_BLUE, colorbar=dict(outlinewidth=0, thickness=12),
    ))
    if title:
        fig.update_layout(title=dict(text=title, font=dict(size=14, color=INK_SECONDARY)))
    return style(fig, show_legend=False)
