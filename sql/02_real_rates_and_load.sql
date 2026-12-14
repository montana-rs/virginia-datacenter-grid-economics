-- 02_real_rates_and_load.sql
-- Builds the state-month analytical panel (nominal & CPI-deflated rates,
-- 2019=100 commercial/residential load indices) and the pre-registered
-- Virginia vs. Mid-Atlantic peer-control spread panel.

CREATE OR REPLACE VIEW v_state_monthly_panel AS
WITH pivoted AS (
    SELECT
        month_date,
        year,
        month,
        state,
        MAX(CASE WHEN sector = 'residential' THEN sales_mwh END) AS res_mwh,
        MAX(CASE WHEN sector = 'residential' THEN revenue_thousand_usd END) AS res_rev_kusd,
        MAX(CASE WHEN sector = 'residential' THEN price_cents_kwh END) AS res_price_nominal,
        MAX(CASE WHEN sector = 'commercial' THEN sales_mwh END) AS com_mwh,
        MAX(CASE WHEN sector = 'commercial' THEN revenue_thousand_usd END) AS com_rev_kusd,
        MAX(CASE WHEN sector = 'commercial' THEN price_cents_kwh END) AS com_price_nominal,
        MAX(CASE WHEN sector = 'industrial' THEN sales_mwh END) AS ind_mwh,
        MAX(CASE WHEN sector = 'industrial' THEN price_cents_kwh END) AS ind_price_nominal,
        MAX(CASE WHEN sector = 'total' THEN sales_mwh END) AS total_mwh,
        MAX(CASE WHEN sector = 'total' THEN price_cents_kwh END) AS total_price_nominal
    FROM v_eia861m_monthly
    GROUP BY 1, 2, 3, 4
),
base_2019 AS (
    SELECT
        state,
        AVG(res_mwh) AS res_mwh_2019_avg,
        AVG(com_mwh) AS com_mwh_2019_avg,
        AVG(COALESCE(com_mwh, 0) + COALESCE(ind_mwh, 0)) AS nonres_mwh_2019_avg,
        AVG(total_mwh) AS total_mwh_2019_avg
    FROM pivoted
    WHERE year = 2019
    GROUP BY 1
)
SELECT
    p.month_date,
    p.year,
    p.month,
    p.state,
    CASE
        WHEN p.state = 'VA' THEN 'treatment_va'
        WHEN p.state IN ('MD', 'PA', 'NC', 'WV') THEN 'peer_control'
        WHEN p.state = 'OH' THEN 'secondary_dc_peer'
        ELSE 'national'
    END AS cohort,
    p.res_mwh,
    p.com_mwh,
    p.ind_mwh,
    COALESCE(p.com_mwh, 0) + COALESCE(p.ind_mwh, 0) AS nonres_mwh,
    p.total_mwh,
    p.com_mwh / NULLIF(p.total_mwh, 0) AS com_mwh_share,
    (COALESCE(p.com_mwh, 0) + COALESCE(p.ind_mwh, 0)) / NULLIF(p.total_mwh, 0) AS nonres_mwh_share,
    p.res_mwh / NULLIF(p.total_mwh, 0) AS res_mwh_share,
    (p.com_mwh / NULLIF(b.com_mwh_2019_avg, 0)) * 100.0 AS com_mwh_idx_2019,
    ((COALESCE(p.com_mwh, 0) + COALESCE(p.ind_mwh, 0)) / NULLIF(b.nonres_mwh_2019_avg, 0)) * 100.0 AS nonres_mwh_idx_2019,
    (p.res_mwh / NULLIF(b.res_mwh_2019_avg, 0)) * 100.0 AS res_mwh_idx_2019,
    p.res_price_nominal,
    p.com_price_nominal,
    p.ind_price_nominal,
    p.total_price_nominal,
    p.res_price_nominal * m.cpi_deflator AS res_price_real,
    p.res_price_nominal * m.cpi_deflator_interp AS res_price_real_interp,
    m.cpi_is_interpolated,
    p.com_price_nominal * m.cpi_deflator AS com_price_real,
    p.ind_price_nominal * m.cpi_deflator AS ind_price_real,
    p.total_price_nominal * m.cpi_deflator AS total_price_real,
    m.base_cpi_year,
    m.cpi_u,
    m.henry_hub_usd_mmbtu,
    m.real_henry_hub_usd_mmbtu,
    m.real_henry_hub_interp,
    m.real_henry_hub_lag1,
    m.real_henry_hub_lag3,
    CASE WHEN p.year >= 2020 THEN 1 ELSE 0 END AS post_2019
FROM pivoted p
LEFT JOIN base_2019 b ON p.state = b.state
LEFT JOIN v_macro_monthly m ON p.month_date = m.month_date;

CREATE OR REPLACE VIEW v_va_vs_peer_monthly AS
WITH va AS (
    SELECT * FROM v_state_monthly_panel WHERE state = 'VA'
),
peers AS (
    SELECT
        month_date,
        AVG(res_price_nominal) AS peer_mean_res_nominal,
        AVG(res_price_real) AS peer_mean_res_real,
        MIN(res_price_real) AS peer_min_res_real,
        MAX(res_price_real) AS peer_max_res_real,
        AVG(com_price_real) AS peer_mean_com_real,
        AVG(com_mwh_share) AS peer_mean_com_share,
        AVG(nonres_mwh_share) AS peer_mean_nonres_share,
        AVG(com_mwh_idx_2019) AS peer_mean_com_idx_2019,
        AVG(nonres_mwh_idx_2019) AS peer_mean_nonres_idx_2019,
        COUNT(*) AS peer_state_count
    FROM v_state_monthly_panel
    WHERE cohort = 'peer_control'
    GROUP BY 1
),
ohio AS (
    SELECT
        month_date,
        res_price_real AS oh_res_price_real,
        com_mwh_share AS oh_com_mwh_share,
        nonres_mwh_share AS oh_nonres_mwh_share,
        com_mwh_idx_2019 AS oh_com_idx_2019,
        nonres_mwh_idx_2019 AS oh_nonres_idx_2019
    FROM v_state_monthly_panel
    WHERE state = 'OH'
)
SELECT
    va.month_date,
    va.year,
    va.month,
    va.post_2019,
    va.base_cpi_year,
    va.res_price_nominal AS va_res_nominal,
    va.res_price_real AS va_res_real,
    peers.peer_mean_res_nominal,
    peers.peer_mean_res_real,
    peers.peer_min_res_real,
    peers.peer_max_res_real,
    va.res_price_real - peers.peer_mean_res_real AS va_minus_peer_res_real,
    va.com_price_real AS va_com_real,
    peers.peer_mean_com_real,
    va.com_mwh_share AS va_com_share,
    peers.peer_mean_com_share,
    va.nonres_mwh_share AS va_nonres_share,
    peers.peer_mean_nonres_share,
    va.com_mwh_idx_2019 AS va_com_idx_2019,
    peers.peer_mean_com_idx_2019,
    va.nonres_mwh_idx_2019 AS va_nonres_idx_2019,
    peers.peer_mean_nonres_idx_2019,
    ohio.oh_res_price_real,
    ohio.oh_com_mwh_share,
    ohio.oh_nonres_mwh_share,
    ohio.oh_com_idx_2019,
    ohio.oh_nonres_idx_2019,
    va.henry_hub_usd_mmbtu,
    va.real_henry_hub_usd_mmbtu,
    va.real_henry_hub_interp,
    va.real_henry_hub_lag1,
    va.real_henry_hub_lag3,
    peers.peer_state_count
FROM va
INNER JOIN peers ON va.month_date = peers.month_date
LEFT JOIN ohio ON va.month_date = ohio.month_date
ORDER BY va.month_date;
