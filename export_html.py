"""Export the Streamlit mockup to one self-contained dashboard.html.

Run: python export_html.py   ->  dashboard.html (open in any browser, no server)

ponytail: reuses sample_data.py + viz.py as-is — every figure is built by the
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


def kpi(label, value):
    """A scorecard. The spec requires every one to carry a comparison to budget
    and to last year — same numbers app.py renders, via sd.kpi_deltas."""
    budget, ly = sd.kpi_deltas(label)
    return (f'<div class="kpi"><div class="l">{label}</div><div class="v">{value}</div>'
            f'<div class="d">{budget}</div><div class="d2">{ly}</div></div>')


def banner(text, kind="warn"):
    return f'<div class="banner {kind}">{text}</div>'


def gap_banner(key):
    return banner(f"<b>No live data source yet.</b> {sd.GAP_SECTIONS[key]}")


def row(*cells, weights=None):
    w = weights or [1] * len(cells)
    inner = "".join(f'<div class="col" style="flex:{k}">{c}</div>' for k, c in zip(w, cells))
    return f'<div class="row">{inner}</div>'


def kpis(*tiles):
    return f'<div class="row">{"".join(tiles)}</div>'


def cap(text, body=""):
    return f'<div class="cap">{text}</div>{body}'


def table(df):
    return df.to_html(index=False, border=0, classes="tbl", escape=False)


# ---------------------------------------------------------------- tab bodies
def tab_general():
    k = sd.sales_tree_kpis()
    h = sd.ifam_member_health()
    tdf = sd.sales_tree_treemap()
    treemap = px.treemap(tdf, path=["Category", "Subcategory"], values="Sales",
                         color="Category", color_discrete_sequence=viz.CATEGORICAL)
    nvr = sd.new_vs_returning()
    pie = px.pie(nvr, names="Segment", values="Customers", hole=0.55,
                 color_discrete_sequence=viz.CATEGORICAL)

    tr = sd.trend_series(START, END, GRANULARITY)
    trend = go.Figure()
    trend.add_trace(go.Scatter(x=tr["period"], y=tr["Actual"], name="Actual",
                               line=dict(color=viz.CATEGORICAL[0], width=2)))
    trend.add_trace(go.Scatter(x=tr["period"], y=tr["Goal"], name="Goal",
                               line=dict(color=viz.INK_MUTED, width=2, dash="dot")))

    import pandas as pd
    adf = pd.DataFrame({
        "Status": ["Active", "Sleeper", "Dormant", "Never Active", "Deleted"],
        "Members": [h["active"], h["sleeper"], h["dormant"], h["never_active"], h["deleted"]],
    })
    act = px.pie(adf, names="Status", values="Members", hole=0.55,
                 color_discrete_sequence=viz.CATEGORICAL)
    sk = sd.lifecycle_sankey()
    sda = sd.same_day_activation()
    ac = px.bar(sd.attribute_completeness(), x="Completeness %", y="Attribute", orientation="h",
                color_discrete_sequence=viz.CATEGORICAL)
    ft = px.bar(sd.frequency_tiers(), x="Tier", y="Members", color_discrete_sequence=viz.CATEGORICAL)
    cp = px.histogram(sd.churn_probability(), x="ChurnScore", nbins=25,
                      color_discrete_sequence=viz.CATEGORICAL)
    sg = px.bar(sd.store_growth_yoy(), x="Store", y="YoY %", color_discrete_sequence=viz.CATEGORICAL)
    sg.update_xaxes(tickangle=-25)

    return "".join([
        "<h2>General Marketing / Sales Tree</h2>",
        cap("Order follows the 4 Aug spec: sales block → volume counts → rates and averages. "
            "Customers and Customer Spend moved to the IFAM section below."),
        kpis(
            kpi("Sales (Actual)", viz.fmt_idr(k["sales_actual"])),
            kpi("Sales (Goal)", viz.fmt_idr(k["sales_goal"])),
            kpi("Visitors", viz.fmt_num(k["visitors"])),
            kpi("Transactions", viz.fmt_num(k["transactions"])),
        ),
        kpis(
            kpi("Items Sold", viz.fmt_num(k["items_sold"])),
            kpi("Conversion Rate", f"{k['conversion_rate']:.1f}%"),
            kpi("Average Transaction Value", viz.fmt_idr(k["avg_check"])),
            kpi("Average Basket Size", f"{k['avg_basket']:.2f}"),
        ),
        row(cap("Sales Tree — Category → Subcategory", chart(viz.style(treemap, height=340))),
            cap("First-time vs Repeat Buyers — by prior purchase history, not signup date",
                chart(viz.style(pie, height=340))),
            weights=[3, 2]),
        cap(f"Same-day activation (registered and bought the same day): "
            f"<b>{sda['rate']:.1f}%</b> — {viz.fmt_num(sda['same_day'])} of "
            f"{viz.fmt_num(sda['registrations'])} registrations. This is the metric the old "
            "'new customer' definition was actually measuring."),
        cap(f"Sales Actual vs Goal — {START:%d %b} to {END:%d %b} by {GRANULARITY}",
            chart(viz.style(trend, height=280, show_legend=True))),
        "<details><summary>Worked example (sample data) — formula check</summary>"
        + table(sd.worked_example_table()) + "</details>",
        "<hr><h2>IFAM — Member Health</h2>",
        cap("Order follows the 4 Aug spec: growth and base → lifecycle status → "
            "RFM behaviour → segmentation → data quality."),
        "<h3>Base and growth</h3>",
        kpis(
            kpi("New Member Acquisition", viz.fmt_num(h["new_acquisition"])),
            kpi("Customers", viz.fmt_num(k["customers"])),
            kpi("Active Members", viz.fmt_num(h["active"])),
            kpi("Never Active Members", viz.fmt_num(h["never_active"])),
        ),
        "<h3>Lifecycle status</h3>",
        kpis(
            kpi("Sleeper Members", viz.fmt_num(h["sleeper"])),
            kpi("Dormant Members", viz.fmt_num(h["dormant"])),
            kpi("Deleted Account Members", viz.fmt_num(h["deleted"])),
            kpi("Retention:Churn Ratio", f"{h['retention_churn_ratio']:.2f}"),
        ),
        row(cap("Lifecycle buckets — mutually exclusive", chart(viz.style(act, height=280))),
            cap("Churn Probability Score distribution", chart(viz.style(cp, height=280))
                + '<div class="cap">The spec\'s rule ("no transaction in the last 90 days") is a '
                  "binary flag, not a probability — a real score needs a model this source "
                  "cannot provide.</div>"),
            weights=[1, 2]),
        cap("Customer Lifecycle — Active = bought within 180 days · Sleeper = 6–12 months · "
            "Dormant = 12 months+ · Reactivated returns from Dormant. Buckets do not overlap.",
            chart(viz.sankey(sk["labels"], sk["source"], sk["target"], sk["value"]))),
        "<h3>RFM behaviour and value</h3>",
        kpis(
            kpi("CLTV", viz.fmt_idr(h["cltv"])),
            kpi("Customer Spend (D/W/M)", viz.fmt_idr(k["customer_spend"])),
            kpi("Reactivated Members", viz.fmt_num(h["reactivated"])),
        ),
        row(cap("Frequency Tiers — the F in RFM", chart(viz.style(ft, height=260))),
            cap("Store Growth YoY", chart(viz.style(sg, height=260)))),
        cap("Attribute Completeness — data quality, and the ceiling on segmentation",
            chart(viz.style(ac, height=240))),
    ])


def tab_commerce():
    ti = sd.top_items().sort_values("Units Sold")
    units = px.bar(ti, x="Units Sold", y="Item", orientation="h",
                   color_discrete_sequence=viz.CATEGORICAL)
    ti2 = sd.top_items().sort_values("Revenue")
    rev = px.bar(ti2, x="Revenue", y="Item", orientation="h",
                 color_discrete_sequence=[viz.CATEGORICAL[1]])
    lift = px.bar(sd.campaign_lift(), x="Campaign", y="Lift %",
                  color_discrete_sequence=viz.CATEGORICAL)

    combos = sd.fbt_ntuples(2)
    n_threshold = min(50, int(combos["Co-occurrence"].max()))
    shown = combos[combos["Co-occurrence"] >= n_threshold].sort_values("Co-occurrence").tail(10)
    fbt = px.bar(shown, x="Co-occurrence", y="Pair", orientation="h",
                 color_discrete_sequence=viz.CATEGORICAL)

    ooo = sd.online_offline_txn()
    pm = px.pie(sd.payment_mix(), names="Method", values="Share", hole=0.5,
                color_discrete_sequence=viz.CATEGORICAL)
    on_off = px.bar(ooo, x="Channel", y="Transactions", color="Channel",
                    color_discrete_sequence=viz.CATEGORICAL)
    fh = px.bar(sd.food_hf_split(), x="Category", y="Transactions", color="Category",
                color_discrete_sequence=viz.CATEGORICAL)

    return "".join([
        "<h2>Item Level</h2>",
        row(cap("Top Items by Units Sold", chart(viz.style(units, height=320))),
            cap("Top Items by Revenue", chart(viz.style(rev, height=320)))),
        row(cap("Frequently Bought Together — co-occurrence matrix",
                chart(viz.heatmap(sd.fbt_matrix()))),
            cap("Campaign Lift vs Baseline", chart(viz.style(lift, height=340))),
            weights=[3, 2]),
        cap(f"Frequently Bought Together — pairs co-occurring ≥ {n_threshold} times "
            f"within the period ({GRANULARITY}) — bundle candidates",
            chart(viz.style(fbt, height=320))),
        "<hr><h2>Transaction Level</h2>",
        kpis(
            kpi("No. of Transactions", viz.fmt_num(ooo["Transactions"].sum())),
            kpi("Returned Transactions", "2.1%"),
            kpi("Average Transaction Value", viz.fmt_idr(sd.sales_tree_kpis()["avg_check"])),
            kpi("Discount Usage Rate", f"{sd.discount_usage_rate():.1f}%"),
        ),
        # static export has no widget: renders the default measure, Streamlit offers all five
        row(cap("Time of Day Distribution — hour × weekday (Transactions; the app offers "
                f"{', '.join(sd.HOURLY_METRICS[1:])})",
                chart(viz.heatmap(sd.hourly_heatmap("Transactions")))),
            cap("Payment Method Mix", chart(viz.style(pm, height=300))),
            weights=[3, 2]),
        row(cap("Online vs Offline Transactions", chart(viz.style(on_off, height=260, show_legend=False))),
            cap("Food vs Home Furnishing Transactions", chart(viz.style(fh, height=260, show_legend=False)))),
    ])


def tab_customer():
    p = sd.customer_group_profile()
    g = px.pie(sd.gender_split(), names="Gender", values="Members", hole=0.5,
               color_discrete_sequence=viz.CATEGORICAL)
    sub = sd.subscribe_status().melt(id_vars="Channel", var_name="Status", value_name="Members")
    subs = px.bar(sub, x="Channel", y="Members", color="Status", barmode="stack",
                  color_discrete_sequence=viz.CATEGORICAL)
    ls = px.bar(sd.living_situation(), x="Living Situation", y="Members",
                color_discrete_sequence=viz.CATEGORICAL)
    bt = px.bar(sd.building_type(), x="Building Type", y="Members",
                color_discrete_sequence=viz.CATEGORICAL)
    ad = px.bar(sd.age_distribution(), x="Age Group", y="Members",
                color_discrete_sequence=viz.CATEGORICAL)
    return "".join([
        "<h2>Group by Customer</h2>",
        kpis(kpi("Total IFAM Members", viz.fmt_num(p["total_members"]))),
        banner(f"Cross-tabs below suppress any cell under {sd.MIN_CELL_MEMBERS} members. "
               "Building Type is derived from the registered address, so this table is "
               "personal data — consult the DFI Personal Data Protection Policy before export.",
               "info"),
        row(cap("Gender", chart(viz.style(g, height=300))),
            cap("Email / Phone Subscribe Status", chart(viz.style(subs, height=300, show_legend=True)))),
        row(cap("Living Situation", chart(viz.style(ls, height=280))),
            cap("Building Type — cross-checked against registered address",
                chart(viz.style(bt, height=280)))),
        cap("Age Group (derived from birthdate)", chart(viz.style(ad, height=260))),
    ])


def tab_maps():
    dp = sd.delivery_perf()
    cm = sd.store_catchment_map()
    sup = sd.catchment_suppression()
    m = px.density_map(cm, lat="lat", lon="lon", z="members", radius=22,
                       color_continuous_scale="Blues", zoom=8.5, height=420)
    m.update_layout(map_style="carto-positron", margin=dict(l=0, r=0, t=0, b=0))

    rt = sd.region_transactions()
    bar = px.bar(rt, x="Region", y="Transactions", color_discrete_sequence=viz.CATEGORICAL,
                 text=rt["Transactions"].map(viz.fmt_num))
    bar.update_traces(textposition="outside")
    bar.update_xaxes(tickangle=-15)
    bar.update_yaxes(range=[0, rt["Transactions"].max() * 1.18])

    show = rt.copy()
    show["Net Sales"] = show["Net Sales"].map(viz.fmt_idr)
    show["Avg Ticket Size"] = show["Avg Ticket Size"].map(viz.fmt_idr)

    return "".join([
        "<h2>MAPS — Spatial Analysis</h2>",
        kpis(
            kpi("On-time Delivery Rate", f"{dp.loc[0, 'Value']:.1f}%"),
            kpi("Avg Delivery Days", f"{dp.loc[1, 'Value']:.1f}"),
            kpi("Damage Rate", f"{dp.loc[2, 'Value']:.1f}%"),
        ),
        banner(f"Aggregated to a ~1km grid. {sup['suppressed']} of {sup['total_cells']} cells "
               f"are hidden because they hold fewer than {sup['floor']} members. Individual "
               "member points are never plotted — at village level with an RFM filter applied, "
               "a point map can resolve to one identifiable person.", "info"),
        cap("Store Catchment Density — aggregated member density (Jabodetabek, synthetic) "
            "<em>· basemap tiles load from the internet</em>", chart(m)),
        cap("Transaction — by Region", chart(viz.style(bar, height=300))),
        "<details><summary>All transaction metrics by region</summary>" + table(show) + "</details>",
    ])


def tab_coupon():
    cf, cinfo = sd.coupon_funnel()
    cfr = sd.coupon_fraud()
    cu = px.bar(sd.coupon_uplift(), x="Coupon Type", y="Uplift %",
                color_discrete_sequence=viz.CATEGORICAL)
    ct = px.bar(sd.coupon_type_breakdown(), x="Coupon Type", y="Issued",
                color_discrete_sequence=viz.CATEGORICAL)
    cc = sd.coupon_cost()
    cost = go.Figure()
    cost.add_trace(go.Bar(x=cc["Coupon Type"], y=cc["Cost"], name="Cost",
                          marker_color=viz.CATEGORICAL[5]))
    cost.add_trace(go.Bar(x=cc["Coupon Type"], y=cc["Attributed Revenue"],
                          name="Attributed Revenue", marker_color=viz.CATEGORICAL[1]))
    rpm = px.bar(sd.redemptions_per_member(), x="Redemptions", y="Members",
                 color_discrete_sequence=viz.CATEGORICAL)
    return "".join([
        "<h2>Coupon</h2>",
        kpis(
            kpi("Coupons Issued", viz.fmt_num(cinfo["issued"])),
            kpi("Redemption Rate", f"{cinfo['redemption_rate']:.1f}%"),
            kpi("Unredeemed / Expired", viz.fmt_num(cinfo["expired"])),
            kpi("Avg Time-to-Redeem", "6.4 days"),
        ),
        row(cap("Issued → Redeemed",
                chart(viz.funnel(cf["stage"].tolist(), cf["value"].tolist()))),
            cap("Coupon-attributed Uplift by Type", chart(viz.style(cu, height=320))),
            weights=[2, 3]),
        cap("Coupons Issued by Type — Eagle Eye campaign types",
            chart(viz.style(ct, height=260))),
        "<hr><h3>Cost and fraud</h3>",
        cap("Absent from the 22 July spec; without cost, 'coupon ROI' is uplift with "
            "no denominator."),
        kpis(
            kpi("Fraud-linked Redemptions", viz.fmt_num(cfr["flagged_redemptions"])),
            kpi("Fraud Flag Rate", f"{cfr['flagged_rate']:.2f}%"),
            kpi("Discount Loss from Fraud", viz.fmt_idr(cfr["discount_loss"])),
        ),
        row(cap("Cost vs Attributed Revenue by Coupon Type",
                chart(viz.style(cost, height=300, show_legend=True))),
            cap("Redemptions per Member — concentration check for reseller/abuse patterns",
                chart(viz.style(rpm, height=300)))),
        banner("Baseline for uplift is uploaded by the marketing team, who are also the team "
               "the number measures. Route it through a fixed methodology (trailing N-week "
               "pre-campaign average) or a second approver before this drives budget."),
    ])


def tab_activity():
    ak = sd.activity_kpis()
    ac_ = sd.activity_cost()
    af = sd.activity_funnel()
    at = px.bar(sd.activity_type_breakdown(), x="Activity", y="Participants",
                color_discrete_sequence=viz.CATEGORICAL)
    return "".join([
        "<h2>User Involvement in Activity</h2>",
        gap_banner("activity"),
        kpis(
            kpi("Participation Rate", f"{ak['participation_rate']:.1f}%"),
            kpi("Completion Rate", f"{ak['completion_rate']:.1f}%"),
            kpi("Repeat Participation", f"{ak['repeat_participation']:.1f}%"),
            kpi("Incremental Sales", viz.fmt_idr(ak["incremental_sales"])),
        ),
        cap(f"Participation Rate uses <b>reached</b> as the denominator "
            f"({viz.fmt_num(ak['reached'])}), not eligible. The addressable base is "
            f"{viz.fmt_num(ak['eligible_base'])} — the spec offered both and they give "
            "very different numbers."),
        row(cap("Participation Funnel",
                chart(viz.funnel(af["stage"].tolist(), af["value"].tolist()))),
            cap("Participants by Activity Type", chart(viz.style(at, height=320))),
            weights=[2, 3]),
        "<hr><h3>Cost</h3>",
        cap("Sales lift alone is not ROI."),
        kpis(
            kpi("Total Activity Cost", viz.fmt_idr(ac_["total_cost"])),
            kpi("Reward Cost", viz.fmt_idr(ac_["reward_cost"])),
            kpi("Cost per Participant", viz.fmt_idr(ac_["cost_per_participant"])),
            kpi("Activity ROI", f"{ac_['roi']:.2f}x"),
        ),
        cap("ROI = (incremental sales − total cost) ÷ total cost."),
    ])


def tab_campaign():
    cr = px.bar(sd.channel_reach(), x="Channel", y="Reach %",
                color_discrete_sequence=viz.CATEGORICAL)
    cvv = sd.channel_conversions()
    cvv["Share %"] = (cvv["Conversions"] / cvv["Conversions"].sum() * 100).round(1)
    cv = px.bar(cvv, x="Channel", y="Conversions", text=cvv["Share %"].astype(str) + "%",
                color_discrete_sequence=viz.CATEGORICAL)
    cv.update_traces(textposition="outside")
    cv.update_yaxes(range=[0, cvv["Conversions"].max() * 1.18])
    ccdf = sd.campaign_cost()
    cc = go.Figure()
    cc.add_trace(go.Bar(x=ccdf["Channel"], y=ccdf["Cost"], name="Cost",
                        marker_color=viz.CATEGORICAL[5]))
    cc.add_trace(go.Bar(x=ccdf["Channel"], y=ccdf["Attributed Revenue"],
                        name="Attributed Revenue", marker_color=viz.CATEGORICAL[1]))
    cost_tbl = ccdf.assign(
        Cost=ccdf["Cost"].map(viz.fmt_idr),
        **{"Attributed Revenue": ccdf["Attributed Revenue"].map(viz.fmt_idr),
           "Cost per Conversion": ccdf["Cost per Conversion"].map(viz.fmt_idr)})

    hl = sd.holdout_lift()
    hold = px.bar(hl, x="Group", y="Conversion %", color="Group",
                  color_discrete_sequence=[viz.INK_MUTED, viz.CATEGORICAL[0]])
    sf = sd.send_frequency()
    freq = go.Figure()
    freq.add_trace(go.Bar(x=sf["Messages received"], y=sf["Members"], name="Members",
                          marker_color=viz.CATEGORICAL[0]))
    freq.add_trace(go.Scatter(x=sf["Messages received"], y=sf["Unsubscribe %"],
                              name="Unsubscribe %", yaxis="y2",
                              line=dict(color=viz.CATEGORICAL[5], width=2)))
    freq.update_layout(yaxis2=dict(overlaying="y", side="right", showgrid=False))

    ef = sd.email_funnel()
    es = dict(zip(ef["stage"], ef["value"]))
    eh = sd.email_hygiene()
    wf = sd.whatsapp_funnel()
    ws = dict(zip(wf["stage"], wf["value"]))
    wa = sd.whatsapp_blast()
    pf = sd.push_funnel()
    ps = dict(zip(pf["stage"], pf["value"]))
    arc = sd.architect_kpis()
    aj = sd.architect_journey()

    return "".join([
        gap_banner("campaign"),
        banner("<b>Known data quality problem in the Insider export (week 32).</b> The funnel "
               "metrics below are specified against fields whose labels do not match their "
               "values:<ul>"
               + "".join(f"<li>{x}</li>" for x in sd.INSIDER_DATA_QUALITY)
               + "</ul>Reconcile these with a fresh export before anyone trusts an open or "
                 "click rate.", "err"),
        "<h2>Campaign-level (cross-channel)</h2>",
        cap(f"Attribution model: <b>{sd.ATTRIBUTION_MODEL}</b>. The spec said 'last-touch or "
            "multi-touch' — an 'or' leaves two engineers building two different numbers."),
        row(cap("Reach / Reachable Members by Channel", chart(viz.style(cr, height=280))),
            cap("Channel Mix — conversions and share of conversions per channel",
                chart(viz.style(cv, height=280)))),
        cap("Campaign Cost vs Attributed Revenue by Channel",
            chart(viz.style(cc, height=280, show_legend=True))),
        table(cost_tbl),
        "<hr><h3>Control vs treatment, fatigue, and A/B</h3>",
        cap("None of this was in the spec. Attributed revenue without a holdout cannot "
            "separate campaign effect from what would have happened anyway."),
        row(cap("Holdout — control vs treatment",
                chart(viz.style(hold, height=260, show_legend=False))
                + f'<div class="cap">Incremental lift: <b>'
                  f'{hl.loc[1, "Conversion %"] - hl.loc[0, "Conversion %"]:+.1f}pp</b> '
                  "over control.</div>"),
            cap("Send Frequency vs Unsubscribe Rate — the cause behind list fatigue",
                chart(viz.style(freq, height=260, show_legend=True)))),
        cap("A/B test — segmented voucher, App push vs WhatsApp"),
        table(sd.ab_test_results()),
        "<hr>",
        cap("Per-channel metric sets — not every channel supports every metric. WhatsApp has "
            "no open rate, push has no bounce or spam concept, and Architect journeys report "
            "entry and completion instead of a send funnel."),
        "<h3>Email</h3>",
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
        cap("Email Funnel — Sent → Delivered → Opened → Clicked → Converted",
            chart(viz.funnel(ef["stage"].tolist(), ef["value"].tolist()))),
        "<hr><h3>WhatsApp</h3>",
        kpis(
            kpi("Sent", viz.fmt_num(ws["Sent"])),
            kpi("Delivery Rate", f"{ws['Delivered'] / ws['Sent'] * 100:.1f}%"),
            kpi("Read Rate", f"{wa['read_rate']:.1f}%"),
            kpi("Click Rate", f"{wa['click_rate']:.1f}%"),
        ),
        cap("Read, not opened — WhatsApp has no open-rate concept."),
        cap("WhatsApp Blast Funnel — Sent → Delivered → Read → Clicked",
            chart(viz.funnel(wf["stage"].tolist(), wf["value"].tolist()))),
        "<hr><h3>App / Web Push</h3>",
        kpis(
            kpi("Sent", viz.fmt_num(ps["Sent"])),
            kpi("Delivery Rate", f"{ps['Delivered'] / ps['Sent'] * 100:.1f}%"),
            kpi("Open Rate", f"{ps['Opened'] / ps['Delivered'] * 100:.1f}%"),
            kpi("Click-Through Rate", f"{ps['Clicked'] / ps['Delivered'] * 100:.1f}%"),
        ),
        cap("No bounce or spam metrics — neither exists for push."),
        cap("App/Web Push Funnel — Sent → Delivered → Opened → Clicked",
            chart(viz.funnel(pf["stage"].tolist(), pf["value"].tolist()))),
        "<hr><h3>Architect</h3>",
        kpis(
            kpi("Entered", viz.fmt_num(arc["entered"])),
            kpi("Completed", viz.fmt_num(arc["completed"])),
            kpi("Drop Rate", f"{arc['drop_rate']:.1f}%"),
            kpi("AOV", viz.fmt_idr(arc["aov"])),
        ),
        cap("Journey metrics, not send metrics — Entered, Drop Rate, Completion and AOV "
            "replace the Sent/Delivered funnel the merged spec table imposed."),
        cap("Architect Triggered Journey — Entered → Completed",
            chart(viz.funnel(aj["stage"].tolist(), aj["value"].tolist()))),
    ])


def tab_web():
    ga = sd.ga4_acquisition()
    sc = px.bar(sd.ga4_sessions_by_channel(), x="Sessions", y="Channel", orientation="h",
                color_discrete_sequence=viz.CATEGORICAL)
    ge = sd.ga4_engagement()
    ecf = sd.ecommerce_funnel()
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
    fields = pd.DataFrame({"Metric": list(sd.GA4_FIELDS), "GA4 field": list(sd.GA4_FIELDS.values())})
    return "".join([
        gap_banner("web"),
        cap("GA4 is authoritative for behaviour and traffic only. Some purchases tracked in "
            "web and Insider are missing in GA4, so sales stays with BI MVBC."),
        "<details><summary>GA4 API field mapping — the spec named fields that don't mean "
        "what the label says</summary>" + table(fields) + "</details>",
        "<h2>Acquisition</h2>",
        kpis(
            kpi("Total Users", viz.fmt_num(ga["total_users"])),
            kpi("Active Users", viz.fmt_num(ga["active_users"])),
            kpi("New Users", viz.fmt_num(ga["new_users"])),
            kpi("Sessions", viz.fmt_num(ga["sessions"])),
        ),
        cap("Sessions by Channel / Source-Medium", chart(viz.style(sc, height=300))),
        "<hr><h2>Engagement</h2>",
        kpis(
            kpi("Engaged Sessions", viz.fmt_num(ge["engaged_sessions"])),
            kpi("Engagement Rate", f"{ge['engagement_rate']:.1f}%"),
            kpi("Avg Engagement Time", f"{ge['avg_engagement_time_s']}s"),
            kpi("Views", viz.fmt_num(ge["views"])),
        ),
        cap("Per-user engagement time is computed as userEngagementDuration ÷ activeUsers — "
            "GA4 has no native per-user field, and averageSessionDuration is per session."),
        cap("Ecommerce Funnel", chart(viz.funnel(ecf["stage"].tolist(), ecf["value"].tolist()))),
        "<hr><h2>Retention</h2>",
        kpis(
            kpi("Active Rate (members)", "28.0%"),
            kpi("DAU/MAU Stickiness", f"{(rt['DAU'].mean() / rt['MAU'].mean()) * 100:.1f}%"),
            kpi("App Uninstalls", viz.fmt_num(au["Uninstalls"].sum())),
        ),
        cap("Active Rate (members) needs a GA4→IFAM ID join that does not exist yet — it is the "
            "metric in this tab furthest from buildable. MAU is active28DayUsers (28, not 30). "
            "Uninstalls are eventCount filtered to app_remove; GA4 has no native uninstall metric."),
        row(chart(viz.style(ret, height=280, show_legend=True)),
            cap("App Uninstalls", chart(viz.style(unin, height=280))),
            weights=[3, 2]),
        "<hr><h2>Platform / Tech</h2>",
        row(cap("Platform Split (Web vs App) — App runs ~2.14x Web transactions",
                chart(viz.style(pl, height=260, show_legend=False))),
            cap("Device Category", chart(viz.style(dc, height=260)))),
    ])


TABS = [
    ("1 · General & Member", tab_general),
    ("2 · Commerce Performance", tab_commerce),
    ("3 · Group by Customer", tab_customer),
    ("4 · MAPS — Spatial", tab_maps),
    ("5 · Coupon", tab_coupon),
    ("6 · User Involvement", tab_activity),
    ("7 · Campaign & Comms", tab_campaign),
    ("8 · Web/App Behaviour", tab_web),
]

CSS = f"""
:root {{ --surface:{viz.SURFACE}; --page:{viz.PAGE}; --ink:{viz.INK_PRIMARY};
  --ink2:{viz.INK_SECONDARY}; --muted:{viz.INK_MUTED}; --grid:{viz.GRID};
  --line:{viz.BASELINE}; --accent:{viz.CATEGORICAL[0]}; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--page); color:var(--ink);
  font:15px/1.45 {viz.FONT_FAMILY}; }}
.wrap {{ max-width:1500px; margin:0 auto; padding:24px 28px 64px; }}
h1 {{ font-size:30px; margin:0 0 4px; }}
h2 {{ font-size:20px; margin:22px 0 10px; }}
h3 {{ font-size:16px; margin:18px 0 8px; color:var(--ink2); }}
hr {{ border:0; border-top:1px solid var(--line); margin:26px 0 4px; }}
.sub {{ color:var(--muted); font-size:13px; margin-bottom:14px; }}
.row {{ display:flex; flex-wrap:wrap; gap:14px; margin-bottom:6px; }}
.col {{ min-width:260px; }}
.cap {{ font-size:13px; color:var(--ink2); margin:10px 0 2px; }}
.kpi {{ flex:1; min-width:150px; background:var(--surface); border:1px solid var(--grid);
  border-radius:8px; padding:12px 14px; }}
.kpi .l {{ font-size:12px; color:var(--muted); }}
.kpi .v {{ font-size:24px; font-weight:600; letter-spacing:-.4px; }}
.kpi .d {{ font-size:12px; color:var(--accent); }}
.kpi .d2 {{ font-size:12px; color:var(--muted); }}
.banner {{ border-radius:8px; padding:10px 14px; margin:10px 0 14px; font-size:13px;
  line-height:1.5; border:1px solid; }}
.banner ul {{ margin:6px 0 0; padding-left:18px; }}
.banner.warn {{ background:#fff8e6; border-color:{viz.STATUS["warning"]}; color:#5c4708; }}
.banner.err {{ background:#fdecec; border-color:{viz.STATUS["critical"]}; color:#7a1f1f; }}
.banner.info {{ background:#eef4fd; border-color:{viz.CATEGORICAL[0]}; color:#173a63; }}
.filters {{ display:flex; flex-wrap:wrap; gap:10px; margin:6px 0 4px; }}
.filters label {{ font-size:12px; color:var(--muted); display:block; }}
.filters select {{ font:inherit; font-size:13px; padding:5px 8px; min-width:150px;
  background:var(--surface); border:1px solid var(--grid); border-radius:6px;
  color:var(--ink2); }}
.tabs {{ display:flex; flex-wrap:wrap; gap:2px; border-bottom:1px solid var(--line);
  margin:16px 0 8px; }}
.tabs label {{ padding:8px 14px; font-size:14px; color:var(--muted); cursor:pointer;
  border-bottom:2px solid transparent; }}
.tabs label:hover {{ color:var(--ink); }}
input.tabsel {{ display:none; }}
.panel {{ display:none; }}
.tbl {{ border-collapse:collapse; font-size:13px; background:var(--surface);
  width:100%; margin:8px 0; }}
.tbl th, .tbl td {{ border-bottom:1px solid var(--grid); padding:6px 10px;
  text-align:left; }}
.tbl th {{ color:var(--ink2); font-weight:600; }}
details {{ margin:12px 0; }}
summary {{ cursor:pointer; font-size:13px; color:var(--ink2); }}
{"".join(f'#t{i}:checked ~ .tabs label[for=t{i}]{{color:var(--ink);border-bottom-color:var(--accent);}}'
         f'#t{i}:checked ~ #p{i}{{display:block;}}' for i in range(len(TABS)))}
"""


def filter_bar():
    def sel(label, options):
        opts = "".join(f"<option>{o}</option>" for o in options)
        return f"<div><label>{label}</label><select disabled>{opts}</select></div>"
    return '<div class="filters">' + "".join([
        sel("Date Range", [sd.DATE_PRESETS[3]]),
        sel("Granularity", [GRANULARITY]),
        sel("Channel", ["All"] + sd.REAL_CHANNELS),
        sel("Product Segment", ["All"] + sd.REAL_PRODUCT_SEGMENTS),
        sel("Lifecycle Status", ["All"] + sd.REAL_LIFECYCLE_STATUS),
        sel("Store", ["All Stores"] + sd.REAL_STORES),
        sel("Region", ["All"] + sd.REAL_AREA_GROUPING),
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
<title>IFAM Marketing Dashboard — Mockup</title>
<style>{CSS}</style></head>
<body><div class="wrap">
<h1>IFAM Marketing Dashboard</h1>
<div class="sub">Mockup on synthetic data — based on the 4 Aug requirements spec.
Not connected to live data. Static export; filters are shown for layout only.</div>
{filter_bar()}
<div class="sub">Showing <b>{START:%d %b %Y} → {END:%d %b %Y}</b> · {GRANULARITY} ·
data available {sd.DATA_MIN_DATE:%b %Y} – {sd.DATA_MAX_DATE:%d %b %Y}</div>
{radios}{nav}{panels}
</div>
<script>
// Plotly sizes charts on layout; hidden tabs start at 0 width, so nudge on switch.
document.querySelectorAll('input.tabsel').forEach(
  r => r.addEventListener('change', () => window.dispatchEvent(new Event('resize'))));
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
