# Kenya Health Data Dashboard

Where Kenya's health indicators are heading nationally, and which counties are furthest behind on
maternal and child health. A small, reproducible Python pipeline over open data, published as a
static dashboard.

**Live dashboard:** https://salvatorewanjohi-a11y.github.io/kenya-health-dashboard/

## What it shows

* **National trends, 2000 onwards** (WHO Global Health Observatory): malaria incidence, TB incidence,
  under-5 mortality, maternal mortality ratio and DTP3 immunisation coverage. For each, the average
  annual percentage change over the last ten years, estimated by least squares on the log scale,
  with a 95% confidence interval, and a plain reading of whether it is improving.
* **County picture** (Kenya Demographic and Health Survey 2022, all 47 counties): full vaccination,
  4+ antenatal visits, skilled birth attendance, modern contraceptive use and stunting, as a map,
  a ranking against the national figure, and a full table.
* **How indicators move together:** Pearson correlations across counties, and the counties that
  fall behind the national figure on three or more of the five indicators.

## Run it

Python 3.10 or later and `requests`; the analysis itself uses only the standard library.

```bash
pip install requests
python fetch_data.py   # downloads WHO, DHS and county boundary data to data/raw/
python analysis.py     # cleans, matches counties, estimates trends -> data/processed/
python build.py        # writes the dashboard to docs/index.html
```

## Files

| File | Purpose |
|---|---|
| `fetch_data.py` | Downloads the raw data from the three public APIs |
| `analysis.py` | Cleaning, county name matching, trend estimation, correlations, gap rule |
| `build.py` | Embeds the results in `template.html` and writes `docs/index.html` |
| `template.html` | Page layout and Plotly.js charts |
| `data/` | Raw downloads and the processed JSON, kept for reproducibility |

## Sources

* WHO Global Health Observatory OData API, https://www.who.int/data/gho
* The DHS Program API, Kenya DHS 2022, https://api.dhsprogram.com
* geoBoundaries, Kenya ADM1 (counties), public domain, https://www.geoboundaries.org

## Limitations

Survey estimates carry sampling error that the dashboard does not display, so small differences between
counties should not be over read. National WHO figures are modelled estimates and are revised over time.
The gap rule (behind the national figure on three of five indicators) is a simple screen, not a formal
index.

## Author

Simon Wanjohi, MBChB (University of Nairobi, 2026).
