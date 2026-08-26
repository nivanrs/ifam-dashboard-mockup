"""IFAM Marketing Dashboard, mockup on synthetic data.

Refactored for minimal redundancy: grouped bars replace isolated single-metric
bars where the spec asks for the same dimension side by side; parameterised
funnels replace duplicate channel blocks; the wordcloud is replaced by sentiment
bars because the same data already appears as an exact sortable table.

ponytail: viz.py and sample_data.py are unchanged. Only app.py is edited.
"""
from datetime import timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import sample_data as sd
import viz

st.set_page_config(page_title="IFAM Marketing Dashboard", layout="wide", page_icon="📊")

st.title("IFAM Marketing Dashboard")
st.caption("Synthetic data. Not connected to a live source.")


# --------------------------------------------------------------------------- helpers
def _index(v):
    if v > 100:
        return f":green[{v}]"
    if v < 100:
        return f":red[{v}]"
    return f"{v}"


def tile(col, label, value):
    budget, ly = sd.kpi_deltas(label)
    col.metric(label, value)
    parts = [] if budget is None else [f"Budget {_index(budget)}"]
    parts.append(f"LY {_index(ly)}")
    col.caption(" · ".join(parts))


def section(title):
    """Every block of tiles or charts opens with its own title, so a block lifted out
    of the page still says what it is. Captions underneath carry the detail.
    """
    st.markdown(f"**{title}**")


def target_metrics(actual, target, fmt=viz.fmt_idr):
    """Read-off row for any chart carrying a target line: where we landed, the plan,
    the gap, and how often we beat it. Deltas are computed, not looked up.
    """
    a, t = float(actual.sum()), float(target.sum())
    hit = int((actual >= target).sum())
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Actual", fmt(a))
    c2.metric("Target", fmt(t))
    c3.metric("Attainment", f"{a / t * 100:.1f}%", delta=fmt(a - t))
    c4.metric("Periods on/above target", f"{hit} of {len(actual)}")


def bar_chart(fig, *, height=260, category_axis="x"):
    fig.update_layout(xaxis_title=None, yaxis_title=None)
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    if category_axis == "x":
        fig.update_xaxes(type="category")
    elif category_axis == "y":
        fig.update_yaxes(type="category")
    return viz.style(fig, height=height, show_legend=False)


def _region_choices_to_names(choices):
    return [sd.region_area(c) for c in choices] if choices else []


def apply_filters(df: pd.DataFrame, channel_col=None, category_col=None,
                  segment_col=None, store_col=None, region_col=None) -> pd.DataFrame:
    """Apply the global UI filters to a dataframe when those columns exist.

    ponytail: we keep all filters in one place rather than sprinkling conditionals
    across every page; adding a new filter later means adding one branch here.
    """
    out = df.copy()
    if channel_col and channel_col in out.columns and channel_filter:
        out = out[out[channel_col].isin(channel_filter)]
    if category_col and category_col in out.columns and category_filter != "All":
        out = out[out[category_col] == category_filter]
    if segment_col and segment_col in out.columns and segment_filter != "All":
        out = out[out[segment_col] == segment_filter]
    if store_col and store_col in out.columns and store_filter:
        out = out[out[store_col].isin(store_filter)]
    if region_col and region_col in out.columns:
        names = _region_choices_to_names(region_filter)
        if names:
            out = out[out[region_col].isin(names)]
    return out


def over_time(key, dimensions, *, base=6_000, label="Over time"):
    """Totals + composition side by side. One selectable split per page."""
    section(label)
    dim = st.selectbox("Split by", dimensions, key=f"split_{key}")
    df = sd.split_series(dim, start_date, end_date, granularity, base=base)
    c1, c2 = st.columns(2)
    with c1:
        st.caption(f"Total by {dim.lower()}")
        st.plotly_chart(viz.area(df, height=300), width='stretch')
    with c2:
        st.caption(f"Composition by {dim.lower()}")
        st.plotly_chart(viz.area(df, normalize=True, height=300), width='stretch')


# --------------------------------------------------------------------------- filters
# Date Range and Granularity reshape chart data; Category/Segment/Store/Region are
# wired through sd.set_mock_filters() and _apply_mock_filters in sample_data.
# Channel has no control of its own: it said the same thing as Store (Ecom ID is the
# online channel, every other store the offline one), so it is derived from the store
# selection instead of asking twice.
f1, f2, f3, f4, f5, f6 = st.columns([1.3, 0.9, 1.3, 1.1, 1.6, 1.4])
date_preset = f1.selectbox("Date Range", sd.DATE_PRESETS, index=3)
granularity = f2.selectbox("Granularity", sd.GRANULARITIES, index=1)
category_filter = f3.selectbox("Category", ["All"] + sd.REAL_CATEGORIES)
segment_filter = f4.selectbox("Segment", sd.SEGMENT_FILTER)
store_filter = f5.multiselect("Store", sd.REAL_STORES, default=[],
               placeholder="All stores", key="store_pick")
region_filter = f6.multiselect("Region", sd.REGION_CHOICES, default=[],
               placeholder="All areas", key="region_area")
channel_filter = sd.channels_for_stores(store_filter)

custom_range = None
if date_preset == "Custom range":
    custom_range = st.date_input(
        "Custom dates", value=(sd.DATA_MAX_DATE - timedelta(weeks=12), sd.DATA_MAX_DATE),
        min_value=sd.DATA_MIN_DATE, max_value=sd.DATA_MAX_DATE,
    )
    if len(custom_range) != 2:
        custom_range = None

start_date, end_date = sd.resolve_date_range(date_preset, custom_range)
sd.set_mock_filters(
    category=category_filter,
    segment=segment_filter,
    store=store_filter,
    region=region_filter,
)
st.caption(f"Showing **{start_date:%d %b %Y} → {end_date:%d %b %Y}** · {granularity} · "
           f"data available {sd.DATA_MIN_DATE:%b %Y} – {sd.DATA_MAX_DATE:%d %b %Y}")
if store_filter:
    st.caption(f"Store selection implies channel: {', '.join(channel_filter)}.")
st.divider()


# ============================================================ 1a. SALES TREE
def sales_scorecards(k):
    """The eight sales tiles. One definition, used at whichever scope is picked."""
    c1, c2, c3, c4 = st.columns(4)
    tile(c1, "Sales", viz.fmt_idr(k["sales_actual"]))
    tile(c2, "Visitors", viz.fmt_num(k["visitors"]))
    tile(c3, "Transactions", viz.fmt_num(k["transactions"]))
    tile(c4, "Items Sold", viz.fmt_num(k["items_sold"]))
    c5, c6, c7, c8 = st.columns(4)
    tile(c5, "Conversion Rate", f"{k['conversion_rate']:.1f}%")
    tile(c6, "Average Check", viz.fmt_idr(k["avg_check"]))
    tile(c7, "Average Basket Size", f"{k['avg_basket']:.2f}")
    tile(c8, "Average Price per Item", viz.fmt_idr(k["avg_price_item"]))


def page_sales_tree():
    st.subheader("General Marketing / Sales Tree")
    section("Sales scorecards")
    scope = st.radio("Scope", ["All customers", "IFAM members only"], horizontal=True,
                     key="sales_scope")
    sales_scorecards(sd.sales_tree_kpis() if scope == "All customers"
                     else sd.ifam_sales_tree_kpis())

    # IFAM vs non-IFAM combo with contribution + LY index on second axis
    section("IFAM vs non-IFAM")
    combo_pick = st.selectbox("Metric", [m for m, c in sd.COMBO_METRICS.items()
                                          if not c.get("ifam_only")], key="combo_sales")
    cdf = sd.combo_series(combo_pick, start_date, end_date, granularity)
    lines = [c for c in ("Contribution %", "LY Index") if c in cdf]
    st.plotly_chart(viz.combo(cdf, line_cols=lines, height=320), width='stretch')

    # Actual vs Budget trend
    section("Sales vs Budget")
    st.caption(f"{start_date:%d %b} to {end_date:%d %b}, by {granularity}")
    tr = sd.trend_series(start_date, end_date, granularity)
    target_metrics(tr["Actual"], tr["Budget"])
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=tr["period"], y=tr["Actual"], name="Actual",
                              line=dict(color=viz.CATEGORICAL[0], width=2)))
    fig.add_trace(go.Scatter(x=tr["period"], y=tr["Budget"], name="Budget",
                              line=dict(color=viz.INK_MUTED, width=2, dash="dot")))
    st.plotly_chart(viz.style(fig, height=280, show_legend=True), width='stretch')

    over_time("sales", ["Category", "Channel", "Store", "Region"],
              base=8.4e9, label="Sales over time")


# ============================================================ 1b. IFAM MEMBERS
def page_ifam():
    st.subheader("IFAM Members")
    st.markdown("#### Behaviour and value")

    st.caption("Sales metrics for members live on Sales Tree — set Scope to "
               "\"IFAM members only\".")

    # Base and growth
    section("Base and growth")
    h = sd.ifam_member_health()
    nvr = sd.new_vs_returning()
    m1, m2, m3, m4 = st.columns(4)
    tile(m1, "Total IFAM Members", viz.fmt_num(h["total_members"]))
    tile(m2, "New Member Acquisition", viz.fmt_num(h["new_acquisition"]))
    tile(m3, "Active Members", viz.fmt_num(h["active"]))
    tile(m4, "Never Active Members", viz.fmt_num(h["never_active"]))

    # Acquisition + Active Members with LY index in one row
    section("Growth against last year")
    gc1, gc2 = st.columns(2)
    for col, metric in ((gc1, "New Member Acquisition"), (gc2, "Active Members")):
        with col:
            st.caption(f"{metric}: IFAM with LY index")
            gdf = sd.combo_series(metric, start_date, end_date, granularity)
            st.plotly_chart(viz.combo(gdf, line_cols=["LY Index"], height=260),
                             width='stretch')

    # New vs Returning over time
    section("Activation")
    st.caption("Active Members: New and Returning over time")
    adf_split = sd.split_series("Active Member Type", start_date, end_date,
                                 granularity, base=float(nvr["Customers"].sum()))
    st.plotly_chart(viz.area(adf_split, height=260), width='stretch')
    st.caption(f"New Members here are {viz.fmt_num(nvr.loc[0, 'Customers'])} of "
               f"{viz.fmt_num(int(nvr['Customers'].sum()))} active buyers.")

    # Lifecycle status scorecards
    section("Lifecycle status")
    s1, s2, s3, s4 = st.columns(4)
    tile(s1, "Sleeper Members", viz.fmt_num(h["sleeper"]))
    tile(s2, "Dormant Members", viz.fmt_num(h["dormant"]))
    tile(s3, "Deleted Account Members", viz.fmt_num(h["deleted"]))
    tile(s4, "Churn Rate", f"{h['retention_churn_ratio']:.2f}")

    # Churn score distribution with plain-language band labels
    section("Churn score distribution")
    seg = st.radio("Segment", sd.CHURN_SEGMENTS, horizontal=True, key="churn_segment")
    cb = sd.churn_score_bands(seg)
    fig = px.bar(cb, x="Score Band", y="Members",
                  color_discrete_sequence=[viz.CATEGORICAL[0]],
                  text=cb["Members"].map(viz.fmt_num))
    fig.update_traces(textposition="outside")
    fig.update_yaxes(range=[0, cb["Members"].max() * 1.18])
    st.plotly_chart(bar_chart(fig, height=260), width='stretch')
    st.caption("Higher score = member is later than their usual order gap. "
               "0–40 on schedule, 41–60 a bit late, 61–80 late, 81–100 probably gone.")

    # Lifecycle Sankey with stayed stubs
    section("Customer Lifecycle")
    st.caption("Visitor → Sign-up → First Purchase → Active → "
               "Sleeper (6 months) → Dormant (12 months) → Deleted.")
    sk = sd.lifecycle_sankey()
    st.plotly_chart(viz.sankey(sk["labels"], sk["source"], sk["target"], sk["value"],
                                title="Customer Lifecycle"),
                      width='stretch')

    # RFM behaviour and value: one parameterised chart instead of three near-identical bars
    section("RFM behaviour and value")
    r1, r2, r3 = st.columns(3)
    tile(r1, "CLTV", viz.fmt_idr(h["cltv"]))
    tile(r2, "Customer Spend (D/W/M)", viz.fmt_idr(sd.sales_tree_kpis()["customer_spend"]))
    tile(r3, "Last Transaction (median days)", f"{sd.recency_median_days()}")

    rfm_pick = st.radio("RFM Measure", ["Recency", "Frequency", "Monetary"],
                        horizontal=True, key="rfm_measure")
    if rfm_pick == "Recency":
        rfm = sd.recency_bands()
        x_col, cap_text = "Days Since Last Purchase", (
            "Days since last purchase. Members who never bought and deleted accounts "
            "have no last transaction, so they sit outside this chart.")
    elif rfm_pick == "Frequency":
        rfm = sd.frequency_tiers()
        x_col, cap_text = "Tier", "Purchases per member."
    else:
        rfm = sd.spend_bands()
        x_col, cap_text = "Spend Band", "Members by lifetime spend."
    fig = px.bar(rfm, x=x_col, y="Members",
                  color_discrete_sequence=[viz.CATEGORICAL[0]],
                  text=rfm["Members"].map(viz.fmt_num))
    fig.update_traces(textposition="outside")
    fig.update_yaxes(range=[0, rfm["Members"].max() * 1.18])
    st.plotly_chart(bar_chart(fig), width='stretch')
    st.caption(cap_text)

    section("Store Growth YoY")
    sg = sd.store_growth_yoy()
    fig = px.bar(sg, x="Store", y="YoY %", color_discrete_sequence=viz.CATEGORICAL)
    fig.update_xaxes(tickangle=-25)
    st.plotly_chart(bar_chart(fig), width='stretch')

    st.divider()
    st.markdown("#### Profile and contactability")
    st.caption(f"Personal data. Cross-tabs suppress any cell under "
               f"{sd.MIN_CELL_MEMBERS} members. Check your data protection policy before export.")

    # Demographics in one row: age, gender, living situation, building type
    section("Demographics")
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.caption("Age Group")
        ad = sd.age_distribution()
        fig = px.bar(ad, x="Age Group", y="Members", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(bar_chart(fig, height=300), width='stretch')
    with col2:
        st.caption("Gender")
        g = sd.gender_split()
        fig = px.pie(g, names="Gender", values="Members", hole=0.5,
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=300), width='stretch')
    with col3:
        st.caption("Living Situation")
        ls = sd.living_situation()
        fig = px.bar(ls, x="Living Situation", y="Members", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(bar_chart(fig, height=300), width='stretch')
    with col4:
        st.caption("Building Type")
        bt = sd.building_type()
        fig = px.bar(bt, x="Building Type", y="Members", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(bar_chart(fig, height=300), width='stretch')

    # Attribute stack + reachability table
    section("Attribute Completeness and Reachability")
    stack = sd.attribute_stack()
    fig = px.bar(stack, x="Members", y="Attribute", color="Status", orientation="h",
                  barmode="stack",
                  category_orders={"Status": ["Reachable", "Complete, opted out", "Missing"]},
                  color_discrete_sequence=[viz.CATEGORICAL[0], viz.CATEGORICAL[2], viz.GRID])
    st.plotly_chart(bar_chart(fig, height=260, category_axis="y"), width='stretch')
    st.caption("Reachable applies subscribe status on top of completeness: a filled-in "
               "phone number the member unsubscribed from is not reachable.")
    ar = sd.attribute_reachability()
    st.dataframe(ar[["Attribute", "Completeness %", "Complete Members", "Opt-in %",
                     "Reachable Members"]].sort_values("Reachable Members", ascending=False),
                 hide_index=True, width='stretch')

    over_time("members", ["Lifecycle", "Member Category", "Channel", "Store"],
              base=42_000, label="Members over time")


# ============================================================ 2. COMMERCE PERFORMANCE
def page_commerce():
    st.subheader("Item Level")

    # One search box scoping both top-items and FBT blocks
    section("Item search")
    q = st.text_input("Item filter", placeholder=sd.ITEM_CODE_HINT, key="item_query")
    picked = sd.item_search(q)
    if q and not picked:
        st.info("Nothing matches that code. Clear the box to see every item.")
        picked = sd.item_search("")
    if q:
        st.caption(f"{len(picked)} of {len(sd.ITEM_CODES)} items: {', '.join(picked)}")

    # Top items: units + revenue side by side
    section("Top items")
    items = sd.top_items()
    items = items[items["Item"].isin(picked)]
    col1, col2 = st.columns(2)
    with col1:
        st.caption("Top Items by Units Sold")
        ti = items.sort_values("Units Sold")
        fig = px.bar(ti, x="Units Sold", y="Item", orientation="h",
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=320), width='stretch')
    with col2:
        st.caption("Top Items by Revenue")
        ti2 = items.sort_values("Revenue")
        fig = px.bar(ti2, x="Revenue", y="Item", orientation="h",
                      color_discrete_sequence=[viz.CATEGORICAL[1]])
        st.plotly_chart(viz.style(fig, height=320), width='stretch')

    # FBT: focus bar + top combinations share one item input
    col1, col2 = st.columns([3, 2])
    with col1:
        section("Frequently Bought Together")
        mq = st.text_input("Item", placeholder=sd.ITEM_CODE_HINT, key="fbt_matrix_item")
        focus = sd.fbt_resolve(mq)
        if mq and not focus:
            st.caption(f"No basket data for that code. Try {', '.join(sd.FBT_ITEMS)}.")
        if focus:
            st.caption(f"What shares a basket with {focus}")
            ff = sd.fbt_focus(focus)
            fig = px.bar(ff, x="Co-occurrence", y="Item", orientation="h",
                          color_discrete_sequence=viz.CATEGORICAL)
            fig.update_layout(xaxis_title=None, yaxis_title=None)
            fig.update_yaxes(automargin=True)
            st.plotly_chart(viz.style(fig, height=320), width='stretch')
        else:
            st.caption("Co-occurrence across the top items")
            st.plotly_chart(viz.heatmap(sd.fbt_matrix()), width='stretch')
    with col2:
        section("Campaign Lift vs Baseline")
        cl = sd.campaign_lift()
        above = int((cl["Lift %"] > 0).sum())
        l1, l2, l3 = st.columns(3)
        l1.metric("Average lift", f"{cl['Lift %'].mean():+.1f}%")
        l2.metric("Best campaign", f"{cl['Lift %'].max():+.1f}%")
        l3.metric("Above baseline", f"{above} of {len(cl)}")
        fig = px.bar(cl, x="Campaign", y="Lift %", color_discrete_sequence=viz.CATEGORICAL)
        # baseline reference line at 0%
        fig.add_hline(y=0, line_dash="dot", line_color=viz.INK_MUTED)
        st.plotly_chart(viz.style(fig, height=340), width='stretch')

    # Top combinations / weakest combinations merged into one grouped bar
    combo_focus = sd.fbt_resolve(q)
    scope = f" containing {combo_focus}" if combo_focus else ""
    combos = sd.fbt_combinations(3, combo_focus or "")
    section("Top 3-item sets")
    if combos.empty:
        st.info(f"No 3-item sets{scope}. Try a smaller set size.")
    else:
        shown = combos.sort_values("Co-occurrence").tail(10)
        st.caption(f"By co-occurrence{scope}")
        fig = px.bar(shown, x="Co-occurrence", y="Pair", orientation="h",
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=320), width='stretch')

    measure = st.selectbox("Measure", list(sd.ITEM_MEASURES), key="item_measure")
    over_time("item", ["Item", "Category", "Channel", "IFAM/NON IFAM"],
              base=sd.ITEM_MEASURES[measure], label=f"{measure} over time")

    st.divider()
    st.subheader("Transaction Level")

    # Scorecards
    section("Transaction scorecards")
    tk1, tk2, tk3, tk4 = st.columns(4)
    ooo = sd.online_offline_txn()
    tile(tk1, "No. of Transactions", viz.fmt_num(ooo["Transactions"].sum()))
    tile(tk2, "Returned Transactions", "2.1%")
    tile(tk3, "Average Transaction Value", viz.fmt_idr(sd.sales_tree_kpis()["avg_check"]))
    tile(tk4, "Discount Usage Rate", f"{sd.discount_usage_rate():.1f}%")

    # Category → Area → Room treemap replaces standalone category/area/room bars
    section("Sales Tree: Category → Area → Room")
    tdf = sd.sales_tree_treemap()
    fig = px.treemap(tdf, path=["Category", "Area", "Room"], values="Sales",
                      color="Category", color_discrete_sequence=viz.CATEGORICAL)
    st.plotly_chart(viz.style(fig, height=340), width='stretch')

    # Time of day heatmap + payment donut side by side
    col1, col2 = st.columns([3, 2])
    with col1:
        section("Time of Day Distribution")
        hm_metric = st.radio("Measure", sd.HOURLY_METRICS, horizontal=True, key="hourly_metric")
        day_type = st.radio("Day type", ["All days", "Weekday", "Weekend"],
                             horizontal=True, key="hourly_day_type")
        st.caption(day_type.lower())
        st.plotly_chart(viz.heatmap(sd.hourly_heatmap(hm_metric, day_type)), width='stretch')
    with col2:
        section("Payment Method Mix")
        pm = sd.payment_mix()
        fig = px.pie(pm, names="Method", values="Share", hole=0.5,
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=300), width='stretch')

    # Online/Offline + Food/HF grouped bars
    col1, col2 = st.columns(2)
    with col1:
        section("Online vs Offline Transactions")
        ooo = apply_filters(sd.online_offline_txn(), channel_col="Channel")
        fig = px.bar(ooo, x="Channel", y="Transactions", color="Channel",
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=260, show_legend=False), width='stretch')
    with col2:
        section("Food vs Home Furnishing Transactions")
        fh = apply_filters(sd.food_hf_split(), category_col="Category")
        fig = px.bar(fh, x="Category", y="Transactions", color="Category",
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=260, show_legend=False), width='stretch')

    # Transaction journey Sankey
    ts = sd.transaction_sankey()
    section("Transaction Journey")
    st.caption(f"First channel → second channel → third channel. "
               f"{viz.fmt_num(ts['total'])} members, each counted once at every stage.")
    st.plotly_chart(viz.sankey(ts["labels"], ts["source"], ts["target"], ts["value"],
                                title="Transaction Journey", columns=ts["columns"]),
                     width='stretch')

    over_time("txn", ["Category", "Channel", "IFAM/NON IFAM", "Payment Method", "Store"],
              base=6_800, label="Transactions over time")


# ============================================================ 3. MAPS
def page_maps():
    st.subheader("Spatial Analysis")

    section("Boundary level")
    LEVEL_LABEL = {"Village": "Village (Kelurahan/Desa)",
                    "Sub-district": "Sub-district (Kecamatan)",
                    "District": "District (Kabupaten/Kota)"}
    level = st.radio("Boundary level", list(sd.BOUNDARY_LEVELS), index=2,
                      horizontal=True, key="maps_level",
                      format_func=lambda l: LEVEL_LABEL[l])
    geojson, poly = sd.admin_polygons(level)
    view = sd.map_center(level)
    pins = sd.STORE_PINS

    # Area KPIs
    section("Area scorecards")
    ak = sd.area_txn_kpis(level)
    m1, m2, m3, m4 = st.columns(4)
    tile(m1, "Transactions", viz.fmt_num(ak["transactions"]))
    tile(m2, "Net Sales", viz.fmt_idr(ak["net_sales"]))
    tile(m3, "Average Basket Size", f"{ak['avg_basket']:.2f}")
    tile(m4, "Average Ticket Size", viz.fmt_idr(ak["avg_ticket"]))
    m5, m6, m7, m8 = st.columns(4)
    tile(m5, "Members", viz.fmt_num(ak["members"]))
    tile(m6, "Active Members", viz.fmt_num(ak["active_members"]))
    tile(m7, "New Members", viz.fmt_num(ak["new_members"]))
    tile(m8, "Items Sold", viz.fmt_num(ak["items_sold"]))
    m9, m10, m11, m12 = st.columns(4)
    tile(m9, "Sales per Member", viz.fmt_idr(ak["sales_per_member"]))
    tile(m10, "Transactions per Member", f"{ak['txn_per_member']:.2f}")
    tile(m11, "Areas Covered", viz.fmt_num(ak["areas"]))
    tile(m12, "Stores", viz.fmt_num(ak["stores"]))
    st.caption(f"Every figure is totalled over the {ak['areas']} areas drawn on the maps "
               "below, so the tiles and the maps can never quote different numbers.")

    # One map with metric toggle instead of two fixed maps
    section("Catchment map")
    map_metric = st.radio("Map metric", ["Members", "Transactions", "Net Sales", "Avg Basket Size", "Avg Ticket Size"],
                           horizontal=True, key="maps_metric")
    st.caption(f"{'Store Catchment Density' if map_metric=='Members' else 'Transaction performance by area'}: {level.lower()}")
    st.plotly_chart(viz.choropleth(geojson, poly, map_metric, view=view, pins=pins,
                                    hover=["Transactions", "Net Sales"] if map_metric == "Members" else ["Members"]),
                     width='stretch')

    # Region leaderboard — filter by the selected PMA/Non-PMA areas directly
    section("Transactions by Region")
    rt = sd.region_transactions()
    picked_regions = [_region_choices_to_names([c])[0] for c in region_filter]
    if picked_regions:
        rt = rt[rt["Region"].isin(picked_regions)]
    metric_pick = st.radio("Metric", sd.AREA_TXN_METRICS, horizontal=True, key="maps_txn_metric")
    if metric_pick in ("Net Sales", "Avg Ticket Size"):
        fmt = viz.fmt_idr
    elif metric_pick == "Avg Basket Size":
        fmt = lambda v: f"{v:.2f}"
    else:
        fmt = viz.fmt_num
    fig = px.bar(rt, x="Region", y=metric_pick, color_discrete_sequence=viz.CATEGORICAL,
                  text=rt[metric_pick].map(fmt))
    fig.update_traces(textposition="outside")
    fig.update_xaxes(tickangle=-15)
    fig.update_yaxes(range=[0, rt[metric_pick].max() * 1.18])
    st.plotly_chart(viz.style(fig, height=300), width='stretch')

    with st.expander("All transaction metrics by region"):
        show = rt.copy()
        show["Net Sales"] = show["Net Sales"].map(viz.fmt_idr)
        show["Avg Ticket Size"] = show["Avg Ticket Size"].map(viz.fmt_idr)
        st.dataframe(show, hide_index=True, width='stretch')

    over_time("area", ["Region", "Store", "Category"],
              base=6_800, label="Transactions over time by area")

    st.divider()
    st.subheader("Member Demographics by Area")
    d1, d2 = st.columns([2, 1])
    attribute = d1.radio("Attribute", list(sd.AREA_DEMOGRAPHICS), horizontal=True,
                          key="maps_demo_attr")
    category = d2.selectbox("Map this band", sd.AREA_DEMOGRAPHICS[attribute],
                             key="maps_demo_cat")

    dc1, dc2 = st.columns(2)
    with dc1:
        st.caption(f"{attribute} mix, largest areas first")
        mix = sd.area_demographic_mix(level, attribute)
        fig = px.bar(mix, x="Share %", y="Area", color=attribute, orientation="h",
                      barmode="stack", color_discrete_sequence=viz.CATEGORICAL,
                      category_orders={attribute: sd.AREA_DEMOGRAPHICS[attribute],
                                       "Area": list(dict.fromkeys(mix["Area"]))[::-1]})
        fig.update_layout(xaxis_title=None, yaxis_title=None)
        fig.update_xaxes(range=[0, 100], ticksuffix="%")
        fig.update_yaxes(automargin=True)
        st.plotly_chart(viz.style(fig, height=380, show_legend=True), width='stretch')
    with dc2:
        st.caption(f"Share of members: {category}")
        share = sd.area_demographic_share(level, attribute, category)
        st.plotly_chart(viz.choropleth(geojson, share, "Share %", height=380, view=view,
                                        pins=pins, hover=["Members"]),
                         width='stretch')

    dsup = sd.area_demographic_suppression(level, attribute)
    st.caption(f"Cross-tabs suppress any area/{attribute.lower()} cell under "
               f"{dsup['floor']} members: {dsup['suppressed']} of {dsup['cells']} cells are "
               "hidden here, so the bands do not add back to the area total. Member "
               "locations are never plotted individually.")

    st.divider()
    st.subheader("Delivery")
    dp = sd.delivery_perf()
    v1, v2, v3 = st.columns(3)
    tile(v1, "On-time Delivery Rate", f"{dp.loc[0,'Value']:.1f}%")
    tile(v2, "Avg Delivery Days", f"{dp.loc[1,'Value']:.1f}")
    tile(v3, "Damage Rate", f"{dp.loc[2,'Value']:.1f}%")

    section("Delivery by area")
    del_metric = st.radio("Rate", ["On-time Delivery Rate", "Avg Delivery Days", "Damage Rate"],
                           horizontal=True, key="maps_delivery_metric")
    st.plotly_chart(viz.choropleth(geojson, poly, del_metric, height=380, view=view, pins=pins,
                                    hover=["Transactions"]),
                     width='stretch')
    st.caption("Darker means worse for Avg Delivery Days and Damage Rate; "
               "darker means better for On-time Delivery Rate.")


# ============================================================ 4. COUPON
def page_coupon():
    st.subheader("Coupon")
    section("Coupon scorecards")
    _, cinfo = sd.coupon_funnel()
    c1, c2, c3, c4 = st.columns(4)
    tile(c1, "Coupons Issued", viz.fmt_num(cinfo["issued"]))
    tile(c2, "Redemption Rate", f"{cinfo['redemption_rate']:.1f}%")
    tile(c3, "Unredemption Rate", f"{cinfo['unredemption_rate']:.1f}%")
    tile(c4, "Avg Time-to-Redeem", "6.4 days")
    st.caption(f"Unredemption Rate covers coupons that expired or were cancelled: "
               f"{viz.fmt_num(cinfo['expired'])} expired and "
               f"{viz.fmt_num(cinfo['cancelled'])} cancelled of "
               f"{viz.fmt_num(cinfo['issued'])} issued.")

    # One row: funnel + uplift side by side
    col1, col2 = st.columns([2, 3])
    with col1:
        section("Issued → Redeemed")
        cf, _ = sd.coupon_funnel()
        st.plotly_chart(viz.funnel(cf["stage"].tolist(), cf["value"].tolist()), width='stretch')
    with col2:
        section("Coupon-attributed Uplift by Type")
        cu = sd.coupon_uplift()
        fig = px.bar(cu, x="Coupon Type", y="Uplift %", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=320), width='stretch')

    # Lifecycle: one parameterised funnel + grouped stage bar
    section("Coupon lifecycle: Create → Verify → Redeem")
    type_pick = st.selectbox("Coupon type", sd.COUPON_TYPES,
                             index=sd.COUPON_TYPES.index("Discount Basket"),
                             key="coupon_lifecycle_type")
    lc1, lc2 = st.columns([2, 3])
    with lc1:
        st.caption(f"{type_pick}: Create → Verify → Redeem")
        clf = sd.coupon_lifecycle_funnel(type_pick)
        st.plotly_chart(viz.funnel(clf["stage"].tolist(), clf["value"].tolist()),
                        width='stretch')
    with lc2:
        st.caption("Coupons at each stage, by coupon type")
        cl = sd.coupon_lifecycle()
        fig = px.bar(cl, x="Stage", y="Coupons", color="Coupon Type", barmode="group",
                     text=cl["Coupons"].map(viz.fmt_num),
                     color_discrete_sequence=viz.CATEGORICAL)
        fig.update_traces(textposition="outside")
        fig.update_yaxes(range=[0, cl["Coupons"].max() * 1.18])
        st.plotly_chart(viz.style(fig, height=320, show_legend=True), width='stretch')
    st.caption("Discount Basket verifies the basket at the till, so it loses more "
               "coupons between create and verify than Continuity does.")

    over_time("coupon", ["Coupon Type", "Store", "Channel"],
              base=48_000, label="Coupons over time")


# ============================================================ 5. USER INVOLVEMENT
def page_activity():
    st.subheader("User Involvement in Activity")
    section("Activity scorecards")
    ak = sd.activity_kpis()
    a1, a2, a3, a4 = st.columns(4)
    tile(a1, "No. of Participants", viz.fmt_num(ak["participants"]))
    tile(a2, "Completion Rate", f"{ak['completion_rate']:.1f}%")
    tile(a3, "Repeat Participation", f"{ak['repeat_participation']:.1f}%")
    tile(a4, "Incremental Sales", viz.fmt_idr(ak["incremental_sales"]))
    st.caption(f"Participation Rate = participants ÷ reached "
               f"({viz.fmt_num(ak['reached'])}). Addressable base: "
               f"{viz.fmt_num(ak['eligible_base'])}.")

    # Funnel + activity type bar
    col1, col2 = st.columns([2, 3])
    with col1:
        section("Participation Funnel")
        af = sd.activity_funnel()
        st.plotly_chart(viz.funnel(af["stage"].tolist(), af["value"].tolist()), width='stretch')
    with col2:
        section("Participants by Activity Type")
        at = sd.activity_type_breakdown()
        fig = px.bar(at, x="Activity", y="Participants", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=320), width='stretch')

    over_time("activity", ["Activity", "Store", "IFAM/NON IFAM"],
              base=11_400, label="Participants over time")


# ============================================================ 6. CAMPAIGN & COMMS
def page_campaign():
    st.subheader("Campaign-level (cross-channel)")
    st.caption(f"Attribution: {sd.ATTRIBUTION_MODEL}.")
    section("Campaign scorecards")
    cx = sd.campaign_totals()
    x1, x2, x3, x4 = st.columns(4)
    tile(x1, "Reachable Members", viz.fmt_num(cx["reach"]))
    tile(x2, "Messages Sent", viz.fmt_num(cx["sent"]))
    tile(x3, "Conversions", viz.fmt_num(cx["conversions"]))
    tile(x4, "Attributed Revenue", viz.fmt_idr(cx["revenue"]))

    # Reach + Conversions + Revenue as one grouped bar with metric toggle
    section("Performance by comms channel")
    metric = st.radio("Metric", ["Reach %", "Conversions", "Attributed Revenue"],
                       horizontal=True, key="campaign_bar_metric")
    if metric == "Reach %":
        df = apply_filters(sd.channel_reach())
        y = "Reach %"
    elif metric == "Conversions":
        df = apply_filters(sd.channel_conversions())
        df["Share %"] = (df["Conversions"] / df["Conversions"].sum() * 100).round(1)
        y = "Conversions"
    else:
        df = apply_filters(sd.campaign_channel_revenue())
        y = "Attributed Revenue"
    fig = px.bar(df, x="Comms Channel", y=y, color_discrete_sequence=viz.CATEGORICAL,
                  text=df[y].map(viz.fmt_num) if y != "Conversions" else df["Share %"].astype(str) + "%")
    fig.update_traces(textposition="outside")
    fig.update_yaxes(range=[0, df[y].max() * 1.18])
    st.plotly_chart(viz.style(fig, height=280, show_legend=False), width='stretch')

    st.divider()
    st.subheader("Channel Detail")
    channel_pick = st.radio("Channel", sd.COMMS_CHANNELS + ["Architect"], horizontal=True)
    section(f"{channel_pick} scorecards")

    # Parameterised funnel: same shape for Email, WhatsApp, Push, Architect
    if channel_pick in sd.COMMS_CHANNELS:
        if channel_pick == "Email":
            funnel_df = sd.email_funnel()
            stg = dict(zip(funnel_df["stage"], funnel_df["value"]))
            eh = sd.email_hygiene()
            e1, e2, e3, e4 = st.columns(4)
            tile(e1, "Sent", viz.fmt_num(stg["Sent"]))
            tile(e2, "Delivered", viz.fmt_num(stg["Delivered"]))
            tile(e3, "Open Rate", f"{stg['Opened'] / stg['Delivered'] * 100:.1f}%")
            tile(e4, "Click-Through Rate", f"{stg['Clicked'] / stg['Delivered'] * 100:.1f}%")
            e5, e6, e7, e8 = st.columns(4)
            tile(e5, "Click-to-Open Rate", f"{stg['Clicked'] / stg['Opened'] * 100:.1f}%")
            tile(e6, "Conversion Rate", f"{stg['Converted'] / stg['Delivered'] * 100:.1f}%")
            tile(e7, "Unsubscribes", viz.fmt_num(eh["unsubscribes"]))
            tile(e8, "Bounces / Spam", f"{viz.fmt_num(eh['bounces'])} / {viz.fmt_num(eh['spam_reports'])}")
            stages = funnel_df["stage"].tolist()
            values = funnel_df["value"].tolist()
        elif channel_pick == "WhatsApp":
            funnel_df = sd.whatsapp_funnel()
            stg = dict(zip(funnel_df["stage"], funnel_df["value"]))
            wa = sd.whatsapp_blast()
            e1, e2, e3, e4 = st.columns(4)
            tile(e1, "Sent", viz.fmt_num(stg["Sent"]))
            tile(e2, "Delivery Rate", f"{stg['Delivered'] / stg['Sent'] * 100:.1f}%")
            tile(e3, "Read Rate", f"{wa['read_rate']:.1f}%")
            tile(e4, "Click Rate", f"{wa['click_rate']:.1f}%")
            stages = funnel_df["stage"].tolist()
            values = funnel_df["value"].tolist()
        else:
            funnel_df = sd.push_funnel(channel_pick)
            stg = dict(zip(funnel_df["stage"], funnel_df["value"]))
            e1, e2, e3, e4 = st.columns(4)
            tile(e1, "Sent", viz.fmt_num(stg["Sent"]))
            tile(e2, "Delivery Rate", f"{stg['Delivered'] / stg['Sent'] * 100:.1f}%")
            tile(e3, "Open Rate", f"{stg['Opened'] / stg['Delivered'] * 100:.1f}%")
            tile(e4, "Click-Through Rate", f"{stg['Clicked'] / stg['Delivered'] * 100:.1f}%")
            stages = funnel_df["stage"].tolist()
            values = funnel_df["value"].tolist()
        section(f"{channel_pick} Funnel")
        st.caption(" → ".join(stages))
        st.plotly_chart(viz.funnel(stages, values), width='stretch')
    else:
        ajk = sd.architect_kpis()
        e1, e2, e3, e4 = st.columns(4)
        tile(e1, "Triggered", viz.fmt_num(ajk["triggered"]))
        tile(e2, "Sent", viz.fmt_num(ajk["sent"]))
        tile(e3, "Delivered", viz.fmt_num(ajk["delivered"]))
        tile(e4, "Entered", viz.fmt_num(ajk["entered"]))
        e5, e6, e7, e8 = st.columns(4)
        tile(e5, "Completed", viz.fmt_num(ajk["completed"]))
        tile(e6, "Delivery Rate", f"{ajk['delivery_rate']:.1f}%")
        tile(e7, "Drop Rate", f"{ajk['drop_rate']:.1f}%")
        tile(e8, "AOV", viz.fmt_idr(ajk["aov"]))
        section("Architect Triggered Journey")
        st.caption("Triggered → Sent → Delivered → Entered → Completed")
        aj = sd.architect_journey()
        st.plotly_chart(viz.funnel(aj["stage"].tolist(), aj["value"].tolist()), width='stretch')

    over_time("comms", ["Comms Channel", "IFAM/NON IFAM"],
              base=350_000, label="Messages over time")


# ============================================================ 7. WEB/APP BEHAVIOUR (GA4)
def page_web():
    st.subheader("Acquisition")
    section("Acquisition scorecards")
    ga = sd.ga4_acquisition()
    g1, g2, g3, g4 = st.columns(4)
    tile(g1, "Total Users", viz.fmt_num(ga["total_users"]))
    tile(g2, "Active Users", viz.fmt_num(ga["active_users"]))
    tile(g3, "New Users", viz.fmt_num(ga["new_users"]))
    tile(g4, "Sessions", viz.fmt_num(ga["sessions"]))

    section("Sessions by Channel / Source-Medium")
    sc = apply_filters(sd.ga4_sessions_by_channel())
    fig = px.bar(sc, x="Sessions", y="GA4 Channel", orientation="h", color_discrete_sequence=viz.CATEGORICAL)
    st.plotly_chart(viz.style(fig, height=300), width='stretch')

    st.divider()
    st.subheader("Engagement")
    section("Engagement scorecards")
    ge = sd.ga4_engagement()
    n1, n2, n3, n4 = st.columns(4)
    tile(n1, "Engaged Sessions", viz.fmt_num(ge["engaged_sessions"]))
    tile(n2, "Engagement Rate", f"{ge['engagement_rate']:.1f}%")
    tile(n3, "Avg Engagement Time", f"{ge['avg_engagement_time_s']}s")
    tile(n4, "Views", viz.fmt_num(ge["views"]))

    section("Engagement Funnel")
    st.caption("View Item → Add to Cart → Begin Checkout → Add Shipping → Add Payment → Purchase")
    enf = sd.engagement_funnel()
    chk = sd.checkout_funnel()
    # Merge into one 6-stage funnel
    stages = enf["stage"].tolist() + chk["stage"].tolist()[1:]
    values = enf["value"].tolist() + chk["value"].tolist()[1:]
    st.plotly_chart(viz.funnel(stages, values), width='stretch')

    st.divider()
    st.subheader("Conversion")
    section("Conversion scorecards")
    ck = sd.conversion_kpis()
    v1, v2, v3, v4 = st.columns(4)
    tile(v1, "Purchases", viz.fmt_num(ck["purchases"]))
    tile(v2, "Session Conversion Rate", f"{ck['conversion_rate']:.1f}%")
    tile(v3, "Checkout Completion Rate", f"{ck['checkout_completion']:.1f}%")
    tile(v4, "Cart Abandonment Rate", f"{ck['cart_abandonment']:.1f}%")

    st.divider()
    st.subheader("Retention")
    section("Retention scorecards")
    rt = sd.retention_trend()
    au = sd.app_uninstalls()
    r1, r2, r3 = st.columns(3)
    tile(r1, "Active Rate (members)", "28.0%")
    tile(r2, "DAU/MAU Stickiness", f"{(rt['DAU'].mean()/rt['MAU'].mean())*100:.1f}%")
    tile(r3, "App Uninstalls", viz.fmt_num(au["Uninstalls"].sum()))

    col1, col2 = st.columns([3, 2])
    with col1:
        section("Daily / Weekly / Monthly Active Users")
        fig = go.Figure()
        for i, col in enumerate(["DAU", "WAU", "MAU"]):
            fig.add_trace(go.Scatter(x=rt["date"], y=rt[col], name=col,
                                      line=dict(color=viz.CATEGORICAL[i], width=2)))
        st.plotly_chart(viz.style(fig, height=280, show_legend=True), width='stretch')
    with col2:
        section("App Uninstalls")
        fig = px.bar(au, x="date", y="Uninstalls", color_discrete_sequence=[viz.CATEGORICAL[5]])
        st.plotly_chart(viz.style(fig, height=280), width='stretch')

    st.divider()
    st.subheader("Platform / Tech")
    # Platform split as scorecards rather than a mislabelled index bar
    section("Platform scorecards")
    ps = sd.platform_split()
    p1, p2 = st.columns(2)
    tile(p1, "Web Transactions (index)", viz.fmt_num(ps.loc[ps["Platform"] == "Web", "Transactions"].iloc[0]))
    tile(p2, "App Transactions (index)", viz.fmt_num(ps.loc[ps["Platform"] == "App", "Transactions"].iloc[0]))
    st.caption("App runs about 2.14× web transactions. Values are index-based, not counts.")

    col1, col2 = st.columns(2)
    with col1:
        section("Platform Split")
        fig = px.bar(ps, x="Platform", y="Transactions", color="Platform",
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=260, show_legend=False), width='stretch')
    with col2:
        section("Device Category")
        dc = sd.device_category()
        fig = px.pie(dc, names="Device", values="Sessions", hole=0.5,
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=260), width='stretch')

    over_time("ga4", ["GA4 Channel", "Device", "IFAM/NON IFAM"],
              base=142_000, label="Sessions over time")


# ============================================================ 8. PULSE CX
def page_pulsecx():
    st.subheader("Pulse CX")
    section("Pulse CX scorecards")
    hc = sd.happy_customer_score()
    c1, c2, c3, c4 = st.columns(4)
    tile(c1, "Happy Customer Score", f"{hc['score']:.1f}")
    tile(c2, "Score Index", f"{hc['index']:.0f}")
    tile(c3, "Responses", viz.fmt_num(hc["responses"]))
    tile(c4, "Stores Covered", viz.fmt_num(hc["stores"]))

    # Sentiment bars replace wordcloud; exact table below gives the full ranked list
    section("Voice of Customer")
    st.caption("Terms by sentiment")
    voc = sd.voice_of_customer()
    tone = {"positive": viz.CATEGORICAL[1], "neutral": viz.INK_MUTED, "negative": viz.CATEGORICAL[5]}
    fig = px.bar(voc, x="Mentions", y="Term", color="Sentiment", orientation="h",
                  color_discrete_map=tone, category_orders={"Sentiment": ["positive", "neutral", "negative"]})
    fig.update_layout(xaxis_title=None, yaxis_title=None)
    fig.update_yaxes(automargin=True)
    st.plotly_chart(viz.style(fig, height=360, show_legend=True), width='stretch')
    st.caption("Green = positive, grey = neutral, red = negative. "
               "Table below gives exact mention counts for every term.")

    st.dataframe(voc.sort_values("Mentions", ascending=False),
                 hide_index=True, width='stretch')

    over_time("pulse", ["Store", "IFAM/NON IFAM"], base=3_100,
              label="Responses over time")


# ---------------------------------------------------------------- navigation
st.navigation([
    st.Page(page_sales_tree, title="Sales Tree", default=True),
    st.Page(page_ifam, title="IFAM Members"),
    st.Page(page_commerce, title="Commerce Performance"),
    st.Page(page_maps, title="MAPS"),
    st.Page(page_coupon, title="Coupon"),
    st.Page(page_activity, title="User Involvement"),
    st.Page(page_campaign, title="Campaign & Comms"),
    st.Page(page_web, title="Web/App Behaviour"),
    st.Page(page_pulsecx, title="Pulse CX"),
]).run()
