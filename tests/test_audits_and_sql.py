"""End-to-end contract tests for DuckDB SQL views and data-quality audits."""

from __future__ import annotations

from datetime import date

import duckdb
import pandas as pd
import pytest

from va_grid.audits import run_warehouse_audits
from va_grid.config import PJM_BRA_CSV, SQL_DIR
from va_grid.ingest import apply_sql_layers


def _seed_minimal_warehouse() -> duckdb.DuckDBPyConnection:
    """Create a deterministic in-memory DuckDB fixture covering 2019 (base) and 2020 (post)."""
    con = duckdb.connect(":memory:")

    # 24 months of CPI & Henry Hub (2019 CPI=100, 2020 CPI=110 -> base_cpi_year=2020, deflator_2019=1.10)
    cpi_rows = []
    gas_rows = []
    for year, cpi_val, gas_val in [(2019, 100.0, 2.5), (2020, 110.0, 2.0)]:
        for month in range(1, 13):
            d = date(year, month, 1)
            cpi_rows.append({"obs_date": d, "cpi_u": cpi_val})
            gas_rows.append({"obs_date": d, "henry_hub_usd_mmbtu": gas_val})

    cpi_df = pd.DataFrame(cpi_rows)
    gas_df = pd.DataFrame(gas_rows)
    con.register("cpi_df", cpi_df)
    con.register("gas_df", gas_df)
    con.execute("CREATE TABLE raw_fred_cpi AS SELECT * FROM cpi_df")
    con.execute("CREATE TABLE raw_fred_henry_hub AS SELECT * FROM gas_df")

    # Synthetic EIA-861M state-month records for VA + 4 peers + OH
    eia_rows = []
    for year in (2019, 2020):
        for month in range(1, 13):
            for st in ("VA", "MD", "PA", "NC", "WV", "OH"):
                res_price = 12.0 if st == "VA" and year == 2019 else (13.2 if st == "VA" else 11.0)
                com_mwh = 2000.0 if (st == "VA" and year == 2020) else 1000.0
                res_mwh = 1000.0
                total_mwh = res_mwh + com_mwh
                for sector, sales, price in [
                    ("residential", res_mwh, res_price),
                    ("commercial", com_mwh, 8.0),
                    ("industrial", 0.0, None),
                    ("total", total_mwh, ((res_mwh * res_price) + (com_mwh * 8.0)) / total_mwh),
                ]:
                    rev = (sales * price / 100.0) if (price is not None and sales > 0) else 0.0
                    eia_rows.append(
                        {
                            "year": year,
                            "month": month,
                            "state": st,
                            "sector": sector,
                            "revenue_thousand_usd": rev,
                            "sales_mwh": sales,
                            "customers": 100,
                            "price_cents_kwh": price,
                            "data_status": "FINAL",
                        }
                    )

    eia_df = pd.DataFrame(eia_rows)
    con.register("eia_df", eia_df)
    con.execute("CREATE TABLE raw_eia861m_state AS SELECT * FROM eia_df")

    # Synthetic annual Virginia utility records (Dominion Bundled + Delivery vs. APCo Bundled)
    util_df = pd.DataFrame(
        [
            {
                "year": 2019,
                "utility_number": 19876,
                "utility_name": "Virginia Electric & Power Co",
                "state": "VA",
                "part": "A",
                "service_type": "Bundled",
                "res_revenue_kusd": 120.0,
                "res_sales_mwh": 1000.0,
                "res_customers": 500,
                "com_revenue_kusd": 160.0,
                "com_sales_mwh": 2000.0,
                "com_customers": 50,
                "ind_revenue_kusd": 0.0,
                "ind_sales_mwh": 0.0,
                "total_revenue_kusd": 280.0,
                "total_sales_mwh": 3000.0,
            },
            {
                "year": 2019,
                "utility_number": 19876,
                "utility_name": "Virginia Electric & Power Co",
                "state": "VA",
                "part": "C",
                "service_type": "Delivery",
                "res_revenue_kusd": 0.0,
                "res_sales_mwh": 0.0,
                "res_customers": 0,
                "com_revenue_kusd": 5.0,
                "com_sales_mwh": 1000.0,
                "com_customers": 5,
                "ind_revenue_kusd": 0.0,
                "ind_sales_mwh": 0.0,
                "total_revenue_kusd": 5.0,
                "total_sales_mwh": 1000.0,
            },
            {
                "year": 2019,
                "utility_number": 3291,
                "utility_name": "Central Virginia Electric Coop",
                "state": "VA",
                "part": "A",
                "service_type": "Bundled",
                "res_revenue_kusd": 999.0,
                "res_sales_mwh": 1000.0,
                "res_customers": 100,
                "com_revenue_kusd": 10.0,
                "com_sales_mwh": 100.0,
                "com_customers": 10,
                "ind_revenue_kusd": 0.0,
                "ind_sales_mwh": 0.0,
                "total_revenue_kusd": 1009.0,
                "total_sales_mwh": 1100.0,
            },
            {
                "year": 2019,
                "utility_number": 733,
                "utility_name": "Appalachian Power Co",
                "state": "VA",
                "part": "A",
                "service_type": "Bundled",
                "res_revenue_kusd": 110.0,
                "res_sales_mwh": 1000.0,
                "res_customers": 300,
                "com_revenue_kusd": 45.0,
                "com_sales_mwh": 500.0,
                "com_customers": 20,
                "ind_revenue_kusd": 0.0,
                "ind_sales_mwh": 0.0,
                "total_revenue_kusd": 155.0,
                "total_sales_mwh": 1500.0,
            },
        ]
    )
    con.register("util_df", util_df)
    con.execute("CREATE TABLE raw_eia861_utility AS SELECT * FROM util_df")

    pjm_df = pd.read_csv(PJM_BRA_CSV)
    con.register("pjm_df", pjm_df)
    con.execute("CREATE TABLE raw_pjm_bra AS SELECT * FROM pjm_df")

    apply_sql_layers(con, sql_dir=SQL_DIR)
    return con


def test_sql_layers_and_audits_pass_on_clean_fixture() -> None:
    con = _seed_minimal_warehouse()
    audits = {a.name: a for a in run_warehouse_audits(con)}
    assert all(a.passed for a in audits.values()), audits

    # Check CPI deflation math: 2019 VA nominal 12.0 * (110/100) == 13.2 real; 2020 VA nominal 13.2 * 1.0 == 13.2 real
    rows = con.execute(
        """
        SELECT year, va_res_nominal, va_res_real, va_com_idx_2019, va_minus_peer_res_real
        FROM v_va_vs_peer_monthly
        WHERE month = 1
        ORDER BY year
        """
    ).fetchall()
    assert rows[0][0] == 2019
    assert rows[0][2] == pytest.approx(13.2, abs=1e-6)
    assert rows[0][3] == pytest.approx(100.0, abs=1e-6)
    # 2019 peer nominal 11.0 -> 12.1 real -> spread = 13.2 - 12.1 = 1.1
    assert rows[0][4] == pytest.approx(1.1, abs=1e-6)

    assert rows[1][0] == 2020
    assert rows[1][2] == pytest.approx(13.2, abs=1e-6)
    assert rows[1][3] == pytest.approx(200.0, abs=1e-6)
    # 2020 peer nominal 11.0 -> 11.0 real -> spread = 13.2 - 11.0 = 2.2
    assert rows[1][4] == pytest.approx(2.2, abs=1e-6)

    # Check Dominion vs. APCo natural experiment real spread in 2019:
    # Dominion Bundled res 12.0 * 1.10 = 13.2; APCo 11.0 * 1.10 = 12.1 -> spread = 1.1
    # Dominion physical com share includes Part C Delivery: (2000+1000)/(3000+1000) = 0.75
    # Dominion Bundled com nominal price stays 160/2000*100 = 8.0 (uncorrupted by Part C Delivery)
    util_row = con.execute(
        """
        SELECT dom_res_real, apco_res_real, dom_minus_apco_res_real, dom_com_share
        FROM v_dominion_vs_apco_annual
        """
    ).fetchone()
    assert util_row[0] == pytest.approx(13.2, abs=1e-6)
    assert util_row[1] == pytest.approx(12.1, abs=1e-6)
    assert util_row[2] == pytest.approx(1.1, abs=1e-6)
    assert util_row[3] == pytest.approx(0.75, abs=1e-6)

    # Verify real_henry_hub_lag1 is CPI-deflated (2019-12 gas=2.5 * 110/100 = 2.75, NOT nominal 2.5)
    lag_row = con.execute(
        """
        SELECT real_henry_hub_usd_mmbtu, real_henry_hub_lag1, real_henry_hub_lag3
        FROM v_va_vs_peer_monthly
        WHERE year = 2020 AND month = 1
        """
    ).fetchone()
    assert lag_row[0] == pytest.approx(2.0, abs=1e-6)
    assert lag_row[1] == pytest.approx(2.75, abs=1e-6)
    assert lag_row[2] == pytest.approx(2.75, abs=1e-6)

    dom_com_nom = con.execute(
        "SELECT com_price_nominal, nonres_mwh_share FROM v_va_utility_annual WHERE utility_group = 'Dominion Energy VA (VEPCO)'"
    ).fetchone()
    assert dom_com_nom[0] == pytest.approx(8.0, abs=1e-6)
    assert dom_com_nom[1] == pytest.approx(0.75, abs=1e-6)
    con.close()


def test_soft_404_html_validator_rejects_fake_zip(tmp_path) -> None:
    from va_grid.fetch import validate_downloaded_file

    fake_zip = tmp_path / "f8612015.zip"
    fake_zip.write_text("<!DOCTYPE html><html><body>404 Not Found</body></html>", encoding="utf-8")
    with pytest.raises(ValueError, match="Soft-404"):
        validate_downloaded_file(fake_zip)


def test_audits_catch_corrupted_accounting_identity() -> None:
    con = _seed_minimal_warehouse()
    con.execute(
        """
        UPDATE raw_eia861m_state
        SET price_cents_kwh = price_cents_kwh + 5.0
        WHERE year = 2020 AND month = 1 AND state = 'VA' AND sector = 'residential'
        """
    )
    audits = {a.name: a for a in run_warehouse_audits(con)}
    assert audits["eia861m_price_revenue_sales_identity"].passed is False
    con.close()
