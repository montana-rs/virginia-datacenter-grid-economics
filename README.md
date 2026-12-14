# Are Data Centers Actually Driving Up Virginia Residential Electric Bills?

An empirical, zero-API-key, reproducible analytics study separating **historical inflation-adjusted retail rates (2015-2026)**, **natural gas fuel shocks**, **within-Virginia utility divergence**, and **forward PJM wholesale capacity shocks (through 2027/28)**.

> **Bottom line:** Neither simplistic talking point survives the federal data. Through **2025**, Virginia's historic non-residential load surge did **not** raise inflation-adjusted residential rates relative to neighboring states. Inside Virginia, the two utilities absorbing data centers saw real residential rates fall (**NOVEC `-20.1%`**) or stay flat (**Dominion `+0.1%`**) while contracting **Appalachian Power surged `+24.2%`**. However, once regional load growth and plant retirements exhausted PJM grid headroom in **mid-2025**, **every PJM state jumped in 2025-2026**, with deregulated neighbors **Maryland (`+25.1%`)** and **Pennsylvania (`+18.5%`)** absorbing sharper residential hits than Virginia (**`+8.9%`** YTD), while non-PJM neighbor **North Carolina** barely moved (**`+1.6%`**).

![Virginia non-residential load surge vs real residential electricity prices](charts/fig1_va_load_vs_real_rates.png)

---

## Headline Findings

1. **The physical load shock is massive even after removing reclassification artifacts:**
   - Combining **Commercial + Industrial (Non-Residential)** electricity sales avoids a major 2022/2024 utility reclassification artifact (detailed below). On true physical Non-Residential MWh, Virginia grew **+39.9%** through finalized 2025 (`71.58 -> 100.12 TWh`, index `139.9` vs. `2019 = 100`) and **+45.1%** through 2026 YTD (`145.1` index; `143.0` on a 12-month trailing average), pushing non-residential share from **60.7% to 68.0%**.
   - Over the identical window, the pre-registered 4-state Mid-Atlantic peer group (`MD`, `PA`, `NC`, `WV`) stayed essentially flat (`100.2` in 2026 YTD; `98.8` on a 12-month trailing average). Emerging data-center peer **Ohio (`OH`)** rose **+21.5%** (`121.5` in 2026 YTD; `119.3` 12-month avg).
   - *(Note: Raw Commercial-only figures show `+67.6%` for Virginia and `+42.6%` for Ohio because large industrial/data-center accounts were reclassified into Commercial after 2021; Non-Residential totals isolate physical grid growth.)*
2. **Pre-registered Difference-in-Differences shows zero overall VA-vs-Peer real residential divergence across 2015-2026:**
   - Deflating all retail rates and natural gas controls to **constant 2024 dollars** (`CPIAUCSL`) and controlling for monthly seasonality plus contemporaneous and lagged real **Henry Hub natural gas (`MHHNGSP`, `t, t-1, t-3`)** with **Newey-West HAC standard errors (`maxlags=12`)**, Virginia's post-2019 residential spread vs. peers (`VA - 4-Peer Mean`) shifted by **`+0.001 ¢/kWh`** (`SE = 0.242`, `p = 0.9966`, `n = 140`).
   - Restricting strictly to finalized EIA-861M months (`2015-2025`, excluding 2026 preliminary data) yields **`+0.033 ¢/kWh`** (`p = 0.8965`). Interpolating the single missing October 2025 official BLS CPI month changes the estimate by less than `0.005 ¢/kWh` (`-0.003 ¢/kWh`, `p = 0.9891`).
3. **Within-Virginia Natural Experiment (2015-2025 finalized EIA-861) refutes "local data centers automatically spike past bills":**
   - **NOVEC** (Northern Virginia data-center epicenter): true Non-Residential load grew **3.43x** (`+243%`, `3.59 -> 12.33 TWh`, reaching **84.2%** of delivered MWh), while bundled real residential rates **fell `-20.1%`** (`15.37 -> 12.28 ¢/kWh`, constant 2024 dollars).
   - **Dominion Energy VA (`VEPCO`)**: Non-Residential load grew **1.36x** (`+36%`, `51.69 -> 70.12 TWh`, **69.8%** share), while bundled real residential rates stayed **flat `+0.1%`** (`14.79 -> 14.81 ¢/kWh`).
   - **Appalachian Power (`APCo`, Southwest/Western VA)**: Non-Residential load **contracted `-8%`** (`0.92x`, `9.09 -> 8.39 TWh`, **58.0%** share), yet bundled real residential rates **surged `+24.2%`** (`13.46 -> 16.72 ¢/kWh`).
   - *Economic interpretation:* While surplus distribution and generation headroom existed, spreading fixed utility infrastructure across high-load-factor non-residential MWh acted as **fixed-cost dilution** locally.
4. **The mid-2025 inflection: regional PJM capacity scarcity hits bills on a lag *(Exploratory)*:**
   - Splitting the post-2019 window at **June 1, 2025** (start of the `2025/2026` PJM delivery year, where Dominion exited its FRR opt-out and cleared as a constrained LDA at **`$444.26/MW-day`** vs. `$269.92` RTO) reveals a sharp regime change in standalone real residential prices:
     - **Virginia standalone (`2020-01..2025-05` vs. `2015-2019`):** `-0.414 ¢/kWh` (`p = 0.0005`).
     - **Virginia standalone (`2025-06..2026-09` vs. `2015-2019`):** **`+0.838 ¢/kWh`** (`p < 0.0001`), a **`+1.25 ¢/kWh` jump** taking VA's 2026 YTD average to **`16.17 ¢/kWh`** (`+8.9%` vs. 2019).
   - Crucially, **disaggregating PJM vs. Non-PJM neighbors exposes the mechanism:** after June 2025, Virginia rose **`-0.853 ¢/kWh` LESS (`p = 0.0007`)** than PJM peers (`MD` jumped `+25.1%`, `PA` `+18.5%`, where deregulated retail-choice markets pass wholesale capacity spikes directly into supply bills), while surging **`+1.116 ¢/kWh` MORE (`p < 0.0001`)** than vertically-integrated **non-PJM neighbor North Carolina (`+1.6%` real since 2019)**.
   - With PJM's FERC-approved price cap collar binding RTO-wide through **May 2028** (`$329.17/MW-day` in `2026/27`, `$333.44/MW-day` in `2027/28`), forward wholesale capacity pressure is now regional across the entire PJM footprint.

---

## Visual Evidence

### Within-Virginia Utility Natural Experiment (Finalized Annual EIA-861, 2015-2025)
![Within-Virginia utility natural experiment comparing NOVEC, Dominion, Appalachian Power, and Rappahannock EC](charts/fig2_dominion_vs_apco_utility_panel.png)

### Forward Wholesale Capacity Shock & Institutional Context (PJM BRA, 2015/16-2027/28)
![PJM Base Residual Auction historical clearing prices with FRR opt-out and FERC price cap annotations](charts/fig3_pjm_bra_capacity_shock.png)

---

## Quantitative Results Tables

### 1. Pre-Registered & Exploratory HAC Regression Models (`maxlags = 12`, Constant 2024 ¢/kWh)

All models control for monthly fixed effects (`C(month)`) and CPI-deflated real Henry Hub natural gas (`t`, `t-1`, `t-3`).

| Model ID | Classification | Dependent Variable | Term | Coef (¢/kWh) | HAC SE | p-value | 95% CI | n |
|---|---|---|---|---:|---:|---:|---|---:|
| `M1_primary_did_full` | **Pre-registered** | `VA - Peer_Mean` | `post_2019` | **+0.001** | 0.242 | 0.9966 | `[-0.47, +0.48]` | 140 |
| `M2_primary_did_final_only` | **Pre-registered** | `VA - Peer_Mean` | `post_2019` | **+0.033** | 0.253 | 0.8965 | `[-0.46, +0.53]` | 131 |
| `M3_oct2025_cpi_interp` | **Pre-registered** | `VA - Peer_Mean` (interp.) | `post_2019` | **-0.003** | 0.241 | 0.9891 | `[-0.48, +0.47]` | 141 |
| `M4_placebo_pretrend_2018` | **Pre-registered** | `VA - Peer_Mean` (pre-2020) | `placebo_2018` | **+0.830** | 0.105 | `<0.0001` | `[+0.62, +1.04]` | 60 |
| `E1_regime_spread` | Exploratory | `VA - Peer_Mean` | `2020-01..2025-05` | +0.085 | 0.255 | 0.7401 | `[-0.42, +0.58]` | 140 |
| `E1_regime_spread` | Exploratory | `VA - Peer_Mean` | `2025-06..2026-09` | **-0.360** | 0.209 | 0.0852 | `[-0.77, +0.05]` | 140 |
| `E2_regime_va_level` | Exploratory | `VA Real Res.` | `2020-01..2025-05` | **-0.414** | 0.118 | 0.0005 | `[-0.65, -0.18]` | 140 |
| `E2_regime_va_level` | Exploratory | `VA Real Res.` | `2025-06..2026-09` | **+0.838** | 0.198 | `<0.0001` | `[+0.45, +1.23]` | 140 |
| `E3_regime_peer_level` | Exploratory | `Peer Mean Real Res.` | `2020-01..2025-05` | -0.499 | 0.308 | 0.1055 | `[-1.10, +0.11]` | 140 |
| `E3_regime_peer_level` | Exploratory | `Peer Mean Real Res.` | `2025-06..2026-09` | **+1.199** | 0.255 | `<0.0001` | `[+0.70, +1.70]` | 140 |

### 2. Peer Subset Sensitivity (`VA minus Peer Subset`, Constant 2024 ¢/kWh)

| Control Subset | Post-2019 Coef (p) | `2020-01..2025-05` Coef (p) | `2025-06..2026-09` Coef (p) |
|---|---:|---:|---:|
| Base 4 Peers (`MD, PA, NC, WV`) | +0.001 (0.997) | +0.085 (0.740) | -0.360 (0.085) |
| Drop MD (`PA, NC, WV`) | -0.067 (0.690) | -0.093 (0.607) | +0.048 (0.775) |
| Drop PA (`MD, NC, WV`) | +0.063 (0.788) | +0.098 (0.693) | -0.089 (0.690) |
| **Drop NC: PJM-Only Peers (`MD, PA, WV`)** | -0.173 (0.587) | -0.016 (0.960) | **-0.853 (0.0007)** |
| Drop WV (`MD, PA, NC`) | +0.181 (0.535) | +0.350 (0.229) | -0.548 (0.015) |
| Add OH (`MD, PA, NC, WV, OH`) | +0.030 (0.899) | +0.127 (0.607) | -0.389 (0.053) |
| **Non-PJM Neighbor Only (`NC / SERC`, Exploratory)** | **+0.524 (0.005)** | +0.387 (0.032) | **+1.116 (<0.0001)** |

### 3. Individual State Trajectories (EIA-861M, Constant 2024 ¢/kWh)

| State | Market / Grid | Non-Res Share '19 -> '26 | Non-Res Idx '25 / '26 (`'19=100`) | Com-Only Idx '26 | Real Res. '19 | Real Res. '25 | Real Res. '26 YTD | % Chg '19->'25 | % Chg '19->'26 YTD |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **VA** | PJM (Regulated) | 60.7% -> **68.0%** | **139.9 / 145.1** | 167.6 | 14.85¢ | 14.91¢ | 16.17¢ | +0.4% | **+8.9%** |
| **MD** | PJM (Retail Choice) | 54.1% -> 52.0% | 95.7 / 97.6 | 97.9 | 16.19¢ | 18.95¢ | 20.26¢ | +17.0% | **+25.1%** |
| **PA** | PJM (Retail Choice) | 62.5% -> 60.7% | 95.8 / 97.1 | 102.3 | 17.01¢ | 18.78¢ | 20.15¢ | +10.4% | **+18.5%** |
| **OH** | PJM (Retail Choice / DC) | 65.1% -> 68.1% | 112.1 / 121.5 | 142.6 | 15.21¢ | 16.42¢ | 17.86¢ | +8.0% | **+17.4%** |
| **WV** | PJM (Regulated) | 66.8% -> 67.6% | 101.9 / 103.1 | 110.9 | 14.00¢ | 15.10¢ | 14.93¢ | +7.8% | +6.6% |
| **NC** | SERC (Non-PJM Reg.) | 56.3% -> 53.7% | 98.9 / 103.2 | 107.8 | 14.05¢ | 13.70¢ | 14.27¢ | -2.5% | **+1.6%** |

### 4. Within-Virginia Utility Natural Experiment (Finalized EIA-861, 2015-2025)

| Utility (EIA ID) | Non-Res TWh '19 -> '25 | Growth | Non-Res Share '19 -> '25 | Real Res. '19 | Real Res. '25 | % Chg '19->'25 | Nominal '25 |
|---|---:|---:|---:|---:|---:|---:|---:|
| **NOVEC** (`13640`) | 3.59 -> 12.33 | **3.43x** | 61.4% -> **84.2%** | 15.37¢ | **12.28¢** | **-20.1%** | 12.60¢ |
| **Dominion Energy VA** (`19876`) | 51.69 -> 70.12 | **1.36x** | 63.3% -> **69.8%** | 14.79¢ | **14.81¢** | **+0.1%** | 15.20¢ |
| **Rappahannock EC** (`40228`) | 1.63 -> 1.75 | 1.07x | 41.4% -> 41.3% | 16.19¢ | 15.10¢ | -6.8% | 15.49¢ |
| **Appalachian Power** (`733`) | 9.09 -> 8.39 | **0.92x** | 59.5% -> 58.0% | 13.46¢ | **16.72¢** | **+24.2%** | 17.16¢ |

---

## Self-Critique, Falsification Checks & What This Data Cannot Prove

An honest analysis states where its own identification strategy breaks down:

1. **Pre-registered parallel-trends placebo check FAILS (`M4_placebo_pretrend_2018`: `+0.830 ¢/kWh`, `p < 0.0001`):**
   - Between 2015 and 2019 (prior to the post-2019 hyperscale load surge), Virginia's residential discount vs. peers narrowed from `-1.70¢` (2016) to `-0.46¢` (2019), driven largely by declining real residential prices in MD/PA following post-2016 shale gas oversupply.
   - **Consequence:** Because pre-trends were not flat, the state-level DiD (`M1`) should be interpreted as a **descriptive benchmark adjusted for fuel and seasonality**, not a clean causal treatment effect. Pairing state totals with the within-Virginia utility panel and the PJM vs. Non-PJM institutional split is essential.
2. **Retail average revenue/kWh blends multiple tariff riders:**
   - EIA's `revenue / MWh` combines base distribution rates, fuel-factor riders, Virginia Clean Economy Act (VCEA) generation riders, and transmission capital riders. Separating exact transmission-upgrade cost allocation between hyperscale commercial tariffs (`GS-3`/`GS-4`) and residential customers (`Schedule 1`) requires Virginia SCC rate-case docket filings beyond EIA data.
3. **Reporting lags & preliminary 2026 figures:**
   - `EIA-861M` months `2026-01` through `2026-09` are marked **`Preliminary`** by EIA and remain subject to revision.
   - Finalized annual `EIA-861` utility filings currently end at **CY 2025**; they do not yet capture 2026 utility-level retail adjustments following PJM's `2025/2026` capacity delivery year.
4. **Institutional confounding in PJM 2025/2026 (`$444.26/MW-day`):**
   - Dominion's `2025/2026` constrained LDA price reflects **three overlapping drivers**: rapid regional load growth (heavily data-center-driven), thermal plant retirements/ELCC accreditation changes, and Dominion's structural transition **out of FRR (`2022/23-2024/25`)** back into the RPM auction. Attributing 100% of the capacity jump to any single driver would overstate the evidence.

---

## Data Engineering & Real-World Federal Data Quirks Caught

Rather than silently papering over upstream quirks, every ingestion hazard was caught by automated audits and locked down with unit tests:

- **NOVEC's 2022/2024 Industrial-to-Commercial reclassification artifact:** Querying `raw_eia861_utility` directly for NOVEC (`#13640`) exposed a ~4.1 TWh reclassification from Industrial (`2.43 TWh` in 2019 -> `4.02` in 2021 -> `0.65` in 2022 -> `0.00` in 2025) into Commercial (`1.16 -> 12.33 TWh`), creating a fake vertical cliff in 2022 and spilling `-4.10 TWh` into Virginia's statewide Industrial drop (`17.60 -> 13.50 TWh`, 2019-2025). Switching headline load metrics to **Non-Residential (`Commercial + Industrial`) MWh** eliminates the reclassification distortion completely (`3.43x` true NOVEC growth; `+39.9%` statewide through 2025 / `+45.1%` 2026 YTD).
- **EIA soft-404 HTML traps on historical ZIPs (`2015-2023`):** `eia.gov/.../eia861/zip/f8612015.zip` returns HTTP `200 OK` with a `55,945-byte` HTML page instead of `404`. `src/va_grid/fetch.py` validates ZIP/XLSX magic bytes before accepting any download, triggering automatic fallback to `archive/zip/f861{year}.zip`.
- **`Part A (Bundled)` vs. `Part C (Delivery-Only)` pricing distortion:** Dominion Energy VA reports `4.53 TWh` of 2025 commercial load under `Part C (Delivery)` (competitive-supply customers paying delivery-only charges). `sql/03_utility_natural_experiment.sql` computes retail prices strictly from **Part A (Bundled)** while measuring physical grid load share across **Part A + Part C**.
- **Utility ID matching vs. fuzzy substring bugs:** Matching on `LIKE '%virginia electric%'` collides `Central Virginia Electric Coop (#3291)` with `Virginia Electric & Power Co (#19876)`. All utility grouping is locked to exact official EIA Utility IDs and guarded by a uniqueness audit (`0` duplicate `(year, utility_group)` rows).
- **Missing official BLS CPI-U month (`2025-10-01`):** Official FRED `CPIAUCSL` contains a `NULL` for October 2025. Headline HAC regressions preserve the raw `NULL` (`n = 140`, zero hidden imputation) while `M3_oct2025_cpi_interp` (`n = 141`) confirms midpoint interpolation shifts the DiD estimate by `< 0.005 ¢/kWh`. Lagged Henry Hub gas controls use CPI-deflated `real_henry_hub_lag1/lag3` so contemporaneous and lagged fuel controls share identical constant-2024 dollar units.
- **Accounting identity audit:** Across all `EIA-861M` state-sector rows (`2015-2026`), max `|reported_price - (revenue_kusd / sales_mwh) * 100| = 0.0070 ¢/kWh` (`0` violations > `0.05 ¢/kWh`).

---

## One-Command Reproduction (Zero API Keys Required)

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install --no-build-isolation --no-deps -e .
.venv/bin/pytest -v

# Stage 1: Fetch official public EIA & FRED files (SHA-256 manifest) + build & audit DuckDB
.venv/bin/python scripts/01_fetch_data.py
.venv/bin/python scripts/02_build_duckdb.py

# Stage 2: Run HAC econometrics, robustness battery, and generate publication charts
.venv/bin/python scripts/03_run_econometrics.py
.venv/bin/python scripts/04_generate_charts.py
```

## Repository Layout

- `src/va_grid/config.py`: Pre-registered study cohorts, official EIA/FRED URLs, and HAC parameters.
- `src/va_grid/fetch.py`: Retry-enabled downloader with soft-404 container validation and SHA-256 manifest (`data/raw/manifest.json`).
- `src/va_grid/ingest.py`: Dynamic 3-row header parsers for `EIA-861M`, annual `EIA-861` ZIPs, `FRED` CSVs, and `PJM` reference data.
- `src/va_grid/audits.py`: 6 strict Stage 1 data-contract & accounting-identity assertions.
- `src/va_grid/models.py`: Newey-West HAC DiD models, regime splits, placebo pre-trend test, and peer-subset sensitivity suite.
- `sql/01_staging_views.sql`, `sql/02_real_rates_and_load.sql`, `sql/03_utility_natural_experiment.sql`: Versioned DuckDB analytical SQL views.
- `data/reference/pjm_bra_clearing_prices.csv`: Source-cited PJM BRA historical clearing prices (`2015/16-2027/28`) with FRR and FERC collar flags.
- `scripts/01_fetch_data.py` .. `scripts/04_generate_charts.py`: End-to-end CLI pipeline.
- `results/` & `charts/`: Exported JSON/CSV scorecards and publication-grade PNG figures.
- `tests/`: Automated `pytest` contract, math, soft-404, and econometric unit tests.
- `LICENSE`: MIT License.
