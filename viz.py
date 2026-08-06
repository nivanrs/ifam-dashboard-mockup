"""Shared chart styling — one place for the palette so all ~30 charts stay
consistent. Values are the dataviz skill's validated reference palette
(references/palette.md), used as-is (already CVD-checked, worst adjacent
delta 24.2 >> the 12 floor).
"""
import numpy as np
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
INK_MUTED = "#6b6864"      # 5.40:1 on SURFACE — was #898781 at 3.50:1, below WCAG AA
GRID = "#e1e0d9"
BASELINE = "#c3c2b7"

# Text-only accent. CATEGORICAL[0] is 4.30:1 on SURFACE, which is fine for a chart
# mark but fails AA for the scorecard comparison lines, which are real values a
# reader has to read. Charts keep the validated palette; text uses this.
ACCENT_TEXT = "#256abf"    # 5.26:1 on SURFACE

FONT_FAMILY = "system-ui, -apple-system, 'Segoe UI', sans-serif"

px.defaults.color_discrete_sequence = CATEGORICAL

# Series that must keep one colour wherever they appear, so a reader never has to
# re-learn the legend between pages. IFAM is always the blue.
SERIES_COLOUR = {"IFAM": CATEGORICAL[0], "NON IFAM": CATEGORICAL[1]}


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
    # automargin: the tight l/b margins above clip long tick labels on bar charts
    fig.update_xaxes(gridcolor=GRID, linecolor=BASELINE, tickfont=dict(color=INK_MUTED),
                     automargin=True)
    fig.update_yaxes(gridcolor=GRID, linecolor=BASELINE, tickfont=dict(color=INK_MUTED),
                     automargin=True)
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


def choropleth(geojson, df, color_col: str, *, height: int = 420,
               hover: list[str] | None = None, view: dict | None = None,
               pins: list[dict] | None = None) -> go.Figure:
    """Filled administrative polygons — the spec's "choropleth by administrative
    boundary" for the MAPS section.

    Reverses the sequential ramp for the two metrics where low is good, so dark
    always reads as "needs attention" rather than flipping meaning per chart.
    `pins` draws store markers on top; they sit above the fill so a store never
    disappears into a dark polygon.
    """
    scale = [c for _, c in SEQUENTIAL_BLUE]
    if color_col in ("Avg Delivery Days", "Damage Rate"):
        scale = scale[::-1]
    v = view or {"lat": -6.26, "lon": 106.81, "zoom": 8.6}
    fig = px.choropleth_map(
        df, geojson=geojson, locations="id", color=color_col,
        color_continuous_scale=scale, opacity=0.72,
        hover_name="name", hover_data=hover or [],
        center={"lat": v["lat"], "lon": v["lon"]}, zoom=v["zoom"], height=height,
    )
    fig.update_traces(marker_line_width=0.4, marker_line_color=SURFACE)

    for pin in pins or []:
        fig.add_trace(go.Scattermap(
            lat=[pin["lat"]], lon=[pin["lon"]], mode="markers+text",
            marker=dict(size=15, color=STATUS["critical"]),
            text=[pin["name"]], textposition="top right",
            textfont=dict(size=12, color=INK_PRIMARY),
            hovertemplate=f"<b>{pin['name']}</b><br>%{{lat:.4f}}, %{{lon:.4f}}<extra></extra>",
            showlegend=False, name=pin["name"],
        ))

    fig.update_layout(
        map_style="carto-positron",
        margin=dict(l=0, r=0, t=0, b=0),
        coloraxis_colorbar=dict(outlinewidth=0, thickness=12, title=""),
        paper_bgcolor=SURFACE,
        font=dict(family=FONT_FAMILY, color=INK_PRIMARY, size=13),
    )
    return fig


def wordcloud(df, *, height: int = 360) -> go.Figure:
    """Terms laid out as sized text, coloured by sentiment.

    ponytail: a scatter of text markers rather than the `wordcloud` package. That
    package renders a bitmap, needs Pillow, and cannot be hovered or recoloured;
    this stays vector, keeps the palette, and adds no dependency. Placement is a
    deterministic spiral, not a packing algorithm, so words never overlap even
    though they are not tightly nested.
    """
    d = df.sort_values("Mentions", ascending=False).reset_index(drop=True)
    n = len(d)
    # golden-angle spiral: even coverage without a collision test
    idx = np.arange(n)
    angle = idx * 2.39996
    radius = np.sqrt(idx / max(n - 1, 1))
    x, y = radius * np.cos(angle), radius * np.sin(angle)

    top = d["Mentions"].max()
    sizes = 13 + 27 * (d["Mentions"] / top) ** 0.7
    tone = {"positive": CATEGORICAL[1], "neutral": INK_MUTED, "negative": CATEGORICAL[5]}
    colours = [tone.get(t, INK_MUTED) for t in d["Sentiment"]]

    fig = go.Figure(go.Scatter(
        x=x, y=y, mode="text", text=d["Term"],
        textfont=dict(size=sizes.tolist(), color=colours, family=FONT_FAMILY),
        hovertext=[f"{t}: {m:,} mentions, {s}"
                   for t, m, s in zip(d["Term"], d["Mentions"], d["Sentiment"])],
        hoverinfo="text",
    ))
    fig.update_xaxes(visible=False, range=[-1.25, 1.25])
    fig.update_yaxes(visible=False, range=[-1.25, 1.25])
    fig = style(fig, height=height, show_legend=False)
    fig.update_layout(plot_bgcolor=SURFACE, margin=dict(l=4, r=4, t=8, b=4))
    return fig


def area(df, *, normalize: bool = False, height: int = 300) -> go.Figure:
    """Stacked area over time, one band per column after `period`.

    normalize=True turns it into a 100% composition chart, which answers "is the
    mix shifting" rather than "is the total growing". Both read off the same
    frame, so the volume and composition views can never disagree.
    """
    cols = [c for c in df.columns if c != "period"]
    d = df.copy()
    if normalize:
        total = d[cols].sum(axis=1).replace(0, float("nan"))
        for c in cols:
            d[c] = d[c] / total * 100

    fig = go.Figure()
    for i, c in enumerate(cols):
        colour = SERIES_COLOUR.get(c, CATEGORICAL[i % len(CATEGORICAL)])
        fig.add_trace(go.Scatter(
            x=d["period"], y=d[c], name=c, mode="lines", stackgroup="one",
            line=dict(width=0.6, color=colour), fillcolor=_rgba(colour, 0.78),
            hovertemplate=f"{c}: %{{y:,.1f}}" + ("%" if normalize else "") + "<extra></extra>",
        ))
    fig.update_layout(legend=dict(orientation="h", y=-0.2))
    if normalize:
        fig.update_yaxes(range=[0, 100], ticksuffix="%")
    return style(fig, height=height, show_legend=True)


def _rgba(hex_colour: str, alpha: float) -> str:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def combo(df, *, line_cols: list[str], height: int = 300) -> go.Figure:
    """IFAM vs non-IFAM bars with contribution / LY-index lines on a second axis.

    The spec asks for this shape on the Sales Tree headline metrics ("Combo Chart
    with total transaction of IFAM and non IFAM, with transaction contribution and
    LY index"). Bars are stacked so the total reads directly; the lines are
    percentages and indices, which share the right axis.
    """
    fig = go.Figure()
    for col in ("IFAM", "NON IFAM"):
        if col in df and df[col].abs().sum() > 0:
            fig.add_trace(go.Bar(x=df["period"], y=df[col], name=col,
                                 marker_color=SERIES_COLOUR[col]))
    for j, col in enumerate(line_cols):
        if col in df:
            fig.add_trace(go.Scatter(x=df["period"], y=df[col], name=col, yaxis="y2",
                                     mode="lines+markers",
                                     line=dict(color=CATEGORICAL[2 + j], width=2)))
    fig.update_layout(
        barmode="stack",
        yaxis2=dict(overlaying="y", side="right", showgrid=False,
                    tickfont=dict(color=INK_MUTED)),
        legend=dict(orientation="h", y=-0.18),
    )
    return style(fig, height=height, show_legend=True)


def sankey(labels: list[str], source: list[int], target: list[int], value: list[int],
           *, title: str = "", columns: list[int] | None = None) -> go.Figure:
    node_colors = [CATEGORICAL[i % len(CATEGORICAL)] for i in range(len(labels))]
    # ponytail: Plotly's auto column-assignment can bunch nodes when a link
    # skips a level (e.g. Sleeper -> Deleted bypassing Dormant), causing label
    # overlap. Pin x to reading order (one node per label = one column) so
    # there's nothing left to overlap; y is left to Plotly's auto-spacing.
    n = len(labels)
    if columns is None:
        # One node per label, so pinned x and a shared y can't collide.
        node_pos = dict(x=[min(0.001 + i / (n - 1) * 0.998, 0.999) for i in range(n)],
                        y=[0.5] * n)
        arrangement = "fixed"
    else:
        # Several nodes share a stage here, and their heights are proportional to
        # value, so a pinned y would let a large node sit on top of a small one.
        # Snap keeps them stacked and gap-separated within the column.
        last = max(columns)
        node_pos = dict(x=[min(0.001 + c / last * 0.998, 0.999) for c in columns])
        arrangement = "snap"
    fig = go.Figure(go.Sankey(
        arrangement=arrangement,
        node=dict(label=labels, color=node_colors, pad=22, thickness=16,
                  line=dict(color=BASELINE, width=0.5), **node_pos),
        link=dict(source=source, target=target, value=value, color="rgba(42,120,214,0.25)"),
    ))
    fig = style(fig, height=400, show_legend=False)
    fig.update_layout(font=dict(size=11))
    if title:
        fig.update_layout(title=dict(text=title, font=dict(size=14, color=INK_SECONDARY)))  # short labels still need the room at 7 columns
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
