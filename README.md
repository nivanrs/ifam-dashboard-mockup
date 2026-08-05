# IFAM Marketing Dashboard — Mockup

A clickable Streamlit mockup of a loyalty and marketing dashboard, built to
validate layout, chart choices, and metric coverage before a real build.

**All data is synthetic.** `sample_data.py` generates every number. Nothing here
connects to a live source, and the ratios are round placeholders chosen to make
the charts behave, not measurements.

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

- `app.py` — page layout, filter bar, eight pages via `st.navigation`.
- `export_html.py` — the same eight pages as one self-contained `dashboard.html`.
- `sample_data.py` — cached synthetic data generators, plus `demo()` self-check.
- `viz.py` — shared Plotly styling (palette, chart helpers).
- `data/*.geojson` — administrative boundaries (191 KB).
- `.streamlit/config.toml` — neutral BI theme (fixed light).

`app.py` and `export_html.py` duplicate the layout — Streamlit widgets and
static HTML differ too much to share one renderer. Only `sample_data.py` and
`viz.py` are shared. **Change both layout files, then re-run the export.**

## Pages

Sales Tree · IFAM Members · Commerce Performance · MAPS · Coupon ·
User Involvement · Campaign & Comms · Web/App Behaviour

Every page carries an over-time block: a stacked volume chart beside a 100%
composition chart, both off one series so they cannot disagree. The split
dimension is selectable per page (category, channel, segment, store, region,
and so on).

Every scorecard shows a comparison to budget and to last year. Metrics nobody
budgets for (spam reports, uninstalls, bounces) show "no budget set" instead.

## Map boundaries

The MAPS page renders choropleths on real administrative boundaries at three
levels. Only the metric values painted on the polygons are synthetic.

| Level | Polygons | Coverage | Source |
|---|---|---|---|
| District (Kabupaten/Kota) | 14 | Jabodetabek | geoBoundaries gbOpen IDN-ADM2 |
| Sub-district (Kecamatan) | 10 | Sample around one store | OpenStreetMap |
| Village (Kelurahan) | 8 | Sample around one store | OpenStreetMap |

The two finer levels are a sample, not national coverage. geoBoundaries
publishes Indonesia only to ADM2, so kecamatan and kelurahan were pulled by name
from OSM via Nominatim and simplified to roughly 20 m tolerance.

> **Attribution — required, must travel with any export or screenshot:**
> District boundaries: geoBoundaries gbOpen IDN-ADM2 (Badan Pusat Statistik /
> World Food Programme / OCHA ROAP), **CC BY 3.0 IGO**.
> Kecamatan and kelurahan boundaries: **© OpenStreetMap contributors, ODbL 1.0**.

A store pin is drawn above the fill on every map. Add more via `STORE_PINS` in
`sample_data.py`.

Maps aggregate by design: any polygon holding fewer than 20 members is dropped
before rendering, and individual locations are never plotted.
