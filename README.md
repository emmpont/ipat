# IPAT / Kaya decomposition explorer

A static web page that decomposes the change in CO₂ emissions, total GHG emissions
or primary energy use into IPAT or Kaya factors, for a country, a region or the
world, using World Bank (World Development Indicators) data only. Made by Emmanuel Pont with Claude assistance.

## Options

| Option | Choices |
|---|---|
| Identity | IPAT: I = P × (GDP/P) × (I/GDP) · Kaya: F = P × (GDP/P) × (E/GDP) × (F/E) |
| Impact | CO₂ from fossil fuel combustion (default) · CO₂ all sources excl. LULUCF · total GHG excl. LULUCF · GCB territorial fossil CO₂ · GCB consumption-based fossil CO₂ (IPAT only) · primary energy use (IPAT only) |
| Fossil share | optional split of carbon intensity into fossil share × CO₂ per unit of fossil energy (Kaya, combustion CO₂ only) |
| GDP | market exchange rates (constant 2015 US$, from 1960) · PPP (constant 2021 int. $, from 1990) |
| Age structure | optional split of GDP/P into (P20–64/P) × (GDP/P20–64) |
| Level | country · region (World Bank regions, income groups, IPCC AR6 10 regions, EU-27, OECD) · world |
| Period | any start and end year where every series needed is available |
| Decomposition | LMDI-I additive · multiplicative (factor ratios; LMDI-I weights for sums of countries or regions) · Shapley/Sun · Laspeyres with residual |

Effects are shown as totals over the period, with averages per year in the results table.
By default they are computed in one step from the start to the end year; an option
adds chained yearly results (year-to-year effects added up) and a year-by-year chart.

For regions and the world, contributions are shown side by side for the group as one
block, as the sum of its countries and, for the world, as the sum of the IPCC AR6 regions.

Regions and the world are rebuilt from countries that have complete data for every
variable in every year of the chosen period (a balanced panel). The page reports the
share of the group's population and impact this covers, and lists excluded countries.

The full method, formulas and references are on the page itself, under *Methods and data*.

## Data

`data/wdi_kaya.json` is produced by `scripts/fetch_wdi.py` (Python standard library
and `openpyxl`) from the World Bank API:

| Variable | WDI code |
|---|---|
| Population | `SP.POP.TOTL` |
| Population aged 20–64 (computed: 15–64 minus 15–19) | `SP.POP.1564.TO`, `SP.POP.1519.FE/MA.5Y`, `SP.POP.TOTL.FE/MA.IN` |
| GDP, constant 2015 US$ | `NY.GDP.MKTP.KD` |
| GDP, PPP, constant 2021 international $ | `NY.GDP.MKTP.PP.KD` |
| Energy use per capita, kgoe (IEA) | `EG.USE.PCAP.KG.OE` |
| Fossil fuel energy consumption, % of total (IEA) | `EG.USE.COMM.FO.ZS` |
| CO₂ from fossil fuel combustion, Mt (EDGAR; sum of power industry, industrial combustion, transport, buildings) | `EN.GHG.CO2.PI/IC/TR/BU.MT.CE.AR5` |
| CO₂ excl. LULUCF, Mt CO₂e (EDGAR) | `EN.GHG.CO2.MT.CE.AR5` |
| Total GHG excl. LULUCF, Mt CO₂e (EDGAR) | `EN.GHG.ALL.MT.CE.AR5` |

Two more emission series come from the Global Carbon Budget national file on the ICOS
Carbon Portal (the script follows ICOS's link to the latest version; needs `openpyxl`):

| Variable | Source |
|---|---|
| Fossil CO₂, territorial, Mt CO₂ (fossil fuels and cement, excl. bunkers) | GCB, sheet *Territorial Emissions* (MtC × 3.664) |
| Fossil CO₂, consumption-based, Mt CO₂ (IPAT only) | GCB, sheet *Consumption Emissions* (MtC × 3.664) |

The workflow in `.github/workflows/update-data.yml` does two things:

- on every push to `main`, it publishes the site to GitHub Pages;
- on the 3rd of each month (and whenever you run it by hand), it reruns the script,
  commits `data/wdi_kaya.json` if the data changed, and republishes the site.

The workflow deploys the site itself because commits pushed by a workflow do not
trigger GitHub's "deploy from a branch" build.

To refresh the data locally instead:

```bash
python scripts/fetch_wdi.py
```

## Publishing on GitHub Pages

1. Create a **public** repository (GitHub Pages on a private repository needs a paid plan).
2. Upload the contents of this folder, keeping the structure, including the hidden
   `.github` folder. With git:
   ```bash
   git init -b main
   git add .
   git commit -m "IPAT / Kaya explorer"
   git remote add origin https://github.com/<you>/<repo>.git
   git push -u origin main
   ```
   If you upload through the web page instead, make sure `.github/workflows/update-data.yml`
   is included (file managers often hide folders starting with a dot).
3. *Settings → Pages → Build and deployment → Source*: choose **GitHub Actions**.
4. *Actions* tab: open **Update data and deploy** and click **Run workflow** once. When it
   finishes, the site is at `https://<you>.github.io/<repo>/`.
5. If the run fails at the commit step, go to *Settings → Actions → General → Workflow
   permissions* and choose *Read and write permissions*.

GitHub switches off scheduled workflows in a public repository after 60 days without
activity in it, and sends an email beforehand. If that happens, re-enable the workflow
from the *Actions* tab (or push any small change).

The page fetches `data/wdi_kaya.json`, so opening `index.html` directly from disk will not
work in most browsers. To try it locally:

```bash
python -m http.server 8000
# then open http://localhost:8000
```

Settings are kept in the URL query string, so a configured view can be shared with
*Copy link to these settings*.

## Licence

Code: MIT (see `LICENSE`). Data: World Bank WDI, CC BY 4.0. Cite the World Bank and the
original producers (IEA for energy, EDGAR/JRC for emissions). Global Carbon Budget data: CC BY 4.0,
cite Global Carbon Project (2026), doi:10.18160/GCP-2026.
