# IFAM Marketing Dashboard — Mockup

A clickable Streamlit mockup of the 8-section dashboard spec in
`Marketing Dashboard Rquirement (version 4 Aug).docx`. Runs on synthetic
data (see `sample_data.py`) scaled to real benchmark ratios from the spec —
not connected to any live source. Built to validate layout, chart choices,
and metric coverage before the real build (Power BI on BigQuery, or Marimo).

## Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

Opens at `http://localhost:8501`.

```bash
python sample_data.py    # self-check on the metric definitions
python export_html.py    # rebuild the static dashboard.html
```

## Files

- `app.py` — page layout, filter bar, 8 tabs (one per spec section).
- `export_html.py` — the same 8 tabs as one self-contained `dashboard.html`.
- `sample_data.py` — cached synthetic data generators, plus `demo()` self-check.
- `viz.py` — shared Plotly styling (palette, chart helpers).
- `.streamlit/config.toml` — neutral BI theme (fixed light).

`app.py` and `export_html.py` duplicate the layout — Streamlit widgets and
static HTML differ too much to share one renderer. Only `sample_data.py` and
`viz.py` are shared. **Change both layout files, then re-run the export.**

## What the mockup asserts about the spec

Several metric definitions in the spec do not survive contact with an
implementation. Where the mockup and the docx disagree, the mockup is the
corrected version and says so on screen:

- **Lifecycle buckets are disjoint.** Sleeper is 6–12 months, Dormant is 12
  months+. The spec's "no purchase in 6 months" / "no purchase in 12 months"
  makes every dormant member also a sleeper.
- **New vs returning is keyed on purchase history**, not same-day
  registration. Same-day activation is shown separately as its own metric.
- **Participation Rate uses reached** as the denominator; the spec offered
  "eligible or reached" and the two give very different numbers.
- **Attribution is last-touch with a 7-day lookback**; the spec's "last-touch
  or multi-touch" is not a choice an engineer can implement.
- **Maps render aggregated density with a 20-member floor.** Individual member
  points are never plotted.
- **Cost metrics exist** for coupons, activities and campaigns. Without them
  the spec's "justify ROI" use cases have no denominator.

Sections with no live data source (Activity, Campaign & Comms, Web/App) carry
a banner saying so, and the Campaign tab records the known Insider
label-vs-value mismatches from week 32.
