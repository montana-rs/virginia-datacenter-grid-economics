-- 01_staging_views.sql
-- Normalizes raw EIA-861M monthly state data, FRED macro controls, annual EIA-861
-- utility filings, and PJM BRA capacity clearing prices.

CREATE OR REPLACE VIEW v_cpi_base AS
WITH complete_years AS (
    SELECT
        EXTRACT(YEAR FROM obs_date)::INTEGER AS year,
        COUNT(*) AS months_present,
        AVG(cpi_u) AS annual_avg_cpi
    FROM raw_fred_cpi
    WHERE cpi_u IS NOT NULL
    GROUP BY 1
    HAVING COUNT(*) = 12
)
SELECT
    year AS base_cpi_year,
    annual_avg_cpi AS base_cpi_value
FROM complete_years
ORDER BY year DESC
LIMIT 1;

CREATE OR REPLACE VIEW v_macro_monthly AS
WITH cpi_interp AS (
    SELECT
        obs_date,
        cpi_u,
        LAG(cpi_u, 1) OVER (ORDER BY obs_date) AS prev_cpi,
        LEAD(cpi_u, 1) OVER (ORDER BY obs_date) AS next_cpi
    FROM raw_fred_cpi
),
base_macro AS (
    SELECT
        c.obs_date AS month_date,
        EXTRACT(YEAR FROM c.obs_date)::INTEGER AS year,
        EXTRACT(MONTH FROM c.obs_date)::INTEGER AS month,
        c.cpi_u,
        CASE
            WHEN c.cpi_u IS NOT NULL THEN c.cpi_u
            WHEN c.prev_cpi IS NOT NULL AND c.next_cpi IS NOT NULL THEN (c.prev_cpi + c.next_cpi) / 2.0
            ELSE NULL
        END AS cpi_u_interp,
        (c.cpi_u IS NULL AND c.prev_cpi IS NOT NULL AND c.next_cpi IS NOT NULL) AS cpi_is_interpolated,
        b.base_cpi_year,
        b.base_cpi_value,
        b.base_cpi_value / NULLIF(c.cpi_u, 0) AS cpi_deflator,
        b.base_cpi_value / NULLIF(
            CASE
                WHEN c.cpi_u IS NOT NULL THEN c.cpi_u
                WHEN c.prev_cpi IS NOT NULL AND c.next_cpi IS NOT NULL THEN (c.prev_cpi + c.next_cpi) / 2.0
                ELSE NULL
            END,
            0
        ) AS cpi_deflator_interp,
        g.henry_hub_usd_mmbtu
    FROM cpi_interp c
    CROSS JOIN v_cpi_base b
    LEFT JOIN raw_fred_henry_hub g
        ON c.obs_date = g.obs_date
    WHERE c.obs_date >= DATE '2014-01-01'
)
SELECT
    month_date,
    year,
    month,
    cpi_u,
    cpi_u_interp,
    cpi_is_interpolated,
    base_cpi_year,
    base_cpi_value,
    cpi_deflator,
    cpi_deflator_interp,
    henry_hub_usd_mmbtu,
    henry_hub_usd_mmbtu * cpi_deflator AS real_henry_hub_usd_mmbtu,
    henry_hub_usd_mmbtu * cpi_deflator_interp AS real_henry_hub_interp,
    -- Lag CPI-deflated Henry Hub (using cpi_deflator_interp so the single Oct 2025 missing
    -- official BLS CPI month does not drop Nov 2025 and Jan 2026 from lagged controls)
    LAG(henry_hub_usd_mmbtu * cpi_deflator_interp, 1) OVER (ORDER BY month_date) AS real_henry_hub_lag1,
    LAG(henry_hub_usd_mmbtu * cpi_deflator_interp, 3) OVER (ORDER BY month_date) AS real_henry_hub_lag3
FROM base_macro;

CREATE OR REPLACE VIEW v_eia861m_monthly AS
SELECT
    MAKE_DATE(year, month, 1) AS month_date,
    year,
    month,
    UPPER(TRIM(state)) AS state,
    LOWER(TRIM(sector)) AS sector,
    revenue_thousand_usd,
    sales_mwh,
    customers,
    price_cents_kwh,
    CASE
        WHEN sales_mwh IS NOT NULL AND sales_mwh > 0
        THEN (revenue_thousand_usd / sales_mwh) * 100.0
        ELSE NULL
    END AS implied_price_cents_kwh,
    data_status
FROM raw_eia861m_state
WHERE year >= 2015
  AND UPPER(TRIM(state)) IN ('VA', 'MD', 'PA', 'NC', 'WV', 'OH', 'US');

CREATE OR REPLACE VIEW v_pjm_bra AS
SELECT
    delivery_year,
    start_year,
    rto_price_usd_mw_day,
    dom_lda_price_usd_mw_day,
    dom_in_frr,
    dom_constrained_lda,
    ferc_collar_binding,
    CASE
        WHEN dom_in_frr THEN NULL
        ELSE dom_lda_price_usd_mw_day - rto_price_usd_mw_day
    END AS dom_minus_rto_spread_usd_mw_day,
    notes,
    source_reference
FROM raw_pjm_bra;
