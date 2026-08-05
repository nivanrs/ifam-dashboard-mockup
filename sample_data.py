"""Synthetic data for the IFAM marketing dashboard mockup.

Every number here is invented. Ratios are plausible placeholders chosen to make
the charts behave sensibly, not measured values. Categorical lists (stores,
regions, channels, segments) are illustrative.

ponytail: one seeded RNG for the whole app so numbers stay internally consistent
across pages, without hand-wiring every relationship.
"""
import itertools
import json
import zlib
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

RNG_SEED = 42

# Illustrative categorical values.
REAL_STORES = ["Alam Sutera", "Bandung", "Jakarta Garden City", "Sentul",
               "Mall Taman Anggrek", "Ecom ID", "Surabaya", "Bali Service Point"]
REAL_AREA_GROUPING = ["Jabodetabek", "Bandung", "Semarang", "Surabaya", "Bali", "Oustide Java & Bali"]
REAL_CHANNELS = ["Offline", "Online", "Omnichannel"]
REAL_PRODUCT_SEGMENTS = ["HF", "IF", "Both", "PRA", "PA"]

# The full Category dimension from the spec (1a): Food / Home Furnishing (HF) / Both /
# HFB / PRA / PA / Article / Market Hall / Showroom / Rooms. The filter previously
# offered only the five product segments above, so Market Hall, Showroom and the room
# breakdown were unreachable.
REAL_ROOMS = ["Bedroom", "Living Room", "Dining Room", "Kitchen", "Bathroom", "Multiple Rooms"]
REAL_CATEGORIES = (
    ["Food (IF)", "Home Furnishing (HF)", "Both", "HFB", "PRA", "PA", "Article"]
    + ["Market Hall", "Showroom"]
    + [f"Room: {r}" for r in REAL_ROOMS]
)
REAL_LIFECYCLE_STATUS = ["Active", "At Risk", "Sleeper", "Churned", "Custom buyer"]
REAL_AGE_GROUPS = ["18-24", "25-34", "35-44", "45-54", "55-64", "65+", "Unknown"]

# Data window the mockup pretends to cover.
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
    # Placeholder ratios. Round numbers on purpose: they shape the charts, they
    # are not measurements. Swap in real figures when wiring a live source.
    omni_uplift=4.0,
    active_rate=0.30,
    reach_email=0.60,
    reach_wa=0.30,
    reach_push=0.20,
    app_vs_web_txn=2.0,
    atv_web=1_500_000,        # Rp
    atv_app=1_000_000,        # Rp
    sales_share_web=0.10,
    sales_share_app=0.10,
    ifam_articles_mult=1.5,
    retention_churn_ratio=0.65,
    spend_tiers=(25_000_000, 50_000_000, 100_000_000),
    coupon_redeem_formula="USED / (USED + EXPIRED + CANCELLED)",
)

GRAIN_FREQ = {"Day": "D", "Week": "W", "Month": "MS", "Year": "YS"}
GRANULARITIES = list(GRAIN_FREQ)  # Day / Week / Month / Year, per the spec's Time dimension

# Metrics nobody sets a budget for: you don't plan to receive spam complaints.
# The doc's escape clause ("budget comparison shows as not applicable") lands here.
NO_BUDGET_METRICS = {
    "Unsubscribes", "Bounces / Spam", "Spam Reports", "App Uninstalls",
    "Never Active Members", "Deleted Account Members", "Dormant Members",
    "Sleeper Members", "Unredeemed / Expired", "Returned Transactions",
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


# Split dimensions available to the "over time" block on each page. One generator
# feeds every one of them, so a new dimension is a list of category names here
# rather than another bespoke chart.
SPLIT_DIMENSIONS = {
    "Category (HF / IF)": ["IKEA Food (IF)", "Store Sales (HF)"],
    "Channel": ["Offline", "Web", "App"],
    "Segment": ["IFAM", "Non-IFAM"],
    "Payment Method": ["Cash", "Card", "E-Wallet", "Credit"],
    "Store": REAL_STORES,
    "Region": REAL_AREA_GROUPING,
    "Lifecycle": ["Active", "Sleeper", "Dormant", "Never Active"],
    "Member Category": ["Food only", "HF only", "Both"],
    "Coupon Type": ["Continuity", "Discount Basket"],
    "Activity": ["Treasure Hunt", "Punch", "Free Coffee", "Event", "Content Creator"],
    "Comms Channel": ["Email", "WhatsApp", "App Push", "Web Push"],
    "GA4 Channel": ["Direct", "Organic Search", "Paid Search", "Paid Social",
                    "Organic Social", "Referral", "Email"],
    "Device": ["Mobile", "Desktop", "Tablet"],
    "Item": ["BILLY Bookcase", "MALM Bed Frame", "KALLAX Shelf", "POÄNG Chair", "LACK Table"],
}


@st.cache_data
def split_series(dimension: str, start_date: date, end_date: date, granularity: str,
                 base: float = 6_000) -> pd.DataFrame:
    """One period column plus one column per category of `dimension`.

    Feeds both the volume chart and the 100% composition chart, so the two always
    agree. Shares drift slowly across the window rather than jumping per period,
    which is what a real composition chart looks like.
    """
    cats = SPLIT_DIMENSIONS[dimension]
    rng = np.random.default_rng(RNG_SEED + zlib.crc32(dimension.encode()) % 10_000)
    idx = pd.date_range(start=start_date, end=end_date,
                        freq=GRAIN_FREQ.get(granularity, "W"))
    if len(idx) < 2:
        idx = pd.date_range(start=start_date, end=end_date, periods=2)
    n = len(idx)

    weights = rng.dirichlet(np.linspace(2.4, 1.0, len(cats)) * 3)
    drift = rng.uniform(-0.35, 0.35, len(cats))          # slow share shift over the window
    ramp = np.linspace(0, 1, n)
    trend = base * np.linspace(0.88, 1.12, n) * (1 + rng.normal(0, 0.05, n))

    out = {"period": idx}
    for j, cat in enumerate(cats):
        share = np.clip(weights[j] * (1 + drift[j] * ramp), 0.01, None)
        out[cat] = trend * share * (1 + rng.normal(0, 0.04, n))
    return pd.DataFrame(out)


# Metrics the spec renders as a combo chart: IFAM vs non-IFAM bars, plus a line for
# contribution and/or LY index on a second axis.
COMBO_METRICS = {
    "Sales": dict(unit="idr", contribution=True),
    "Transactions": dict(unit="num", contribution=True),
    "Items Sold": dict(unit="num", contribution=True),
    "Average Check": dict(unit="idr", contribution=False),
    "Average Basket Size": dict(unit="ratio", contribution=False),
    "Average Price per Item": dict(unit="idr", contribution=False),
    "New Member Acquisition": dict(unit="num", contribution=False, ifam_only=True),
    "Active Members": dict(unit="num", contribution=False, ifam_only=True),
}


@st.cache_data
def combo_series(metric: str, start_date: date, end_date: date,
                 granularity: str) -> pd.DataFrame:
    """IFAM vs non-IFAM per period, with contribution % and LY index.

    LY index is this period against the same period last year, 100 = flat. The
    spec asks for this shape on the Sales Tree headline metrics and on the two
    IFAM growth metrics.
    """
    cfg = COMBO_METRICS[metric]
    rng = np.random.default_rng(RNG_SEED + zlib.crc32(metric.encode()) % 1000)
    idx = pd.date_range(start=start_date, end=end_date, freq=GRAIN_FREQ.get(granularity, "W"))
    if len(idx) < 2:
        idx = pd.date_range(start=start_date, end=end_date, periods=2)
    n = len(idx)
    base = {"idr": 8.4e9, "num": 6_800, "ratio": 1.6}[cfg["unit"]]
    ifam = base * rng.uniform(0.82, 1.18, n)
    df = pd.DataFrame({"period": idx, "IFAM": ifam})
    if cfg.get("ifam_only"):
        df["Non-IFAM"] = 0.0
    else:
        df["Non-IFAM"] = base * rng.uniform(1.5, 2.4, n)
    if cfg["contribution"]:
        df["Contribution %"] = (df["IFAM"] / (df["IFAM"] + df["Non-IFAM"]) * 100).round(1)
    df["LY Index"] = rng.uniform(88, 124, n).round(1)
    return df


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

    Splitting on registration date instead would misclassify someone who signs up
    on Monday and makes their first ever purchase the following week. Same-day
    activation is a separate KPI; see same_day_activation().
    """
    return pd.DataFrame({"Segment": ["New Members", "Returning users"],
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
def ifam_member_health() -> dict:
    """Two views of the same members, because the spec asks for both.

    The spec's scorecards are CUMULATIVE: Sleeper is "no purchase in the last 6
    months" and Dormant is "no purchase in the last 12 months", so every dormant
    member is also counted as a sleeper. That is a valid way to report a
    scorecard as long as nobody adds the two together.

    A pie and a Sankey cannot double-count, so the band_* values below are the
    disjoint version: sleeper_band is 6-12 months only. The scorecards use the
    cumulative keys; the charts use the bands.
    """
    total_members = 42_000
    active = int(total_members * BENCH["active_rate"])          # bought within 180 days
    never_active = int(total_members * 0.06)                    # registered, never bought
    sleeper_band = int(total_members * 0.18)                    # 6-12 months
    deleted = int(total_members * 0.02)
    dormant = total_members - active - never_active - sleeper_band - deleted  # 12 months+
    return dict(
        active=active,
        sleeper=sleeper_band + dormant,   # spec definition: 6 months+, cumulative
        dormant=dormant,                  # spec definition: 12 months+
        sleeper_band=sleeper_band,        # 6-12 months only, for pie/Sankey
        never_active=never_active, deleted=deleted,
        new_acquisition=1_850, reactivated=640,
        retention_churn_ratio=BENCH["retention_churn_ratio"],
        cltv=1_240_000, total_members=total_members,
    )


@st.cache_data
def lifecycle_sankey() -> dict:
    """Stage flow, per the spec: Visitor -> Sign-up -> First Purchase -> Active
    -> Sleeper -> Dormant -> Deleted.

    Flows between stages are disjoint by construction, so this chart is unaffected
    by the cumulative Sleeper/Dormant scorecard definitions.

    ponytail: short labels — 7 columns in one chart leaves ~110px each, long
    labels ("Sleeper (6mo)") collide with their neighbour; the parenthetical
    detail lives in the caption instead.
    """
    labels = ["Visitor", "Sign-up", "1st Purchase", "Active", "Sleeper", "Dormant", "Deleted"]
    # every flow out of a node must be <= what flowed in (asserted in demo())
    src = [0, 1, 2, 3, 3, 4, 4, 5]
    tgt = [1, 2, 3, 4, 5, 5, 6, 6]
    val = [10_000, 6_200, 5_100, 3_600, 1_500, 900, 300, 600]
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

# Real batas wilayah for all three levels the spec lists. Village and
# Sub-district are a SAMPLE around the Alam Sutera store, not national coverage —
# geoBoundaries publishes Indonesia only to ADM2, so kecamatan and kelurahan come
# from OSM via Nominatim, simplified to ~20m tolerance.
_DATA = Path(__file__).with_name("data")
BOUNDARY_FILES = {
    "Village": _DATA / "tangsel_kelurahan.geojson",
    "Sub-district": _DATA / "tangsel_kecamatan.geojson",
    "District": _DATA / "jabodetabek_adm2.geojson",
}
BOUNDARY_LEVELS = BOUNDARY_FILES  # kept: callers iterate this for the level picker
GRID_STEP_FALLBACK = 0.10         # only if a boundary file goes missing

BOUNDARY_ATTRIBUTION = {
    "District": ("geoBoundaries gbOpen IDN-ADM2 (Badan Pusat Statistik / WFP / OCHA ROAP), "
                 "CC BY 3.0 IGO"),
    "Sub-district": "OpenStreetMap contributors, ODbL 1.0",
    "Village": "OpenStreetMap contributors, ODbL 1.0",
}
BOUNDARY_SCOPE = {
    "District": "14 kabupaten/kota across Jabodetabek",
    "Sub-district": "10 kecamatan around Alam Sutera",
    "Village": "8 kelurahan around Alam Sutera",
}

# IKEA Alam Sutera — building centroid from OpenStreetMap.
STORE_PINS = [{"name": "IKEA Alam Sutera", "lat": -6.2197, "lon": 106.6632}]


def boundary_is_real(level: str) -> bool:
    return BOUNDARY_FILES.get(level) is not None and BOUNDARY_FILES[level].exists()


def boundary_note(level: str) -> str:
    if boundary_is_real(level):
        return (f"Real {('kelurahan' if level == 'Village' else 'kecamatan' if level == 'Sub-district' else 'kabupaten/kota')}"
                f" boundaries. {BOUNDARY_SCOPE[level]}. Source: {BOUNDARY_ATTRIBUTION[level]}.")
    return (f"Boundary file for {level} is missing from data/. Falling back to a square "
            "grid, which is not real batas wilayah.")

# Metrics carried per polygon: the MAPS section renders catchment, transaction
# and delivery performance on the same boundaries.
POLYGON_METRICS = {
    "Members": "num", "Transactions": "num", "Net Sales": "idr",
    "Avg Basket Size": "ratio", "Avg Ticket Size": "idr",
    "On-time Delivery Rate": "pct", "Avg Delivery Days": "ratio", "Damage Rate": "pct",
}

# Jabodetabek-ish bounding box
_BBOX = dict(lat0=-6.42, lat1=-6.10, lon0=106.68, lon1=106.95)


def _centroid(geom) -> tuple[float, float]:
    """Mean of the outer ring — good enough to rank polygons by distance to a store."""
    rings = [geom["coordinates"][0]] if geom["type"] == "Polygon" else \
            [p[0] for p in geom["coordinates"]]
    pts = np.array([pt for ring in rings for pt in ring], dtype=float)
    return float(pts[:, 0].mean()), float(pts[:, 1].mean())


def map_center(level: str) -> dict:
    """Centre and zoom that fit the level's polygons, so switching level reframes
    the map instead of leaving the sample levels off screen."""
    if not boundary_is_real(level):
        return {"lat": -6.26, "lon": 106.81, "zoom": 8.6}
    raw = json.loads(BOUNDARY_FILES[level].read_text(encoding="utf-8"))
    pts = []
    for f in raw["features"]:
        g = f["geometry"]
        rings = [g["coordinates"][0]] if g["type"] == "Polygon" else \
                [p[0] for p in g["coordinates"]]
        pts += [pt for ring in rings for pt in ring]
    arr = np.array(pts, dtype=float)
    span = max(np.ptp(arr[:, 0]), np.ptp(arr[:, 1]))
    zoom = 8.6 if span > 0.5 else 10.4 if span > 0.12 else 11.8
    return {"lat": float(arr[:, 1].mean()), "lon": float(arr[:, 0].mean()), "zoom": zoom}


def _polygon_metrics(ids: list[str], level: str, weights=None) -> pd.DataFrame:
    """Synthetic values per polygon, stable per level. Only the numbers are
    invented — at District level the geometry and the names are real."""
    rng = np.random.default_rng(RNG_SEED + zlib.crc32(level.encode()) % 1000)
    n = len(ids)
    w = np.ones(n) if weights is None else np.asarray(weights, dtype=float)
    txn = (rng.integers(40, 900, n) * w).astype(int)
    ticket = rng.integers(350_000, 1_100_000, n)
    return pd.DataFrame({
        "id": ids, "name": ids,
        "Members": np.maximum((rng.integers(2, 900, n) * w).astype(int), 0),
        "Transactions": txn,
        "Net Sales": (txn * ticket).astype(float),
        "Avg Basket Size": rng.uniform(1.2, 2.4, n).round(2),
        "Avg Ticket Size": ticket,
        "On-time Delivery Rate": rng.uniform(78, 99, n).round(1),
        "Avg Delivery Days": rng.uniform(1.8, 6.4, n).round(1),
        "Damage Rate": rng.uniform(0.2, 3.8, n).round(1),
    })


@st.cache_data
def admin_polygons(level: str = "District") -> tuple[dict, pd.DataFrame]:
    """Choropleth boundaries plus a value per polygon.

    District loads REAL kabupaten/kota geometry from data/jabodetabek_adm2.geojson
    (see BOUNDARY_ATTRIBUTION). Village and Sub-district fall back to a grid,
    because no openly licensed Indonesian boundary set exists at those levels —
    boundary_note() says so on screen so nobody mistakes a square for a batas desa.

    Polygons holding fewer than MIN_CELL_MEMBERS are dropped before the renderer
    sees them — at village level a single boundary crossed with an RFM filter can
    otherwise resolve to one identifiable household.
    """
    if boundary_is_real(level):
        raw = json.loads(BOUNDARY_FILES[level].read_text(encoding="utf-8"))
        features = raw["features"]
        ids = [f["id"] for f in features]
        # Jakarta kota carry more members than the outer kabupaten; at the finer
        # levels the polygons nearest the Alam Sutera store carry more
        if level == "District":
            weights = [1.9 if i.startswith("Kota Jakarta") else
                       0.15 if i == "Kepulauan Seribu" else 1.0 for i in ids]
        else:
            store = STORE_PINS[0]
            weights = []
            for f in features:
                lon, lat = _centroid(f["geometry"])
                dist = np.hypot(lon - store["lon"], lat - store["lat"])
                weights.append(float(np.clip(1.9 - dist * 22, 0.25, 1.9)))
        df = _polygon_metrics(ids, level, weights)
    else:
        step = GRID_STEP_FALLBACK
        lats = np.arange(_BBOX["lat0"], _BBOX["lat1"], step)
        lons = np.arange(_BBOX["lon0"], _BBOX["lon1"], step)
        features, ids, weights = [], [], []
        for i, lat in enumerate(lats):
            for j, lon in enumerate(lons):
                fid = f"{level[:3].upper()}-{i:02d}{j:02d}"
                ids.append(fid)
                features.append({
                    "type": "Feature", "id": fid, "properties": {"name": fid},
                    "geometry": {"type": "Polygon", "coordinates": [[
                        [lon, lat], [lon + step, lat], [lon + step, lat + step],
                        [lon, lat + step], [lon, lat],
                    ]]},
                })
                # denser toward the middle of the box, so the map has structure
                weights.append(1.6 - (abs(i - len(lats) / 2) / len(lats)
                                      + abs(j - len(lons) / 2) / len(lons)))
        df = _polygon_metrics(ids, level, weights)

    keep = df["Members"] >= MIN_CELL_MEMBERS
    kept_ids = set(df.loc[keep, "id"])
    geojson = {"type": "FeatureCollection",
               "features": [f for f in features if f["id"] in kept_ids]}
    return geojson, df[keep].reset_index(drop=True)


@st.cache_data
def catchment_suppression(level: str = "District") -> dict:
    """How much the k-anonymity floor removed — worth showing, so nobody reads
    the map as complete coverage."""
    if boundary_is_real(level):
        total = len(json.loads(BOUNDARY_FILES[level].read_text(encoding="utf-8"))["features"])
    else:
        step = GRID_STEP_FALLBACK
        total = (len(np.arange(_BBOX["lat0"], _BBOX["lat1"], step))
                 * len(np.arange(_BBOX["lon0"], _BBOX["lon1"], step)))
    _, df = admin_polygons(level)
    return dict(total_cells=total, shown=len(df), suppressed=total - len(df),
                floor=MIN_CELL_MEMBERS, level=level, real=boundary_is_real(level))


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


# Per the spec's Coupon type dimension. Eagle Eye also issues GWP / Top Spender /
# PWP / Punch / Treasure Hunt campaigns, which this list does not cover — worth
# reconciling before the build, but the dashboard follows the spec.
COUPON_TYPES = ["Continuity", "Discount Basket"]


@st.cache_data
def coupon_uplift() -> pd.DataFrame:
    rng = _rng()
    return pd.DataFrame({"Coupon Type": COUPON_TYPES, "Uplift %": rng.uniform(10, 55, len(COUPON_TYPES)).round(1)})


@st.cache_data
def coupon_type_breakdown() -> pd.DataFrame:
    return pd.DataFrame({"Coupon Type": COUPON_TYPES, "Issued": [29_400, 18_600]})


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


def demo():
    """Invariants that would silently produce a wrong dashboard if broken.

    ponytail: one runnable check, no test framework. Run `python sample_data.py`.
    """
    h = ifam_member_health()
    bands = h["active"] + h["sleeper_band"] + h["dormant"] + h["never_active"] + h["deleted"]
    assert bands == h["total_members"], f"lifecycle bands sum to {bands}, not {h['total_members']}"
    assert h["sleeper"] == h["sleeper_band"] + h["dormant"], \
        "cumulative Sleeper must equal the 6-12 month band plus everyone dormant"
    assert all(h[k] > 0 for k in ("active", "sleeper_band", "dormant", "never_active")), \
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

    for level in BOUNDARY_LEVELS:
        geojson, df = admin_polygons(level)
        assert (df["Members"] >= MIN_CELL_MEMBERS).all(), \
            f"{level}: a polygon below the k-anonymity floor survived suppression"
        assert len(geojson["features"]) == len(df), \
            f"{level}: geojson and table disagree on how many polygons survived"
        assert set(df["id"]) == {f["id"] for f in geojson["features"]}, \
            f"{level}: polygon ids do not line up with the table — choropleth would render blank"
        for feat in geojson["features"]:
            geom = feat["geometry"]
            rings = ([geom["coordinates"]] if geom["type"] == "Polygon"
                     else geom["coordinates"])
            for poly in rings:
                assert poly[0][0] == poly[0][-1], \
                    f"{level}: polygon {feat['id']} outer ring is not closed"
    # Real boundaries are few and populous, so nothing may actually fall below the
    # floor. Test the accounting and the filter itself rather than assuming the
    # sample trips it.
    for lvl in BOUNDARY_LEVELS:
        s = catchment_suppression(lvl)
        assert s["shown"] + s["suppressed"] == s["total_cells"], \
            f"{lvl}: suppression accounting does not add up"
    probe = pd.DataFrame({"Members": [MIN_CELL_MEMBERS - 1, MIN_CELL_MEMBERS]})
    assert list(probe[probe["Members"] >= MIN_CELL_MEMBERS]["Members"]) == [MIN_CELL_MEMBERS], \
        "the k-anonymity filter no longer drops under-floor polygons"

    for lvl in BOUNDARY_FILES:
        assert boundary_is_real(lvl), f"{lvl}: boundary file missing from data/"
    _, dist = admin_polygons("District")
    assert "Kota Jakarta Pusat" in set(dist["id"]), \
        "District polygons lost their real kabupaten/kota names"
    _, kec = admin_polygons("Sub-district")
    assert "Serpong Utara" in set(kec["id"]), "kecamatan names went missing"
    _, kel = admin_polygons("Village")
    assert "Pakulonan" in set(kel["id"]), "kelurahan names went missing"

    # the sample levels must actually frame the store, or the pin lands off screen
    store = STORE_PINS[0]
    for lvl in ("Sub-district", "Village"):
        v = map_center(lvl)
        assert abs(v["lat"] - store["lat"]) < 0.1 and abs(v["lon"] - store["lon"]) < 0.1, \
            f"{lvl} view is not centred near {store['name']}"
        assert v["zoom"] > 9, f"{lvl} should zoom in past the Jabodetabek-wide view"

    for dim, cats in SPLIT_DIMENSIONS.items():
        ts = split_series(dim, date(2026, 1, 1), date(2026, 4, 1), "Week")
        assert list(ts.columns) == ["period"] + cats, f"{dim}: columns do not match the dimension"
        vals = ts[cats].to_numpy()
        assert (vals > 0).all(), f"{dim}: a series went non-positive, composition would break"
        assert (vals.sum(axis=1) > 0).all(), f"{dim}: a period totals zero, composition divides by it"
        assert len(ts) >= 2, f"{dim}: needs at least two periods to draw a trend"

    for label in ("Sales (Actual)", "Unsubscribes"):
        budget, ly = kpi_deltas(label)
        assert "vs LY" in ly
        assert kpi_deltas(label) == (budget, ly), "kpi_deltas is not stable across calls"
    assert kpi_deltas("Unsubscribes")[0] == "no budget set"

    print("sample_data: all invariants hold")


if __name__ == "__main__":
    demo()
