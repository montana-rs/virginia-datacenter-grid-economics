"""Strict data-contract and accounting-identity audits run before any modeling."""

from __future__ import annotations

from dataclasses import dataclass

import duckdb


@dataclass(frozen=True)
class AuditResult:
    name: str
    passed: bool
    detail: str


def run_warehouse_audits(
    con: duckdb.DuckDBPyConnection,
    *,
    price_identity_tol_cents: float = 0.05,
) -> list[AuditResult]:
    """Run all Stage 1 data-contract checks against the built DuckDB warehouse."""
    results: list[AuditResult] = []

    # 1. Primary key uniqueness on EIA-861M monthly state-sector panel
    dup_eia861m = con.execute(
        """
        SELECT COUNT(*) FROM (
            SELECT year, month, state, sector, COUNT(*) AS n
            FROM v_eia861m_monthly
            GROUP BY 1, 2, 3, 4
            HAVING COUNT(*) > 1
        )
        """
    ).fetchone()[0]
    results.append(
        AuditResult(
            name="eia861m_pk_unique",
            passed=(dup_eia861m == 0),
            detail=f"Duplicate (year, month, state, sector) keys: {dup_eia861m}",
        )
    )

    # 2. Accounting identity check: reported price_cents_kwh ~= (revenue_kusd / sales_mwh) * 100
    max_price_diff, bad_rows = con.execute(
        """
        SELECT
            COALESCE(MAX(ABS(price_cents_kwh - implied_price_cents_kwh)), 0.0),
            COUNT(*) FILTER (WHERE ABS(price_cents_kwh - implied_price_cents_kwh) > ?)
        FROM v_eia861m_monthly
        WHERE price_cents_kwh IS NOT NULL AND implied_price_cents_kwh IS NOT NULL
        """,
        [price_identity_tol_cents],
    ).fetchone()
    results.append(
        AuditResult(
            name="eia861m_price_revenue_sales_identity",
            passed=(bad_rows == 0),
            detail=f"Max |reported - implied| = {max_price_diff:.4f} cents/kWh; rows > {price_identity_tol_cents}: {bad_rows}",
        )
    )

    # 3. Pre-registered peer control completeness (4 peer states per month in VA spread view)
    bad_peer_months = con.execute(
        "SELECT COUNT(*) FROM v_va_vs_peer_monthly WHERE peer_state_count != 4"
    ).fetchone()[0]
    results.append(
        AuditResult(
            name="peer_control_completeness",
            passed=(bad_peer_months == 0),
            detail=f"Months with peer_state_count != 4: {bad_peer_months}",
        )
    )

    # 4. CPI deflator sanity: every month with official non-null CPI must produce valid positive real VA prices,
    #    and surface any upstream BLS missing-CPI months explicitly (e.g., Oct 2025 federal shutdown gap).
    unexpected_bad_real, missing_bls_cpi = con.execute(
        """
        SELECT
            COUNT(*) FILTER (WHERE m.cpi_u IS NOT NULL AND (v.va_res_real IS NULL OR v.va_res_real <= 0)),
            COUNT(*) FILTER (WHERE m.cpi_u IS NULL)
        FROM v_va_vs_peer_monthly v
        LEFT JOIN v_macro_monthly m ON v.month_date = m.month_date
        """
    ).fetchone()
    missing_dates = [
        str(r[0])
        for r in con.execute(
            """
            SELECT v.month_date
            FROM v_va_vs_peer_monthly v
            LEFT JOIN v_macro_monthly m ON v.month_date = m.month_date
            WHERE m.cpi_u IS NULL
            ORDER BY 1
            """
        ).fetchall()
    ]
    results.append(
        AuditResult(
            name="cpi_deflation_valid",
            passed=(unexpected_bad_real == 0 and missing_bls_cpi <= 1),
            detail=(
                f"Unexpected bad real VA rows (with CPI present): {unexpected_bad_real}; "
                f"upstream missing BLS CPI months: {missing_bls_cpi} ({', '.join(missing_dates) or 'none'})"
            ),
        )
    )

    # 5. PJM BRA institutional integrity (FRR years must have NULL DOM auction price; non-FRR must be positive)
    bad_pjm = con.execute(
        """
        SELECT COUNT(*) FROM v_pjm_bra
        WHERE (dom_in_frr = TRUE AND dom_lda_price_usd_mw_day IS NOT NULL)
           OR (dom_in_frr = FALSE AND (dom_lda_price_usd_mw_day IS NULL OR dom_lda_price_usd_mw_day <= 0))
           OR rto_price_usd_mw_day <= 0
        """
    ).fetchone()[0]
    results.append(
        AuditResult(
            name="pjm_bra_frr_integrity",
            passed=(bad_pjm == 0),
            detail=f"Invalid PJM BRA institutional rows: {bad_pjm}",
        )
    )

    # 6. Within-Virginia natural experiment: strictly 1 row per (year, utility_group) and paired Dominion/APCo
    dup_util = con.execute(
        """
        SELECT COUNT(*) FROM (
            SELECT year, utility_group, COUNT(*) AS n
            FROM v_va_utility_annual
            GROUP BY 1, 2
            HAVING COUNT(*) > 1
        )
        """
    ).fetchone()[0]
    paired_years = con.execute("SELECT COUNT(*) FROM v_dominion_vs_apco_annual").fetchone()[0]
    results.append(
        AuditResult(
            name="va_utility_natural_experiment_paired",
            passed=(dup_util == 0 and paired_years > 0),
            detail=f"Duplicate (year, utility_group) rows: {dup_util}; paired annual Dominion vs. APCo years: {paired_years}",
        )
    )

    return results
