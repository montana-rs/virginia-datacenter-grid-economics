"""Parsers and DuckDB ingestion pipeline for EIA-861M, EIA-861, FRED, and PJM BRA data."""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from typing import Iterable

import duckdb
import pandas as pd

from va_grid.config import (
    ALL_TARGET_STATES,
    DATA_RAW_DIR,
    DUCKDB_PATH,
    PJM_BRA_CSV,
    SQL_DIR,
    START_YEAR,
)

SECTOR_NAMES = ("residential", "commercial", "industrial", "transportation", "total")


def _to_numeric(series: pd.Series) -> pd.Series:
    cleaned = series.astype(str).str.strip().replace({".": None, "-": None, "": None, "nan": None, "None": None})
    return pd.to_numeric(cleaned, errors="coerce")


def parse_fred_csv(path: Path, value_col_name: str) -> pd.DataFrame:
    """Parse a standard 2-column FRED graph CSV into (obs_date, <value_col_name>)."""
    df = pd.read_csv(path)
    if df.shape[1] < 2:
        raise ValueError(f"Expected >= 2 columns in FRED CSV {path}, got {df.columns.tolist()}")
    date_col, val_col = df.columns[0], df.columns[1]
    out = pd.DataFrame(
        {
            "obs_date": pd.to_datetime(df[date_col], errors="coerce").dt.date,
            value_col_name: _to_numeric(df[val_col]),
        }
    )
    out = out.dropna(subset=["obs_date"]).drop_duplicates(subset=["obs_date"], keep="last")
    return out.sort_values("obs_date").reset_index(drop=True)


def parse_eia861m_excel(path: Path, *, min_year: int = START_YEAR) -> pd.DataFrame:
    """Parse EIA-861M sales_revenue.xlsx dynamically across its 3-row sector/metric/unit headers."""
    raw = pd.read_excel(path, sheet_name=0, header=None, engine="openpyxl")

    # Locate the metadata header row containing Year, Month, State
    header_row_idx = None
    for idx in range(min(15, len(raw))):
        row_vals = [str(v).strip().lower() for v in raw.iloc[idx].tolist()]
        if "year" in row_vals and "month" in row_vals and "state" in row_vals:
            header_row_idx = idx
            break
    if header_row_idx is None:
        raise ValueError(f"Could not locate Year/Month/State header row in {path}")

    # EIA-861M uses 3 header rows: R(h-2)=Sector group, R(h-1)=Metric name, R(h)=Base cols + Units
    if header_row_idx >= 2:
        group_row = raw.iloc[header_row_idx - 2].ffill()
        metric_row = raw.iloc[header_row_idx - 1]
    elif header_row_idx == 1:
        group_row = raw.iloc[0].ffill()
        metric_row = raw.iloc[1]
    else:
        raise ValueError(f"Unexpected header row index {header_row_idx} in {path}")

    unit_row = raw.iloc[header_row_idx]
    body = raw.iloc[header_row_idx + 1 :].copy()

    col_map: dict[str, int] = {}
    sector_cols: dict[tuple[str, str], int] = {}
    for col_idx in range(raw.shape[1]):
        grp = str(group_row.iloc[col_idx]).strip().lower()
        met = str(metric_row.iloc[col_idx]).strip().lower()
        sub = str(unit_row.iloc[col_idx]).strip().lower()
        if sub == "year":
            col_map["year"] = col_idx
        elif sub == "month":
            col_map["month"] = col_idx
        elif sub == "state":
            col_map["state"] = col_idx
        elif "status" in sub:
            col_map["data_status"] = col_idx
        else:
            matched_sector = next((s for s in SECTOR_NAMES if s in grp), None)
            if not matched_sector:
                continue
            metric_text = f"{met} {sub}"
            if "revenue" in metric_text or "thousand dollars" in metric_text:
                sector_cols[(matched_sector, "revenue_thousand_usd")] = col_idx
            elif "sales" in metric_text or "megawatthours" in metric_text:
                sector_cols[(matched_sector, "sales_mwh")] = col_idx
            elif "customer" in metric_text or "count" in metric_text:
                sector_cols[(matched_sector, "customers")] = col_idx
            elif "price" in metric_text or "cents/kwh" in metric_text:
                sector_cols[(matched_sector, "price_cents_kwh")] = col_idx

    required_base = {"year", "month", "state"}
    if not required_base.issubset(col_map):
        raise ValueError(f"Missing base columns in {path}: found {list(col_map.keys())}")

    years = _to_numeric(body.iloc[:, col_map["year"]])
    months = _to_numeric(body.iloc[:, col_map["month"]])
    states = body.iloc[:, col_map["state"]].astype(str).str.strip().str.upper()
    statuses = (
        body.iloc[:, col_map["data_status"]].astype(str).str.strip()
        if "data_status" in col_map
        else pd.Series(["unknown"] * len(body), index=body.index)
    )

    valid_mask = years.notna() & months.notna() & (years >= min_year) & states.isin(ALL_TARGET_STATES)
    frames: list[pd.DataFrame] = []
    for sector in SECTOR_NAMES:
        rev_idx = sector_cols.get((sector, "revenue_thousand_usd"))
        sales_idx = sector_cols.get((sector, "sales_mwh"))
        cust_idx = sector_cols.get((sector, "customers"))
        price_idx = sector_cols.get((sector, "price_cents_kwh"))
        if sales_idx is None or price_idx is None:
            continue
        frames.append(
            pd.DataFrame(
                {
                    "year": years[valid_mask].astype(int),
                    "month": months[valid_mask].astype(int),
                    "state": states[valid_mask],
                    "sector": sector,
                    "revenue_thousand_usd": _to_numeric(body.iloc[:, rev_idx][valid_mask]) if rev_idx is not None else None,
                    "sales_mwh": _to_numeric(body.iloc[:, sales_idx][valid_mask]),
                    "customers": _to_numeric(body.iloc[:, cust_idx][valid_mask]) if cust_idx is not None else None,
                    "price_cents_kwh": _to_numeric(body.iloc[:, price_idx][valid_mask]),
                    "data_status": statuses[valid_mask],
                }
            )
        )

    if not frames:
        raise ValueError(f"No sector columns parsed from {path}")

    out = pd.concat(frames, ignore_index=True)
    return out.sort_values(["year", "month", "state", "sector"]).reset_index(drop=True)


def parse_eia861_annual_zip(zip_path: Path, *, target_state: str = "VA") -> pd.DataFrame:
    """Extract and parse Virginia utility rows from an annual EIA-861 ZIP archive."""
    with zipfile.ZipFile(zip_path, "r") as zf:
        candidates = [
            name
            for name in zf.namelist()
            if re.search(r"sales_ult_cust_\d{4}\.xlsx?$", Path(name).name, flags=re.IGNORECASE)
            and "_cs_" not in Path(name).name.lower()
            and not Path(name).name.startswith("~$")
        ]
        if not candidates:
            raise FileNotFoundError(f"No primary Sales_Ult_Cust workbook found inside {zip_path}")
        member = sorted(candidates)[0]
        raw_bytes = zf.read(member)

    raw = pd.read_excel(io.BytesIO(raw_bytes), sheet_name=0, header=None, engine="openpyxl")

    header_row_idx = None
    for idx in range(min(15, len(raw))):
        vals = [str(v).strip().lower() for v in raw.iloc[idx].tolist()]
        if any("utility number" in v for v in vals) and any("utility name" in v for v in vals):
            header_row_idx = idx
            break
    if header_row_idx is None:
        raise ValueError(f"Could not locate Utility Number/Name header row in {zip_path}:{member}")

    if header_row_idx >= 2:
        group_row = raw.iloc[header_row_idx - 2].ffill()
        metric_row = raw.iloc[header_row_idx - 1]
    elif header_row_idx == 1:
        group_row = raw.iloc[0].ffill()
        metric_row = raw.iloc[1]
    else:
        raise ValueError(f"Unexpected header row index {header_row_idx} in {zip_path}:{member}")

    unit_row = raw.iloc[header_row_idx]
    body = raw.iloc[header_row_idx + 1 :].copy()

    col_map: dict[str, int] = {}
    sector_map: dict[tuple[str, str], int] = {}
    for col_idx in range(raw.shape[1]):
        grp = str(group_row.iloc[col_idx]).strip().lower()
        met = str(metric_row.iloc[col_idx]).strip().lower()
        sub = str(unit_row.iloc[col_idx]).strip().lower()
        if "data year" in sub or sub == "year":
            col_map["year"] = col_idx
        elif "utility number" in sub:
            col_map["utility_number"] = col_idx
        elif "utility name" in sub:
            col_map["utility_name"] = col_idx
        elif sub == "state":
            col_map["state"] = col_idx
        elif sub == "part":
            col_map["part"] = col_idx
        elif "service type" in sub:
            col_map["service_type"] = col_idx
        else:
            matched_sector = next((s for s in ("residential", "commercial", "industrial", "total") if s in grp), None)
            if not matched_sector:
                continue
            metric_text = f"{met} {sub}"
            if "revenue" in metric_text or "thousand dollars" in metric_text:
                sector_map[(matched_sector, "revenue_kusd")] = col_idx
            elif "sales" in metric_text or "megawatthours" in metric_text:
                sector_map[(matched_sector, "sales_mwh")] = col_idx
            elif "customer" in metric_text or "count" in metric_text:
                sector_map[(matched_sector, "customers")] = col_idx

    years = _to_numeric(body.iloc[:, col_map["year"]])
    util_num = _to_numeric(body.iloc[:, col_map["utility_number"]])
    util_name = body.iloc[:, col_map["utility_name"]].astype(str).str.strip()
    states = body.iloc[:, col_map["state"]].astype(str).str.strip().str.upper()
    parts = (
        body.iloc[:, col_map["part"]].astype(str).str.strip().str.upper()
        if "part" in col_map
        else pd.Series(["A"] * len(body), index=body.index)
    )
    service_types = (
        body.iloc[:, col_map["service_type"]].astype(str).str.strip()
        if "service_type" in col_map
        else pd.Series(["Bundled"] * len(body), index=body.index)
    )

    # Exclude EIA adjustment/placeholder summary rows (e.g., utility_number == 99999 or 'Adjustment')
    valid = (
        years.notna()
        & util_num.notna()
        & (util_num != 99999)
        & (states == target_state.upper())
        & (~util_name.str.lower().str.contains("adjustment", na=False))
    )

    def _get(sector: str, metric: str) -> pd.Series:
        idx = sector_map.get((sector, metric))
        if idx is None:
            return pd.Series([None] * int(valid.sum()))
        return _to_numeric(body.iloc[:, idx][valid]).reset_index(drop=True)

    return pd.DataFrame(
        {
            "year": years[valid].astype(int).reset_index(drop=True),
            "utility_number": util_num[valid].astype(int).reset_index(drop=True),
            "utility_name": util_name[valid].reset_index(drop=True),
            "state": states[valid].reset_index(drop=True),
            "part": parts[valid].reset_index(drop=True),
            "service_type": service_types[valid].reset_index(drop=True),
            "res_revenue_kusd": _get("residential", "revenue_kusd"),
            "res_sales_mwh": _get("residential", "sales_mwh"),
            "res_customers": _get("residential", "customers"),
            "com_revenue_kusd": _get("commercial", "revenue_kusd"),
            "com_sales_mwh": _get("commercial", "sales_mwh"),
            "com_customers": _get("commercial", "customers"),
            "ind_revenue_kusd": _get("industrial", "revenue_kusd"),
            "ind_sales_mwh": _get("industrial", "sales_mwh"),
            "total_revenue_kusd": _get("total", "revenue_kusd"),
            "total_sales_mwh": _get("total", "sales_mwh"),
        }
    )


def apply_sql_layers(con: duckdb.DuckDBPyConnection, sql_dir: Path = SQL_DIR) -> list[str]:
    """Execute numbered SQL layer scripts in sorted order."""
    applied: list[str] = []
    for sql_file in sorted(sql_dir.glob("*.sql")):
        con.execute(sql_file.read_text(encoding="utf-8"))
        applied.append(sql_file.name)
    return applied


def build_warehouse(
    *,
    raw_dir: Path = DATA_RAW_DIR,
    db_path: Path = DUCKDB_PATH,
    pjm_csv: Path = PJM_BRA_CSV,
    sql_dir: Path = SQL_DIR,
) -> duckdb.DuckDBPyConnection:
    """Ingest raw files into DuckDB and materialize all analytical SQL views."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    con = duckdb.connect(str(db_path))

    # 1. FRED macro tables
    cpi_df = parse_fred_csv(raw_dir / "fred_cpiaucsl.csv", "cpi_u")
    gas_df = parse_fred_csv(raw_dir / "fred_mhhngsp.csv", "henry_hub_usd_mmbtu")
    con.register("cpi_df", cpi_df)
    con.register("gas_df", gas_df)
    con.execute("CREATE TABLE raw_fred_cpi AS SELECT * FROM cpi_df")
    con.execute("CREATE TABLE raw_fred_henry_hub AS SELECT * FROM gas_df")

    # 2. EIA-861M monthly state table
    eia861m_df = parse_eia861m_excel(raw_dir / "eia861m_sales_revenue.xlsx")
    con.register("eia861m_df", eia861m_df)
    con.execute("CREATE TABLE raw_eia861m_state AS SELECT * FROM eia861m_df")

    # 3. EIA-861 annual Virginia utility table
    zip_files = sorted(raw_dir.glob("f861*.zip"))
    if not zip_files:
        raise FileNotFoundError(f"No EIA-861 annual ZIP files found in {raw_dir}")
    annual_frames = [parse_eia861_annual_zip(zp) for zp in zip_files]
    util_df = pd.concat(annual_frames, ignore_index=True)
    con.register("util_df", util_df)
    con.execute("CREATE TABLE raw_eia861_utility AS SELECT * FROM util_df")

    # 4. PJM BRA reference CSV
    pjm_df = pd.read_csv(pjm_csv)
    con.register("pjm_df", pjm_df)
    con.execute("CREATE TABLE raw_pjm_bra AS SELECT * FROM pjm_df")

    apply_sql_layers(con, sql_dir=sql_dir)
    return con
