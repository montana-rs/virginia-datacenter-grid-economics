"""Locked pre-registration configuration and official public source URLs."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DATA_REFERENCE_DIR = PROJECT_ROOT / "data" / "reference"
SQL_DIR = PROJECT_ROOT / "sql"
RESULTS_DIR = PROJECT_ROOT / "results"
CHARTS_DIR = PROJECT_ROOT / "charts"

DUCKDB_PATH = DATA_PROCESSED_DIR / "va_grid.duckdb"
MANIFEST_PATH = DATA_RAW_DIR / "manifest.json"
PJM_BRA_CSV = DATA_REFERENCE_DIR / "pjm_bra_clearing_prices.csv"

# Pre-registered study window & cohorts (locked 2026-12-14 before inspecting results)
START_YEAR = 2015
TREATMENT_STATE = "VA"
PEER_CONTROL_STATES = ("MD", "PA", "NC", "WV")
SECONDARY_DC_PEER_STATES = ("OH",)
ALL_TARGET_STATES = (
    TREATMENT_STATE,
    *PEER_CONTROL_STATES,
    *SECONDARY_DC_PEER_STATES,
    "US",
)

POST_TREATMENT_START_YEAR = 2020
PLACEBO_BREAK_YEAR = 2018
HAC_MAXLAGS_MONTHLY = 12

# Annual EIA-861 utility archive years to attempt (latest year may still be preliminary/unavailable)
EIA861_ANNUAL_YEARS = tuple(range(2015, 2026))

# Official zero-API-key download endpoints
EIA861M_XLSX_URL = (
    "https://www.eia.gov/electricity/data/eia861m/xls/sales_revenue.xlsx"
)
EIA861_ANNUAL_ZIP_URLS = (
    "https://www.eia.gov/electricity/data/eia861/zip/f861{year}.zip",
    "https://www.eia.gov/electricity/data/eia861/archive/zip/f861{year}.zip",
)

FRED_CSV_URLS = {
    "fred_cpiaucsl.csv": [
        "https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCSL&cosd=2014-01-01",
        "https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCSL",
    ],
    "fred_mhhngsp.csv": [
        "https://fred.stlouisfed.org/graph/fredgraph.csv?id=MHHNGSP&cosd=2014-01-01",
        "https://fred.stlouisfed.org/graph/fredgraph.csv?id=MHHNGSP",
    ],
}

TARGET_VA_UTILITY_GROUPS = (
    "Dominion Energy VA (VEPCO)",
    "Appalachian Power (APCo)",
    "NOVEC",
    "Rappahannock Electric Coop",
)
