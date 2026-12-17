"""Turn the raw downloads into the tidy tables the dashboard shows.

Uses only the Python standard library, so it runs anywhere Python 3.10+ is installed.

  * National trends (WHO GHO): annual percentage change over the last ten years,
    estimated by least squares on the log of each indicator, with a 95% confidence interval.
  * County picture (KDHS 2022): one value per county and indicator, the gap to the
    national figure, the correlation between indicators across the 47 counties, and
    counties that fall below the national figure on most maternal and child health indicators.

Run:  python analysis.py   (after fetch_data.py)
Writes data/processed/dashboard_data.json
"""
import json
import math
import pathlib
import re
import statistics

HERE = pathlib.Path(__file__).parent
RAW = HERE / "data" / "raw"
OUT = HERE / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- national trends
TRENDS = {
    "malaria_incidence": dict(label="Malaria incidence", unit="per 1,000 at risk", good="down"),
    "tb_incidence": dict(label="TB incidence", unit="per 100,000", good="down"),
    "under5_mortality": dict(label="Under-5 mortality", unit="per 1,000 live births", good="down"),
    "maternal_mortality": dict(label="Maternal mortality ratio", unit="per 100,000 live births", good="down"),
    "dtp3_coverage": dict(label="DTP3 immunisation coverage", unit="% of 1-year-olds", good="up"),
}

# two-sided 97.5% t quantiles for small samples (df -> t)
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
        8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179}


def load_series(name):
    rows = json.loads((RAW / f"gho_{name}.json").read_text())
    series = {}
    for r in rows:
        if r.get("NumericValue") is None:
            continue
        # keep the headline series: both sexes, and all wealth quintiles where the
        # indicator is also broken down that way (under-5 mortality is)
        if r.get("Dim1") not in (None, "SEX_BTSX"):
            continue
        if r.get("Dim3") not in (None, "WEALTHQUINTILE_TOTL"):
            continue
        series[int(r["TimeDim"])] = float(r["NumericValue"])
    return dict(sorted(series.items()))


def annual_change(series, window=10):
    """Average annual % change from a log-linear least squares fit, with 95% CI."""
    years = sorted(series)[-window:]
    x = years
    y = [math.log(series[t]) for t in years if series[t] > 0]
    if len(y) != len(x) or len(x) < 4:
        return None
    slope, intercept = statistics.linear_regression(x, y)
    resid = [yi - (intercept + slope * xi) for xi, yi in zip(x, y)]
    n = len(x)
    s2 = sum(e * e for e in resid) / (n - 2)
    sxx = sum((xi - statistics.fmean(x)) ** 2 for xi in x)
    se = math.sqrt(s2 / sxx)
    t = T975.get(n - 2, 1.96)
    pct = lambda b: (math.exp(b) - 1) * 100
    return dict(pct=pct(slope), lo=pct(slope - t * se), hi=pct(slope + t * se),
                start=years[0], end=years[-1])


def build_trends():
    out = {}
    for name, meta in TRENDS.items():
        s = load_series(name)
        latest_year = max(s)
        out[name] = dict(
            **meta,
            years=list(s.keys()),
            values=[round(v, 2) for v in s.values()],
            latest_year=latest_year,
            latest=round(s[latest_year], 1),
            change=annual_change(s),
        )
    return out


# ---------------------------------------------------------------- county picture
COUNTY_IND = {
    "CH_VACC_C_BAS": dict(key="fully_vaccinated", label="Children fully vaccinated (12 to 23 months)", good="up"),
    "RH_ANCN_W_N4P": dict(key="anc4", label="Women with 4+ antenatal visits", good="up"),
    "RH_DELA_C_SKP": dict(key="skilled_birth", label="Births assisted by a skilled provider", good="up"),
    "FP_CUSM_W_MOD": dict(key="modern_fp", label="Married women using modern contraception", good="up"),
    "CN_NUTS_C_HA2": dict(key="stunting", label="Children under 5 stunted", good="down"),
}

# DHS spelling -> geoBoundaries spelling, after normalising
ALIASES = {"tharakanithi": "tharaka"}


def norm(name):
    n = re.sub(r"[^a-z]", "", name.lower())
    return ALIASES.get(n, n)


def pick(rows):
    """One value per indicator and county. ANC and delivery come in two recall
    periods; keep the two years before the survey, the most recent window."""
    chosen = {}
    rank = {"": 0, "Two years preceding the survey": 1, "Three years preceding the survey": 2}
    for r in rows:
        key = (r["IndicatorId"], r["CharacteristicLabel"].lstrip(".").strip())
        if key not in chosen or rank[r["ByVariableLabel"]] < rank[chosen[key]["ByVariableLabel"]]:
            chosen[key] = r
    return chosen


def pearson(a, b):
    return statistics.correlation(a, b)


def build_counties():
    geo = json.loads((RAW / "kenya_counties.geojson").read_text())
    geo_names = {norm(f["properties"]["shapeName"]): f["properties"]["shapeName"] for f in geo["features"]}

    sub = json.loads((RAW / "dhs_kdhs2022_subnational.json").read_text())
    nat = json.loads((RAW / "dhs_kdhs2022_national.json").read_text())
    sub_pick = pick(sub)
    nat_pick = pick(nat)

    counties = {}
    for (ind, label), r in sub_pick.items():
        if ind not in COUNTY_IND:
            continue
        g = geo_names.get(norm(label))
        if g is None:          # a former province such as "Coast", not a county
            continue
        counties.setdefault(g, {})[COUNTY_IND[ind]["key"]] = r["Value"]

    missing = sorted(set(geo_names.values()) - set(counties))
    if missing:
        raise SystemExit(f"No KDHS data matched for: {missing}")

    national = {COUNTY_IND[i]["key"]: r["Value"] for (i, _), r in nat_pick.items() if i in COUNTY_IND}

    indicators = []
    for ind, meta in COUNTY_IND.items():
        k = meta["key"]
        vals = {c: v[k] for c, v in counties.items()}
        ordered = sorted(vals.items(), key=lambda kv: kv[1], reverse=(meta["good"] == "up"))
        indicators.append(dict(
            **meta, dhs_id=ind, national=national[k],
            best=ordered[0], worst=ordered[-1],
            spread=round(max(vals.values()) - min(vals.values()), 1),
        ))

    # correlation between indicators across counties
    keys = [m["key"] for m in COUNTY_IND.values()]
    names = sorted(counties)
    corr = [[round(pearson([counties[c][a] for c in names], [counties[c][b] for c in names]), 2)
             for b in keys] for a in keys]

    # counties behind the national figure on 3 or more of the 5 indicators
    priority = []
    for c in names:
        behind = []
        for ind, meta in COUNTY_IND.items():
            k, v, n = meta["key"], counties[c][meta["key"]], national[meta["key"]]
            if (meta["good"] == "up" and v < n) or (meta["good"] == "down" and v > n):
                behind.append(k)
        if len(behind) >= 3:
            priority.append(dict(county=c, behind=behind, count=len(behind)))
    priority.sort(key=lambda p: (-p["count"], p["county"]))

    return dict(values=counties, indicators=indicators, national=national,
                corr=dict(keys=keys, matrix=corr), priority=priority)


if __name__ == "__main__":
    data = dict(trends=build_trends(), counties=build_counties())
    (OUT / "dashboard_data.json").write_text(json.dumps(data, indent=1))
    t = data["trends"]
    for k, v in t.items():
        c = v["change"]
        print(f"{v['label']:30s} {v['latest']:>8} ({v['latest_year']})  "
              f"{c['pct']:+.1f}%/yr [{c['lo']:+.1f}, {c['hi']:+.1f}] {c['start']}-{c['end']}")
    print("Priority counties:", [p["county"] for p in data["counties"]["priority"]])
