#!/usr/bin/env python3
"""Download the World Bank WDI series used by the IPAT / Kaya explorer
and write them to data/wdi_kaya.json.

Run from the repository root:  python scripts/fetch_wdi.py
Needs the Python standard library and openpyxl (pip install openpyxl).
"""
import json, time, urllib.request, datetime, pathlib, re, unicodedata, io

API = "https://api.worldbank.org/v2"
SERIES = {
    "pop":   "SP.POP.TOTL",            # Population, total
    "pop1564": "SP.POP.1564.TO",       # Population ages 15-64, total
    "gdp_mer": "NY.GDP.MKTP.KD",       # GDP, constant 2015 US$
    "gdp_ppp": "NY.GDP.MKTP.PP.KD",    # GDP, PPP, constant 2021 international $
    "energy_pc": "EG.USE.PCAP.KG.OE",  # Energy use, kg of oil equivalent per capita (IEA)
    "co2":   "EN.GHG.CO2.MT.CE.AR5",   # CO2 emissions excl. LULUCF, Mt CO2e (EDGAR)
    "ghg":   "EN.GHG.ALL.MT.CE.AR5",   # Total GHG emissions excl. LULUCF, Mt CO2e AR5 (EDGAR)
    "fossil_pct": "EG.USE.COMM.FO.ZS", # Fossil fuel energy consumption, % of total (IEA)
}
# Population aged 20-64 = (15-64) - (15-19), the 15-19 group being given as % of each sex
AGE = {
    "pop_fe": "SP.POP.TOTL.FE.IN",     # Population, female
    "pop_ma": "SP.POP.TOTL.MA.IN",     # Population, male
    "f1519": "SP.POP.1519.FE.5Y",      # Population ages 15-19, female (% of female population)
    "m1519": "SP.POP.1519.MA.5Y",      # Population ages 15-19, male (% of male population)
}
# CO2 from fossil fuel combustion = sum of the four EDGAR energy-combustion sectors (IPCC 1A)
COMBUSTION = {
    "co2_pi": "EN.GHG.CO2.PI.MT.CE.AR5",  # Power industry
    "co2_ic": "EN.GHG.CO2.IC.MT.CE.AR5",  # Industrial combustion
    "co2_tr": "EN.GHG.CO2.TR.MT.CE.AR5",  # Transport
    "co2_bu": "EN.GHG.CO2.BU.MT.CE.AR5",  # Buildings
}
Y0, Y1 = 1960, datetime.date.today().year

# Global Carbon Budget national fossil CO2 emissions (territorial and consumption-based), from ICOS.
# Any version of the file works as a starting point: the script follows ICOS's "latest version" link.
GCB_START = "https://meta.icos-cp.eu/objects/loCXyssaalv6DPdO6Qdj90qQ"
MTC_TO_MTCO2 = 3.664
GCB_NAMES = {   # GCB names that differ from World Bank names
    "Bahamas": "BHS", "Cape Verde": "CPV", "Congo": "COG", "Democratic Republic of the Congo": "COD",
    "Egypt": "EGY", "Faeroe Islands": "FRO", "Gambia": "GMB", "Hong Kong": "HKG", "Iran": "IRN",
    "Kyrgyzstan": "KGZ", "Laos": "LAO", "Macao": "MAC", "Micronesia (Federated States of)": "FSM",
    "Nauru": "NRU", "North Korea": "PRK", "Russia": "RUS", "Saint Kitts and Nevis": "KNA",
    "Saint Lucia": "LCA", "Saint Vincent and the Grenadines": "VCT", "Slovakia": "SVK", "Somalia": "SOM",
    "South Korea": "KOR", "State of Palestine": "PSE", "Syria": "SYR", "USA": "USA", "Venezuela": "VEN",
    "Yemen": "YEM",
}

def get(url, tries=5):
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=300) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # network hiccup: retry with back-off
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))

def norm(name):
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower())

def fetch_gcb(countries, years):
    """Return ({'gcb_terr': {...}, 'gcb_cons': {...}}, info) in Mt CO2, keyed by ISO3, aligned on years."""
    import openpyxl  # pip install openpyxl
    meta = json.loads(urllib.request.urlopen(
        urllib.request.Request(GCB_START, headers={"Accept": "application/json"}), timeout=120).read())
    latest = meta.get("latestVersion") or GCB_START
    if isinstance(latest, list):
        latest = latest[-1]
    meta = json.loads(urllib.request.urlopen(urllib.request.Request(latest, headers={"Accept": "application/json"}), timeout=120).read())
    h = meta["hash"]
    req = urllib.request.Request("https://data.icos-cp.eu/objects/" + h, headers={"Cookie": "CpLicenseAcceptedFor=" + h})
    raw = urllib.request.urlopen(req, timeout=300).read()
    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    by_norm = {norm(c["name"]): c["iso"] for c in countries}
    out = {}
    for key, sheet in (("gcb_terr", "Territorial Emissions"), ("gcb_cons", "Consumption Emissions")):
        rows = list(wb[sheet].iter_rows(values_only=True))
        hdr = next(i for i, r in enumerate(rows) if r and r[0] is None and r[1] and str(r[1]).isupper() and i + 1 < len(rows) and isinstance(rows[i + 2][0], (int, float)))
        names = rows[hdr + 1]
        cols = {}
        for j, n in enumerate(names):
            if j and n:
                iso = GCB_NAMES.get(n) or by_norm.get(norm(n))
                if iso:
                    cols[j] = iso
        vals = {c["iso"]: [None] * len(years) for c in countries}
        for r in rows[hdr + 2:]:
            if not r or not isinstance(r[0], (int, float)):
                continue
            y = int(r[0])
            if y < years[0] or y > years[-1]:
                continue
            for j, iso in cols.items():
                v = r[j] if j < len(r) else None
                if isinstance(v, (int, float)):
                    vals[iso][y - years[0]] = float(f"{v * MTC_TO_MTCO2:.6g}")
        out[key] = vals
    info = {
        "gcb_terr": {"code": "GCB " + meta["fileName"] + ", Territorial Emissions", "name": "Fossil CO2 emissions, territorial, Mt CO2 (Global Carbon Budget; fossil fuels and cement, excl. bunkers)", "lastupdated": meta.get("submission", {}).get("stop", "")[:10]},
        "gcb_cons": {"code": "GCB " + meta["fileName"] + ", Consumption Emissions", "name": "Fossil CO2 emissions, consumption-based, Mt CO2 (Global Carbon Budget)", "lastupdated": meta.get("submission", {}).get("stop", "")[:10]},
    }
    return out, info

def main():
    root = pathlib.Path(__file__).resolve().parents[1]
    meta = get(f"{API}/country?format=json&per_page=500")[1]
    countries = []
    for c in meta:
        if c["region"]["id"] == "NA":      # aggregates are not countries
            continue
        countries.append({"iso": c["id"], "iso2": c["iso2Code"], "name": c["name"],
                          "region": c["region"]["id"], "income": c["incomeLevel"]["id"]})
    countries.sort(key=lambda c: c["name"])
    isos = sorted(c["iso"] for c in countries)   # sorted, so the file only changes when the data do
    regions = {c["region"]["id"]: c["region"]["value"].strip() for c in meta if c["region"]["id"] != "NA"}
    incomes = {c["incomeLevel"]["id"]: c["incomeLevel"]["value"].strip() for c in meta if c["region"]["id"] != "NA"}

    years = list(range(Y0, Y1 + 1))
    out_series, info = {}, {}
    for key, code in {**SERIES, **COMBUSTION, **AGE}.items():
        d = get(f"{API}/country/all/indicator/{code}?format=json&source=2&per_page=30000&date={Y0}:{Y1}")
        head, rows = d[0], d[1] or []
        vals = {iso: [None] * len(years) for iso in isos}
        name = None
        for r in rows:
            iso = r["countryiso3code"]
            if iso not in isos or r["value"] is None:
                continue
            y = int(r["date"])
            if Y0 <= y <= Y1:
                v = float(r["value"])
                vals[iso][y - Y0] = float(f"{v:.6g}")
            name = r["indicator"]["value"]
        out_series[key] = vals
        info[key] = {"code": code, "name": name, "lastupdated": head.get("lastupdated")}
        print(key, code, head.get("lastupdated"), sum(v is not None for a in vals.values() for v in a))

    # combine the combustion sectors; a year counts only if all four are reported
    parts = [out_series.pop(k) for k in COMBUSTION]
    comb = {}
    for iso in isos:
        comb[iso] = [None if any(p[iso][i] is None for p in parts) else float(f"{sum(p[iso][i] for p in parts):.6g}") for i in range(len(years))]
    out_series["co2comb"] = comb
    info["co2comb"] = {"code": " + ".join(COMBUSTION.values()),
                       "name": "CO2 emissions from fossil fuel combustion, Mt CO2 (EDGAR: power industry + industrial combustion + transport + buildings)",
                       "lastupdated": max(info.pop(k)["lastupdated"] or "" for k in COMBUSTION)}

    # population aged 20-64
    a = {k: out_series.pop(k) for k in AGE}
    w = out_series["pop1564"]
    p2064 = {}
    for iso in isos:
        p2064[iso] = [None if any(x[iso][i] is None for x in a.values()) or w[iso][i] is None else
                      float(f"{w[iso][i] - (a['f1519'][iso][i] * a['pop_fe'][iso][i] + a['m1519'][iso][i] * a['pop_ma'][iso][i]) / 100:.6g}")
                      for i in range(len(years))]
    out_series["pop2064"] = p2064
    info["pop2064"] = {"code": "SP.POP.1564.TO - SP.POP.1519.FE.5Y × SP.POP.TOTL.FE.IN - SP.POP.1519.MA.5Y × SP.POP.TOTL.MA.IN",
                       "name": "Population ages 20-64, total (computed from WDI age and sex series)",
                       "lastupdated": max(info.pop(k)["lastupdated"] or "" for k in AGE)}

    # Global Carbon Budget (territorial and consumption-based fossil CO2)
    gcb, ginfo = fetch_gcb(countries, years)
    out_series.update(gcb); info.update(ginfo)
    for k in gcb:
        print(k, info[k]["code"], sum(v is not None for a in gcb[k].values() for v in a))

    # trim trailing years that no series covers
    last = max(i for i in range(len(years)) for s in out_series.values() for a in s.values() if a[i] is not None)
    years = years[: last + 1]
    for s in out_series.values():
        for iso in s:
            s[iso] = s[iso][: last + 1]

    data = {
        "source": "World Bank, World Development Indicators (api.worldbank.org, source=2)",
        "retrieved": datetime.date.today().isoformat(),
        "years": years,
        "series_info": info,
        "regions": regions,
        "incomes": incomes,
        "countries": countries,
        "series": out_series,
    }
    path = root / "data" / "wdi_kaya.json"
    path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print("wrote", path, path.stat().st_size // 1024, "KB")

if __name__ == "__main__":
    main()
