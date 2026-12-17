"""Download the open data behind the Kenya health dashboard.

Sources
  * WHO Global Health Observatory (GHO) OData API: national time series for Kenya.
  * The DHS Program API: Kenya Demographic and Health Survey 2022, county estimates.
  * geoBoundaries (gbOpen, ADM1): Kenya's 47 county boundaries, public domain.

Run:  python fetch_data.py
Writes raw JSON to data/raw/ so the analysis can be re-run offline.
"""
import json
import pathlib
import requests

RAW = pathlib.Path(__file__).parent / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

# WHO GHO indicator codes -> short names used in the dashboard
GHO = {
    "MALARIA_EST_INCIDENCE": "malaria_incidence",   # per 1,000 population at risk
    "MDG_0000000020": "tb_incidence",               # per 100,000 population
    "MDG_0000000007": "under5_mortality",           # per 1,000 live births
    "WHS4_100": "dtp3_coverage",                    # % of 1-year-olds
    "MDG_0000000026": "maternal_mortality",         # per 100,000 live births
}

# DHS indicator IDs (KDHS 2022, subnational breakdown)
DHS = [
    "CH_VACC_C_BAS",   # children 12-23 months fully vaccinated (basic antigens)
    "CN_NUTS_C_HA2",   # children under 5 stunted
    "FP_CUSM_W_MOD",   # married women using a modern contraceptive method
    "RH_ANCN_W_N4P",   # 4+ antenatal care visits
    "RH_DELA_C_SKP",   # delivery assisted by a skilled provider
]

GEOBOUNDARIES = "https://www.geoboundaries.org/api/current/gbOpen/KEN/ADM1/"


def get_json(url, **params):
    r = requests.get(url, params=params, timeout=120)
    r.raise_for_status()
    return r.json()


def fetch_gho():
    for code, name in GHO.items():
        data = get_json(
            f"https://ghoapi.azureedge.net/api/{code}",
            **{"$filter": "SpatialDim eq 'KEN'"},
        )
        rows = data.get("value", [])
        (RAW / f"gho_{name}.json").write_text(json.dumps(rows, indent=1))
        print(f"GHO {code:24s} {len(rows):5d} rows")


def fetch_dhs():
    data = get_json(
        "https://api.dhsprogram.com/rest/dhs/data",
        countryIds="KE",
        surveyIds="KE2022DHS",
        indicatorIds=",".join(DHS),
        breakdown="subnational",
        f="json",
        perpage=5000,
    )
    rows = data["Data"]
    (RAW / "dhs_kdhs2022_subnational.json").write_text(json.dumps(rows, indent=1))
    print(f"DHS KDHS 2022 subnational  {len(rows):5d} rows")

    national = get_json(
        "https://api.dhsprogram.com/rest/dhs/data",
        countryIds="KE",
        surveyIds="KE2022DHS",
        indicatorIds=",".join(DHS),
        breakdown="national",
        f="json",
        perpage=500,
    )["Data"]
    (RAW / "dhs_kdhs2022_national.json").write_text(json.dumps(national, indent=1))
    print(f"DHS KDHS 2022 national     {len(national):5d} rows")


def fetch_counties():
    meta = get_json(GEOBOUNDARIES)
    r = requests.get(meta["simplifiedGeometryGeoJSON"], timeout=120)
    r.raise_for_status()
    (RAW / "kenya_counties.geojson").write_bytes(r.content)
    print(f"geoBoundaries KEN ADM1      {len(r.json()['features']):5d} counties")


if __name__ == "__main__":
    fetch_gho()
    fetch_dhs()
    fetch_counties()
