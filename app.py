"""IFAM Marketing Dashboard — mockup on synthetic data.

Built from `Marketing Dashboard Rquirement (version 4 Aug).docx`. Visual
mockup only — sample_data.py generates synthetic numbers scaled to real
benchmark ratios from the spec, not a live data connection. Filter option
lists ARE real production values (stores, regions, channels, segments) from
the IFAM BI warehouse — see sample_data.py's module docstring.

ponytail: only Date Range + Granularity actually reshape a chart (the trend
line) — everything else in the filter bar is decorative. Wiring every filter
to every chart is real-dashboard work, not mockup work.

Layout is duplicated in export_html.py (Streamlit widgets and static HTML
differ too much to share one renderer). Change both, then regenerate.
"""
from datetime import timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import sample_data as sd
import viz

st.set_page_config(page_title="IFAM Marketing Dashboard — Mockup", layout="wide", page_icon="📊")

st.title("IFAM Marketing Dashboard")
st.caption("Mockup on synthetic data — based on the 4 Aug requirements spec. Not connected to live data.")


def tile(col, label, value):
    """A scorecard. The spec requires every one of them to carry a comparison to
    budget and to last year, so there is one place that renders them."""
    budget, ly = sd.kpi_deltas(label)
    col.metric(label, value, budget)
    col.caption(ly)


def gap_banner(key):
    st.warning(f"**No live data source yet.** {sd.GAP_SECTIONS[key]}", icon="⚠️")

# ---------------------------------------------------------------- filter bar
# Date range first (dataviz skill: "the filter every reader reaches for"),
# presets before custom, real data window as the bound.
f1, f2, f3, f4, f5, f6, f7 = st.columns([1.3, 0.9, 1, 1, 1.1, 1.3, 1.3])
date_preset = f1.selectbox("Date Range", sd.DATE_PRESETS, index=3)
granularity = f2.selectbox("Granularity", ["Day", "Week", "Month", "Year"], index=1)
f3.selectbox("Channel", ["All"] + sd.REAL_CHANNELS)
f4.selectbox("Product Segment", ["All"] + sd.REAL_PRODUCT_SEGMENTS)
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

TABS = st.tabs([
    "1 · General & Member", "2 · Commerce Performance", "3 · Group by Customer",
    "4 · MAPS — Spatial", "5 · Coupon", "6 · User Involvement", "7 · Campaign & Comms",
    "8 · Web/App Behaviour",
])

# ============================================================ 1. GENERAL & MEMBER
with TABS[0]:
    st.subheader("General Marketing / Sales Tree")
    st.caption("Order follows the 4 Aug spec: sales block → volume counts → rates and averages. "
               "Customers and Customer Spend moved to the IFAM section below.")
    k = sd.sales_tree_kpis()
    c1, c2, c3, c4 = st.columns(4)
    tile(c1, "Sales (Actual)", viz.fmt_idr(k["sales_actual"]))
    tile(c2, "Sales (Goal)", viz.fmt_idr(k["sales_goal"]))
    tile(c3, "Visitors", viz.fmt_num(k["visitors"]))
    tile(c4, "Transactions", viz.fmt_num(k["transactions"]))
    c5, c6, c7, c8 = st.columns(4)
    tile(c5, "Items Sold", viz.fmt_num(k["items_sold"]))
    tile(c6, "Conversion Rate", f"{k['conversion_rate']:.1f}%")
    tile(c7, "Average Transaction Value", viz.fmt_idr(k["avg_check"]))
    tile(c8, "Average Basket Size", f"{k['avg_basket']:.2f}")

    col1, col2 = st.columns([3, 2])
    with col1:
        st.caption("Sales Tree — Category → Subcategory")
        tdf = sd.sales_tree_treemap()
        fig = px.treemap(tdf, path=["Category", "Subcategory"], values="Sales",
                          color="Category", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=340), use_container_width=True)
    with col2:
        st.caption("First-time vs Repeat Buyers — by prior purchase history, not signup date")
        nvr = sd.new_vs_returning()
        fig = px.pie(nvr, names="Segment", values="Customers", hole=0.55,
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=340), use_container_width=True)
        sda = sd.same_day_activation()
        st.caption(f"Same-day activation (registered and bought the same day): "
                   f"**{sda['rate']:.1f}%** — {viz.fmt_num(sda['same_day'])} of "
                   f"{viz.fmt_num(sda['registrations'])} registrations. This is the metric the "
                   "old 'new customer' definition was actually measuring.")

    st.caption(f"Sales Actual vs Goal — {start_date:%d %b} to {end_date:%d %b} by {granularity}")
    tr = sd.trend_series(start_date, end_date, granularity)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=tr["period"], y=tr["Actual"], name="Actual",
                              line=dict(color=viz.CATEGORICAL[0], width=2)))
    fig.add_trace(go.Scatter(x=tr["period"], y=tr["Goal"], name="Goal",
                              line=dict(color=viz.INK_MUTED, width=2, dash="dot")))
    st.plotly_chart(viz.style(fig, height=280, show_legend=True), use_container_width=True)

    with st.expander("Worked example (sample data) — formula check"):
        st.dataframe(sd.worked_example_table(), hide_index=True, use_container_width=True)

    st.divider()
    st.subheader("IFAM — Member Health")
    st.caption("Order follows the 4 Aug spec: growth and base → lifecycle status → "
               "RFM behaviour → segmentation → data quality.")
    h = sd.ifam_member_health()

    st.markdown("**Base and growth**")
    m1, m2, m3, m4 = st.columns(4)
    tile(m1, "New Member Acquisition", viz.fmt_num(h["new_acquisition"]))
    tile(m2, "Customers", viz.fmt_num(k["customers"]))
    tile(m3, "Active Members", viz.fmt_num(h["active"]))
    tile(m4, "Never Active Members", viz.fmt_num(h["never_active"]))

    st.markdown("**Lifecycle status**")
    s1, s2, s3, s4 = st.columns(4)
    tile(s1, "Sleeper Members", viz.fmt_num(h["sleeper"]))
    tile(s2, "Dormant Members", viz.fmt_num(h["dormant"]))
    tile(s3, "Deleted Account Members", viz.fmt_num(h["deleted"]))
    tile(s4, "Retention:Churn Ratio", f"{h['retention_churn_ratio']:.2f}")

    dc1, dc2 = st.columns([1, 2])
    with dc1:
        st.caption("Lifecycle buckets — mutually exclusive")
        adf = pd.DataFrame({
            "Status": ["Active", "Sleeper", "Dormant", "Never Active", "Deleted"],
            "Members": [h["active"], h["sleeper"], h["dormant"], h["never_active"], h["deleted"]],
        })
        fig = px.pie(adf, names="Status", values="Members", hole=0.55,
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=280), use_container_width=True)
    with dc2:
        st.caption("Churn Probability Score distribution")
        cp = sd.churn_probability()
        fig = px.histogram(cp, x="ChurnScore", nbins=25, color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=280), use_container_width=True)
        st.caption("The spec's rule ('no transaction in the last 90 days') is a binary flag, "
                   "not a probability — a real score needs a model this source cannot provide.")

    st.caption("Customer Lifecycle — Active = bought within 180 days · Sleeper = 6–12 months · "
               "Dormant = 12 months+ · Reactivated returns from Dormant. Buckets do not overlap.")
    sk = sd.lifecycle_sankey()
    st.plotly_chart(viz.sankey(sk["labels"], sk["source"], sk["target"], sk["value"]),
                      use_container_width=True)

    st.markdown("**RFM behaviour and value**")
    r1, r2, r3 = st.columns(3)
    tile(r1, "CLTV", viz.fmt_idr(h["cltv"]))
    tile(r2, "Customer Spend (D/W/M)", viz.fmt_idr(k["customer_spend"]))
    tile(r3, "Reactivated Members", viz.fmt_num(h["reactivated"]))

    col1, col2 = st.columns(2)
    with col1:
        st.caption("Frequency Tiers — the F in RFM")
        ft = sd.frequency_tiers()
        fig = px.bar(ft, x="Tier", y="Members", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=260), use_container_width=True)
    with col2:
        st.caption("Store Growth YoY")
        sg = sd.store_growth_yoy()
        fig = px.bar(sg, x="Store", y="YoY %", color_discrete_sequence=viz.CATEGORICAL)
        fig.update_xaxes(tickangle=-25)
        st.plotly_chart(viz.style(fig, height=260), use_container_width=True)

    st.caption("Attribute Completeness — data quality, and the ceiling on segmentation")
    ac = sd.attribute_completeness()
    fig = px.bar(ac, x="Completeness %", y="Attribute", orientation="h",
                  color_discrete_sequence=viz.CATEGORICAL)
    st.plotly_chart(viz.style(fig, height=240), use_container_width=True)

# ============================================================ 2. COMMERCE PERFORMANCE
with TABS[1]:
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
        st.caption("Frequently Bought Together — co-occurrence matrix")
        st.plotly_chart(viz.heatmap(sd.fbt_matrix()), use_container_width=True)
    with col2:
        st.caption("Campaign Lift vs Baseline")
        cl = sd.campaign_lift()
        fig = px.bar(cl, x="Campaign", y="Lift %", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=340), use_container_width=True)

    st.caption("Frequently Bought Together — Top N Combinations (Article/SPR)")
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
                   f"({granularity}) — to recommend the product bundle")
    else:
        shown = combos.sort_values("Co-occurrence", ascending=False).tail(10)
        st.caption(f"Weakest {combo_size}-item sets within the period ({granularity}) "
                   "— candidates to push together via promotion")
    if shown.empty:
        st.info("No combinations meet this threshold — lower N.")
    else:
        fig = px.bar(shown, x="Co-occurrence", y="Pair", orientation="h",
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=320), use_container_width=True)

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
        st.caption("Time of Day Distribution — hour × weekday")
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

# ============================================================ 3. GROUP BY CUSTOMER
with TABS[2]:
    st.subheader("Group by Customer")
    p = sd.customer_group_profile()
    tile(st.columns(4)[0], "Total IFAM Members", viz.fmt_num(p["total_members"]))
    st.caption(f"Cross-tabs below suppress any cell under {sd.MIN_CELL_MEMBERS} members. "
               "Building Type is derived from the registered address, so this table is "
               "personal data — consult the DFI Personal Data Protection Policy before export.")

    col1, col2 = st.columns(2)
    with col1:
        st.caption("Gender")
        g = sd.gender_split()
        fig = px.pie(g, names="Gender", values="Members", hole=0.5,
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=300), use_container_width=True)
    with col2:
        st.caption("Email / Phone Subscribe Status")
        sub = sd.subscribe_status().melt(id_vars="Channel", var_name="Status", value_name="Members")
        fig = px.bar(sub, x="Channel", y="Members", color="Status", barmode="stack",
                      color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=300, show_legend=True), use_container_width=True)

    col1, col2 = st.columns(2)
    with col1:
        st.caption("Living Situation")
        ls = sd.living_situation()
        fig = px.bar(ls, x="Living Situation", y="Members", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=280), use_container_width=True)
    with col2:
        st.caption("Building Type — cross-checked against registered address")
        bt = sd.building_type()
        fig = px.bar(bt, x="Building Type", y="Members", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=280), use_container_width=True)

    st.caption("Age Group (derived from birthdate)")
    ad = sd.age_distribution()
    fig = px.bar(ad, x="Age Group", y="Members", color_discrete_sequence=viz.CATEGORICAL)
    st.plotly_chart(viz.style(fig, height=260), use_container_width=True)

# ============================================================ 4. MAPS -- SPATIAL
with TABS[3]:
    st.subheader("MAPS — Spatial Analysis")
    dp = sd.delivery_perf()
    m1, m2, m3 = st.columns(3)
    tile(m1, "On-time Delivery Rate", f"{dp.loc[0,'Value']:.1f}%")
    tile(m2, "Avg Delivery Days", f"{dp.loc[1,'Value']:.1f}")
    tile(m3, "Damage Rate", f"{dp.loc[2,'Value']:.1f}%")

    sup = sd.catchment_suppression()
    st.caption("Store Catchment Density — aggregated member density (Jabodetabek, synthetic)")
    st.info(f"Aggregated to a ~1km grid. {sup['suppressed']} of {sup['total_cells']} cells are "
            f"hidden because they hold fewer than {sup['floor']} members. Individual member "
            "points are never plotted — at village level with an RFM filter applied, a point "
            "map can resolve to one identifiable person.", icon="🔒")
    cm = sd.store_catchment_map()
    fig = px.density_map(cm, lat="lat", lon="lon", z="members", radius=22,
                          color_continuous_scale="Blues", zoom=8.5, height=420)
    fig.update_layout(map_style="carto-positron", margin=dict(l=0, r=0, t=0, b=0))
    st.plotly_chart(fig, use_container_width=True)

    st.caption("Transaction — by Region")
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

# ============================================================ 5. COUPON
with TABS[4]:
    st.subheader("Coupon")
    _, cinfo = sd.coupon_funnel()
    cfr = sd.coupon_fraud()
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

    st.caption("Coupons Issued by Type — Eagle Eye campaign types")
    ct = sd.coupon_type_breakdown()
    fig = px.bar(ct, x="Coupon Type", y="Issued", color_discrete_sequence=viz.CATEGORICAL)
    st.plotly_chart(viz.style(fig, height=260), use_container_width=True)

    st.divider()
    st.markdown("**Cost and fraud** — absent from the 22 July spec; without cost, "
                "'coupon ROI' is uplift with no denominator.")
    f1, f2, f3 = st.columns(3)
    tile(f1, "Fraud-linked Redemptions", viz.fmt_num(cfr["flagged_redemptions"]))
    tile(f2, "Fraud Flag Rate", f"{cfr['flagged_rate']:.2f}%")
    tile(f3, "Discount Loss from Fraud", viz.fmt_idr(cfr["discount_loss"]))

    col1, col2 = st.columns(2)
    with col1:
        st.caption("Cost vs Attributed Revenue by Coupon Type")
        cc = sd.coupon_cost()
        fig = go.Figure()
        fig.add_trace(go.Bar(x=cc["Coupon Type"], y=cc["Cost"], name="Cost",
                              marker_color=viz.CATEGORICAL[5]))
        fig.add_trace(go.Bar(x=cc["Coupon Type"], y=cc["Attributed Revenue"],
                              name="Attributed Revenue", marker_color=viz.CATEGORICAL[1]))
        st.plotly_chart(viz.style(fig, height=300, show_legend=True), use_container_width=True)
    with col2:
        st.caption("Redemptions per Member — concentration check for reseller/abuse patterns")
        rpm = sd.redemptions_per_member()
        fig = px.bar(rpm, x="Redemptions", y="Members", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=300), use_container_width=True)

    st.caption("Baseline for uplift is uploaded by the marketing team, who are also the team "
               "the number measures. Route it through a fixed methodology (trailing N-week "
               "pre-campaign average) or a second approver before this drives budget.")

# ============================================================ 6. USER INVOLVEMENT
with TABS[5]:
    st.subheader("User Involvement in Activity")
    gap_banner("activity")
    ak = sd.activity_kpis()
    ac_ = sd.activity_cost()
    a1, a2, a3, a4 = st.columns(4)
    tile(a1, "Participation Rate", f"{ak['participation_rate']:.1f}%")
    tile(a2, "Completion Rate", f"{ak['completion_rate']:.1f}%")
    tile(a3, "Repeat Participation", f"{ak['repeat_participation']:.1f}%")
    tile(a4, "Incremental Sales", viz.fmt_idr(ak["incremental_sales"]))
    st.caption(f"Participation Rate uses **reached** as the denominator "
               f"({viz.fmt_num(ak['reached'])}), not eligible. The addressable base is "
               f"{viz.fmt_num(ak['eligible_base'])} — the spec offered both and they give "
               "very different numbers.")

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

    st.divider()
    st.markdown("**Cost** — sales lift alone is not ROI.")
    k1, k2, k3, k4 = st.columns(4)
    tile(k1, "Total Activity Cost", viz.fmt_idr(ac_["total_cost"]))
    tile(k2, "Reward Cost", viz.fmt_idr(ac_["reward_cost"]))
    tile(k3, "Cost per Participant", viz.fmt_idr(ac_["cost_per_participant"]))
    tile(k4, "Activity ROI", f"{ac_['roi']:.2f}x")
    st.caption("ROI = (incremental sales − total cost) ÷ total cost.")

# ============================================================ 7. CAMPAIGN & COMMS
with TABS[6]:
    gap_banner("campaign")
    st.error("**Known data quality problem in the Insider export (week 32).** The funnel "
             "metrics below are specified against fields whose labels do not match their "
             "values:\n\n" + "\n".join(f"- {x}" for x in sd.INSIDER_DATA_QUALITY) +
             "\n\nReconcile these with a fresh export before anyone trusts an open or click rate.",
             icon="🚨")

    st.subheader("Campaign-level (cross-channel)")
    st.caption(f"Attribution model: **{sd.ATTRIBUTION_MODEL}**. The spec said "
               "'last-touch or multi-touch' — an 'or' leaves two engineers building "
               "two different numbers.")
    cr = sd.channel_reach()
    col1, col2 = st.columns(2)
    with col1:
        st.caption("Reach / Reachable Members by Channel")
        fig = px.bar(cr, x="Channel", y="Reach %", color_discrete_sequence=viz.CATEGORICAL)
        st.plotly_chart(viz.style(fig, height=280), use_container_width=True)
    with col2:
        st.caption("Channel Mix — no. of conversions and share of conversions per channel")
        cvv = sd.channel_conversions()
        cvv["Share %"] = (cvv["Conversions"] / cvv["Conversions"].sum() * 100).round(1)
        fig = px.bar(cvv, x="Channel", y="Conversions", text=cvv["Share %"].astype(str) + "%",
                      color_discrete_sequence=viz.CATEGORICAL)
        fig.update_traces(textposition="outside")
        fig.update_yaxes(range=[0, cvv["Conversions"].max() * 1.18])
        st.plotly_chart(viz.style(fig, height=280), use_container_width=True)

    st.caption("Campaign Cost vs Attributed Revenue by Channel")
    cc = sd.campaign_cost()
    fig = go.Figure()
    fig.add_trace(go.Bar(x=cc["Channel"], y=cc["Cost"], name="Cost", marker_color=viz.CATEGORICAL[5]))
    fig.add_trace(go.Bar(x=cc["Channel"], y=cc["Attributed Revenue"], name="Attributed Revenue",
                          marker_color=viz.CATEGORICAL[1]))
    st.plotly_chart(viz.style(fig, height=280, show_legend=True), use_container_width=True)
    st.dataframe(cc.assign(Cost=cc["Cost"].map(viz.fmt_idr),
                           **{"Attributed Revenue": cc["Attributed Revenue"].map(viz.fmt_idr),
                              "Cost per Conversion": cc["Cost per Conversion"].map(viz.fmt_idr)}),
                 hide_index=True, use_container_width=True)

    st.divider()
    st.subheader("Control vs treatment, fatigue, and A/B")
    st.caption("None of this was in the spec. Attributed revenue without a holdout cannot "
               "separate campaign effect from what would have happened anyway.")
    col1, col2 = st.columns(2)
    with col1:
        st.caption("Holdout — control vs treatment")
        hl = sd.holdout_lift()
        fig = px.bar(hl, x="Group", y="Conversion %", color="Group",
                      color_discrete_sequence=[viz.INK_MUTED, viz.CATEGORICAL[0]])
        st.plotly_chart(viz.style(fig, height=260, show_legend=False), use_container_width=True)
        lift = hl.loc[1, "Conversion %"] - hl.loc[0, "Conversion %"]
        st.caption(f"Incremental lift: **{lift:+.1f}pp** over control.")
    with col2:
        st.caption("Send Frequency vs Unsubscribe Rate — the cause behind list fatigue")
        sf = sd.send_frequency()
        fig = go.Figure()
        fig.add_trace(go.Bar(x=sf["Messages received"], y=sf["Members"], name="Members",
                              marker_color=viz.CATEGORICAL[0]))
        fig.add_trace(go.Scatter(x=sf["Messages received"], y=sf["Unsubscribe %"],
                                  name="Unsubscribe %", yaxis="y2",
                                  line=dict(color=viz.CATEGORICAL[5], width=2)))
        fig.update_layout(yaxis2=dict(overlaying="y", side="right", showgrid=False))
        st.plotly_chart(viz.style(fig, height=260, show_legend=True), use_container_width=True)

    st.caption("A/B test — segmented voucher, App push vs WhatsApp")
    st.dataframe(sd.ab_test_results(), hide_index=True, use_container_width=True)

    st.divider()
    st.subheader("Email / App / Web / WhatsApp / Architect")
    st.caption("Per-channel metric sets — not every channel supports every metric. WhatsApp "
               "has no open rate, push has no bounce or spam concept, and Architect journeys "
               "report entry and completion instead of a send funnel.")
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
        st.caption("Email Funnel — Sent → Delivered → Opened → Clicked → Converted")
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
        st.caption("Read, not opened — WhatsApp has no open-rate concept.")
        st.caption("WhatsApp Blast Funnel — Sent → Delivered → Read → Clicked")
        st.plotly_chart(viz.funnel(wf["stage"].tolist(), wf["value"].tolist()), use_container_width=True)

    elif channel_pick == "App/Web Push":
        pf = sd.push_funnel()
        stg = dict(zip(pf["stage"], pf["value"]))
        e1, e2, e3, e4 = st.columns(4)
        tile(e1, "Sent", viz.fmt_num(stg["Sent"]))
        tile(e2, "Delivery Rate", f"{stg['Delivered'] / stg['Sent'] * 100:.1f}%")
        tile(e3, "Open Rate", f"{stg['Opened'] / stg['Delivered'] * 100:.1f}%")
        tile(e4, "Click-Through Rate", f"{stg['Clicked'] / stg['Delivered'] * 100:.1f}%")
        st.caption("No bounce or spam metrics — neither exists for push.")
        st.caption("App/Web Push Funnel — Sent → Delivered → Opened → Clicked")
        st.plotly_chart(viz.funnel(pf["stage"].tolist(), pf["value"].tolist()), use_container_width=True)

    else:  # Architect
        ajk = sd.architect_kpis()
        e1, e2, e3, e4 = st.columns(4)
        tile(e1, "Entered", viz.fmt_num(ajk["entered"]))
        tile(e2, "Completed", viz.fmt_num(ajk["completed"]))
        tile(e3, "Drop Rate", f"{ajk['drop_rate']:.1f}%")
        tile(e4, "AOV", viz.fmt_idr(ajk["aov"]))
        st.caption("Journey metrics, not send metrics — Entered, Drop Rate, Completion and AOV "
                   "replace the Sent/Delivered funnel the merged spec table imposed.")
        st.caption("Architect Triggered Journey — Entered → Completed")
        aj = sd.architect_journey()
        st.plotly_chart(viz.funnel(aj["stage"].tolist(), aj["value"].tolist()), use_container_width=True)

# ============================================================ 8. WEB/APP BEHAVIOUR (GA4)
with TABS[7]:
    gap_banner("web")
    st.caption("GA4 is authoritative for behaviour and traffic only. Some purchases tracked "
               "in web and Insider are missing in GA4, so sales stays with BI MVBC.")
    with st.expander("GA4 API field mapping — the spec named fields that don't mean what the label says"):
        st.dataframe(pd.DataFrame({"Metric": list(sd.GA4_FIELDS),
                                    "GA4 field": list(sd.GA4_FIELDS.values())}),
                     hide_index=True, use_container_width=True)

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
    st.caption("Per-user engagement time is computed as userEngagementDuration ÷ activeUsers — "
               "GA4 has no native per-user field, and averageSessionDuration is per session.")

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
    st.caption("Active Rate (members) needs a GA4→IFAM ID join that does not exist yet — it is "
               "the metric in this tab furthest from buildable. MAU is active28DayUsers (28, not 30). "
               "Uninstalls are eventCount filtered to app_remove; GA4 has no native uninstall metric.")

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
        st.caption("Platform Split (Web vs App) — App runs ~2.14x Web transactions")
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
