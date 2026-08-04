"""Synthetic IFAM data, scaled to the real benchmark ratios in the 22 July
requirements doc (dashboard_requirements.md, new_sections_draft.md,
ga4_behaviour_requirement.md). No real data — mockup only.

Categorical option lists (stores, regions, channels, segments) ARE the real
production values, pulled from the live warehouse at
`IFAM/20260203_super_clean_data_and _workflow/BI` (DuckDB `ikea_ifam_bronze`,
dbt models under `models/gold/`) — only the metric numbers are synthetic.

ponytail: one seeded RNG for the whole app so numbers are internally
consistent across tabs (e.g. App txns really are ~2.14x Web everywhere you
look), without hand-wiring every relationship.
"""
import itertools
import zlib
from datetime import date, timedelta

import numpy as np
import pandas as pd
import streamlit as st

RNG_SEED = 42

# Real categorical values (source: gold_customer_segmentation, gold_area_analysis,
# silver_sales_transactions.store_name — queried live from ikea_ifam_bronze.duckdb).
REAL_STORES = ["Alam Sutera", "Bandung", "Jakarta Garden City", "Sentul",
               "Mall Taman Anggrek", "Ecom ID", "Surabaya", "Bali Service Point"]
REAL_AREA_GROUPING = ["Jabodetabek", "Bandung", "Semarang", "Surabaya", "Bali", "Oustide Java & Bali"]
REAL_CHANNELS = ["Offline", "Online", "Omnichannel"]
# HF/IF/Both are live in the DB; PRA/PA are kept per user request even though
# the live schema doesn't have them (they exist in the 22 July docx taxonomy).
REAL_PRODUCT_SEGMENTS = ["HF", "IF", "Both", "PRA", "PA"]
# Active/At Risk/Sleeper/Churned are live; "Custom buyer" kept per user
# request even though it has no column value in the current warehouse.
REAL_LIFECYCLE_STATUS = ["Active", "At Risk", "Sleeper", "Churned", "Custom buyer"]
REAL_AGE_GROUPS = ["18-24", "25-34", "35-44", "45-54", "55-64", "65+", "Unknown"]

# Real data window (silver_sales_transactions.transaction_date MIN/MAX, live-queried).
DATA_MIN_DATE = date(2022, 9, 1)
DATA_MAX_DATE = date(2026, 7, 18)

DATE_PRESETS = ["Last 7 days", "Last 30 days", "Last 90 days", "Last 12 weeks (fiscal default)",
                "Month-to-date", "Custom range"]


def resolve_date_range(preset: str, custom: tuple | None = None) -> tuple[date, date]:
    """Turn a preset label (or an explicit custom tuple) into (start, end),
    clamped to the real data window."""
    end = DATA_MAX_DATE
    if preset == "Last 7 days":
        start = end - timedelta(days=7)
    elif preset == "Last 30 days":
        start = end - timedelta(days=30)
    elif preset == "Last 90 days":
        start = end - timedelta(days=90)
    elif preset == "Month-to-date":
        start = end.replace(day=1)
    elif preset == "Custom range" and custom:
        start, end = custom
    else:  # "Last 12 weeks (fiscal default)" — matches the real pipeline's
        # canonical fiscal-week (Sunday-start) reporting window
        start = end - timedelta(weeks=12)
    return max(start, DATA_MIN_DATE), min(end, DATA_MAX_DATE)
BENCH = dict(
    omni_uplift=4.7,          # omnichannel vs offline-only spend
    active_rate=0.28,         # ~28% active, 72% dormant
    reach_email=0.65,
    reach_wa=0.28,
    reach_push=0.17,
    app_vs_web_txn=2.14,      # App transactions ~2.14x Web
    atv_web=1_600_000,        # Rp
    atv_app=987_000,          # Rp
    sales_share_web=0.09,
    sales_share_app=0.11,
    ifam_articles_mult=1.7,   # IFAM articles/txn vs non-IFAM
    retention_churn_ratio=0.67,
    spend_tiers=(25_000_000, 50_000_000, 150_000_000),
    coupon_redeem_formula="USED / (USED + EXPIRED + CANCELLED)",
)

GRAIN_FREQ = {"Day": "D", "Week": "W", "Month": "MS", "Year": "YS"}

# Sections with no live source in the warehouse yet — the mockup renders them
# from synthetic numbers, so say so on the tab rather than letting a reviewer
# assume a build would ship them on day one. Text lives here (one place) and
# each renderer styles it its own way.
GAP_SECTIONS = {
    "activity": "No live source. Participation, completion and reward data sit in "
                "Eagle Eye missions and event logs; neither is loaded to the warehouse yet.",
    "campaign": "No live source. Insider and Architect data lives in manual exports, "
                "not in the warehouse — and see the data-quality note below.",
    "web": "No live source. GA4 is not in the warehouse, and member-level metrics "
           "additionally need GA4→IFAM ID stitching that does not exist yet.",
}

# The three label-vs-value mismatches found in the Insider export (week 32).
INSIDER_DATA_QUALITY = [
    "Email — the dashboard labels the field Sent, but the value stored is Open.",
    "App push 2024 — Open 70,865 against Delivered 21,000,000.",
    "Web push 2025 — Click 44,638 against Sent 18,000,000.",
]

# Metrics nobody sets a budget for: you don't plan to receive spam complaints.
# The doc's escape clause ("budget comparison shows as not applicable") lands here.
NO_BUDGET_METRICS = {
    "Unsubscribes", "Bounces / Spam", "Spam Reports", "App Uninstalls",
    "Never Active Members", "Deleted Account Members", "Dormant Members",
    "Sleeper Members", "Unredeemed / Expired", "Returned Transactions",
    "Fraud-linked Redemptions", "Churn Probability (avg)",
}


def _rng():
    return np.random.default_rng(RNG_SEED)


def kpi_deltas(label: str) -> tuple[str, str]:
    """The two comparison lines every scorecard carries: vs budget, vs last year.

    ponytail: variance is derived from a CRC of the label rather than a 50-row
    lookup table — stable across runs and processes, one function to maintain.
    Real dashboards read these from the plan and the LY period instead.
    """
    seed = zlib.crc32(label.encode()) % 2**32
    rng = np.random.default_rng(seed)
    vs_ly = rng.uniform(-8, 22)
    ly = f"{vs_ly:+.1f}% vs LY"
    if label in NO_BUDGET_METRICS:
        return "no budget set", ly
    return f"{rng.uniform(-12, 14):+.1f}% vs budget", ly


@st.cache_data
def trend_series(start_date: date, end_date: date, granularity: str) -> pd.DataFrame:
    """Sales Actual vs Goal trend, bucketed over the selected Date Range
    filter at the selected Granularity — the two controls that actually
    reshape this chart."""
    rng = _rng()
    freq = GRAIN_FREQ.get(granularity, "W")
    idx = pd.date_range(start=start_date, end=end_date, freq=freq)
    if len(idx) < 2:
        idx = pd.date_range(start=start_date, end=end_date, periods=2)
    n = len(idx)
    span_days = max((end_date - start_date).days, 1)
    base = 15_000_000 * (span_days / 30)  # scales with the selected window length
    actual = base * (1 + rng.normal(0, 0.08, n)).cumsum() / np.arange(1, n + 1) * np.linspace(0.85, 1.15, n)
    goal = np.linspace(base * 0.95, base * 1.05, n)
    return pd.DataFrame({"period": idx, "Actual": actual, "Goal": goal})


@st.cache_data
def sales_tree_kpis() -> dict:
    rng = _rng()
    visitors = 12_400
    customers = int(visitors * 0.24)  # conversion rate 24%
    transactions = int(customers * 1.15)
    sales_actual = 15_230_000_00
    sales_goal = sales_actual / 0.96
    items_sold = int(transactions * 1.5)
    return dict(
        visitors=visitors, customers=customers, transactions=transactions,
        sales_actual=sales_actual, sales_goal=sales_goal,
        conversion_rate=customers / visitors * 100,
        avg_check=sales_actual / transactions,
        items_sold=items_sold,
        avg_basket=items_sold / transactions,
        avg_price_item=sales_actual / items_sold,
        customer_spend=sales_actual / customers,
    )


@st.cache_data
def sales_tree_treemap() -> pd.DataFrame:
    # real taxonomy (gold_customer_segmentation.segment_product / segment_room):
    # IF = IKEA Food; HF rooms = Market Hall, Bedroom, Living Room, Kitchen, Multiple Rooms
    cats = {
        "IKEA Food (IF)": ["IKEA Food"],
        "Store Sales (HF)": ["Market Hall", "Bedroom", "Living Room", "Kitchen", "Multiple Rooms"],
    }
    rng = _rng()
    rows = []
    for cat, subs in cats.items():
        for sub in subs:
            rows.append({"Category": cat, "Subcategory": sub, "Sales": int(rng.uniform(3e8, 2.2e9))})
    return pd.DataFrame(rows)


@st.cache_data
def new_vs_returning() -> pd.DataFrame:
    """New vs returning keyed on prior purchase history, not registration date.

    The 22 July spec defined a new customer as one who "registered and purchased
    on the same day" — that misclassifies someone who registers Monday and makes
    their first ever purchase the following week as returning. Same-day
    activation is a real KPI, but it is a different one; see same_day_activation().
    """
    return pd.DataFrame({"Segment": ["First-time buyers", "Repeat buyers"],
                         "Customers": [4_100, 6_700]})


@st.cache_data
def same_day_activation() -> dict:
    """Members who registered and purchased on the same day — the metric the old
    new-vs-returning definition was actually measuring."""
    registrations = 6_200
    same_day = 1_490
    return dict(registrations=registrations, same_day=same_day,
                rate=same_day / registrations * 100)


@st.cache_data
def worked_example_table() -> pd.DataFrame:
    """Mirrors the DRAFT worked-example table added to the 22 July docx."""
    return pd.DataFrame({
        "Field (sample data)": ["Visitors (sample day)", "Customers (sample day)", "Transactions (sample day)",
                                 "Sales / Net Sales (sample day)", "Items Sold (sample day)",
                                 "Conversion Rate = Customers ÷ Visitors × 100"],
        "Value / formula result": ["500", "120", "140", "Rp 15,000,000", "210", "120 ÷ 500 × 100 = 24%"],
    })


@st.cache_data
def ifam_member_health() -> dict:
    """Lifecycle buckets are mutually exclusive and exhaustive.

    The 22 July spec defined Sleeper as "no purchase in 6 months" and Dormant as
    "no purchase in 12 months", which makes every dormant member also a sleeper
    and double-counts them in the Sankey. Sleeper is 6-12 months here; Dormant
    is 12 months+. Never Active is carved out separately (registered, never
    bought), so the five buckets sum to the member base.
    """
    total_members = 42_000
    active = int(total_members * BENCH["active_rate"])          # bought within 180 days
    never_active = int(total_members * 0.06)                    # registered, never bought
    sleeper = int(total_members * 0.18)                         # 6-12 months since last purchase
    deleted = int(total_members * 0.02)
    dormant = total_members - active - never_active - sleeper - deleted  # 12 months+
    return dict(
        active=active, sleeper=sleeper, dormant=dormant,
        never_active=never_active, deleted=deleted,
        new_acquisition=1_850, reactivated=640,
        retention_churn_ratio=BENCH["retention_churn_ratio"],
        cltv=1_240_000, total_members=total_members,
    )


@st.cache_data
def lifecycle_sankey() -> dict:
    """Stage flow. Reactivated is a real stage in the warehouse lifecycle model
    (New -> Active -> Dormant -> Reactivated) and was missing from the spec.

    ponytail: short labels — 8 columns in one chart leaves ~100px each, long
    labels ("Sleeper (6-12mo)") collide with their neighbour; the parenthetical
    detail lives in the caption instead.
    """
    labels = ["Visitor", "Sign-up", "1st Purchase", "Active", "Sleeper",
              "Dormant", "Reactivated", "Deleted"]
    # Every flow out of a node must be <= what flowed in (asserted in demo()).
    # Reactivated is terminal here rather than looping back to Active: a
    # backward link in a left-to-right Sankey reads as a rendering bug.
    src = [0, 1, 2, 3, 3, 4, 4, 5, 5]
    tgt = [1, 2, 3, 4, 5, 5, 7, 6, 7]
    val = [10_000, 6_200, 5_100, 3_600, 1_500, 900, 300, 420, 600]
    return dict(labels=labels, source=src, target=tgt, value=val)


@st.cache_data
def attribute_completeness() -> pd.DataFrame:
    return pd.DataFrame({
        "Attribute": ["Phone", "Email", "Postal Address"],
        "Completeness %": [88, 74, 52],
    })


@st.cache_data
def frequency_tiers() -> pd.DataFrame:
    return pd.DataFrame({
        "Tier": ["0 (Never active)", "1 (New/One-time)", "2-3 (Occasional)", "4-6 (Regular)", "7+ (High-value)"],
        "Members": [9_800, 12_600, 11_200, 6_100, 2_300],
    })


@st.cache_data
def churn_probability() -> pd.DataFrame:
    rng = _rng()
    scores = np.clip(rng.beta(2, 5, 2000), 0, 1)
    return pd.DataFrame({"ChurnScore": scores})


@st.cache_data
def store_growth_yoy() -> pd.DataFrame:
    rng = _rng()
    return pd.DataFrame({"Store": REAL_STORES, "YoY %": rng.normal(4, 8, len(REAL_STORES)).round(1)})


# ---------- 2. Commerce Performance ----------

@st.cache_data
def top_items() -> pd.DataFrame:
    rng = _rng()
    items = ["BILLY Bookcase", "MALM Bed Frame", "KALLAX Shelf", "POÄNG Chair",
             "LACK Table", "HEMNES Dresser", "FRAKTA Bag", "RIBBA Frame"]
    return pd.DataFrame({
        "Item": items,
        "Units Sold": rng.integers(800, 5200, len(items)),
        "Revenue": rng.integers(80_000_000, 620_000_000, len(items)),
    }).sort_values("Units Sold", ascending=False)


FBT_ITEMS = ["BILLY", "KALLAX", "POÄNG", "LACK", "HEMNES"]


@st.cache_data
def _fbt_baskets() -> np.ndarray:
    """Synthetic transaction/item incidence matrix — each row a basket, each
    column an item. Real N-item combination counts (pairs, triplets,
    quadruplets, ...) are derived from this, so a triplet's count is never
    larger than any of its constituent pairs' — consistent the way real
    basket data is, unlike independently-randomized counts per N."""
    rng = _rng()
    item_probs = np.array([0.34, 0.30, 0.32, 0.27, 0.24])
    return rng.random((20_000, len(FBT_ITEMS))) < item_probs


@st.cache_data
def fbt_ntuples(n: int) -> pd.DataFrame:
    """Co-occurrence counts for all n-item combinations — n=2 pairs, n=3
    triplets, n=4 quadruplets, etc. Docx: 'Top N pairs of items cooccurring
    in the same transaction or within the period.'"""
    baskets = _fbt_baskets()
    rows = []
    for combo in itertools.combinations(range(len(FBT_ITEMS)), n):
        count = int(baskets[:, combo].all(axis=1).sum())
        rows.append({"Pair": " + ".join(FBT_ITEMS[i] for i in combo), "Co-occurrence": count})
    return pd.DataFrame(rows).sort_values("Co-occurrence", ascending=False).reset_index(drop=True)


@st.cache_data
def fbt_matrix() -> pd.DataFrame:
    pairs = fbt_ntuples(2)
    m = pd.DataFrame(0, index=FBT_ITEMS, columns=FBT_ITEMS)
    for _, row in pairs.iterrows():
        a, b = row["Pair"].split(" + ")
        m.loc[a, b] = m.loc[b, a] = row["Co-occurrence"]
    return m


@st.cache_data
def campaign_lift() -> pd.DataFrame:
    rng = _rng()
    camp = ["Ramadhan GWP", "Back to School", "Year End Sale", "Anniversary"]
    return pd.DataFrame({
        "Campaign": camp,
        "Lift %": rng.uniform(8, 45, len(camp)).round(1),
    })


HOURLY_METRICS = ["Transactions", "Net Sales", "Items Sold", "Avg Basket Size", "Avg Ticket Size"]


@st.cache_data
def hourly_heatmap(metric: str = "Transactions") -> pd.DataFrame:
    """One measure per heatmap. The spec lists five behind a single chart, but a
    heatmap encodes one value in colour — the caller picks which."""
    rng = _rng()
    hours = list(range(9, 22))
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    txn = rng.integers(20, 90, (len(days), len(hours))).astype(float)
    txn[5:, :] *= 1.6  # weekend boost
    if metric == "Net Sales":
        vals = txn * rng.uniform(6e5, 9e5, txn.shape)
    elif metric == "Items Sold":
        vals = txn * rng.uniform(1.2, 2.1, txn.shape)
    elif metric == "Avg Basket Size":
        vals = rng.uniform(1.2, 2.4, txn.shape)
    elif metric == "Avg Ticket Size":
        vals = rng.uniform(3.5e5, 1.1e6, txn.shape)
    else:
        vals = txn
    return pd.DataFrame(vals.round(2), index=days, columns=hours)


@st.cache_data
def payment_mix() -> pd.DataFrame:
    return pd.DataFrame({"Method": ["Cash", "Card", "E-Wallet", "Credit"], "Share": [0.28, 0.34, 0.26, 0.12]})


@st.cache_data
def online_offline_txn() -> pd.DataFrame:
    web = 100
    app = web * BENCH["app_vs_web_txn"]
    offline = (web + app) * 3.2
    return pd.DataFrame({"Channel": ["Offline", "Web", "App"], "Transactions": [offline, web, app]})


@st.cache_data
def food_hf_split() -> pd.DataFrame:
    # real split logic (gold_weekly_hfif_kpi.sql): hfb_number in ('60','61') -> IKEA Food, else Store Sales
    return pd.DataFrame({"Category": ["IKEA Food (IF)", "Store Sales (HF)"], "Transactions": [5_400, 8_900]})


@st.cache_data
def discount_usage_rate() -> float:
    return 31.5


# ---------- 3. Group by Customer ----------

@st.cache_data
def customer_group_profile() -> dict:
    return dict(total_members=42_000)


@st.cache_data
def gender_split() -> pd.DataFrame:
    # real column values are m / f / o (+ null) — friendly-labeled here
    return pd.DataFrame({"Gender": ["Female", "Male", "Other"], "Members": [24_400, 15_800, 1_800]})


@st.cache_data
def subscribe_status() -> pd.DataFrame:
    return pd.DataFrame({
        "Channel": ["Email", "Phone"],
        "Subscribed": [27_300, 39_600],
        "Unsubscribed": [14_700, 2_400],
    })


@st.cache_data
def living_situation() -> pd.DataFrame:
    return pd.DataFrame({"Living Situation": ["Alone", "With Partner", "With Children", "With Other Relative"],
                          "Members": [7_800, 10_400, 16_900, 6_900]})


@st.cache_data
def building_type() -> pd.DataFrame:
    return pd.DataFrame({"Building Type": ["Home", "Apartment"], "Members": [32_600, 9_400]})


@st.cache_data
def age_distribution() -> pd.DataFrame:
    weights = np.array([0.14, 0.27, 0.24, 0.16, 0.09, 0.05, 0.05])
    counts = (weights / weights.sum() * 5000).round().astype(int)
    return pd.DataFrame({"Age Group": REAL_AGE_GROUPS, "Members": counts})


# ---------- 4. MAPS -- Spatial ----------

MIN_CELL_MEMBERS = 20  # k-anonymity floor for anything drawn on a map


@st.cache_data
def store_catchment_map() -> pd.DataFrame:
    """Aggregated density grid, not member points.

    A point map of individual members filtered to village level and crossed with
    an RFM segment can resolve to one or two identifiable people — Indonesian
    desa populations run to the low hundreds. Members are binned to a ~1km grid
    and any cell holding fewer than MIN_CELL_MEMBERS is dropped before it ever
    reaches the renderer.
    """
    rng = _rng()
    # Jabodetabek-ish bounding box, ~1km cells (0.01 degrees)
    lat = rng.uniform(-6.42, -6.10, 400).round(2)
    lon = rng.uniform(106.68, 106.95, 400).round(2)
    df = pd.DataFrame({"lat": lat, "lon": lon, "members": rng.integers(2, 260, 400)})
    grid = df.groupby(["lat", "lon"], as_index=False)["members"].sum()
    return grid[grid["members"] >= MIN_CELL_MEMBERS].reset_index(drop=True)


@st.cache_data
def catchment_suppression() -> dict:
    """How much the k-anonymity floor removed — worth showing, so nobody reads
    the map as complete coverage."""
    rng = _rng()
    lat = rng.uniform(-6.42, -6.10, 400).round(2)
    lon = rng.uniform(106.68, 106.95, 400).round(2)
    df = pd.DataFrame({"lat": lat, "lon": lon, "members": rng.integers(2, 260, 400)})
    grid = df.groupby(["lat", "lon"], as_index=False)["members"].sum()
    kept = grid[grid["members"] >= MIN_CELL_MEMBERS]
    return dict(total_cells=len(grid), shown=len(kept),
                suppressed=len(grid) - len(kept), floor=MIN_CELL_MEMBERS)


@st.cache_data
def region_transactions() -> pd.DataFrame:
    # docx MAPS > Transaction: "Includes Transaction count, Net sales value, Average
    # basket size per region/store, Average ticket size"
    rng = _rng()
    n = len(REAL_AREA_GROUPING)
    txn = rng.integers(1200, 9800, n)
    basket = rng.uniform(1.2, 2.4, n).round(2)
    ticket = rng.integers(350_000, 1_100_000, n)
    net_sales = (txn * ticket).astype(float)
    return pd.DataFrame({
        "Region": REAL_AREA_GROUPING,
        "Transactions": txn,
        "Net Sales": net_sales,
        "Avg Basket Size": basket,
        "Avg Ticket Size": ticket,
    })


@st.cache_data
def delivery_perf() -> pd.DataFrame:
    return pd.DataFrame({"Metric": ["On-time Rate", "Avg Delivery Days", "Damage Rate"],
                          "Value": [92.4, 3.2, 1.1]})


# ---------- 5. Coupon ----------

@st.cache_data
def coupon_funnel() -> pd.DataFrame:
    issued = 48_000
    redeemed = int(issued * 0.42)
    expired = int(issued * 0.44)
    cancelled = issued - redeemed - expired
    return pd.DataFrame({
        "stage": ["Issued", "Redeemed"],
        "value": [issued, redeemed],
    }), dict(issued=issued, redeemed=redeemed, expired=expired, cancelled=cancelled,
              redemption_rate=redeemed / issued * 100)


# The types coupons are actually issued as. The 22 July spec filtered on
# "Continuity / Discount Basket", which does not match Eagle Eye's campaigns.
COUPON_TYPES = ["GWP", "Top Spender", "PWP", "Punch", "Treasure Hunt"]


@st.cache_data
def coupon_uplift() -> pd.DataFrame:
    rng = _rng()
    return pd.DataFrame({"Coupon Type": COUPON_TYPES, "Uplift %": rng.uniform(10, 55, len(COUPON_TYPES)).round(1)})


@st.cache_data
def coupon_type_breakdown() -> pd.DataFrame:
    return pd.DataFrame({"Coupon Type": COUPON_TYPES,
                         "Issued": [14_200, 9_600, 8_100, 11_300, 4_800]})


@st.cache_data
def coupon_fraud() -> dict:
    """Redemptions matched against the fraud list. Absent from the 22 July spec
    despite fraud checks being part of the live top-spender workflow."""
    _, info = coupon_funnel()
    flagged = int(info["redeemed"] * 0.021)
    return dict(flagged_redemptions=flagged,
                flagged_rate=flagged / info["redeemed"] * 100,
                discount_loss=flagged * 78_000)


@st.cache_data
def coupon_cost() -> pd.DataFrame:
    """Eagle Eye exposes a Cost Price per coupon; without it 'coupon ROI' is
    just uplift with no denominator."""
    rng = _rng()
    issued = coupon_type_breakdown()["Issued"].to_numpy()
    unit_cost = rng.uniform(9_000, 42_000, len(COUPON_TYPES))
    redeemed = issued * rng.uniform(0.28, 0.55, len(COUPON_TYPES))
    cost = redeemed * unit_cost
    revenue = cost * rng.uniform(2.1, 6.4, len(COUPON_TYPES))
    return pd.DataFrame({
        "Coupon Type": COUPON_TYPES,
        "Cost": cost.round(),
        "Attributed Revenue": revenue.round(),
        "ROI": (revenue / cost).round(2),
    })


@st.cache_data
def redemptions_per_member() -> pd.DataFrame:
    """Concentration check — a handful of members taking most of the discount is
    the reseller/abuse pattern the segment filter already warns about."""
    return pd.DataFrame({
        "Redemptions": ["1", "2", "3", "4-5", "6-9", "10+"],
        "Members": [12_400, 5_800, 2_600, 1_450, 520, 130],
    })


# ---------- 6. User Involvement in Activity ----------

@st.cache_data
def activity_funnel() -> pd.DataFrame:
    return pd.DataFrame({
        "stage": ["Reached", "Participants", "Completed", "Reward Redeemed", "Buyer"],
        "value": [30_000, 11_400, 8_200, 6_700, 4_100],
    })


@st.cache_data
def activity_type_breakdown() -> pd.DataFrame:
    types = ["Treasure Hunt", "Punch", "Free Coffee", "Event", "Content Creator"]
    return pd.DataFrame({"Activity": types, "Participants": [3_100, 4_800, 2_600, 900, 1_300]})


@st.cache_data
def activity_kpis() -> dict:
    """Participation Rate uses REACHED as the denominator, not "eligible or
    reached" — the spec offered both, and they give very different numbers.
    Eligible is reported separately as the addressable base.
    """
    funnel = activity_funnel()
    reached, participants = funnel["value"][0], funnel["value"][1]
    return dict(participation_rate=participants / reached * 100,
                eligible_base=48_000, reached=reached,
                completion_rate=71.9, repeat_participation=22.4,
                incremental_sales=1_840_000_000)


@st.cache_data
def activity_cost() -> dict:
    """Sales lift alone is not ROI. Reward and operating cost make it one."""
    ak = activity_kpis()
    participants = activity_funnel()["value"][1]
    reward_cost = 640_000_000
    operating_cost = 210_000_000
    total = reward_cost + operating_cost
    lift = ak["incremental_sales"]
    return dict(reward_cost=reward_cost, operating_cost=operating_cost,
                total_cost=total, cost_per_participant=total / participants,
                roi=(lift - total) / total)


# ---------- 7. Campaign Interaction & Comms ----------

@st.cache_data
def channel_reach() -> pd.DataFrame:
    return pd.DataFrame({
        "Channel": ["Email", "WhatsApp", "App/Web Push"],
        "Reach %": [BENCH["reach_email"] * 100, BENCH["reach_wa"] * 100, BENCH["reach_push"] * 100],
    })


@st.cache_data
def channel_conversions() -> pd.DataFrame:
    # docx: "Channel Mix — Share of interactions / conversions per channel."
    return pd.DataFrame({"Channel": ["Email", "WhatsApp", "App/Web Push"], "Conversions": [2_611, 3_840, 1_920]})


@st.cache_data
def email_funnel() -> pd.DataFrame:
    sent = 200_000
    delivered = int(sent * 0.97)
    opened = int(delivered * 0.34)
    clicked = int(opened * 0.18)
    converted = int(clicked * 0.22)
    return pd.DataFrame({
        "stage": ["Sent", "Delivered", "Opened", "Clicked", "Converted"],
        "value": [sent, delivered, opened, clicked, converted],
    })


@st.cache_data
def email_hygiene() -> dict:
    return dict(unsubscribes=1_240, bounces=3_100, spam_reports=210)


@st.cache_data
def whatsapp_blast() -> dict:
    return dict(read_rate=61.2, click_rate=14.8)


@st.cache_data
def whatsapp_funnel() -> pd.DataFrame:
    sent = 90_000
    delivered = int(sent * 0.95)
    read = int(delivered * 0.612)   # matches whatsapp_blast() read_rate
    clicked = int(read * (14.8 / 61.2))  # matches whatsapp_blast() click_rate (of delivered)
    return pd.DataFrame({
        "stage": ["Sent", "Delivered", "Read", "Clicked"],
        "value": [sent, delivered, read, clicked],
    })


@st.cache_data
def push_funnel() -> pd.DataFrame:
    sent = 60_000
    delivered = int(sent * 0.92)
    opened = int(delivered * 0.31)
    clicked = int(opened * 0.24)
    return pd.DataFrame({
        "stage": ["Sent", "Delivered", "Opened", "Clicked"],
        "value": [sent, delivered, opened, clicked],
    })


@st.cache_data
def architect_journey() -> pd.DataFrame:
    # docx (new_sections_draft.md): "Architech Triggered Journeys
    # (Entered→Drop→Completion, AOV)" — modeled as Entered vs Completed,
    # with Drop = the entered members who did not complete.
    entered = 8_400
    completed = int(entered * 0.58)
    return pd.DataFrame({"stage": ["Entered", "Completed"], "value": [entered, completed]})


@st.cache_data
def architect_kpis() -> dict:
    journey = architect_journey()
    entered, completed = journey["value"]
    return dict(entered=entered, completed=completed,
                drop_rate=(entered - completed) / entered * 100, aov=1_380_000)


@st.cache_data
def campaign_channel_revenue() -> pd.DataFrame:
    return pd.DataFrame({
        "Channel": ["Email", "WhatsApp", "App Push", "Web Push"],
        "Attributed Revenue": [1_240_000_000, 2_180_000_000, 640_000_000, 310_000_000],
    })


# Attribution is last-touch with a 7-day lookback. The spec said "last-touch or
# multi-touch" — an "or" leaves two engineers building two different numbers.
ATTRIBUTION_MODEL = "Last-touch, 7-day lookback"


@st.cache_data
def campaign_cost() -> pd.DataFrame:
    """Spend per channel. Without it the revenue bar chart cannot answer the
    only question anyone asks of it — was it worth sending?"""
    rev = campaign_channel_revenue()
    cost = np.array([48_000_000, 356_000_000, 22_000_000, 14_000_000], dtype=float)
    conversions = channel_conversions_full()["Conversions"].to_numpy()
    return pd.DataFrame({
        "Channel": rev["Channel"],
        "Cost": cost,
        "Attributed Revenue": rev["Attributed Revenue"],
        "Cost per Conversion": (cost / conversions).round(),
        "ROI": (rev["Attributed Revenue"] / cost).round(2),
    })


@st.cache_data
def channel_conversions_full() -> pd.DataFrame:
    """Four channels, matching campaign_channel_revenue — channel_conversions()
    keeps App and Web push merged for the cross-channel view."""
    return pd.DataFrame({"Channel": ["Email", "WhatsApp", "App Push", "Web Push"],
                         "Conversions": [2_611, 3_840, 1_280, 640]})


@st.cache_data
def send_frequency() -> pd.DataFrame:
    """Messages received per member in the period. Unsubscribes are framed as a
    fatigue signal, but nothing in the spec measured the cause."""
    return pd.DataFrame({
        "Messages received": ["1", "2", "3", "4", "5-7", "8+"],
        "Members": [9_800, 8_600, 6_200, 3_900, 2_400, 780],
        "Unsubscribe %": [0.2, 0.3, 0.5, 0.9, 1.8, 4.6],
    })


@st.cache_data
def holdout_lift() -> pd.DataFrame:
    """Control vs treatment. Attributed revenue without a holdout cannot
    separate campaign effect from what would have happened anyway."""
    return pd.DataFrame({
        "Group": ["Control (holdout)", "Treatment (sent)"],
        "Members": [4_200, 84_000],
        "Conversion %": [3.1, 5.4],
        "Revenue per member": [128_000, 214_000],
    })


@st.cache_data
def ab_test_results() -> pd.DataFrame:
    """Segmented-voucher A/B across App and WhatsApp — the live test noted in
    week 30, absent from the spec."""
    return pd.DataFrame({
        "Variant": ["A — App push", "B — WhatsApp"],
        "Sent": [42_000, 42_000],
        "Conversion %": [4.1, 5.9],
        "Revenue per send": [8_400, 12_600],
    })


# ---------- 8. User Behaviour Web/App (GA4) ----------

@st.cache_data
def ga4_acquisition() -> dict:
    return dict(total_users=88_000, active_users=61_600, new_users=14_200, sessions=142_000)


@st.cache_data
def ga4_sessions_by_channel() -> pd.DataFrame:
    return pd.DataFrame({
        "Channel": ["Direct", "Organic Search", "Paid Search", "Paid Social", "Organic Social", "Referral", "Email"],
        "Sessions": [41_000, 33_500, 22_100, 18_400, 12_600, 8_900, 5_500],
    })


@st.cache_data
def ga4_engagement() -> dict:
    return dict(engaged_sessions=94_000, engagement_rate=66.2, avg_engagement_time_s=142, views=310_000)


@st.cache_data
def ecommerce_funnel() -> pd.DataFrame:
    return pd.DataFrame({
        "stage": ["View Item", "Add to Cart", "Begin Checkout", "Add Payment/Shipping", "Purchase"],
        "value": [120_000, 46_000, 28_000, 21_000, 15_500],
    })


@st.cache_data
def retention_trend() -> pd.DataFrame:
    idx = pd.date_range(end=pd.Timestamp.today(), periods=30, freq="D")
    rng = _rng()
    dau = rng.integers(4_800, 7_200, 30)
    wau = dau * rng.uniform(3.2, 3.8, 30)
    mau = wau * rng.uniform(2.8, 3.3, 30)
    return pd.DataFrame({"date": idx, "DAU": dau, "WAU": wau, "MAU": mau})


@st.cache_data
def platform_split() -> pd.DataFrame:
    web = 100
    app = web * BENCH["app_vs_web_txn"]
    return pd.DataFrame({"Platform": ["Web", "App"], "Transactions": [web, app]})


@st.cache_data
def device_category() -> pd.DataFrame:
    return pd.DataFrame({"Device": ["Mobile", "Desktop", "Tablet"], "Sessions": [98_000, 32_000, 12_000]})


@st.cache_data
def app_uninstalls() -> pd.DataFrame:
    """GA4 has no native uninstall metric — this is eventCount filtered to the
    app_remove event. Missing from the mockup entirely until now."""
    idx = pd.date_range(end=pd.Timestamp.today(), periods=30, freq="D")
    rng = _rng()
    return pd.DataFrame({"date": idx, "Uninstalls": rng.integers(180, 520, 30)})


# GA4 metric -> the API field it actually maps to. The spec named fields that
# either don't exist or don't mean what the label says.
GA4_FIELDS = {
    "Total / Active Users": "totalUsers, activeUsers",
    "New Users": "newUsers",
    "Sessions": "sessions",
    "Engaged Sessions": "engagedSessions",
    "Engagement Rate": "engagementRate",
    "Avg Engagement Time": "userEngagementDuration ÷ activeUsers (no native per-user field)",
    "Views": "screenPageViews",
    "Active Users (DAU / WAU / MAU)": "active1DayUsers, active7DayUsers, active28DayUsers (28, not 30)",
    "App Uninstalls": "eventCount where eventName = app_remove",
    "Device Category": "deviceCategory",
}


def demo():
    """Invariants that would silently produce a wrong dashboard if broken.

    ponytail: one runnable check, no test framework. Run `python sample_data.py`.
    """
    h = ifam_member_health()
    buckets = h["active"] + h["sleeper"] + h["dormant"] + h["never_active"] + h["deleted"]
    assert buckets == h["total_members"], f"lifecycle buckets sum to {buckets}, not {h['total_members']}"
    assert all(h[k] > 0 for k in ("active", "sleeper", "dormant", "never_active")), \
        "a lifecycle bucket went negative — the shares no longer fit the member base"

    sk = lifecycle_sankey()
    inflow, outflow = {}, {}
    for s, t, v in zip(sk["source"], sk["target"], sk["value"]):
        outflow[s] = outflow.get(s, 0) + v
        inflow[t] = inflow.get(t, 0) + v
    for node, out in outflow.items():
        if node == 0:
            continue  # Visitor is the entry point, nothing flows in
        assert out <= inflow.get(node, 0), \
            f"Sankey node {sk['labels'][node]} emits {out} but only received {inflow.get(node, 0)}"

    for name, f in (("coupon", coupon_funnel()[0]), ("activity", activity_funnel()),
                    ("email", email_funnel()), ("whatsapp", whatsapp_funnel()),
                    ("push", push_funnel()), ("ecommerce", ecommerce_funnel())):
        vals = list(f["value"])
        assert vals == sorted(vals, reverse=True), f"{name} funnel is not monotonically decreasing: {vals}"

    grid = store_catchment_map()
    assert (grid["members"] >= MIN_CELL_MEMBERS).all(), \
        "a map cell below the k-anonymity floor survived suppression"
    assert catchment_suppression()["suppressed"] > 0, \
        "suppression removed nothing — the floor is not doing anything"

    for label in ("Sales (Actual)", "Unsubscribes"):
        budget, ly = kpi_deltas(label)
        assert "vs LY" in ly
        assert kpi_deltas(label) == (budget, ly), "kpi_deltas is not stable across calls"
    assert kpi_deltas("Unsubscribes")[0] == "no budget set"

    print("sample_data: all invariants hold")


if __name__ == "__main__":
    demo()
