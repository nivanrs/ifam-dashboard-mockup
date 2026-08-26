"""Export the Streamlit mockup to one self-contained dashboard.html.

Run: python export_html.py   ->  dashboard.html (open in any browser, no server)

ponytail: reuses sample_data.py + viz.py as-is. Every figure is built by the
same code Streamlit runs, so charts can't drift between the two outputs.
Interactive widgets have no server here, so they're frozen at their default:
filters render disabled, the per-channel radio renders all four channels
stacked, FBT renders pairs/top-10, MAPS renders Transactions plus the full
table. Tabs are a CSS radio hack; one line of JS pokes Plotly to resize.
"""
import plotly.express as px
import plotly.graph_objects as go

import sample_data as sd
import viz

GRANULARITY = "Week"
START, END = sd.resolve_date_range(sd.DATE_PRESETS[3])

_first = True


def chart(fig):
    """Figure -> html fragment; the plotly.js bundle is embedded once."""
    global _first
    html = fig.to_html(full_html=False, include_plotlyjs=_first,
                       config={"responsive": True, "displayModeBar": False})
    _first = False
    return html


def _index(v):
    """Colour an index by which side of 100 it lands on. 100 is flat, so grey."""
    cls = "up" if v > 100 else "down" if v < 100 else "flat"
    return f'<span class="{cls}">{v}</span>'


def kpi(label, value):
    """A scorecard carrying a comparison to budget and to last year, as an index
    with 100 flat. Same numbers app.py renders, via sd.kpi_deltas.

    Renders as a draggable card with an editable value."""
    budget, ly = sd.kpi_deltas(label)
    parts = [] if budget is None else [f"Budget {_index(budget)}"]
    parts.append(f"LY {_index(ly)}")
    return card(label, value, " &middot; ".join(parts))


def bar_chart(fig, *, height=260, category_axis="x"):
    """A bar chart that keeps its own tick labels.

    Two defaults get in the way. Tick labels sit outside the shared tight margins
    unless the axes claim their own room, and a category whose labels look numeric
    ("0", "1", "2-3") is read as a number line, which drops every bar whose label
    is not a number. The caption above each chart names the measure, so the axis
    titles come off and that room goes to the ticks.
    """
    fig.update_layout(xaxis_title=None, yaxis_title=None)
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    if category_axis == "x":
        fig.update_xaxes(type="category")
    elif category_axis == "y":
        fig.update_yaxes(type="category")
    return viz.style(fig, height=height, show_legend=False)


def banner(text, kind="warn"):
    return f'<div class="banner {kind}">{text}</div>'



def row(*cells, weights=None):
    w = weights or [1] * len(cells)
    inner = "".join(f'<div class="col" style="flex:{k}">{c}</div>' for k, c in zip(w, cells))
    return f'<div class="row">{inner}</div>'


def kpis(*tiles):
    """Scorecard tiles as a draggable grid — card() already wraps each in .item."""
    return f'<div class="grid">{"".join(tiles)}</div>'


def cap(text, body=""):
    return f'<div class="cap">{text}</div>{body}'


def sec(title):
    """Section title. Mirrors app.py's section(): every block of tiles or charts says
    what it is, and the caption underneath carries the detail."""
    return f"<h3>{title}</h3>"


def drag(body: str) -> str:
    """Wrap any section content in a draggable card."""
    return (f'<div class="item"><div class="grip"><svg viewBox="0 0 16 16" fill="currentColor">'
            f'<circle cx="6" cy="3" r="1.8"/><circle cx="14" cy="3" r="1.8"/>'
            f'<circle cx="6" cy="9" r="1.8"/><circle cx="14" cy="9" r="1.8"/>'
            f'<circle cx="6" cy="15" r="1.8"/><circle cx="14" cy="15" r="1.8"/>'
            f'</svg></div>{body}</div>')


def table(df):
    return df.to_html(index=False, border=0, classes="tbl", escape=False)


def grid(items):
    """Wrap a list of content strings in draggable .item cards."""
    return f'<div class="grid">{"".join(items)}</div>'


def editable(value: str, editable: bool = True) -> str:
    """Wrap a KPI value so it can be edited inline when the page loads."""
    if not editable:
        return value
    return f'<span contenteditable="true" title="Click to edit">{value}</span>'


def card(label: str, value: str, delta: str = "") -> str:
    """A draggable KPI tile with an editable value."""
    v = editable(value)
    d = f'<div class="d">{delta}</div>' if delta else ""
    return (f'<div class="item"><div class="grip"><svg viewBox="0 0 16 16" fill="currentColor">'
            f'<circle cx="6" cy="3" r="1.8"/><circle cx="14" cy="3" r="1.8"/>'
            f'<circle cx="6" cy="9" r="1.8"/><circle cx="14" cy="9" r="1.8"/>'
            f'<circle cx="6" cy="15" r="1.8"/><circle cx="14" cy="15" r="1.8"/>'
            f'</svg></div><div class="kpi"><div class="l">{label}</div>'
            f'<div class="v">{v}</div>{d}</div></div>')


def over_time(dim, base, label, others=()):
    """Totals and composition over the window. The static export renders the first
    split; the app offers the rest."""
    df = sd.split_series(dim, START, END, GRANULARITY, base=base)
    extra = f" (the app also splits by {', '.join(others)})" if others else ""
    return ("".join([
        sec(label),
        cap(f"Split by {dim.lower()}{extra}"),
        row(cap("Total", chart(viz.area(df, height=300))),
            cap("Composition", chart(viz.area(df, normalize=True, height=300)))),
    ]))


# ---------------------------------------------------------------- tab bodies
def sales_scorecards(k):
    """The eight sales tiles. Rendered once per scope, on the Sales Tree tab only."""
    return kpis(
        kpi("Sales", viz.fmt_idr(k["sales_actual"])),
        kpi("Visitors", viz.fmt_num(k["visitors"])),
        kpi("Transactions", viz.fmt_num(k["transactions"])),
        kpi("Items Sold", viz.fmt_num(k["items_sold"])),
    ) + kpis(
        kpi("Conversion Rate", f"{k['conversion_rate']:.1f}%"),
        kpi("Average Check", viz.fmt_idr(k["avg_check"])),
        kpi("Average Basket Size", f"{k['avg_basket']:.2f}"),
        kpi("Average Price per Item", viz.fmt_idr(k["avg_price_item"])),
    )


def target_metrics(actual, target, fmt=viz.fmt_idr):
    """Read-off row for a chart carrying a target line. Mirrors app.py."""
    a, t = float(actual.sum()), float(target.sum())
    hit = int((actual >= target).sum())
    return kpis(
        kpi("Actual", fmt(a)),
        kpi("Target", fmt(t)),
        kpi("Attainment", f"{a / t * 100:.1f}%"),
        kpi("Periods on/above target", f"{hit} of {len(actual)}"),
    )


def tab_general():
    k = sd.sales_tree_kpis()
    # static export has no widget: renders the first combo metric, the app offers all six
    cdf = sd.combo_series("Sales", START, END, GRANULARITY)
    sales_combo = viz.combo(cdf, line_cols=["Contribution %", "LY Index"], height=320)

    tr = sd.trend_series(START, END, GRANULARITY)
    trend = go.Figure()
    trend.add_trace(go.Scatter(x=tr["period"], y=tr["Actual"], name="Actual",
                               line=dict(color=viz.CATEGORICAL[0], width=2)))
    trend.add_trace(go.Scatter(x=tr["period"], y=tr["Budget"], name="Budget",
                               line=dict(color=viz.INK_MUTED, width=2, dash="dot")))

    return "".join([
        "<h2>General Marketing / Sales Tree</h2>",
        # static export has no widget: renders the All customers scope, the app also
        # offers IFAM members only on the same tiles
        sec("Sales scorecards"),
        cap("Scope: All customers"),
        sales_scorecards(k),
        sec("IFAM vs non-IFAM"),
        cap("Sales", chart(sales_combo)),
        sec("Sales vs Budget"),
        cap(f"{START:%d %b} to {END:%d %b}, by {GRANULARITY}"),
        target_metrics(tr["Actual"], tr["Budget"]),
        chart(viz.style(trend, height=280, show_legend=True)),
        over_time("Category", 8.4e9, "Sales over time",
                  ("Channel", "Store", "Region")),
    ])


def tab_ifam():
    """Everything keyed on IFAM number: behaviour and value, then profile."""
    import pandas as pd
    k = sd.sales_tree_kpis()
    h = sd.ifam_member_health()
    sk = sd.lifecycle_sankey()
    nvr = sd.new_vs_returning()
    active_split = viz.area(
        sd.split_series("Active Member Type", START, END, GRANULARITY,
                        base=float(nvr["Customers"].sum())), height=260)
    adf = pd.DataFrame({
        "Status": ["Active", "Sleeper (6–12m)", "Dormant (12m+)", "Never Active", "Deleted"],
        "Members": [h["active"], h["sleeper_band"], h["dormant"],
                    h["never_active"], h["deleted"]],
    })
    act = px.pie(adf, names="Status", values="Members", hole=0.55,
                 color_discrete_sequence=viz.CATEGORICAL)
    rfm_figs = {}
    for _measure, _frame, _x in (
            ("Recency", sd.recency_bands(), "Days Since Last Purchase"),
            ("Frequency", sd.frequency_tiers(), "Tier"),
            ("Monetary", sd.spend_bands(), "Spend Band")):
        f = px.bar(_frame, x=_x, y="Members",
                   color_discrete_sequence=[viz.CATEGORICAL[0]],
                   text=_frame["Members"].map(viz.fmt_num))
        f.update_traces(textposition="outside")
        f.update_yaxes(range=[0, _frame["Members"].max() * 1.18])
        rfm_figs[_measure] = f
    cb = sd.churn_score_bands("ALL")
    churn = px.bar(cb, x="Score Band", y="Members",
                   color_discrete_sequence=[viz.CATEGORICAL[0]],
                   text=cb["Members"].map(viz.fmt_num))
    churn.update_traces(textposition="outside")
    churn.update_yaxes(range=[0, cb["Members"].max() * 1.18])
    sg = px.bar(sd.store_growth_yoy(), x="Store", y="YoY %",
                color_discrete_sequence=viz.CATEGORICAL)
    sg.update_xaxes(tickangle=-25)
    # bars carry the reachable count; completeness rides along as the bar label, so
    # two measures of different scale never share an axis
    stack = sd.attribute_stack()
    ac = px.bar(stack, x="Members", y="Attribute", color="Status", orientation="h",
                barmode="stack",
                category_orders={"Status": ["Reachable", "Complete, opted out", "Missing"]},
                color_discrete_sequence=[viz.CATEGORICAL[0], viz.CATEGORICAL[2], viz.GRID])
    ar = sd.attribute_reachability()
    growth_combos = {m: viz.combo(sd.combo_series(m, START, END, GRANULARITY),
                                  line_cols=["LY Index"], height=260)
                     for m in ("New Member Acquisition", "Active Members")}
    p_ = sd.customer_group_profile()
    g = px.pie(sd.gender_split(), names="Gender", values="Members", hole=0.5,
               color_discrete_sequence=viz.CATEGORICAL)
    sub = sd.subscribe_status().melt(id_vars="Reachable Via", var_name="Status", value_name="Members")
    subs = px.bar(sub, x="Reachable Via", y="Members", color="Status", barmode="stack",
                  color_discrete_sequence=viz.CATEGORICAL)
    ls = px.bar(sd.living_situation(), x="Living Situation", y="Members",
                color_discrete_sequence=viz.CATEGORICAL)
    bt = px.bar(sd.building_type(), x="Building Type", y="Members",
                color_discrete_sequence=viz.CATEGORICAL)
    ad = px.bar(sd.age_distribution(), x="Age Group", y="Members",
                color_discrete_sequence=viz.CATEGORICAL)

    return "".join([
        "<h2>IFAM Members</h2>",
        sec("Behaviour and value"),
        cap('Sales metrics for members live on Sales Tree — set Scope to '
            '"IFAM members only".'),
        sec("Base and growth"),
        kpis(
            kpi("Total IFAM Members", viz.fmt_num(p_["total_members"])),
            kpi("New Member Acquisition", viz.fmt_num(h["new_acquisition"])),
            kpi("Active Members", viz.fmt_num(h["active"])),
            kpi("Never Active Members", viz.fmt_num(h["never_active"])),
        ),
        sec("Growth against last year"),
        row(cap("New Member Acquisition: IFAM with LY index",
                chart(growth_combos["New Member Acquisition"])),
            cap("Active Members: IFAM with LY index",
                chart(growth_combos["Active Members"]))),
        sec("Activation"),
        cap("Active Members: New and Returning over time", chart(active_split)),
        f'<div class="cap">New Members here are '
        f'{viz.fmt_num(nvr.loc[0, "Customers"])} of '
        f'{viz.fmt_num(int(nvr["Customers"].sum()))} active buyers.</div>',
        sec("Lifecycle status"),
        kpis(
            kpi("Sleeper Members", viz.fmt_num(h["sleeper"])),
            kpi("Dormant Members", viz.fmt_num(h["dormant"])),
            kpi("Deleted Account Members", viz.fmt_num(h["deleted"])),
            kpi("Churn Rate", f"{h['retention_churn_ratio']:.2f}"),
        ),
        sec("Churn score distribution"),
        cap("Across the member base (ALL; the app also splits HF and IF)",
            chart(bar_chart(churn, height=260)))
        + '<div class="cap">S = 100 &times; (1 &minus; e^&minus;x), where x is recency '
          "&divide; the member's usual gap between orders. A member exactly on schedule "
          "scores about 63; one at twice their usual gap scores about 86.</div>",
        cap("Sleeper counts members inactive 6 months or more, Dormant 12 months or more. "
            "The two overlap, so do not add them. Charts below use non-overlapping bands."),
        sec("Customer Lifecycle"),
        cap("Visitor → Sign-up → First Purchase → Active → "
            "Sleeper (6 months) → Dormant (12 months) → Deleted.",
            chart(viz.sankey(sk["labels"], sk["source"], sk["target"], sk["value"],
                             title="Customer Lifecycle"))),
        sec("RFM behaviour and value"),
        kpis(
            kpi("CLTV", viz.fmt_idr(h["cltv"])),
            kpi("Customer Spend (D/W/M)", viz.fmt_idr(k["customer_spend"])),
            kpi("Last Transaction (median days)", f"{sd.recency_median_days()}"),
        ),
        row(cap("RFM Recency: members per band", chart(bar_chart(rfm_figs["Recency"])))
            + cap("Members who never bought and deleted accounts have no last "
                  "transaction, so they sit outside this chart."),
            cap("RFM Frequency / Monetary",
                chart(bar_chart(rfm_figs["Frequency"]))
                + cap("Purchases per member.")
                + chart(bar_chart(rfm_figs["Monetary"]))
                + cap("Members by lifetime spend."))),
        sec("Store Growth YoY"),
        chart(bar_chart(sg)),
        "<hr>" + sec("Profile and contactability"),
        banner(f"Personal data. Cross-tabs suppress any cell under "
               f"{sd.MIN_CELL_MEMBERS} members. Check your data protection policy before "
               "export.", "info"),
        sec("Demographics"),
        cap("Age Group (derived from birthdate)", chart(bar_chart(ad, height=300))),
        row(cap("Gender", chart(viz.style(g, height=280))),
            cap("Living Situation", chart(viz.style(ls, height=280))),
            cap("Building Type",
                chart(viz.style(bt, height=280)))),
        sec("Attribute Completeness and Reachability"),
        chart(bar_chart(ac, height=240, category_axis="y")),
        cap("Reachable applies subscribe status on top of completeness: a filled-in "
            "phone number the member unsubscribed from is not reachable."),
        table(ar[["Attribute", "Completeness %", "Complete Members", "Opt-in %",
                  "Reachable Members"]].sort_values("Reachable Members", ascending=False)),
        over_time("Lifecycle", 42_000, "Members over time",
                  ("Member Category", "Channel", "Store")),
    ])


def tab_commerce():
    def box(label, placeholder):
        """A text filter, frozen like the selects in the filter bar. Styled inline
        because the shared .filters rule only covers <select>."""
        style = ("font:inherit;font-size:13px;padding:5px 8px;min-width:360px;"
                 "background:var(--surface);border:1px solid var(--grid);"
                 "border-radius:var(--r);color:var(--ink2)")
        return (f'<div class="filters"><div><label>{label}</label>'
                f'<input type="text" disabled placeholder="{placeholder}" style="{style}">'
                f"</div></div>")

    ti = sd.top_items().sort_values("Units Sold")
    units = px.bar(ti, x="Units Sold", y="Item", orientation="h",
                   color_discrete_sequence=viz.CATEGORICAL)
    ti2 = sd.top_items().sort_values("Revenue")
    rev = px.bar(ti2, x="Revenue", y="Item", orientation="h",
                 color_discrete_sequence=[viz.CATEGORICAL[1]])
    cl = sd.campaign_lift()
    lift = px.bar(cl, x="Campaign", y="Lift %", color_discrete_sequence=viz.CATEGORICAL)
    lift.add_hline(y=0, line_dash="dot", line_color=viz.INK_MUTED)
    lift_metrics = kpis(
        kpi("Average lift", f"{cl['Lift %'].mean():+.1f}%"),
        kpi("Best campaign", f"{cl['Lift %'].max():+.1f}%"),
        kpi("Above baseline", f"{int((cl['Lift %'] > 0).sum())} of {len(cl)}"),
    )

    combos = sd.fbt_combinations(2)
    n_threshold = min(50, int(combos["Co-occurrence"].max()))
    shown = combos[combos["Co-occurrence"] >= n_threshold].sort_values("Co-occurrence").tail(10)
    fbt = px.bar(shown, x="Co-occurrence", y="Pair", orientation="h",
                 color_discrete_sequence=viz.CATEGORICAL)

    ts = sd.transaction_sankey()
    txn_flow = viz.sankey(ts["labels"], ts["source"], ts["target"], ts["value"],
                          title="Transaction Journey", columns=ts["columns"])

    tdf = sd.sales_tree_treemap()
    treemap = px.treemap(tdf, path=["Category", "Area", "Room"], values="Sales",
                         color="Category", color_discrete_sequence=viz.CATEGORICAL)

    ooo = sd.online_offline_txn()
    pm = px.pie(sd.payment_mix(), names="Method", values="Share", hole=0.5,
                color_discrete_sequence=viz.CATEGORICAL)
    on_off = px.bar(ooo, x="Channel", y="Transactions", color="Channel",
                    color_discrete_sequence=viz.CATEGORICAL)
    fh = px.bar(sd.food_hf_split(), x="Category", y="Transactions", color="Category",
                color_discrete_sequence=viz.CATEGORICAL)

    # static export has no widget: the item box renders empty, so every item shows
    # and the FBT charts render unfocused
    return "".join([
        "<h2>Item Level</h2>",
        sec("Item search"),
        box("Item filter", sd.ITEM_CODE_HINT),
        sec("Top items"),
        row(cap("Top Items by Units Sold", chart(viz.style(units, height=320))),
            cap("Top Items by Revenue", chart(viz.style(rev, height=320)))),
        row(sec("Frequently Bought Together")
            + cap("Co-occurrence matrix", chart(viz.heatmap(sd.fbt_matrix()))),
            sec("Campaign Lift vs Baseline")
            + lift_metrics + chart(viz.style(lift, height=340)),
            weights=[3, 2]),
        sec("Top item pairs"),
        cap(f"Pairs co-occurring at least {n_threshold} times "
            f"in the period ({GRANULARITY})",
            chart(viz.style(fbt, height=320))),
        # static export has no widget: renders the first measure, the item trend
        # is also drawn in revenue and transactions
        over_time("Item", sd.ITEM_MEASURES["Units Sold"], "Units Sold over time",
                  ("Category", "Channel", "IFAM/NON IFAM")),
        "<hr><h2>Transaction Level</h2>",
        sec("Transaction scorecards"),
        kpis(
            kpi("No. of Transactions", viz.fmt_num(ooo["Transactions"].sum())),
            kpi("Returned Transactions", "2.1%"),
            kpi("Average Transaction Value", viz.fmt_idr(sd.sales_tree_kpis()["avg_check"])),
            kpi("Discount Usage Rate", f"{sd.discount_usage_rate():.1f}%"),
        ),
        sec("Sales Tree: Category → Area → Room"),
        chart(viz.style(treemap, height=340)),
        # static export has no widget: renders the default measure, Streamlit offers all five
        row(sec("Time of Day Distribution")
            + chart(viz.heatmap(sd.hourly_heatmap("Transactions"))),
            sec("Payment Method Mix") + chart(viz.style(pm, height=300)),
            weights=[3, 2]),
        row(sec("Online vs Offline Transactions")
            + chart(viz.style(on_off, height=260, show_legend=False)),
            sec("Food vs Home Furnishing Transactions")
            + chart(viz.style(fh, height=260, show_legend=False))),
        sec("Transaction Journey"),
        cap(f"Channel → basket contents → basket outcome. "
            f"{viz.fmt_num(ts['total'])} transactions, each counted once at every stage. "
            "Mixed means the basket held both food and home furnishing lines.",
            chart(txn_flow)),
        over_time("Category", 6_800, "Transactions over time",
                  ("Channel", "IFAM/NON IFAM", "Payment Method", "Store")),
    ])


def tab_maps():
    dp = sd.delivery_perf()
    # static export has no widget, so it renders District for the metric maps
    # and adds one kecamatan + one kelurahan view so the finer levels are visible too
    LEVEL = "District"
    geojson, poly = sd.admin_polygons(LEVEL)
    sup = sd.catchment_suppression(LEVEL)
    view, pins = sd.map_center(LEVEL), sd.STORE_PINS
    ak = sd.area_txn_kpis(LEVEL)
    catchment = viz.choropleth(geojson, poly, "Members", view=view, pins=pins,
                               hover=["Transactions", "Net Sales"])
    txn_map = viz.choropleth(geojson, poly, "Transactions", view=view, pins=pins,
                             hover=["Members"])
    del_map = viz.choropleth(geojson, poly, "On-time Delivery Rate", height=380,
                             view=view, pins=pins, hover=["Transactions"])

    fine = {}
    for lvl in ("Sub-district", "Village"):
        gj, pdf = sd.admin_polygons(lvl)
        fine[lvl] = viz.choropleth(gj, pdf, "Members", height=380,
                                   view=sd.map_center(lvl), pins=pins,
                                   hover=["Transactions"])

    at = sd.area_metrics_table(LEVEL).copy()
    for c in ("Members", "Transactions"):
        at[c] = at[c].map(viz.fmt_num)
    for c in ("Net Sales", "Avg Ticket Size"):
        at[c] = at[c].map(viz.fmt_idr)
    at["Avg Basket Size"] = at["Avg Basket Size"].map(lambda v: f"{v:.2f}")

    rt = sd.region_transactions()
    bar = px.bar(rt, x="Region", y="Transactions", color_discrete_sequence=viz.CATEGORICAL,
                 text=rt["Transactions"].map(viz.fmt_num))
    bar.update_traces(textposition="outside")
    bar.update_xaxes(tickangle=-15)
    bar.update_yaxes(range=[0, rt["Transactions"].max() * 1.18])

    show = rt.copy()
    show["Net Sales"] = show["Net Sales"].map(viz.fmt_idr)
    show["Avg Ticket Size"] = show["Avg Ticket Size"].map(viz.fmt_idr)

    # static export has no widget: renders the first attribute and its first band
    ATTR = list(sd.AREA_DEMOGRAPHICS)[0]
    BAND = sd.AREA_DEMOGRAPHICS[ATTR][0]
    mix = sd.area_demographic_mix(LEVEL, ATTR)
    demo_mix = px.bar(mix, x="Share %", y="Area", color=ATTR, orientation="h",
                      barmode="stack", color_discrete_sequence=viz.CATEGORICAL,
                      category_orders={ATTR: sd.AREA_DEMOGRAPHICS[ATTR],
                                       "Area": list(dict.fromkeys(mix["Area"]))[::-1]})
    # axis titles would sit on top of the marks at this margin, and the caption
    # already names both axes
    demo_mix.update_layout(xaxis_title=None, yaxis_title=None)
    demo_mix.update_xaxes(range=[0, 100], ticksuffix="%")
    demo_mix.update_yaxes(automargin=True)
    demo_map = viz.choropleth(geojson, sd.area_demographic_share(LEVEL, ATTR, BAND),
                              "Share %", height=380, view=view, pins=pins, hover=["Members"])
    dsup = sd.area_demographic_suppression(LEVEL, ATTR)

    return "".join([
        "<h2>Spatial Analysis</h2>",
        sec("Area scorecards"),
        kpis(
            kpi("Transactions", viz.fmt_num(ak["transactions"])),
            kpi("Net Sales", viz.fmt_idr(ak["net_sales"])),
            kpi("Average Basket Size", f"{ak['avg_basket']:.2f}"),
            kpi("Average Ticket Size", viz.fmt_idr(ak["avg_ticket"])),
        ),
        kpis(
            kpi("Members", viz.fmt_num(ak["members"])),
            kpi("Active Members", viz.fmt_num(ak["active_members"])),
            kpi("New Members", viz.fmt_num(ak["new_members"])),
            kpi("Items Sold", viz.fmt_num(ak["items_sold"])),
        ),
        kpis(
            kpi("Sales per Member", viz.fmt_idr(ak["sales_per_member"])),
            kpi("Transactions per Member", f"{ak['txn_per_member']:.2f}"),
            kpi("Areas Covered", viz.fmt_num(ak["areas"])),
            kpi("Stores", viz.fmt_num(ak["stores"])),
        ),
        cap(f"Every figure is totalled over the {ak['areas']} areas drawn on the maps "
            "below, so the tiles and the maps can never quote different numbers."),
        (cap(f"{sup['suppressed']} areas hidden for holding fewer than "
             f"{sup['floor']} members.") if sup["suppressed"] else ""),
        sec("Catchment map"),
        cap("Store Catchment Density: members per kabupaten/kota", chart(catchment)),
        cap("Transactions by area", chart(txn_map)),
        sec("Kecamatan and Kelurahan"),
        row(cap("Sub-district (Kecamatan)",
                chart(fine["Sub-district"])),
            cap("Village (Kelurahan)", chart(fine["Village"]))),
        cap("Every kabupaten/kota on the maps above, ranked by transactions") + table(at),
        cap("Boundaries: " + "; ".join(sd.BOUNDARY_ATTRIBUTION[l]
            for l in ("District", "Sub-district"))),
        sec("Transactions by Region"),
        chart(viz.style(bar, height=300)),
        "<details><summary>All transaction metrics by region</summary>" + table(show) + "</details>",
        over_time("Region", 6_800, "Transactions over time by area",
                  ("Store", "Category")),
        "<hr><h2>Member Demographics by Area</h2>",
        sec("Demographic mix by area"),
        row(cap(f"{ATTR} mix, largest areas first",
                chart(viz.style(demo_mix, height=380, show_legend=True))),
            cap(f"Share of members: {BAND}", chart(demo_map))),
        cap(f"Cross-tabs suppress any area/{ATTR.lower()} cell under {dsup['floor']} members: "
            f"{dsup['suppressed']} of {dsup['cells']} cells are hidden here, so the bands do "
            "not add back to the area total. Member locations are never plotted individually."),
        "<hr><h2>Delivery</h2>",
        sec("Delivery scorecards"),
        kpis(
            kpi("On-time Delivery Rate", f"{dp.loc[0, 'Value']:.1f}%"),
            kpi("Avg Delivery Days", f"{dp.loc[1, 'Value']:.1f}"),
            kpi("Damage Rate", f"{dp.loc[2, 'Value']:.1f}%"),
        ),
        sec("Delivery by area"),
        chart(del_map),
        cap("On Avg Delivery Days and Damage Rate, darker means worse."),
    ])


def tab_coupon():
    cf, cinfo = sd.coupon_funnel()
    cu = px.bar(sd.coupon_uplift(), x="Coupon Type", y="Uplift %",
                color_discrete_sequence=viz.CATEGORICAL)
    # static export has no widget: renders Discount Basket, the type the verify
    # step matters most for; the app offers every type
    TYPE = "Discount Basket"
    clf = sd.coupon_lifecycle_funnel(TYPE)
    cl = sd.coupon_lifecycle()
    stages = px.bar(cl, x="Stage", y="Coupons", color="Coupon Type", barmode="group",
                    text=cl["Coupons"].map(viz.fmt_num),
                    color_discrete_sequence=viz.CATEGORICAL)
    stages.update_traces(textposition="outside")
    stages.update_yaxes(range=[0, cl["Coupons"].max() * 1.18])
    return "".join([
        "<h2>Coupon</h2>",
        sec("Coupon scorecards"),
        kpis(
            kpi("Coupons Issued", viz.fmt_num(cinfo["issued"])),
            kpi("Redemption Rate", f"{cinfo['redemption_rate']:.1f}%"),
            kpi("Unredemption Rate", f"{cinfo['unredemption_rate']:.1f}%"),
            kpi("Avg Time-to-Redeem", "6.4 days"),
        ),
        cap(f"Unredemption Rate covers coupons that expired or were cancelled: "
            f"{viz.fmt_num(cinfo['expired'])} expired and "
            f"{viz.fmt_num(cinfo['cancelled'])} cancelled of "
            f"{viz.fmt_num(cinfo['issued'])} issued."),
        row(sec("Issued → Redeemed")
            + chart(viz.funnel(cf["stage"].tolist(), cf["value"].tolist())),
            sec("Coupon-attributed Uplift by Type")
            + chart(viz.style(cu, height=320)),
            weights=[2, 3]),
        sec("Coupon lifecycle: Create → Verify → Redeem"),
        row(cap(f"{TYPE}: Create → Verify → Redeem",
                chart(viz.funnel(clf["stage"].tolist(), clf["value"].tolist()))),
            cap("Coupons at each stage, by coupon type",
                chart(viz.style(stages, height=320, show_legend=True))),
            weights=[2, 3]),
        cap("Discount Basket verifies the basket at the till, so it loses more "
            "coupons between create and verify than Continuity does."),
        over_time("Coupon Type", 48_000, "Coupons over time", ("Store", "Channel")),
    ])


def tab_activity():
    ak = sd.activity_kpis()
    af = sd.activity_funnel()
    at = px.bar(sd.activity_type_breakdown(), x="Activity", y="Participants",
                color_discrete_sequence=viz.CATEGORICAL)
    return "".join([
        "<h2>User Involvement in Activity</h2>",
        sec("Activity scorecards"),
        kpis(
            kpi("No. of Participants", viz.fmt_num(ak["participants"])),
            kpi("Completion Rate", f"{ak['completion_rate']:.1f}%"),
            kpi("Repeat Participation", f"{ak['repeat_participation']:.1f}%"),
            kpi("Incremental Sales", viz.fmt_idr(ak["incremental_sales"])),
        ),
        cap(f"Participation Rate = participants ÷ reached "
            f"({viz.fmt_num(ak['reached'])}). Addressable base: "
            f"{viz.fmt_num(ak['eligible_base'])}."),
        row(sec("Participation Funnel")
            + chart(viz.funnel(af["stage"].tolist(), af["value"].tolist())),
            sec("Participants by Activity Type")
            + chart(viz.style(at, height=320)),
            weights=[2, 3]),
        over_time("Activity", 11_400, "Participants over time", ("Store", "IFAM/NON IFAM")),
    ])


def tab_campaign():
    cx = sd.campaign_totals()
    cr = px.bar(sd.channel_reach(), x="Comms Channel", y="Reach %",
                color_discrete_sequence=viz.CATEGORICAL)
    cvv = sd.channel_conversions()
    cvv["Share %"] = (cvv["Conversions"] / cvv["Conversions"].sum() * 100).round(1)
    cv = px.bar(cvv, x="Comms Channel", y="Conversions", text=cvv["Share %"].astype(str) + "%",
                color_discrete_sequence=viz.CATEGORICAL)
    cv.update_traces(textposition="outside")
    cv.update_yaxes(range=[0, cvv["Conversions"].max() * 1.18])
    cc = px.bar(sd.campaign_channel_revenue(), x="Comms Channel", y="Attributed Revenue",
                color_discrete_sequence=viz.CATEGORICAL)

    ef = sd.email_funnel()
    es = dict(zip(ef["stage"], ef["value"]))
    eh = sd.email_hygiene()
    wf = sd.whatsapp_funnel()
    ws = dict(zip(wf["stage"], wf["value"]))
    wa = sd.whatsapp_blast()
    push = {c: sd.push_funnel(c) for c in sd.PUSH_CHANNELS}
    arc = sd.architect_kpis()
    aj = sd.architect_journey()

    def push_block(channel):
        pf = push[channel]
        ps = dict(zip(pf["stage"], pf["value"]))
        return "".join([
            f"<hr><h2>{channel}</h2>",
            sec(f"{channel} scorecards"),
            kpis(
                kpi("Sent", viz.fmt_num(ps["Sent"])),
                kpi("Delivery Rate", f"{ps['Delivered'] / ps['Sent'] * 100:.1f}%"),
                kpi("Open Rate", f"{ps['Opened'] / ps['Delivered'] * 100:.1f}%"),
                kpi("Click-Through Rate", f"{ps['Clicked'] / ps['Delivered'] * 100:.1f}%"),
            ),
            sec(f"{channel} Funnel"),
            cap("Sent → Delivered → Opened → Clicked",
                chart(viz.funnel(pf["stage"].tolist(), pf["value"].tolist()))),
        ])

    return "".join([
        "<h2>Campaign-level (cross-channel)</h2>",
        sec("Campaign scorecards"),
        cap(f"Attribution: {sd.ATTRIBUTION_MODEL}."),
        kpis(
            kpi("Reachable Members", viz.fmt_num(cx["reach"])),
            kpi("Messages Sent", viz.fmt_num(cx["sent"])),
            kpi("Conversions", viz.fmt_num(cx["conversions"])),
            kpi("Attributed Revenue", viz.fmt_idr(cx["revenue"])),
        ),
        sec("Performance by comms channel"),
        row(cap("Reach / Reachable Members by Channel", chart(viz.style(cr, height=280))),
            cap("Conversions by Channel",
                chart(viz.style(cv, height=280)))),
        cap("Campaign-attributed Revenue by Channel", chart(viz.style(cc, height=280))),
        "<hr>",
        "<h2>Email</h2>",
        sec("Email scorecards"),
        kpis(
            kpi("Sent", viz.fmt_num(es["Sent"])),
            kpi("Delivered", viz.fmt_num(es["Delivered"])),
            kpi("Open Rate", f"{es['Opened'] / es['Delivered'] * 100:.1f}%"),
            kpi("Click-Through Rate", f"{es['Clicked'] / es['Delivered'] * 100:.1f}%"),
        ),
        kpis(
            kpi("Click-to-Open Rate", f"{es['Clicked'] / es['Opened'] * 100:.1f}%"),
            kpi("Conversion Rate", f"{es['Converted'] / es['Delivered'] * 100:.1f}%"),
            kpi("Unsubscribes", viz.fmt_num(eh["unsubscribes"])),
            kpi("Bounces / Spam", f"{viz.fmt_num(eh['bounces'])} / {viz.fmt_num(eh['spam_reports'])}"),
        ),
        sec("Email Funnel"),
        cap("Sent → Delivered → Opened → Clicked → Converted",
            chart(viz.funnel(ef["stage"].tolist(), ef["value"].tolist()))),
        "<hr><h2>WhatsApp</h2>",
        sec("WhatsApp scorecards"),
        kpis(
            kpi("Sent", viz.fmt_num(ws["Sent"])),
            kpi("Delivery Rate", f"{ws['Delivered'] / ws['Sent'] * 100:.1f}%"),
            kpi("Read Rate", f"{wa['read_rate']:.1f}%"),
            kpi("Click Rate", f"{wa['click_rate']:.1f}%"),
        ),
        sec("WhatsApp Blast Funnel"),
        cap("Sent → Delivered → Read → Clicked",
            chart(viz.funnel(wf["stage"].tolist(), wf["value"].tolist()))),
        "".join(push_block(c) for c in sd.PUSH_CHANNELS),
        "<hr><h2>Architect</h2>",
        sec("Architect scorecards"),
        kpis(
            kpi("Triggered", viz.fmt_num(arc["triggered"])),
            kpi("Sent", viz.fmt_num(arc["sent"])),
            kpi("Delivered", viz.fmt_num(arc["delivered"])),
            kpi("Entered", viz.fmt_num(arc["entered"])),
        ),
        kpis(
            kpi("Completed", viz.fmt_num(arc["completed"])),
            kpi("Delivery Rate", f"{arc['delivery_rate']:.1f}%"),
            kpi("Drop Rate", f"{arc['drop_rate']:.1f}%"),
            kpi("AOV", viz.fmt_idr(arc["aov"])),
        ),
        sec("Architect Triggered Journey"),
        cap("Triggered → Sent → Delivered → Entered → Completed",
            chart(viz.funnel(aj["stage"].tolist(), aj["value"].tolist()))),
        over_time("Comms Channel", 350_000, "Messages over time", ("IFAM/NON IFAM",)),
    ])


def tab_web():
    ga = sd.ga4_acquisition()
    sc = px.bar(sd.ga4_sessions_by_channel(), x="Sessions", y="GA4 Channel", orientation="h",
                color_discrete_sequence=viz.CATEGORICAL)
    ge = sd.ga4_engagement()
    enf = sd.engagement_funnel()
    ck = sd.conversion_kpis()
    chk = sd.checkout_funnel()
    rt = sd.retention_trend()
    ret = go.Figure()
    for i, col in enumerate(["DAU", "WAU", "MAU"]):
        ret.add_trace(go.Scatter(x=rt["date"], y=rt[col], name=col,
                                 line=dict(color=viz.CATEGORICAL[i], width=2)))
    pl = px.bar(sd.platform_split(), x="Platform", y="Transactions", color="Platform",
                color_discrete_sequence=viz.CATEGORICAL)
    dc = px.pie(sd.device_category(), names="Device", values="Sessions", hole=0.5,
                color_discrete_sequence=viz.CATEGORICAL)
    import pandas as pd
    au = sd.app_uninstalls()
    unin = px.bar(au, x="date", y="Uninstalls", color_discrete_sequence=[viz.CATEGORICAL[5]])
    return "".join([
        "<h2>Acquisition</h2>",
        sec("Acquisition scorecards"),
        kpis(
            kpi("Total Users", viz.fmt_num(ga["total_users"])),
            kpi("Active Users", viz.fmt_num(ga["active_users"])),
            kpi("New Users", viz.fmt_num(ga["new_users"])),
            kpi("Sessions", viz.fmt_num(ga["sessions"])),
        ),
        sec("Sessions by Channel / Source-Medium"),
        chart(viz.style(sc, height=300)),
        "<hr><h2>Engagement</h2>",
        sec("Engagement scorecards"),
        kpis(
            kpi("Engaged Sessions", viz.fmt_num(ge["engaged_sessions"])),
            kpi("Engagement Rate", f"{ge['engagement_rate']:.1f}%"),
            kpi("Avg Engagement Time", f"{ge['avg_engagement_time_s']}s"),
            kpi("Views", viz.fmt_num(ge["views"])),
        ),
        sec("Engagement Funnel"),
        cap("View Item → Add to Cart",
            chart(viz.funnel(enf["stage"].tolist(), enf["value"].tolist()))),

        "<hr><h2>Conversion</h2>",
        sec("Conversion scorecards"),
        kpis(
            kpi("Purchases", viz.fmt_num(ck["purchases"])),
            kpi("Session Conversion Rate", f"{ck['conversion_rate']:.1f}%"),
            kpi("Checkout Completion Rate", f"{ck['checkout_completion']:.1f}%"),
            kpi("Cart Abandonment Rate", f"{ck['cart_abandonment']:.1f}%"),
        ),
        sec("Checkout Funnel"),
        cap("Begin Checkout → Add Shipping Info → Add Payment Info → Purchase",
            chart(viz.funnel(chk["stage"].tolist(), chk["value"].tolist()))),
        "<hr><h2>Retention</h2>",
        sec("Retention scorecards"),
        kpis(
            kpi("Active Rate (members)", "28.0%"),
            kpi("DAU/MAU Stickiness", f"{(rt['DAU'].mean() / rt['MAU'].mean()) * 100:.1f}%"),
            kpi("App Uninstalls", viz.fmt_num(au["Uninstalls"].sum())),
        ),
        row(sec("Daily / Weekly / Monthly Active Users")
            + chart(viz.style(ret, height=280, show_legend=True)),
            sec("App Uninstalls") + chart(viz.style(unin, height=280)),
            weights=[3, 2]),
        "<hr><h2>Platform / Tech</h2>",
        row(sec("Platform Split (Web vs App)")
            + chart(viz.style(pl, height=260, show_legend=False)),
            sec("Device Category") + chart(viz.style(dc, height=260))),
        over_time("GA4 Channel", 142_000, "Sessions over time", ("Device", "IFAM/NON IFAM")),
    ])


def tab_pulsecx():
    hc = sd.happy_customer_score()
    voc = sd.voice_of_customer()
    return "".join([
        "<h2>Pulse CX</h2>",
        sec("Pulse CX scorecards"),
        kpis(
            kpi("Happy Customer Score", f"{hc['score']:.1f}"),
            kpi("Score Index", f"{hc['index']:.0f}"),
            kpi("Responses", viz.fmt_num(hc["responses"])),
            kpi("Stores Covered", viz.fmt_num(hc["stores"])),
        ),
        sec("Voice of Customer"),
        cap("Terms customers used, sized by mentions",
            chart(viz.wordcloud(voc))),
        cap("Green reads positive, red negative, grey neutral. A large word is what "
            "customers talked about, not necessarily what pleased them."),
        table(voc.sort_values("Mentions", ascending=False)),
        over_time("Store", 3_100, "Responses over time", ("IFAM/NON IFAM",)),
    ])


TABS = [
    ("Sales Tree", tab_general),
    ("IFAM Members", tab_ifam),
    ("Commerce Performance", tab_commerce),
    ("MAPS", tab_maps),
    ("Coupon", tab_coupon),
    ("User Involvement", tab_activity),
    ("Campaign & Comms", tab_campaign),
    ("Web/App Behaviour", tab_web),
    ("Pulse CX", tab_pulsecx),
]

CSS = f"""
:root {{ --surface:{viz.SURFACE}; --page:{viz.PAGE}; --ink:{viz.INK_PRIMARY};
  --ink2:{viz.INK_SECONDARY}; --muted:{viz.INK_MUTED}; --grid:{viz.GRID};
  --line:{viz.BASELINE}; --accent:{viz.ACCENT_TEXT};
  --r:8px; --edit:#256abf; --drag:#256abf; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--page); color:var(--ink);
  font:15px/1.45 {viz.FONT_FAMILY}; }}
.wrap {{ max-width:1500px; margin:0 auto; padding:24px 28px 64px; }}
h1 {{ font-size:30px; margin:0 0 4px; }}
h2 {{ font-size:20px; margin:22px 0 10px; }}
h3 {{ font-size:16px; margin:18px 0 8px; color:var(--ink2); }}
hr {{ border:0; border-top:1px solid var(--line); margin:26px 0 4px; }}
.sub {{ color:var(--muted); font-size:13px; margin-bottom:14px; }}

/* ---- draggable grid ---- */
.grid {{ display:grid; grid-template-columns:repeat(auto-fill, minmax(260px, 1fr));
  gap:14px; align-items:start; }}
.item {{ position:relative; border-radius:var(--r); background:var(--surface);
  border:1px solid transparent; transition:border-color .15s, box-shadow .15s; }}
.item:hover {{ border-color:var(--grid); }}
.item.sortable-ghost {{ border-color:var(--drag); background:#eef4fd; opacity:.6; }}
.sortable-drag {{ box-shadow:0 8px 32px rgba(0,0,0,.15); border-radius:var(--r); }}
.grip {{ position:absolute; top:6px; right:6px; width:18px; height:18px; cursor:grab;
  opacity:0; transition:opacity .15s; color:var(--muted); }}
.item:hover .grip {{ opacity:1; }}
.grip:active {{ cursor:grabbing; }}
.grip svg {{ width:100%; height:100%; display:block; }}

/* ---- KPI tiles ---- */
.kpi {{ padding:12px 14px; }}
.kpi .l {{ font-size:12px; color:var(--muted); }}
.kpi .v {{ font-size:24px; font-weight:600; letter-spacing:-.4px; cursor:pointer;
  border-bottom:1px dashed transparent; transition:border-color .15s; padding:1px 0; }}
.kpi .v:hover {{ border-bottom-color:var(--edit); }}
.kpi .v[contenteditable="true"] {{ outline:2px solid var(--edit); outline-offset:2px;
  border-radius:3px; min-width:60px; display:inline-block; }}
.kpi .d {{ font-size:12px; color:var(--muted); }}
.kpi .up {{ color:{viz.STATUS["good"]}; font-weight:600; }}
.kpi .down {{ color:{viz.STATUS["critical"]}; font-weight:600; }}
.kpi .flat {{ color:var(--muted); font-weight:600; }}

/* ---- existing styles ---- */
.banner {{ border-radius:var(--r); padding:10px 14px; margin:10px 0 14px; font-size:13px;
  line-height:1.5; border:1px solid; }}
.banner ul {{ margin:6px 0 0; padding-left:18px; }}
.banner.warn {{ background:#fff8e6; border-color:{viz.STATUS["warning"]}; color:#5c4708; }}
.banner.err {{ background:#fdecec; border-color:{viz.STATUS["critical"]}; color:#7a1f1f; }}
.banner.info {{ background:#eef4fd; border-color:{viz.CATEGORICAL[0]}; color:#173a63; }}
.filters {{ display:flex; flex-wrap:wrap; gap:10px; margin:6px 0 4px; }}
.filters label {{ font-size:12px; color:var(--muted); display:block; }}
.filters select {{ font:inherit; font-size:13px; padding:5px 8px; min-width:150px;
  background:var(--surface); border:1px solid var(--grid); border-radius:var(--r);
  color:var(--ink2); }}
.body {{ display:flex; align-items:flex-start; gap:28px; margin-top:18px; }}
.tabs {{ display:flex; flex-direction:column; gap:2px; flex:0 0 196px;
  border-right:1px solid var(--line); padding-right:12px; position:sticky; top:16px; }}
.tabs label {{ padding:9px 12px; font-size:14px; color:var(--muted); cursor:pointer;
  border-left:2px solid transparent; border-radius:0 var(--r) var(--r) 0; }}
.tabs label:hover {{ color:var(--ink); background:var(--surface); }}
@media (max-width: 860px) {{
  .body {{ flex-direction:column; gap:10px; }}
  .tabs {{ flex:1 1 auto; flex-direction:row; flex-wrap:wrap; border-right:0;
    border-bottom:1px solid var(--line); padding:0 0 6px; position:static; }}
}}
input.tabsel {{ display:none; }}
.panel {{ display:none; flex:1; min-width:0; }}
.panel > * {{ min-width:0; }}
.tbl {{ border-collapse:collapse; font-size:13px; background:var(--surface);
  width:100%; margin:8px 0; }}
.tbl th, .tbl td {{ border-bottom:1px solid var(--grid); padding:6px 10px;
  text-align:left; }}
.tbl th {{ color:var(--ink2); font-weight:600; }}
details {{ margin:12px 0; }}
summary {{ cursor:pointer; font-size:13px; color:var(--ink2); }}
{"".join(f'#t{i}:checked ~ .tabs label[for=t{i}]{{color:var(--ink);'
         f'border-left-color:var(--accent);background:var(--surface);font-weight:600;}}'
         f'#t{i}:checked ~ #p{i}{{display:block;}}' for i in range(len(TABS)))}
"""


def filter_bar():
    """Every dropdown lists its full option set, with the frozen value selected.

    These were previously rendered with a single option each, so a reader of the
    static export could not see that Day, Month and Year granularities exist at
    all: the dropdown looked like it only offered Week.
    """
    def opt(o, chosen):
        return f'<option{" selected" if o == chosen else ""}>{o}</option>'

    def sel(label, options, chosen=None):
        opts = "".join(opt(o, chosen) for o in options)
        return f"<div><label>{label}</label><select disabled>{opts}</select></div>"

    def store_sel():
        """The app's Store multiselect. Channel is derived from it, so no Channel box."""
        opts = "".join(opt(s, None) for s in sd.REAL_STORES)
        return ('<div><label>Store</label><select disabled multiple size="4">'
                f'<option selected>All stores</option>{opts}</select></div>')

    def region_sel():
        """Kota/kabupaten grouped by market area. The app uses a multiselect;
        a native optgroup carries the same grouping and multi-pick shape here,
        disabled like every other filter in the static export."""
        groups = "".join(
            f'<optgroup label="{g}">{"".join(opt(a, None) for a in areas)}</optgroup>'
            for g, areas in sd.AREA_GROUPS.items())
        return ('<div><label>Region (kota / kabupaten)</label>'
                '<select disabled multiple size="4">'
                f'<option selected>All areas</option>{groups}</select></div>')

    return '<div class="filters">' + "".join([
        sel("Date Range", sd.DATE_PRESETS, sd.DATE_PRESETS[3]),
        sel("Granularity", sd.GRANULARITIES, GRANULARITY),
        sel("Category", ["All"] + sd.REAL_CATEGORIES, "All"),
        sel("Segment", sd.SEGMENT_FILTER, "All"),
        # no Channel control: it duplicated Store (Ecom ID is the online channel),
        # so channel follows the store selection instead of being asked twice
        store_sel(),
        region_sel(),
    ]) + "</div>"


def build():
    radios = "".join(
        f'<input class="tabsel" type="radio" name="tab" id="t{i}"{" checked" if i == 0 else ""}>'
        for i in range(len(TABS)))
    nav = '<div class="tabs">' + "".join(
        f'<label for="t{i}">{name}</label>' for i, (name, _) in enumerate(TABS)) + "</div>"
    panels = "".join(f'<div class="panel" id="p{i}">{fn()}</div>'
                     for i, (_, fn) in enumerate(TABS))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>IFAM Marketing Dashboard</title>
<style>{CSS}</style></head>
<body><div class="wrap">
<h1>IFAM Marketing Dashboard</h1>
<div class="sub">Synthetic data. Not connected to a live source. Drag cards to rearrange. Click any KPI value to edit.</div>
{filter_bar()}
<div class="sub">Showing <b>{START:%d %b %Y} → {END:%d %b %Y}</b> · {GRANULARITY} ·
data available {sd.DATA_MIN_DATE:%b %Y} – {sd.DATA_MAX_DATE:%d %b %Y}</div>
<div class="body">{radios}{nav}{panels}</div>
</div>
<script src="https://cdn.jsdelivr.net/npm/sortablejs@1.15.0/Sortable.min.js"></script>
<script>
// Plotly sizes charts on layout; hidden tabs start at 0 width, so nudge on switch.
document.querySelectorAll('input.tabsel').forEach(
  r => r.addEventListener('change', () => window.dispatchEvent(new Event('resize'))));

// Drag-and-drop on every .grid.
document.querySelectorAll('.grid').forEach(g => {{
  new Sortable(g, {{ animation:150, ghostClass:'sortable-ghost', dragClass:'sortable-drag',
    handle:'.grip', revert:true }});
}});

// Editable KPIs — save to localStorage on blur.
document.querySelectorAll('.kpi .v[contenteditable]').forEach(el => {{
  const save = () => localStorage.setItem('kpi:' + el.closest('.item').querySelector('.l').textContent.trim(), el.textContent.trim());
  el.addEventListener('blur', save);
  el.addEventListener('keydown', e => {{ if (e.key === 'Enter') {{ e.preventDefault(); el.blur(); }} }});
}});

// Restore edited KPIs on load.
document.querySelectorAll('.kpi .v[contenteditable]').forEach(el => {{
  const key = 'kpi:' + el.closest('.item').querySelector('.l').textContent.trim();
  const saved = localStorage.getItem(key);
  if (saved !== null) el.textContent = saved;
}});
</script>
</body></html>"""


if __name__ == "__main__":
    import pathlib
    out = pathlib.Path(__file__).with_name("dashboard.html")
    html = build()
    assert html.count('class="panel"') == len(TABS), "a tab panel went missing"
    assert "plotly" in html.lower(), "plotly.js was not embedded"
    out.write_text(html, encoding="utf-8")
    print(f"{out}  ({len(html) / 1e6:.1f} MB)")
