"""IFAM Marketing Dashboard, mockup on synthetic data.

Visual mockup only. sample_data.py generates every number; nothing here reads a
live source.

ponytail: only Date Range and Granularity actually reshape a chart. Everything
else in the filter bar is decorative. Wiring every filter to every chart is
real-dashboard work, not mockup work.

Layout is duplicated in export_html.py (Streamlit widgets and static HTML differ
too much to share one renderer). Change both, then regenerate.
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


def over_time(key, dimensions, *, base=6_000, label="Over time"):
    """Volume and composition over the selected window, side by side.

    Every page gets one of these. The left chart answers "is it growing", the
    right one "is the mix shifting"; both read the same series.
    """
    st.markdown(f"**{label}**")
    dim = st.selectbox("Split by", dimensions, key=f"split_{key}")
    df = sd.split_series(dim, start_date, end_date, granularity, base=base)
    c1, c2 = st.columns(2)
    with c1:
        st.caption(f"Volume by {dim.lower()}")
        st.plotly_chart(viz.area(df, height=300), use_container_width=True)
    with c2:
        st.caption(f"Composition by {dim.lower()}")
        st.plotly_chart(viz.area(df, normalize=True, height=300), use_container_width=True)


def tile(col, label, value):
    """A scorecard. The spec requires every one of them to carry a comparison to
    budget and to last year, so there is one place that renders them."""
    budget, ly = sd.kpi_deltas(label)
    col.metric(label, value, budget)
    col.caption(ly)


# ---------------------------------------------------------------- filter bar
# Date range first (dataviz skill: "the filter every reader reaches for"),
# presets before custom, real data window as the bound.
f1, f2, f3, f4, f5, f6, f7 = st.columns([1.3, 0.9, 1, 1.3, 1.1, 1.3, 1.3])
date_preset = f1.selectbox("Date Range", sd.DATE_PRESETS, index=3)
granularity = f2.selectbox("Granularity", sd.GRANULARITIES, index=1)
f3.selectbox("Channel", ["All"] + sd.REAL_CHANNELS)
# full Category dimension from the spec — Market Hall, Showroom and the rooms
# were missing before, so those cuts could not be reached at all
f4.selectbox("Category", ["All"] + sd.REAL_CATEGORIES)
f5.selectbox("Lifecycle Status", ["All"] + sd.REAL_LIFECYCLE_STATUS)
f6.selectbox("Store", ["All Stores"] + sd.REAL_STORES)
f7.selectbox("Region", ["All"] + sd.REAL_AREA_GROUPING)

custom_range = None
if date_preset == "Custom range":
    custom_range = st.date_input(
        "Custom dates", value=(sd.DATA_MAX_DATE - timedelta(weeks=12), sd.DATA_MAX_DATE),
        min_value=sd.DATA_MIN_DATE, max_value=sd.DATA_MAX_DATE,
    )
    if len(custom_range) != 2:
        custom_range = None

start_date, end_date = sd.resolve_date_range(date_preset, custom_range)
st.caption(f"Showing **{start_date:%d %b %Y} → {end_date:%d %b %Y}** · {granularity} · "
           f"data available {sd.DATA_MIN_DATE:%b %Y} – {sd.DATA_MAX_DATE:%d %b %Y}")
st.divider()


# ============================================================ 1a. SALES TREE
def page_sales_tree():
    st.subheader("General Marketing / Sales Tree")
    k = sd.sales_tree_kpis()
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

    st.markdown("**IFAM vs non-IFAM**")
    combo_pick = st.selectbox("Metric", [m for m, c in sd.COMBO_METRICS.items()
                                          if not c.get("ifam_only")], key="combo_sales")
    cdf = sd.combo_series(combo_pick, start_date, end_date, granularity)
    lines = [c for c in ("Contribution %", "LY Index") if c in cdf]
    st.plotly_chart(viz.combo(cdf, line_cols=lines, height=320), use_container_width=True)

    col1, col2 = st.columns([3, 2])
    with col1:
        st.caption("Sales Tree: Category → Subcategory")
        tdf = sd.sales_tree_treemap()
        fig = px.treemap(tdf, path=["Category", "Subcategory"], values="Sales",
                          color="Category", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=340), use_container_width=True)
    with col2:
        st.caption("Sales contribution: IKEA Family ÷ total sales")
        contrib = pd.DataFrame({"Segment": ["IKEA Family", "Non-IFAM"],
                                 "Sales": [k["sales_actual"], k["sales_actual"] * 1.9]})
        fig = px.pie(contrib, names="Segment", values="Sales", hole=0.55,
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=340), use_container_width=True)

    st.caption(f"Sales vs Goal, {start_date:%d %b} to {end_date:%d %b}, by {granularity}")
    tr = sd.trend_series(start_date, end_date, granularity)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=tr["period"], y=tr["Actual"], name="Actual",
                              line=dict(color=viz.CATEGORICAL[0], width=2)))
    fig.add_trace(go.Scatter(x=tr["period"], y=tr["Goal"], name="Goal",
                              line=dict(color=viz.INK_MUTED, width=2, dash="dot")))
    st.plotly_chart(viz.style(fig, height=280, show_legend=True), use_container_width=True)

    over_time("sales", ["Category (HF / IF)", "Channel", "Segment", "Store", "Region"],
              base=8.4e9, label="Sales over time")

# ============================================================ 1b. IFAM MEMBERS
def page_ifam():
    st.subheader("IFAM Members")

    st.markdown("#### Behaviour and value")
    k = sd.sales_tree_kpis()      # Customer Spend and Customers are derived here
    h = sd.ifam_member_health()

    st.markdown("**Base and growth**")
    p = sd.customer_group_profile()
    m1, m2, m3, m4 = st.columns(4)
    tile(m1, "Total IFAM Members", viz.fmt_num(p["total_members"]))
    tile(m2, "New Member Acquisition", viz.fmt_num(h["new_acquisition"]))
    tile(m3, "Active Members", viz.fmt_num(h["active"]))
    tile(m4, "Never Active Members", viz.fmt_num(h["never_active"]))

    gc1, gc2 = st.columns(2)
    for col, metric in ((gc1, "New Member Acquisition"), (gc2, "Active Members")):
        with col:
            st.caption(f"{metric}: IFAM with LY index")
            gdf = sd.combo_series(metric, start_date, end_date, granularity)
            st.plotly_chart(viz.combo(gdf, line_cols=["LY Index"], height=260),
                             use_container_width=True)

    nvr = sd.new_vs_returning()
    sda = sd.same_day_activation()
    bd1, bd2 = st.columns([3, 2])
    with bd1:
        st.caption("Active Members Breakdown (New Members, Returning users)")
        fig = px.pie(nvr, names="Segment", values="Customers", hole=0.55,
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=260), use_container_width=True)
    with bd2:
        tile(st.container(), "Same-day activation", f"{sda['rate']:.1f}%")
        st.caption(f"{viz.fmt_num(sda['same_day'])} of "
                   f"{viz.fmt_num(sda['registrations'])} registrations bought on the day they "
                   "signed up.")
        st.caption(f"New Members here are {viz.fmt_num(nvr.loc[0, 'Customers'])} of "
                   f"{viz.fmt_num(int(nvr['Customers'].sum()))} active buyers.")

    st.markdown("**Lifecycle status**")
    s1, s2, s3, s4 = st.columns(4)
    tile(s1, "Sleeper Members", viz.fmt_num(h["sleeper"]))
    tile(s2, "Dormant Members", viz.fmt_num(h["dormant"]))
    tile(s3, "Deleted Account Members", viz.fmt_num(h["deleted"]))
    tile(s4, "Retention:Churn Ratio", f"{h['retention_churn_ratio']:.2f}")
    st.caption("Sleeper counts members inactive 6 months or more, Dormant 12 months or "
               "more. The two overlap, so do not add them. Charts below use "
               "non-overlapping bands.")

    dc1, _ = st.columns([1, 1])
    with dc1:
        st.caption("Lifecycle bands")
        adf = pd.DataFrame({
            "Status": ["Active", "Sleeper (6–12m)", "Dormant (12m+)", "Never Active", "Deleted"],
            "Members": [h["active"], h["sleeper_band"], h["dormant"],
                        h["never_active"], h["deleted"]],
        })
        fig = px.pie(adf, names="Status", values="Members", hole=0.55,
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=280), use_container_width=True)

    st.caption("Customer Lifecycle: Visitor → Sign-up → First Purchase → Active → "
               "Sleeper (6 months) → Dormant (12 months) → Deleted.")
    sk = sd.lifecycle_sankey()
    st.plotly_chart(viz.sankey(sk["labels"], sk["source"], sk["target"], sk["value"]),
                      use_container_width=True)

    st.markdown("**RFM behaviour and value**")
    r1, r2 = st.columns(2)
    tile(r1, "CLTV", viz.fmt_idr(h["cltv"]))
    tile(r2, "Customer Spend (D/W/M)", viz.fmt_idr(k["customer_spend"]))

    col1, col2 = st.columns(2)
    with col1:
        st.caption("Frequency Tiers")
        ft = sd.frequency_tiers()
        fig = px.bar(ft, x="Tier", y="Members", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=260), use_container_width=True)
    with col2:
        st.caption("Store Growth YoY")
        sg = sd.store_growth_yoy()
        fig = px.bar(sg, x="Store", y="YoY %", color_discrete_sequence=viz.CATEGORICAL)
        fig.update_xaxes(tickangle=-25)
        st.plotly_chart(viz.style(fig, height=260), use_container_width=True)

    st.divider()
    st.markdown("#### Profile and contactability")
    st.caption(f"Personal data. Cross-tabs suppress any cell under "
               f"{sd.MIN_CELL_MEMBERS} members. Check your data protection policy before export.")

    col1, col2 = st.columns(2)
    with col1:
        st.caption("Email / Phone Subscribe Status")
        sub = sd.subscribe_status().melt(id_vars="Channel", var_name="Status", value_name="Members")
        fig = px.bar(sub, x="Channel", y="Members", color="Status", barmode="stack",
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=300, show_legend=True), use_container_width=True)
    with col2:
        st.caption("Age Group (derived from birthdate)")
        ad = sd.age_distribution()
        fig = px.bar(ad, x="Age Group", y="Members", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=300), use_container_width=True)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.caption("Gender")
        g = sd.gender_split()
        fig = px.pie(g, names="Gender", values="Members", hole=0.5,
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=280), use_container_width=True)
    with col2:
        st.caption("Living Situation")
        ls = sd.living_situation()
        fig = px.bar(ls, x="Living Situation", y="Members", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=280), use_container_width=True)
    with col3:
        st.caption("Building Type")
        bt = sd.building_type()
        fig = px.bar(bt, x="Building Type", y="Members", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=280), use_container_width=True)

    st.caption("Attribute Completeness")
    ac = sd.attribute_completeness()
    fig = px.bar(ac, x="Completeness %", y="Attribute", orientation="h",
                  color_discrete_sequence=viz.CATEGORICAL)
    st.plotly_chart(viz.style(fig, height=240), use_container_width=True)

    over_time("members", ["Lifecycle", "Member Category", "Channel", "Store"],
              base=42_000, label="Members over time")

# ============================================================ 2. COMMERCE PERFORMANCE
def page_commerce():
    st.subheader("Item Level")
    col1, col2 = st.columns(2)
    with col1:
        st.caption("Top Items by Units Sold")
        ti = sd.top_items().sort_values("Units Sold")
        fig = px.bar(ti, x="Units Sold", y="Item", orientation="h",
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=320), use_container_width=True)
    with col2:
        st.caption("Top Items by Revenue")
        ti2 = sd.top_items().sort_values("Revenue")
        fig = px.bar(ti2, x="Revenue", y="Item", orientation="h",
                      color_discrete_sequence=[viz.CATEGORICAL[1]])
        st.plotly_chart(viz.style(fig, height=320), use_container_width=True)

    col1, col2 = st.columns([3, 2])
    with col1:
        st.caption("Frequently Bought Together: co-occurrence matrix")
        st.plotly_chart(viz.heatmap(sd.fbt_matrix()), use_container_width=True)
    with col2:
        st.caption("Campaign Lift vs Baseline")
        cl = sd.campaign_lift()
        fig = px.bar(cl, x="Campaign", y="Lift %", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=340), use_container_width=True)

    st.caption("Frequently Bought Together: top combinations (Article/SPR)")
    fv0, fv1, fv2 = st.columns([1, 2, 1])
    combo_size = fv0.selectbox("Set size", [2, 3, 4],
                                format_func=lambda n: {2: "Pairs (2)", 3: "Triplets (3)", 4: "Quadruplets (4)"}[n])
    fbt_view = fv1.radio("View", ["Top combinations (bundle candidates)", "Weakest combinations (to promote)"],
                          horizontal=True, key="fbt_view")
    combos = sd.fbt_ntuples(combo_size)
    max_n = int(combos["Co-occurrence"].max())
    n_threshold = fv2.number_input("Min. co-occurrence (N)", min_value=0, max_value=max_n,
                                    value=min(50, max_n), step=10)
    if fbt_view.startswith("Top"):
        shown = combos[combos["Co-occurrence"] >= n_threshold].sort_values("Co-occurrence").tail(10)
        st.caption(f"{combo_size}-item sets co-occurring ≥ {n_threshold} times within the period "
                   f"({granularity})")
    else:
        shown = combos.sort_values("Co-occurrence", ascending=False).tail(10)
        st.caption(f"Weakest {combo_size}-item sets within the period ({granularity}) "
                   "as promotion candidates")
    if shown.empty:
        st.info("No combinations meet this threshold. Lower N.")
    else:
        fig = px.bar(shown, x="Co-occurrence", y="Pair", orientation="h",
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=320), use_container_width=True)

    over_time("item", ["Item", "Category (HF / IF)", "Channel", "Segment"],
              base=4_200, label="Units sold over time")

    st.divider()
    st.subheader("Transaction Level")
    tk1, tk2, tk3, tk4 = st.columns(4)
    ooo = sd.online_offline_txn()
    tile(tk1, "No. of Transactions", viz.fmt_num(ooo["Transactions"].sum()))
    tile(tk2, "Returned Transactions", "2.1%")
    tile(tk3, "Average Transaction Value", viz.fmt_idr(sd.sales_tree_kpis()["avg_check"]))
    tile(tk4, "Discount Usage Rate", f"{sd.discount_usage_rate():.1f}%")

    col1, col2 = st.columns([3, 2])
    with col1:
        st.caption("Time of Day Distribution")
        # a heatmap encodes one value in colour; the spec lists five behind this chart
        hm_metric = st.radio("Measure", sd.HOURLY_METRICS, horizontal=True, key="hourly_metric")
        st.plotly_chart(viz.heatmap(sd.hourly_heatmap(hm_metric)), use_container_width=True)
    with col2:
        st.caption("Payment Method Mix")
        pm = sd.payment_mix()
        fig = px.pie(pm, names="Method", values="Share", hole=0.5,
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=300), use_container_width=True)

    col1, col2 = st.columns(2)
    with col1:
        st.caption("Online vs Offline Transactions")
        fig = px.bar(ooo, x="Channel", y="Transactions", color="Channel",
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=260, show_legend=False), use_container_width=True)
    with col2:
        st.caption("Food vs Home Furnishing Transactions")
        fh = sd.food_hf_split()
        fig = px.bar(fh, x="Category", y="Transactions", color="Category",
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=260, show_legend=False), use_container_width=True)

    over_time("txn", ["Category (HF / IF)", "Channel", "Segment", "Payment Method", "Store"],
              base=6_800, label="Transactions over time")

# ============================================================ 3. MAPS -- SPATIAL
def page_maps():
    st.subheader("Spatial Analysis")
    dp = sd.delivery_perf()
    m1, m2, m3 = st.columns(3)
    tile(m1, "On-time Delivery Rate", f"{dp.loc[0,'Value']:.1f}%")
    tile(m2, "Avg Delivery Days", f"{dp.loc[1,'Value']:.1f}")
    tile(m3, "Damage Rate", f"{dp.loc[2,'Value']:.1f}%")

    # spec: boundaries follow village, sub-district and district lines
    LEVEL_LABEL = {"Village": "Village (Kelurahan/Desa)",
                    "Sub-district": "Sub-district (Kecamatan)",
                    "District": "District (Kabupaten/Kota)"}
    level = st.radio("Boundary level", list(sd.BOUNDARY_LEVELS), index=2,
                      horizontal=True, key="maps_level",
                      format_func=lambda l: LEVEL_LABEL[l])
    geojson, poly = sd.admin_polygons(level)
    sup = sd.catchment_suppression(level)
    view = sd.map_center(level)
    pins = sd.STORE_PINS

    if sup["suppressed"]:
        st.caption(f"{sup['suppressed']} areas hidden for holding fewer than "
                   f"{sup['floor']} members.")

    st.caption(f"Store Catchment Density: members per {level.lower()}")
    st.plotly_chart(viz.choropleth(geojson, poly, "Members", view=view, pins=pins,
                                    hover=["Transactions", "Net Sales"]),
                     use_container_width=True)

    st.caption("Transactions by area")
    txn_metric = st.radio("Metric", ["Transactions", "Net Sales", "Avg Basket Size",
                                      "Avg Ticket Size"], horizontal=True, key="maps_poly_metric")
    st.plotly_chart(viz.choropleth(geojson, poly, txn_metric, view=view, pins=pins,
                                    hover=["Members"]),
                     use_container_width=True)

    st.caption("Delivery by area")
    del_metric = st.radio("Rate", ["On-time Delivery Rate", "Avg Delivery Days", "Damage Rate"],
                           horizontal=True, key="maps_delivery_metric")
    st.plotly_chart(viz.choropleth(geojson, poly, del_metric, height=380, view=view, pins=pins,
                                    hover=["Transactions"]),
                     use_container_width=True)
    st.caption("On Avg Delivery Days and Damage Rate, darker means worse.")
    st.caption(f"Boundaries: {sd.BOUNDARY_ATTRIBUTION[level]}")

    st.caption("Transactions by Region")
    rt = sd.region_transactions()
    metric_pick = st.radio("Metric", ["Transactions", "Net Sales", "Avg Basket Size", "Avg Ticket Size"],
                            horizontal=True, key="maps_txn_metric")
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
    st.plotly_chart(viz.style(fig, height=300), use_container_width=True)

    with st.expander("All transaction metrics by region"):
        show = rt.copy()
        show["Net Sales"] = show["Net Sales"].map(viz.fmt_idr)
        show["Avg Ticket Size"] = show["Avg Ticket Size"].map(viz.fmt_idr)
        st.dataframe(show, hide_index=True, use_container_width=True)

    over_time("area", ["Region", "Store", "Category (HF / IF)"],
              base=6_800, label="Transactions over time by area")

# ============================================================ 4. COUPON
def page_coupon():
    st.subheader("Coupon")
    _, cinfo = sd.coupon_funnel()
    c1, c2, c3, c4 = st.columns(4)
    tile(c1, "Coupons Issued", viz.fmt_num(cinfo["issued"]))
    tile(c2, "Redemption Rate", f"{cinfo['redemption_rate']:.1f}%")
    tile(c3, "Unredeemed / Expired", viz.fmt_num(cinfo["expired"]))
    tile(c4, "Avg Time-to-Redeem", "6.4 days")

    col1, col2 = st.columns([2, 3])
    with col1:
        st.caption("Issued → Redeemed")
        cf, _ = sd.coupon_funnel()
        st.plotly_chart(viz.funnel(cf["stage"].tolist(), cf["value"].tolist()), use_container_width=True)
    with col2:
        st.caption("Coupon-attributed Uplift by Type")
        cu = sd.coupon_uplift()
        fig = px.bar(cu, x="Coupon Type", y="Uplift %", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=320), use_container_width=True)

    st.caption("Coupons Issued by Type")
    ct = sd.coupon_type_breakdown()
    fig = px.bar(ct, x="Coupon Type", y="Issued", color_discrete_sequence=viz.CATEGORICAL)
    st.plotly_chart(viz.style(fig, height=260), use_container_width=True)

    over_time("coupon", ["Coupon Type", "Store", "Channel"],
              base=48_000, label="Coupons over time")

# ============================================================ 5. USER INVOLVEMENT
def page_activity():
    st.subheader("User Involvement in Activity")
    ak = sd.activity_kpis()
    a1, a2, a3, a4 = st.columns(4)
    tile(a1, "Participation Rate", f"{ak['participation_rate']:.1f}%")
    tile(a2, "Completion Rate", f"{ak['completion_rate']:.1f}%")
    tile(a3, "Repeat Participation", f"{ak['repeat_participation']:.1f}%")
    tile(a4, "Incremental Sales", viz.fmt_idr(ak["incremental_sales"]))
    st.caption(f"Participation Rate = participants ÷ reached "
               f"({viz.fmt_num(ak['reached'])}). Addressable base: "
               f"{viz.fmt_num(ak['eligible_base'])}.")

    col1, col2 = st.columns([2, 3])
    with col1:
        st.caption("Participation Funnel")
        af = sd.activity_funnel()
        st.plotly_chart(viz.funnel(af["stage"].tolist(), af["value"].tolist()), use_container_width=True)
    with col2:
        st.caption("Participants by Activity Type")
        at = sd.activity_type_breakdown()
        fig = px.bar(at, x="Activity", y="Participants", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=320), use_container_width=True)

    over_time("activity", ["Activity", "Store", "Segment"],
              base=11_400, label="Participants over time")

# ============================================================ 6. CAMPAIGN & COMMS
def page_campaign():
    st.subheader("Campaign-level (cross-channel)")
    st.caption(f"Attribution: {sd.ATTRIBUTION_MODEL}.")
    cr = sd.channel_reach()
    col1, col2 = st.columns(2)
    with col1:
        st.caption("Reach / Reachable Members by Channel")
        fig = px.bar(cr, x="Channel", y="Reach %", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=280), use_container_width=True)
    with col2:
        st.caption("Conversions by Channel")
        cvv = sd.channel_conversions()
        cvv["Share %"] = (cvv["Conversions"] / cvv["Conversions"].sum() * 100).round(1)
        fig = px.bar(cvv, x="Channel", y="Conversions", text=cvv["Share %"].astype(str) + "%",
                      color_discrete_sequence=viz.CATEGORICAL)
        fig.update_traces(textposition="outside")
        fig.update_yaxes(range=[0, cvv["Conversions"].max() * 1.18])
        st.plotly_chart(viz.style(fig, height=280), use_container_width=True)

    st.caption("Campaign-attributed Revenue by Channel")
    cc = sd.campaign_channel_revenue()
    fig = px.bar(cc, x="Channel", y="Attributed Revenue", color_discrete_sequence=viz.CATEGORICAL)
    st.plotly_chart(viz.style(fig, height=280), use_container_width=True)

    st.divider()
    st.subheader("Channel Detail")
    channel_pick = st.radio("Channel", ["Email", "WhatsApp", "App/Web Push", "Architect"], horizontal=True)

    if channel_pick == "Email":
        ef = sd.email_funnel()
        stg = dict(zip(ef["stage"], ef["value"]))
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
        st.caption("Email Funnel: Sent → Delivered → Opened → Clicked → Converted")
        st.plotly_chart(viz.funnel(ef["stage"].tolist(), ef["value"].tolist()), use_container_width=True)

    elif channel_pick == "WhatsApp":
        wf = sd.whatsapp_funnel()
        stg = dict(zip(wf["stage"], wf["value"]))
        wa = sd.whatsapp_blast()
        e1, e2, e3, e4 = st.columns(4)
        tile(e1, "Sent", viz.fmt_num(stg["Sent"]))
        tile(e2, "Delivery Rate", f"{stg['Delivered'] / stg['Sent'] * 100:.1f}%")
        tile(e3, "Read Rate", f"{wa['read_rate']:.1f}%")
        tile(e4, "Click Rate", f"{wa['click_rate']:.1f}%")
        st.caption("WhatsApp Blast Funnel: Sent → Delivered → Read → Clicked")
        st.plotly_chart(viz.funnel(wf["stage"].tolist(), wf["value"].tolist()), use_container_width=True)

    elif channel_pick == "App/Web Push":
        pf = sd.push_funnel()
        stg = dict(zip(pf["stage"], pf["value"]))
        e1, e2, e3, e4 = st.columns(4)
        tile(e1, "Sent", viz.fmt_num(stg["Sent"]))
        tile(e2, "Delivery Rate", f"{stg['Delivered'] / stg['Sent'] * 100:.1f}%")
        tile(e3, "Open Rate", f"{stg['Opened'] / stg['Delivered'] * 100:.1f}%")
        tile(e4, "Click-Through Rate", f"{stg['Clicked'] / stg['Delivered'] * 100:.1f}%")
        st.caption("App/Web Push Funnel: Sent → Delivered → Opened → Clicked")
        st.plotly_chart(viz.funnel(pf["stage"].tolist(), pf["value"].tolist()), use_container_width=True)

    else:  # Architect
        ajk = sd.architect_kpis()
        e1, e2, e3, e4 = st.columns(4)
        tile(e1, "Entered", viz.fmt_num(ajk["entered"]))
        tile(e2, "Completed", viz.fmt_num(ajk["completed"]))
        tile(e3, "Drop Rate", f"{ajk['drop_rate']:.1f}%")
        tile(e4, "AOV", viz.fmt_idr(ajk["aov"]))
        st.caption("Architect Triggered Journey: Entered → Completed")
        aj = sd.architect_journey()
        st.plotly_chart(viz.funnel(aj["stage"].tolist(), aj["value"].tolist()), use_container_width=True)

    over_time("comms", ["Comms Channel", "Segment"],
              base=350_000, label="Messages over time")

# ============================================================ 7. WEB/APP BEHAVIOUR (GA4)
def page_web():
    st.subheader("Acquisition")
    ga = sd.ga4_acquisition()
    g1, g2, g3, g4 = st.columns(4)
    tile(g1, "Total Users", viz.fmt_num(ga["total_users"]))
    tile(g2, "Active Users", viz.fmt_num(ga["active_users"]))
    tile(g3, "New Users", viz.fmt_num(ga["new_users"]))
    tile(g4, "Sessions", viz.fmt_num(ga["sessions"]))

    st.caption("Sessions by Channel / Source-Medium")
    sc = sd.ga4_sessions_by_channel()
    fig = px.bar(sc, x="Sessions", y="Channel", orientation="h", color_discrete_sequence=viz.CATEGORICAL)
    st.plotly_chart(viz.style(fig, height=300), use_container_width=True)

    st.divider()
    st.subheader("Engagement")
    ge = sd.ga4_engagement()
    n1, n2, n3, n4 = st.columns(4)
    tile(n1, "Engaged Sessions", viz.fmt_num(ge["engaged_sessions"]))
    tile(n2, "Engagement Rate", f"{ge['engagement_rate']:.1f}%")
    tile(n3, "Avg Engagement Time", f"{ge['avg_engagement_time_s']}s")
    tile(n4, "Views", viz.fmt_num(ge["views"]))

    st.caption("Ecommerce Funnel")
    ecf = sd.ecommerce_funnel()
    st.plotly_chart(viz.funnel(ecf["stage"].tolist(), ecf["value"].tolist()), use_container_width=True)

    st.divider()
    st.subheader("Retention")
    rt = sd.retention_trend()
    au = sd.app_uninstalls()
    r1, r2, r3 = st.columns(3)
    tile(r1, "Active Rate (members)", "28.0%")
    tile(r2, "DAU/MAU Stickiness", f"{(rt['DAU'].mean()/rt['MAU'].mean())*100:.1f}%")
    tile(r3, "App Uninstalls", viz.fmt_num(au["Uninstalls"].sum()))

    col1, col2 = st.columns([3, 2])
    with col1:
        fig = go.Figure()
        for i, col in enumerate(["DAU", "WAU", "MAU"]):
            fig.add_trace(go.Scatter(x=rt["date"], y=rt[col], name=col,
                                      line=dict(color=viz.CATEGORICAL[i], width=2)))
        st.plotly_chart(viz.style(fig, height=280, show_legend=True), use_container_width=True)
    with col2:
        st.caption("App Uninstalls")
        fig = px.bar(au, x="date", y="Uninstalls", color_discrete_sequence=[viz.CATEGORICAL[5]])
        st.plotly_chart(viz.style(fig, height=280), use_container_width=True)

    st.divider()
    st.subheader("Platform / Tech")
    col1, col2 = st.columns(2)
    with col1:
        st.caption("Platform Split (Web vs App)")
        ps = sd.platform_split()
        fig = px.bar(ps, x="Platform", y="Transactions", color="Platform",
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=260, show_legend=False), use_container_width=True)
    with col2:
        st.caption("Device Category")
        dc = sd.device_category()
        fig = px.pie(dc, names="Device", values="Sessions", hole=0.5,
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=260), use_container_width=True)

    over_time("ga4", ["GA4 Channel", "Device", "Segment"],
              base=142_000, label="Sessions over time")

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
]).run()
