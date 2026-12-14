-- 03_utility_natural_experiment.sql
-- Within-Virginia annual utility natural experiment (EIA Form 861):
-- Dominion Energy Virginia (VEPCO) vs. Appalachian Power (APCo) vs. NOVEC / REC.
--
-- Methodology note:
--   * Effective retail prices (cents/kWh) are computed strictly from Part A (Bundled)
--     revenue/sales so Part C (Delivery-only) customers buying generation from third-party
--     suppliers never artificially depress average utility rates.
--   * Total physical grid load (MWh & commercial load share) sums Part A (Bundled) +
--     Part C (Delivery) so commercial/data-center load on competitive supply is captured.

CREATE OR REPLACE VIEW v_annual_cpi AS
SELECT
    EXTRACT(YEAR FROM obs_date)::INTEGER AS year,
    AVG(cpi_u) AS annual_cpi_u,
    b.base_cpi_year,
    b.base_cpi_value,
    b.base_cpi_value / NULLIF(AVG(cpi_u), 0) AS cpi_deflator
FROM raw_fred_cpi
CROSS JOIN v_cpi_base b
WHERE cpi_u IS NOT NULL
GROUP BY 1, 3, 4;

CREATE OR REPLACE VIEW v_va_utility_annual AS
WITH normalized AS (
    SELECT
        year,
        utility_number,
        ANY_VALUE(utility_name) AS utility_name,
        -- Match strictly on official EIA Utility IDs to avoid substring collisions
        -- (e.g., Central Virginia Electric Coop #3291 vs. Virginia Electric & Power Co #19876)
        CASE utility_number
            WHEN 19876 THEN 'Dominion Energy VA (VEPCO)'
            WHEN 733 THEN 'Appalachian Power (APCo)'
            WHEN 13640 THEN 'NOVEC'
            WHEN 40228 THEN 'Rappahannock Electric Coop'
            ELSE NULL
        END AS utility_group,
        -- Bundled (Part A) revenue & sales for clean apples-to-apples retail pricing
        SUM(CASE WHEN UPPER(TRIM(part)) = 'A' THEN COALESCE(res_revenue_kusd, 0) ELSE 0 END) AS bundled_res_rev_kusd,
        SUM(CASE WHEN UPPER(TRIM(part)) = 'A' THEN COALESCE(res_sales_mwh, 0) ELSE 0 END) AS bundled_res_sales_mwh,
        SUM(CASE WHEN UPPER(TRIM(part)) = 'A' THEN COALESCE(com_revenue_kusd, 0) ELSE 0 END) AS bundled_com_rev_kusd,
        SUM(CASE WHEN UPPER(TRIM(part)) = 'A' THEN COALESCE(com_sales_mwh, 0) ELSE 0 END) AS bundled_com_sales_mwh,
        SUM(CASE WHEN UPPER(TRIM(part)) = 'A' THEN COALESCE(total_sales_mwh, 0) ELSE 0 END) AS bundled_total_sales_mwh,
        -- Total physical load delivered on utility wires (Part A Bundled + Part C Delivery)
        SUM(CASE WHEN UPPER(TRIM(part)) IN ('A', 'C') THEN COALESCE(res_sales_mwh, 0) ELSE 0 END) AS res_sales_mwh,
        SUM(CASE WHEN UPPER(TRIM(part)) IN ('A', 'C') THEN COALESCE(res_customers, 0) ELSE 0 END) AS res_customers,
        SUM(CASE WHEN UPPER(TRIM(part)) IN ('A', 'C') THEN COALESCE(com_sales_mwh, 0) ELSE 0 END) AS com_sales_mwh,
        SUM(CASE WHEN UPPER(TRIM(part)) IN ('A', 'C') THEN COALESCE(com_customers, 0) ELSE 0 END) AS com_customers,
        SUM(CASE WHEN UPPER(TRIM(part)) IN ('A', 'C') THEN COALESCE(ind_sales_mwh, 0) ELSE 0 END) AS ind_sales_mwh,
        SUM(CASE WHEN UPPER(TRIM(part)) IN ('A', 'C') THEN COALESCE(total_sales_mwh, 0) ELSE 0 END) AS total_sales_mwh
    FROM raw_eia861_utility
    WHERE UPPER(TRIM(state)) = 'VA'
      AND year >= 2015
      AND utility_number IN (19876, 733, 13640, 40228)
    GROUP BY 1, 2
)
SELECT
    n.year,
    n.utility_number,
    n.utility_name,
    n.utility_group,
    n.res_sales_mwh,
    n.com_sales_mwh,
    n.ind_sales_mwh,
    n.com_sales_mwh + n.ind_sales_mwh AS nonres_sales_mwh,
    n.total_sales_mwh,
    n.res_customers,
    n.com_customers,
    n.com_sales_mwh / NULLIF(n.total_sales_mwh, 0) AS com_mwh_share,
    (n.com_sales_mwh + n.ind_sales_mwh) / NULLIF(n.total_sales_mwh, 0) AS nonres_mwh_share,
    n.bundled_com_sales_mwh / NULLIF(n.bundled_total_sales_mwh, 0) AS bundled_com_mwh_share,
    (n.bundled_res_rev_kusd / NULLIF(n.bundled_res_sales_mwh, 0)) * 100.0 AS res_price_nominal,
    (n.bundled_com_rev_kusd / NULLIF(n.bundled_com_sales_mwh, 0)) * 100.0 AS com_price_nominal,
    ((n.bundled_res_rev_kusd / NULLIF(n.bundled_res_sales_mwh, 0)) * 100.0) * c.cpi_deflator AS res_price_real,
    ((n.bundled_com_rev_kusd / NULLIF(n.bundled_com_sales_mwh, 0)) * 100.0) * c.cpi_deflator AS com_price_real,
    c.base_cpi_year
FROM normalized n
LEFT JOIN v_annual_cpi c ON n.year = c.year
WHERE n.utility_group IN (
    'Dominion Energy VA (VEPCO)',
    'Appalachian Power (APCo)',
    'NOVEC',
    'Rappahannock Electric Coop'
)
ORDER BY n.year, n.utility_group;

CREATE OR REPLACE VIEW v_dominion_vs_apco_annual AS
WITH dom AS (
    SELECT * FROM v_va_utility_annual WHERE utility_group = 'Dominion Energy VA (VEPCO)'
),
apco AS (
    SELECT * FROM v_va_utility_annual WHERE utility_group = 'Appalachian Power (APCo)'
)
SELECT
    dom.year,
    dom.base_cpi_year,
    dom.res_price_nominal AS dom_res_nominal,
    dom.res_price_real AS dom_res_real,
    dom.com_mwh_share AS dom_com_share,
    dom.nonres_mwh_share AS dom_nonres_share,
    apco.res_price_nominal AS apco_res_nominal,
    apco.res_price_real AS apco_res_real,
    apco.com_mwh_share AS apco_com_share,
    apco.nonres_mwh_share AS apco_nonres_share,
    dom.res_price_real - apco.res_price_real AS dom_minus_apco_res_real
FROM dom
INNER JOIN apco ON dom.year = apco.year
ORDER BY dom.year;
