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
REAL_CHANNELS = ["Offline", "Online", "Omnichannel"]

# Store and Channel are the same cut seen two ways: Ecom ID is the online channel,
# every physical store is the offline one. The UI exposes Store only; the channel a
# selection implies is derived here so Channel-keyed frames still filter correctly.
STORE_CHANNEL = {s: ("Online" if s == "Ecom ID" else "Offline") for s in REAL_STORES}


def channels_for_stores(stores) -> list:
    """Channels implied by a store selection. Empty selection means no cut at all.

    Omnichannel is a basket that spans both, so it only survives when the selection
    still contains an online and an offline store.
    """
    picked = {STORE_CHANNEL[s] for s in stores if s in STORE_CHANNEL}
    if not picked:
        return []
    if picked == {"Online", "Offline"}:
        return REAL_CHANNELS
    return sorted(picked)
REAL_PRODUCT_SEGMENTS = ["HF", "IF", "Both", "PRA", "PA"]

# The full Category dimension from the spec (1a): Food / Home Furnishing (HF) / Both /
# HFB / PRA / PA / Article / Market Hall / Showroom / Rooms. The filter previously
# offered only the five product segments above, so Market Hall, Showroom and the room
# breakdown were unreachable.
# Home Furnishing splits into two selling areas. Rooms sit inside Showroom;
# Market Hall is not divided by room.
SHOWROOM_ROOMS = ["Living Room", "Bedroom", "Kitchen"]
REAL_ROOMS = SHOWROOM_ROOMS
REAL_CATEGORIES = (
    ["Food (IF)", "Home Furnishing (HF)", "Both", "HFB", "PRA", "PA", "Article"]
    + ["Market Hall", "Showroom"]
    + [f"Showroom: {r}" for r in SHOWROOM_ROOMS]
)
# The Segment filter. "IFAM by segment" drills into the loyalty tiers rather than
# splitting members in two, so it sits alongside the flat IFAM / NON IFAM cut.
REAL_SEGMENTS = ["IFAM", "NON IFAM", "Custom buyer", "IFAM by segment"]
REAL_AGE_GROUPS = ["18-24", "25-34", "35-44", "45-54", "55-64", "65+", "Unknown"]

# Kota/kabupaten grouped by Primary Market Area. PMA is the catchment the stores
# actually draw from; everything else is served but not planned against. Names
# match the ids in data/jabodetabek_adm2.geojson so the map and the filter agree.
PMA_DISTRICTS = [
    "Kota Jakarta Pusat", "Kota Jakarta Selatan", "Kota Jakarta Barat",
    "Kota Jakarta Timur", "Kota Jakarta Utara", "Kota Tangerang",
    "Kota Tangerang Selatan", "Kota Depok", "Kota Bekasi",
]
NON_PMA_DISTRICTS = ["Bekasi", "Bogor", "Kota Bogor", "Tangerang", "Kepulauan Seribu"]
REGION_GROUPS = {"PMA": PMA_DISTRICTS, "Non-PMA": NON_PMA_DISTRICTS}


def market_area(district: str) -> str:
    """Which side of the Primary Market Area line a kota/kabupaten falls on."""
    return "PMA" if district in PMA_DISTRICTS else "Non-PMA"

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
    "Last Transaction (median days)",
}


def _rng():
    return np.random.default_rng(RNG_SEED)


def kpi_deltas(label: str) -> tuple[str, str]:
    """The comparison indices a scorecard carries: vs budget, vs last year.

    Indices with 100 as flat, not percentages, so a scorecard reads the same way
    as the LY Index line on the combo charts. Eleven percent up is 111.

    Returns None for the budget index on metrics nobody plans for, so the caller
    omits the line rather than printing an apology for its absence.

    ponytail: variance is derived from a CRC of the label rather than a 50-row
    lookup table — stable across runs and processes, one function to maintain.
    Real dashboards read these from the plan and the LY period instead.
    """
    seed = zlib.crc32(label.encode()) % 2**32
    rng = np.random.default_rng(seed)
    ly = int(round(100 + rng.uniform(-8, 22)))
    if label in NO_BUDGET_METRICS:
        return None, ly          # caller renders no budget line at all
    return int(round(100 + rng.uniform(-12, 14))), ly


@st.cache_data
def trend_series(start_date: date, end_date: date, granularity: str) -> pd.DataFrame:
    """Sales vs Budget trend, bucketed over the selected Date Range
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
    return pd.DataFrame({"period": idx, "Actual": actual, "Budget": goal})


# Split dimensions available to the "over time" block on each page. One generator
# feeds every one of them, so a new dimension is a list of category names here
# rather than another bespoke chart.
SPLIT_DIMENSIONS = {
    "Category": ["Food (IF)", "Home Furnishing (HF)"],
    "Channel": ["Offline", "Online", "Omnichannel"],
    "IFAM/NON IFAM": ["IFAM", "NON IFAM"],
    "Payment Method": ["Cash", "Card", "E-Wallet", "Credit"],
    "Store": REAL_STORES,
    "Region": PMA_DISTRICTS + NON_PMA_DISTRICTS,
    "Lifecycle": ["Active", "Sleeper", "Dormant", "Never Active"],
    "Active Member Type": ["New Members", "Returning Members"],
    "Member Category": ["Food only", "HF only", "Both"],
    "Coupon Type": ["Continuity", "Discount Basket"],
    "Activity": ["Treasure Hunt", "Punch", "Free Coffee", "Event", "Content Creator"],
    "Comms Channel": ["Email", "WhatsApp", "App Push", "Web Push"],
    "GA4 Channel": ["Direct", "Organic Search", "Paid Search", "Paid Social",
                    "Organic Social", "Referral", "Email"],
    "Device": ["Mobile", "Desktop", "Tablet"],
    "Item": ["BILLY Bookcase", "MALM Bed Frame", "KALLAX Shelf", "POÄNG Chair", "LACK Table"],
}

# Lightweight filter state for the mockup. The UI lives in app.py and calls
# `set_mock_filters(...)`; data generators read it through `_apply_mock_filters`.
_MOCK_FILTERS = {
    "channel": [],       # derived from `store`, except for Comms/GA4 channel frames
    "category": "All",
    "segment": "All",
    "store": [],         # empty list means all stores
    "region": [],
}


def set_mock_filters(channel=None, category="All", segment="All", store=None, region=None):
    """Store is the control the UI shows; channel is derived from it.

    `channel` stays an explicit argument because Comms Channel and GA4 Channel frames
    are keyed on channel names that have nothing to do with stores.
    """
    _MOCK_FILTERS["store"] = list(store or [])
    _MOCK_FILTERS["channel"] = (list(channel) if channel is not None
                                else channels_for_stores(_MOCK_FILTERS["store"]))
    _MOCK_FILTERS["category"] = category
    _MOCK_FILTERS["segment"] = segment
    _MOCK_FILTERS["region"] = list(region or [])


def _apply_mock_filters(df: pd.DataFrame, channel_col=None, category_col=None,
                        segment_col=None, store_col=None, region_col=None) -> pd.DataFrame:
    out = df.copy()
    if channel_col and channel_col in out.columns and _MOCK_FILTERS["channel"]:
        out = out[out[channel_col].isin(_MOCK_FILTERS["channel"])]
    if category_col and category_col in out.columns and _MOCK_FILTERS["category"] != "All":
        out = out[out[category_col] == _MOCK_FILTERS["category"]]
    if segment_col and segment_col in out.columns and _MOCK_FILTERS["segment"] != "All":
        out = out[out[segment_col] == _MOCK_FILTERS["segment"]]
    if store_col and store_col in out.columns and _MOCK_FILTERS["store"]:
        out = out[out[store_col].isin(_MOCK_FILTERS["store"])]
    if region_col and region_col in out.columns and _MOCK_FILTERS["region"]:
        out = out[out[region_col].isin(_MOCK_FILTERS["region"])]
    return out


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
    df = pd.DataFrame(out)
    return _apply_mock_filters(df)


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
        df["NON IFAM"] = 0.0
    else:
        df["NON IFAM"] = base * rng.uniform(1.5, 2.4, n)
    if cfg["contribution"]:
        df["Contribution %"] = (df["IFAM"] / (df["IFAM"] + df["NON IFAM"]) * 100).round(1)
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


def sales_tree_treemap() -> pd.DataFrame:
    """Three levels: Category, then selling area, then room.

    Only Showroom is divided by room. Market Hall and IKEA Food are leaves, so
    their Room repeats the area name to keep the treemap path well formed.
    """
    rng = _rng()
    rows = [{"Category": "Food (IF)", "Area": "IKEA Food", "Room": "IKEA Food",
             "Sales": int(rng.uniform(3e8, 2.2e9))},
            {"Category": "Home Furnishing (HF)", "Area": "Market Hall", "Room": "Market Hall",
             "Sales": int(rng.uniform(3e8, 2.2e9))}]
    for room in SHOWROOM_ROOMS:
        rows.append({"Category": "Home Furnishing (HF)", "Area": "Showroom", "Room": room,
                     "Sales": int(rng.uniform(3e8, 2.2e9))})
    return _apply_mock_filters(pd.DataFrame(rows), category_col="Category")


@st.cache_data
def new_vs_returning() -> pd.DataFrame:
    """New vs returning keyed on prior purchase history, not registration date.

    Splitting on registration date instead would misclassify someone who signs up
    on Monday and makes their first ever purchase the following week.
    """
    return pd.DataFrame({"Segment": ["New Members", "Returning Members"],
                         "Customers": [4_100, 6_700]})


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
def spend_bands() -> pd.DataFrame:
    """Members by lifetime spend band, the Monetary leg of RFM.

    Band edges come from BENCH["spend_tiers"], the same tiers used elsewhere, so
    a change there moves every view of value at once.
    """
    tiers = BENCH["spend_tiers"]
    labels = ([f"< {fmt_rp(tiers[0])}"]
              + [f"{fmt_rp(a)} - {fmt_rp(b)}" for a, b in zip(tiers, tiers[1:])]
              + [f"{fmt_rp(tiers[-1])}+"])
    return pd.DataFrame({"Spend Band": labels,
                         "Members": [18_400, 11_900, 7_600, 4_100]})


def fmt_rp(v: float) -> str:
    """Short rupiah for an axis label: 25_000_000 -> 25jt."""
    return f"{v / 1_000_000:.0f}jt"


CHURN_SEGMENTS = ["ALL", "HF", "IF"]


@st.cache_data
def churn_scores(segment: str = "ALL") -> pd.DataFrame:
    """Member-level churn score, computed from the spec formula rather than shaped.

        n = transactions the member has made
        g = (last_order - first_order) / (n - 1)   the member's usual gap, in days
        x = recency / g                            how overdue they are
        S = 100 * (1 - exp(-x))                    the score

    Synthesising the inputs and running the real formula means the distribution
    has the shape the formula produces: a mass of on-schedule members near zero
    and a long tail pinned just under 100, which a hand-written band table would
    have got wrong.
    """
    rng = np.random.default_rng(RNG_SEED + zlib.crc32(segment.encode()) % 1000)
    size = {"ALL": 12_000, "HF": 7_500, "IF": 6_200}[segment]
    n = rng.integers(2, 40, size)                       # transactions per member
    span = rng.integers(30, 900, size)                  # first to last order, days
    gap = np.maximum(span / np.maximum(n - 1, 1), 1.0)  # never divide by zero
    # IKEA Food is bought more often, so its members look overdue sooner
    overdue = {"ALL": 1.0, "HF": 0.9, "IF": 1.3}[segment]
    recency = rng.exponential(gap * overdue, size)
    x = recency / gap
    return pd.DataFrame({"Churn Score": (100 * (1 - np.exp(-x))).round(1)})


@st.cache_data
def churn_score_bands(segment: str = "ALL") -> pd.DataFrame:
    """The same scores bucketed, for a bar chart beside the distribution."""
    scores = churn_scores(segment)["Churn Score"]
    edges = [0, 20, 40, 60, 80, 100.01]
    labels = ["0-20", "20-40", "40-60", "60-80", "80-100"]
    binned = pd.cut(scores, bins=edges, labels=labels, right=False, include_lowest=True)
    out = binned.value_counts().reindex(labels).reset_index()
    out.columns = ["Score Band", "Members"]
    return out


@st.cache_data
def frequency_tiers() -> pd.DataFrame:
    """Members by purchase count in the period. Tier labels are the counts
    themselves, so the axis reads as a scale rather than as five names."""
    return pd.DataFrame({
        "Tier": ["0", "1", "2-3", "4-6", "7+"],
        "Members": [9_800, 12_600, 11_200, 6_100, 2_300],
    })


@st.cache_data
def store_growth_yoy() -> pd.DataFrame:
    rng = _rng()
    return pd.DataFrame({"Store": REAL_STORES, "YoY %": rng.normal(4, 8, len(REAL_STORES)).round(1)})


# ---------- 1c. Segment filter, market area, rooms, recency, reachability ----------

# What the Segment filter offers. "IFAM by segment" fans the IFAM base out into its
# own sub-segments; the other four are whole-population cuts.
SEGMENT_FILTER = ["All"] + REAL_SEGMENTS

# Primary Market Area. The kota inside the Jabodetabek urban ring sit within a short
# drive of a store, so they carry the store's primary catchment; the outer kabupaten
# and Kota Bogor are served but not primary. Names are exactly the kabupaten/kota in
# data/jabodetabek_adm2.geojson, so the filter and the choropleth speak one
# vocabulary (demo() asserts the two lists still cover it exactly).
PMA_AREAS = [
    "Kota Jakarta Pusat", "Kota Jakarta Utara", "Kota Jakarta Barat",
    "Kota Jakarta Selatan", "Kota Jakarta Timur",
    "Kota Tangerang", "Kota Tangerang Selatan", "Kota Depok", "Kota Bekasi",
]
NON_PMA_AREAS = ["Tangerang", "Bekasi", "Bogor", "Kota Bogor", "Kepulauan Seribu"]
AREA_GROUPS = {"PMA": PMA_AREAS, "Non-PMA": NON_PMA_AREAS}


# Labelled so one flat multiselect still shows which areas are primary catchment.
REGION_CHOICES = ([f"PMA · {a}" for a in PMA_DISTRICTS]
                  + [f"Non-PMA · {a}" for a in NON_PMA_DISTRICTS])


def region_area(choice: str) -> str:
    """Strip the group prefix off a REGION_CHOICES entry."""
    return choice.split(" · ", 1)[1]


def region_options(group: str = "All") -> list[str]:
    """Kota/kabupaten belonging to one market-area group, or all of them."""
    return AREA_GROUPS.get(group, PMA_AREAS + NON_PMA_AREAS)


# Round placeholders for the IFAM slice of the sales tree. IFAM members shop a
# bigger basket, which is the one relationship worth keeping honest here.
IFAM_SALES_SHARE = 0.35
IFAM_VISITOR_SHARE = 0.30


@st.cache_data
def ifam_sales_tree_kpis() -> dict:
    """The Sales Tree scorecards restricted to IFAM members.

    ponytail: scaled off sales_tree_kpis() rather than generated separately, so the
    IFAM slice can never exceed the total it is a slice of.
    """
    k = sales_tree_kpis()
    visitors = int(k["visitors"] * IFAM_VISITOR_SHARE)
    transactions = int(k["transactions"] * IFAM_SALES_SHARE)
    customers = int(transactions / 1.15)
    sales_actual = k["sales_actual"] * IFAM_SALES_SHARE
    items_sold = int(transactions * k["avg_basket"] * BENCH["ifam_articles_mult"])
    return dict(
        visitors=visitors, customers=customers, transactions=transactions,
        sales_actual=sales_actual,
        conversion_rate=customers / visitors * 100,
        avg_check=sales_actual / transactions,
        items_sold=items_sold,
        avg_basket=items_sold / transactions,
        avg_price_item=sales_actual / items_sold,
        customer_spend=sales_actual / customers,
    )


@st.cache_data
def recency_bands() -> pd.DataFrame:
    """Members by days since their last purchase.

    Derived from the lifecycle buckets so the two can never disagree: the first four
    bands are the active base (bought within 180 days), then the 6-12 month sleeper
    band, then everyone dormant. Members who never bought and deleted accounts have
    no last transaction, so they are out of scope here.
    """
    h = ifam_member_health()
    active = h["active"]
    shares = [0.27, 0.24, 0.22]
    early = [int(active * s) for s in shares]
    early.append(active - sum(early))          # last band absorbs the rounding
    return pd.DataFrame({
        "Days Since Last Purchase": ["0-30", "31-60", "61-90", "91-180", "181-365", "365+"],
        "Members": early + [h["sleeper_band"], h["dormant"]],
    })


# Upper edge of each recency band, for the median interpolation below.
_RECENCY_EDGES = [0, 30, 60, 90, 180, 365, 730]


def recency_median_days() -> int:
    """Median days since last purchase.

    ponytail: interpolated inside the band that crosses the halfway mark, rather
    than simulating a last-purchase date per member to take a real median.
    """
    df = recency_bands()
    counts = df["Members"].to_numpy()
    half = counts.sum() / 2
    seen = 0
    for i, c in enumerate(counts):
        if seen + c >= half:
            lo, hi = _RECENCY_EDGES[i], _RECENCY_EDGES[i + 1]
            return int(lo + (hi - lo) * (half - seen) / c)
        seen += c
    return _RECENCY_EDGES[-1]


def attribute_stack() -> pd.DataFrame:
    # Uncached on purpose: a cheap reshape of an already-cached frame.
    """attribute_reachability() reshaped into three stacked bands per attribute.

    The bands partition the whole member base, so a stacked bar reads as "of every
    member, this many are reachable, this many gave the field but opted out, this
    many never gave it".
    """
    ar = attribute_reachability()
    total = customer_group_profile()["total_members"]
    rows = []
    for _, r in ar.iterrows():
        reachable = int(r["Reachable Members"])
        rows += [
            {"Attribute": r["Attribute"], "Status": "Reachable", "Members": reachable},
            {"Attribute": r["Attribute"], "Status": "Complete, opted out",
             "Members": int(r["Complete Members"]) - reachable},
            {"Attribute": r["Attribute"], "Status": "Missing",
             "Members": total - int(r["Complete Members"])},
        ]
    return pd.DataFrame(rows)


@st.cache_data
def attribute_reachability() -> pd.DataFrame:
    """Completeness and reach in one frame, per attribute.

    Completeness alone overstates who you can actually contact: a phone number the
    member has unsubscribed from is filled in but unreachable. Reachable Members
    applies the subscribe status on top of completeness. Postal address carries no
    subscribe flag, so its opt-in is 100%.
    """
    total = customer_group_profile()["total_members"]
    sub = subscribe_status().set_index("Reachable Via")
    opt_in = {
        "Phone": sub.loc["Phone", "Subscribed"] / sub.loc["Phone"].sum(),
        "Email": sub.loc["Email", "Subscribed"] / sub.loc["Email"].sum(),
        "Postal Address": 1.0,
    }
    ac = attribute_completeness().copy()
    ac["Opt-in %"] = ac["Attribute"].map(lambda a: round(opt_in[a] * 100, 1))
    ac["Complete Members"] = (total * ac["Completeness %"] / 100).round().astype(int)
    ac["Reachable Members"] = (ac["Complete Members"] * ac["Attribute"].map(opt_in)
                               ).round().astype(int)
    return ac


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
def hourly_heatmap(metric: str = "Transactions", day_type: str = "All days") -> pd.DataFrame:
    """One measure per heatmap, optionally split to weekdays or weekends.

    The spec asks for a weekday/weekend split; the toggle picks which slice of
    the same grid is shown instead of drawing two heatmaps with different scales.
    """
    rng = _rng()
    hours = list(range(9, 22))
    if day_type == "Weekday":
        days = ["Mon", "Tue", "Wed", "Thu", "Fri"]
    elif day_type == "Weekend":
        days = ["Sat", "Sun"]
    else:
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    txn = rng.integers(20, 90, (len(days), len(hours))).astype(float)
    if day_type == "All days":
        txn[5:, :] *= 1.6  # weekend rows are last two
    elif day_type == "Weekend":
        txn *= 1.6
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


def online_offline_txn() -> pd.DataFrame:
    web = 100
    app = web * BENCH["app_vs_web_txn"]
    offline = (web + app) * 3.2
    base = pd.DataFrame({"Channel": ["Offline", "Online", "Omnichannel"], "Transactions": [offline, web, app]})
    return _apply_mock_filters(base, channel_col="Channel")


def food_hf_split() -> pd.DataFrame:
    base = pd.DataFrame({"Category": ["Food (IF)", "Home Furnishing (HF)"], "Transactions": [5_400, 8_900]})
    return _apply_mock_filters(base, category_col="Category")


@st.cache_data
def discount_usage_rate() -> float:
    return 31.5


# Item codes behind the typed item filter. Picking from a list only works if you
# already know the item name; merchandising works in codes, so the box takes an
# HFB, a PA, an article code or a name. Every code here is a synthetic
# placeholder shaped like the taxonomy (HFB two digits, PA four, article
# prefixed ART-), not a real article number.
ITEM_CODES = pd.DataFrame({
    "Item": ["BILLY Bookcase", "MALM Bed Frame", "KALLAX Shelf", "POÄNG Chair",
             "LACK Table", "HEMNES Dresser", "FRAKTA Bag", "RIBBA Frame"],
    "Series": ["BILLY", "MALM", "KALLAX", "POÄNG", "LACK", "HEMNES", "FRAKTA", "RIBBA"],
    "HFB": ["11", "05", "11", "03", "07", "05", "10", "07"],
    "PA": ["1101", "0502", "1103", "0301", "0704", "0505", "1006", "0708"],
    "Article": [f"ART-{n:04d}" for n in range(101, 109)],
})

ITEM_CODE_HINT = "HFB (11), PA (1101), article (ART-0101) or name (BILLY)"


def item_search(query: str) -> list[str]:
    """Item names matching a typed code or name. A blank query returns everything,
    and comma-separated terms are unioned, so "11, 0301" reads as two codes.

    ponytail: plain case-insensitive substring matching over the code columns, no
    parser and no fuzzy library. A code that is a prefix of another code matches
    both, which is what a merchandiser typing "11" usually wants anyway.
    """
    terms = [t.strip().lower() for t in (query or "").split(",") if t.strip()]
    if not terms:
        return list(ITEM_CODES["Item"])
    hay = ITEM_CODES[["Item", "Series", "HFB", "PA", "Article"]].agg(" ".join, axis=1).str.lower()
    hit = pd.Series(False, index=ITEM_CODES.index)
    for t in terms:
        hit |= hay.str.contains(t, regex=False)
    return list(ITEM_CODES.loc[hit, "Item"])


def fbt_resolve(query: str) -> str | None:
    """Resolve a typed code or name to the one item the FBT charts focus on.

    Returns None when the box is empty or nothing matches, which is the signal to
    show the unfocused view.
    """
    if not (query or "").strip():
        return None
    for item in item_search(query):
        series = ITEM_CODES.loc[ITEM_CODES["Item"] == item, "Series"].iloc[0]
        if series in FBT_ITEMS:
            return series
    return None


@st.cache_data
def fbt_focus(item: str) -> pd.DataFrame:
    """One row of the co-occurrence matrix: how often `item` shares a basket with
    each other item. A single row of a heatmap is a bar chart, so the focused
    view hands the caller a frame shaped for one."""
    row = fbt_matrix().loc[item].drop(item)
    return (pd.DataFrame({"Item": row.index, "Co-occurrence": row.to_numpy()})
            .sort_values("Co-occurrence").reset_index(drop=True))


@st.cache_data
def fbt_combinations(n: int, focus: str = "") -> pd.DataFrame:
    """N-item combinations, optionally narrowed to the sets containing `focus`."""
    combos = fbt_ntuples(n)
    if focus:
        combos = combos[combos["Pair"].str.contains(focus, regex=False)]
    return combos.reset_index(drop=True)


# Measures the item trend can be drawn in. Units and transactions are counts;
# revenue is rupiah, so it needs a base three orders of magnitude larger for the
# axis to read sensibly.
ITEM_MEASURES = {"Units Sold": 4_200, "Revenue": 4.2e9, "Transactions": 6_800}


# Transaction path through the shop, for the Sankey. Three stages, each one a
# complete and mutually exclusive partition of the same transactions, so a
# transaction is counted exactly once end to end:
#   channel it was bought through -> what was in the basket -> how it ended.
# Basket contents and return outcome are independent of each other, which the
# stage-2/stage-3 split relies on; "Mixed" means the basket held both food and
# home furnishing lines.
TXN_SANKEY_STAGES = (
    ["Offline", "Online"],
    ["Home Furnishing", "Food", "Mixed"],
    ["Kept", "Partly returned", "Fully returned"],
)

# Round placeholder shares, in the spirit of BENCH. Each list sums to 1.
_TXN_CHANNEL_SHARE = [0.75, 0.25]
_TXN_CATEGORY_MIX = {"Offline": [0.45, 0.30, 0.25], "Online": [0.60, 0.10, 0.30]}
_TXN_OUTCOME_MIX = {
    "Home Furnishing": [0.92, 0.05, 0.03],
    "Food": [0.98, 0.015, 0.005],
    "Mixed": [0.94, 0.04, 0.02],
}


def _split(total: int, shares: list[float]) -> list[int]:
    """Integer split that always sums back to `total` — the last bucket takes the
    rounding remainder, so no Sankey node ever emits more than it received."""
    parts = [int(round(total * s)) for s in shares[:-1]]
    return parts + [total - sum(parts)]


@st.cache_data
def transaction_sankey() -> dict:
    """Channel of a member's first, second and third transaction.

    One category the whole way through: each stage asks the same question of a
    later purchase, so a path reads as "online, then online, then offline".
    Members who never make a third transaction stop at the stage they reached, so
    no stage can carry more than the one before it.
    """
    rng = np.random.default_rng(RNG_SEED + 77)
    channels = ["Online", "Offline"]
    labels = [f"Txn {n}: {c}" for n in (1, 2, 3) for c in channels]
    counts = [12_000, 18_000]                     # members by first-transaction channel
    first, src, tgt, val = list(counts), [], [], []
    for stage in (0, 1):
        nxt = [0, 0]
        for i in range(2):
            # most members repeat the channel they used before; the rest switch
            retained = int(counts[i] * rng.uniform(0.55, 0.68))
            same = int(retained * rng.uniform(0.68, 0.80))
            for j, flow in ((i, same), (1 - i, retained - same)):
                src.append(stage * 2 + i)
                tgt.append((stage + 1) * 2 + j)
                val.append(flow)
                nxt[j] += flow
        counts = nxt
    return dict(labels=labels, source=src, target=tgt, value=val,
                columns=[0, 0, 1, 1, 2, 2], first=first, total=sum(first))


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
        "Reachable Via": ["Email", "Phone"],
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
    # Regions are the same kabupaten/kota the choropleth draws and the Region
    # filter offers, so one vocabulary everywhere (asserted in demo()).
    rng = _rng()
    regions = PMA_DISTRICTS + NON_PMA_DISTRICTS
    n = len(regions)
    txn = rng.integers(1200, 9800, n)
    basket = rng.uniform(1.2, 2.4, n).round(2)
    ticket = rng.integers(350_000, 1_100_000, n)
    net_sales = (txn * ticket).astype(float)
    return pd.DataFrame({
        "Region": regions,
        "Transactions": txn,
        "Net Sales": net_sales,
        "Avg Basket Size": basket,
        "Avg Ticket Size": ticket,
    })


@st.cache_data
def delivery_perf() -> pd.DataFrame:
    return pd.DataFrame({"Metric": ["On-time Rate", "Avg Delivery Days", "Damage Rate"],
                          "Value": [92.4, 3.2, 1.1]})


# Transaction metrics available per polygon, in the order the map offers them.
AREA_TXN_METRICS = ["Transactions", "Net Sales", "Avg Basket Size", "Avg Ticket Size"]

# Member attributes that can be cut by area. Same categories as the profile
# charts on the IFAM page, so the two never disagree on what a band is called.
AREA_DEMOGRAPHICS = {
    "Age Group": REAL_AGE_GROUPS,
    "Gender": ["Female", "Male", "Other"],
    "Building Type": ["Home", "Apartment"],
    "Living Situation": ["Alone", "With Partner", "With Children", "With Other Relative"],
}


@st.cache_data
def area_txn_kpis(level: str = "District") -> dict:
    """Headline transaction figures for the areas the map is actually showing.

    Read off the same suppressed polygon table as the choropleths, so the tiles
    and the map can never quote different totals.
    """
    _, poly = admin_polygons(level)
    txn = int(poly["Transactions"].sum())
    sales = float(poly["Net Sales"].sum())
    members = int(poly["Members"].sum())
    health = ifam_member_health()
    # Active and new are national figures scaled to the members actually on the
    # map, so the tiles stay consistent with the member page.
    share = members / health["total_members"] if health["total_members"] else 0.0
    return dict(
        areas=len(poly), members=members, transactions=txn, net_sales=sales,
        avg_basket=float(poly["Avg Basket Size"].mean()),
        avg_ticket=sales / txn if txn else 0.0,
        items_sold=int(txn * float(poly["Avg Basket Size"].mean())),
        active_members=int(health["active"] * share),
        new_members=int(health["new_acquisition"] * share),
        sales_per_member=sales / members if members else 0.0,
        txn_per_member=txn / members if members else 0.0,
        stores=len(REAL_STORES),
    )


@st.cache_data
def area_metrics_table(level: str = "District") -> pd.DataFrame:
    """Every polygon on the map as a row, so each map has a readable twin.

    Only areas that cleared the k-anonymity floor appear, because the frame comes
    from admin_polygons after suppression.
    """
    _, poly = admin_polygons(level)
    cols = ["name", "Members", "Transactions", "Net Sales", "Avg Basket Size", "Avg Ticket Size"]
    return (poly[cols].rename(columns={"name": "Area"})
            .sort_values("Transactions", ascending=False).reset_index(drop=True))


@st.cache_data
def area_demographics(level: str = "District", attribute: str = "Age Group") -> pd.DataFrame:
    """Member mix per area: one row per area and category.

    Two suppression rules apply, not one. The area itself already had to clear
    MIN_CELL_MEMBERS to reach the map, and each area/attribute cell has to clear
    it again here, because an age band inside one village can resolve to a
    household even when the village as a whole does not. Suppressed cells are
    zeroed and flagged rather than dropped, so the caller can say how many went.
    """
    _, poly = admin_polygons(level)
    cats = AREA_DEMOGRAPHICS[attribute]
    rng = np.random.default_rng(RNG_SEED + zlib.crc32((level + attribute).encode()) % 10_000)
    shares = rng.dirichlet(np.linspace(2.6, 1.0, len(cats)) * 4, len(poly))
    # Round on the cumulative shares, then difference. Rounding each band on its
    # own lets a row sum to one or two more members than the area actually has.
    cum = np.round(np.cumsum(shares, axis=1) * poly["Members"].to_numpy()[:, None])
    counts = np.diff(cum, axis=1, prepend=0).astype(int)
    df = pd.DataFrame({
        "Area": np.repeat(poly["name"].to_numpy(), len(cats)),
        attribute: cats * len(poly),
        "Members": counts.reshape(-1),
    })
    df["Suppressed"] = df["Members"] < MIN_CELL_MEMBERS
    df.loc[df["Suppressed"], "Members"] = 0
    return df


@st.cache_data
def area_demographic_mix(level: str = "District", attribute: str = "Age Group",
                         top: int = 10) -> pd.DataFrame:
    """The demographic mix as a share of each area's members, largest areas first.

    ponytail: capped at `top` areas. A 100% stacked bar with 14 rows and 7 bands
    is a table pretending to be a chart; the table underneath carries the rest.
    """
    d = area_demographics(level, attribute)
    total = d.groupby("Area")["Members"].sum()
    keep = total.sort_values(ascending=False).head(top).index
    out = d[d["Area"].isin(keep)].copy()
    out["Share %"] = (out["Members"] / out["Area"].map(total) * 100).round(1)
    order = {a: i for i, a in enumerate(keep)}
    return out.sort_values("Area", key=lambda s: s.map(order)).reset_index(drop=True)


@st.cache_data
def area_demographic_share(level: str = "District", attribute: str = "Age Group",
                           category: str = "") -> pd.DataFrame:
    """Polygon table carrying one category's share of members, for the choropleth."""
    _, poly = admin_polygons(level)
    cats = AREA_DEMOGRAPHICS[attribute]
    category = category or cats[0]
    d = area_demographics(level, attribute)
    total = d.groupby("Area")["Members"].sum()
    pick = d[d[attribute] == category].set_index("Area")["Members"]
    out = poly[["id", "name", "Members", "Transactions"]].copy()
    share = out["name"].map(pick) / out["name"].map(total).replace(0, np.nan) * 100
    out["Share %"] = share.round(1).fillna(0.0)
    return out


@st.cache_data
def area_demographic_suppression(level: str = "District",
                                 attribute: str = "Age Group") -> dict:
    d = area_demographics(level, attribute)
    return dict(cells=len(d), suppressed=int(d["Suppressed"].sum()), floor=MIN_CELL_MEMBERS)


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
              redemption_rate=redeemed / issued * 100,
              unredemption_rate=(expired + cancelled) / issued * 100)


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


# Share of created coupons that reach the verify step, per type. A Continuity
# coupon verifies against the member record, a Discount Basket coupon has to
# verify the basket at the till, so the two behave differently.
COUPON_VERIFY_RATE = {"Continuity": 0.85, "Discount Basket": 0.60}


@st.cache_data
def coupon_lifecycle() -> pd.DataFrame:
    """Create → Verify → Redeem per coupon type, long form.

    Created reads off coupon_type_breakdown() and Redeemed is split out of the
    headline redeemed total in proportion to verified volume, so this table can
    never disagree with the scorecards above it.
    """
    created = dict(zip(coupon_type_breakdown()["Coupon Type"],
                       coupon_type_breakdown()["Issued"]))
    verified = {t: int(created[t] * COUPON_VERIFY_RATE[t]) for t in COUPON_TYPES}
    total_verified = sum(verified.values())
    total_redeemed = coupon_funnel()[1]["redeemed"]

    rows, spent = [], 0
    for i, t in enumerate(COUPON_TYPES):
        if i == len(COUPON_TYPES) - 1:
            redeemed = total_redeemed - spent   # last type absorbs the rounding
        else:
            redeemed = int(total_redeemed * verified[t] / total_verified)
        spent += redeemed
        for stage, value in (("Created", created[t]), ("Verified", verified[t]),
                             ("Redeemed", redeemed)):
            rows.append({"Coupon Type": t, "Stage": stage, "Coupons": value})
    return pd.DataFrame(rows)


def coupon_lifecycle_funnel(coupon_type: str) -> pd.DataFrame:
    """One coupon type's lifecycle, in the shape viz.funnel expects."""
    d = coupon_lifecycle()
    d = d[d["Coupon Type"] == coupon_type]
    return pd.DataFrame({"stage": d["Stage"].tolist(), "value": d["Coupons"].tolist()})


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
                participants=participants,
                eligible_base=48_000, reached=reached,
                completion_rate=71.9, repeat_participation=22.4,
                incremental_sales=1_840_000_000)


# ---------- 7. Campaign Interaction & Comms ----------

# App push and web push are separate delivery channels: one needs an installed
# app, the other a browser subscription. They have their own reachable bases,
# their own send volumes and their own drop-off, so nothing on this page merges
# them. Sent volume and stage rates per channel:
PUSH_CHANNELS = ["App Push", "Web Push"]
PUSH_PROFILE = {
    "App Push": dict(reach=BENCH["reach_push"], sent=60_000, conversions=1_280,
                     delivered=0.92, opened=0.31, clicked=0.24),
    "Web Push": dict(reach=0.10, sent=24_000, conversions=640,
                     delivered=0.85, opened=0.20, clicked=0.15),
}

COMMS_CHANNELS = ["Email", "WhatsApp"] + PUSH_CHANNELS


def channel_reach() -> pd.DataFrame:
    base = pd.DataFrame({"Comms Channel": COMMS_CHANNELS,
                         "Reach %": [r * 100 for r in [BENCH["reach_email"], BENCH["reach_wa"]] + [PUSH_PROFILE[c]["reach"] for c in PUSH_CHANNELS]]})
    return _apply_mock_filters(base, channel_col="Comms Channel")


def channel_conversions() -> pd.DataFrame:
    base = pd.DataFrame({"Comms Channel": COMMS_CHANNELS,
                         "Conversions": [2_611, 3_840] + [PUSH_PROFILE[c]["conversions"] for c in PUSH_CHANNELS]})
    return _apply_mock_filters(base, channel_col="Comms Channel")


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
def push_funnel(channel: str = "App Push") -> pd.DataFrame:
    p = PUSH_PROFILE[channel]
    sent = p["sent"]
    delivered = int(sent * p["delivered"])
    opened = int(delivered * p["opened"])
    clicked = int(opened * p["clicked"])
    return pd.DataFrame({
        "stage": ["Sent", "Delivered", "Opened", "Clicked"],
        "value": [sent, delivered, opened, clicked],
    })


@st.cache_data
def architect_journey() -> pd.DataFrame:
    """The triggered journey as a full comms funnel.

    A journey step fires a message, so it drops off the same way the blast
    channels do: an event triggers it, a message goes out, it is delivered,
    the member enters the journey, and some finish it.
    """
    triggered = 24_000
    sent = int(triggered * 0.95)
    delivered = int(sent * 0.90)
    entered = int(delivered * 0.40)
    completed = int(entered * 0.58)
    return pd.DataFrame({
        "stage": ["Triggered", "Sent", "Delivered", "Entered", "Completed"],
        "value": [triggered, sent, delivered, entered, completed],
    })


@st.cache_data
def architect_kpis() -> dict:
    stg = dict(zip(architect_journey()["stage"], architect_journey()["value"]))
    entered, completed = stg["Entered"], stg["Completed"]
    return dict(triggered=stg["Triggered"], sent=stg["Sent"], delivered=stg["Delivered"],
                entered=entered, completed=completed,
                delivery_rate=stg["Delivered"] / stg["Sent"] * 100,
                drop_rate=(entered - completed) / entered * 100, aov=1_380_000)


@st.cache_data
def campaign_totals() -> dict:
    """The cross-channel section summed from the per-channel frames.

    Nothing here is generated: every figure is a sum of a chart already on the
    page, so the scorecard row and the charts under it can never disagree.
    """
    reach = channel_reach()
    conv = channel_conversions()
    rev = campaign_channel_revenue()
    members = customer_group_profile()["total_members"]
    sent = sum(int(f["value"].iloc[0]) for f in
               (email_funnel(), whatsapp_funnel(),
                push_funnel("App Push"), push_funnel("Web Push")))
    conversions = int(conv["Conversions"].sum())
    # reach is a per-channel percentage of the base; the union is what matters,
    # and the best single channel is its floor
    return dict(reach=int(members * reach["Reach %"].max() / 100),
                sent=sent, conversions=conversions,
                revenue=float(rev["Attributed Revenue"].sum()),
                conversion_rate=conversions / sent * 100 if sent else 0.0)


def campaign_channel_revenue() -> pd.DataFrame:
    base = pd.DataFrame({
        "Comms Channel": ["Email", "WhatsApp", "App Push", "Web Push"],
        "Attributed Revenue": [1_240_000_000, 2_180_000_000, 640_000_000, 310_000_000],
    })
    return _apply_mock_filters(base, channel_col="Comms Channel")


# Attribution is last-touch with a 7-day lookback. The spec said "last-touch or
# multi-touch" — an "or" leaves two engineers building two different numbers.
ATTRIBUTION_MODEL = "Last-touch, 7-day lookback"


# ---------- 8. Pulse CX ----------

@st.cache_data
def happy_customer_score() -> dict:
    """Happy Customer Score and its index against the period before."""
    return dict(score=78.4, index=104.0, responses=3_120, stores=len(REAL_STORES))


@st.cache_data
def voice_of_customer() -> pd.DataFrame:
    """Terms customers used, with how often and how they leaned.

    Sentiment rides along so the cloud can colour by tone: a big word is not
    automatically good news.
    """
    rows = [
        ("delivery", 420, "negative"), ("staff", 380, "positive"),
        ("queue", 310, "negative"), ("price", 295, "positive"),
        ("assembly", 240, "negative"), ("restaurant", 230, "positive"),
        ("parking", 210, "negative"), ("showroom", 195, "positive"),
        ("stock", 180, "negative"), ("cashier", 165, "neutral"),
        ("quality", 160, "positive"), ("meatballs", 150, "positive"),
        ("returns", 140, "negative"), ("clean", 130, "positive"),
        ("app", 125, "neutral"), ("kids area", 115, "positive"),
        ("waiting", 110, "negative"), ("design", 105, "positive"),
        ("click and collect", 95, "neutral"), ("staff help", 90, "positive"),
    ]
    return pd.DataFrame(rows, columns=["Term", "Mentions", "Sentiment"])


# ---------- 9. User Behaviour Web/App (GA4) ----------

@st.cache_data
def ga4_acquisition() -> dict:
    return dict(total_users=88_000, active_users=61_600, new_users=14_200, sessions=142_000)


def ga4_sessions_by_channel() -> pd.DataFrame:
    base = pd.DataFrame({
        "GA4 Channel": ["Direct", "Organic Search", "Paid Search", "Paid Social", "Organic Social", "Referral", "Email"],
        "Sessions": [41_000, 33_500, 22_100, 18_400, 12_600, 8_900, 5_500],
    })
    return _apply_mock_filters(base)  # ponytail: GA4 channels are not the sales-channel filter's domain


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
def engagement_funnel() -> pd.DataFrame:
    """The pre-checkout half of the ecommerce funnel.

    Engagement owns browsing up to the point of intent; Begin Checkout onward
    belongs to Conversion. Sliced off ecommerce_funnel() rather than generated,
    so the two halves always meet at the same number.
    """
    e = ecommerce_funnel()
    return e[e["stage"].isin(["View Item", "Add to Cart"])].reset_index(drop=True)


@st.cache_data
def checkout_funnel() -> pd.DataFrame:
    """Checkout detail, Begin Checkout downward.

    The ecommerce funnel collapses shipping and payment into one step; this one
    splits them. Both endpoints are read off ecommerce_funnel(), so the two
    charts can never disagree about where checkout starts or ends.
    """
    e = dict(zip(ecommerce_funnel()["stage"], ecommerce_funnel()["value"]))
    begin, both, purchase = e["Begin Checkout"], e["Add Payment/Shipping"], e["Purchase"]
    # ponytail: one split point between the two collapsed steps, rather than a
    # separate generator with its own numbers to keep in sync.
    shipping = begin - int((begin - both) * 0.55)
    return pd.DataFrame({
        "stage": ["Begin Checkout", "Add Shipping Info", "Add Payment Info", "Purchase"],
        "value": [begin, shipping, both, purchase],
    })


@st.cache_data
def conversion_kpis() -> dict:
    """Everything here is derived from the two funnels and the session count, so
    the scorecards and the funnel below them always tell the same story."""
    c = dict(zip(checkout_funnel()["stage"], checkout_funnel()["value"]))
    e = dict(zip(ecommerce_funnel()["stage"], ecommerce_funnel()["value"]))
    purchases = c["Purchase"]
    return dict(
        purchases=purchases,
        conversion_rate=purchases / ga4_acquisition()["sessions"] * 100,
        checkout_completion=purchases / c["Begin Checkout"] * 100,
        cart_abandonment=(1 - purchases / e["Add to Cart"]) * 100,
    )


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
    return pd.DataFrame({"Platform": ["Web", "App"], "Transactions": [web, app]})  # ponytail: Platform stays Web/App (GA4 tech view), not the sales-channel filter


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

    # Successive transactions drop off: stage 2 cannot carry more than stage 1,
    # and no node emits more than it received.
    ts = transaction_sankey()
    t_in, t_out = {}, {}
    for a, b, v in zip(ts["source"], ts["target"], ts["value"]):
        assert v >= 0, "a transaction Sankey flow went negative"
        t_out[a] = t_out.get(a, 0) + v
        t_in[b] = t_in.get(b, 0) + v
    for node, out in t_out.items():
        received = t_in.get(node, ts["first"][node] if ts["columns"][node] == 0 else 0)
        assert out <= received,             f"transaction Sankey node {ts['labels'][node]} emits more than it received"
    stages = [sum(v for i, v in t_out.items() if ts["columns"][i] == c) for c in (0, 1)]
    assert stages[0] <= ts["total"], "more members made a second transaction than a first"
    assert stages[1] <= stages[0], "more members made a third transaction than a second"
    assert len(ts["labels"]) == 6 and ts["columns"] == [0, 0, 1, 1, 2, 2],         "the transaction Sankey is no longer three stages of the same channel question"

    e = ecommerce_funnel()
    eng, chk = engagement_funnel(), checkout_funnel()
    assert list(eng["stage"]) == ["View Item", "Add to Cart"],         "the engagement funnel must stop before checkout"
    assert chk["value"].iloc[0] == e.set_index("stage").loc["Begin Checkout", "value"],         "the checkout funnel no longer starts where the ecommerce funnel says checkout starts"
    assert eng["value"].iloc[-1] >= chk["value"].iloc[0],         "more sessions began checkout than added to cart"

    funnels = [("coupon", coupon_funnel()[0]), ("activity", activity_funnel()),
               ("email", email_funnel()), ("whatsapp", whatsapp_funnel()),
               ("architect", architect_journey()), ("ecommerce", ecommerce_funnel()),
               ("checkout", checkout_funnel())]
    funnels += [(f"push/{c}", push_funnel(c)) for c in PUSH_CHANNELS]
    funnels += [(f"coupon/{t}", coupon_lifecycle_funnel(t)) for t in COUPON_TYPES]
    for name, f in funnels:
        vals = list(f["value"])
        assert vals == sorted(vals, reverse=True), f"{name} funnel is not monotonically decreasing: {vals}"
        assert min(vals) > 0, f"{name} funnel has an empty stage: {vals}"

    cinfo = coupon_funnel()[1]
    assert abs(cinfo["redemption_rate"] + cinfo["unredemption_rate"] - 100) < 1e-9, \
        "redeemed and unredeemed coupons no longer account for every coupon issued"
    life = coupon_lifecycle()
    assert life[life["Stage"] == "Redeemed"]["Coupons"].sum() == cinfo["redeemed"], \
        "the per-type lifecycle disagrees with the headline redeemed count"
    assert (life[life["Stage"] == "Created"]["Coupons"].sum()
            == coupon_type_breakdown()["Issued"].sum() == cinfo["issued"]), \
        "created coupons no longer reconcile with coupons issued"

    # App and Web push must stay separate everywhere on the campaign page, or a
    # reader gets one number in the channel picker and another in the charts.
    for frame in (channel_reach(), channel_conversions(), campaign_channel_revenue()):
        channels = set(frame["Comms Channel"])
        assert {"App Push", "Web Push"} <= channels, f"push channels merged again: {channels}"
        assert not any("/" in c for c in channels), f"a merged channel label survived: {channels}"
    assert set(SPLIT_DIMENSIONS["Comms Channel"]) == set(COMMS_CHANNELS), \
        "the comms split dimension and the channel charts list different channels"

    ck = conversion_kpis()
    assert 0 < ck["conversion_rate"] < ck["checkout_completion"] < 100, \
        "session conversion should sit below checkout completion"
    assert 0 < ck["cart_abandonment"] < 100, "cart abandonment left the 0-100 range"
    ecf = dict(zip(ecommerce_funnel()["stage"], ecommerce_funnel()["value"]))
    chk = dict(zip(checkout_funnel()["stage"], checkout_funnel()["value"]))
    assert chk["Begin Checkout"] == ecf["Begin Checkout"] and chk["Purchase"] == ecf["Purchase"], \
        "the checkout funnel drifted away from the ecommerce funnel it continues"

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

    # market-area grouping: a name that drifts from the geojson silently drops a
    # kabupaten out of the Region filter, or filters on an area the map cannot draw
    _, adm2 = admin_polygons("District")
    assert set(PMA_AREAS) | set(NON_PMA_AREAS) == set(adm2["id"]), \
        "PMA / non-PMA lists no longer cover exactly the kabupaten/kota on the map"
    assert not set(PMA_AREAS) & set(NON_PMA_AREAS), "an area is in both market-area groups"
    assert region_options("PMA") == PMA_AREAS and len(region_options()) == len(adm2), \
        "region_options no longer returns the group it was asked for"

    ik, tk = ifam_sales_tree_kpis(), sales_tree_kpis()
    for key in ("sales_actual", "visitors", "transactions", "items_sold"):
        assert 0 < ik[key] < tk[key], f"IFAM {key} is not a slice of the total"
    assert ik["avg_basket"] > tk["avg_basket"], \
        "IFAM basket should stay above the all-member basket"

    tm = sales_tree_treemap()
    showroom = set(tm.loc[tm["Area"] == "Showroom", "Room"])
    assert showroom == set(SHOWROOM_ROOMS), "the Showroom branch lost a room"
    hf_areas = set(tm.loc[tm["Category"] == "Home Furnishing (HF)", "Area"])
    assert hf_areas == {"Market Hall", "Showroom"}, \
        "Home Furnishing must split into exactly Market Hall and Showroom"
    covered = {region_area(c) for c in REGION_CHOICES}
    assert covered == set(PMA_DISTRICTS) | set(NON_PMA_DISTRICTS), \
        "region choices no longer cover every kota/kabupaten"
    assert set(region_transactions()["Region"]) == set(PMA_DISTRICTS) | set(NON_PMA_DISTRICTS), \
        "region_transactions vocabulary diverged from the Region filter/choropleth"

    rb = recency_bands()
    hh = ifam_member_health()
    assert rb["Members"].iloc[:4].sum() == hh["active"], \
        "the sub-180-day recency bands must add up to the active base"
    assert rb["Members"].sum() == hh["active"] + hh["sleeper_band"] + hh["dormant"], \
        "recency bands and lifecycle buckets disagree on the purchasing base"
    assert len(rb) == len(_RECENCY_EDGES) - 1, "a recency band has no upper edge to interpolate to"
    assert 0 < recency_median_days() <= _RECENCY_EDGES[-1], "median recency fell outside the bands"

    for seg in CHURN_SEGMENTS:
        sc = churn_scores(seg)["Churn Score"]
        assert sc.between(0, 100).all(), f"{seg}: a churn score fell outside 0-100"
        bands = churn_score_bands(seg)
        assert bands["Members"].sum() == len(sc), \
            f"{seg}: the churn bands lost members the distribution has"
        assert (bands["Members"] >= 0).all(), f"{seg}: a churn band went negative"

    hc = happy_customer_score()
    assert 0 <= hc["score"] <= 100, "the happy customer score is not a 0-100 score"
    voc = voice_of_customer()
    assert (voc["Mentions"] > 0).all(), "a voice-of-customer term has no mentions"
    assert set(voc["Sentiment"]) <= {"positive", "neutral", "negative"}, \
        "an unknown sentiment leaked into the word cloud"

    sb, cb = spend_bands(), churn_score_bands()
    assert len(sb) == len(BENCH["spend_tiers"]) + 1, \
        "spend bands must have one more band than there are tier edges"
    assert (sb["Members"] > 0).all() and (cb["Members"] > 0).all(), \
        "a value or risk band is empty"
    assert cb["Members"].sum() <= ifam_member_health()["total_members"], \
        "more members carry a churn score than exist"

    for lvl in BOUNDARY_LEVELS:
        k = area_txn_kpis(lvl)
        _, poly = admin_polygons(lvl)
        assert k["members"] == int(poly["Members"].sum()), \
            f"{lvl}: the member tile disagrees with the area table"
        assert k["active_members"] <= k["members"], f"{lvl}: more active members than members"
        assert k["new_members"] <= k["members"], f"{lvl}: more new members than members"
        assert k["sales_per_member"] > 0 and k["txn_per_member"] > 0, \
            f"{lvl}: an intensity metric collapsed to zero"

    assert "IFAM/NON IFAM" in SPLIT_DIMENSIONS and "Segment" not in SPLIT_DIMENSIONS, \
        "the IFAM split must say what it splits by"

    stack = attribute_stack()
    per_attr = stack.groupby("Attribute")["Members"].sum().unique()
    assert len(per_attr) == 1, "attributes disagree on the size of the member base"
    assert per_attr[0] == customer_group_profile()["total_members"], \
        "the completeness bands must partition the whole member base"
    assert (stack["Members"] >= 0).all(), "a completeness band went negative"

    ar = attribute_reachability()
    assert (ar["Reachable Members"] <= ar["Complete Members"]).all(), \
        "an attribute reaches more members than have it filled in"
    assert (ar["Complete Members"] <= customer_group_profile()["total_members"]).all(), \
        "an attribute is complete for more members than exist"

    assert item_search("") == list(ITEM_CODES["Item"]), "a blank item filter must match everything"
    assert item_search("0301") == ["POÄNG Chair"], "a PA code no longer resolves to its item"
    assert set(item_search("BILLY, 0502")) == {"BILLY Bookcase", "MALM Bed Frame"}, \
        "comma-separated item terms are no longer unioned"
    assert item_search("nothing-matches-this") == [], "an unmatched item code must return nothing"
    assert fbt_resolve("1101") == "BILLY", "an HFB/PA code no longer focuses an FBT item"
    assert fbt_resolve("") is None and fbt_resolve("MALM") is None, \
        "only items present in the basket matrix can be focused"

    for n in (2, 3, 4):
        wide, narrow = fbt_combinations(n), fbt_combinations(n, "BILLY")
        assert narrow["Pair"].str.contains("BILLY").all(), \
            f"{n}-item focused combinations include sets without the focus item"
        assert len(narrow) < len(wide), f"{n}-item focus filter did not narrow anything"
    focus = fbt_focus("BILLY")
    assert "BILLY" not in set(focus["Item"]), "the focused item must not co-occur with itself"
    assert len(focus) == len(FBT_ITEMS) - 1, "the focused matrix row lost partners"
    assert (focus["Co-occurrence"] <= fbt_ntuples(2)["Co-occurrence"].max()).all(), \
        "a focused pair count exceeds the largest pair count"

    for lvl in BOUNDARY_LEVELS:
        tbl = area_metrics_table(lvl)
        assert (tbl["Members"] >= MIN_CELL_MEMBERS).all(), \
            f"{lvl}: the area table shows an area below the k-anonymity floor"
        k = area_txn_kpis(lvl)
        assert k["areas"] == len(tbl) and k["transactions"] == int(tbl["Transactions"].sum()), \
            f"{lvl}: the transaction tiles and the area table disagree"
        for attr in AREA_DEMOGRAPHICS:
            d = area_demographics(lvl, attr)
            live = d.loc[~d["Suppressed"], "Members"]
            assert live.empty or live.min() >= MIN_CELL_MEMBERS, \
                f"{lvl}/{attr}: a demographic cell below the floor survived"
            assert (d.loc[d["Suppressed"], "Members"] == 0).all(), \
                f"{lvl}/{attr}: a suppressed cell still carries a count"
            per_area = d.groupby("Area")["Members"].sum()
            _, poly = admin_polygons(lvl)
            assert (per_area <= poly.set_index("name")["Members"].reindex(per_area.index)).all(), \
                f"{lvl}/{attr}: a demographic breakdown exceeds the area's member count"
            share = area_demographic_share(lvl, attr, AREA_DEMOGRAPHICS[attr][0])
            assert share["Share %"].between(0, 100).all(), \
                f"{lvl}/{attr}: a demographic share fell outside 0-100%"
            mix = area_demographic_mix(lvl, attr)
            assert mix["Area"].nunique() <= 10, f"{lvl}/{attr}: the mix chart is over its area cap"

    for label in ("Sales (Actual)", "Unsubscribes"):
        budget, ly = kpi_deltas(label)
        assert isinstance(ly, int) and 50 < ly < 200, \
            "the LY comparison must be an index around 100, not a percentage"
        assert kpi_deltas(label) == (budget, ly), "kpi_deltas is not stable across calls"
    assert kpi_deltas("Unsubscribes")[0] is None, "a no-budget metric must omit the budget line"
    assert kpi_deltas("Sales")[0] is not None, "a budgeted metric lost its budget line"

    print("sample_data: all invariants hold")


if __name__ == "__main__":
    demo()
