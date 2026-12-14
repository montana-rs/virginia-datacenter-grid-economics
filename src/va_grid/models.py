"""Pre-registered Newey-West HAC econometric models and robustness/falsification battery."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from va_grid.config import (
    DUCKDB_PATH,
    HAC_MAXLAGS_MONTHLY,
    PEER_CONTROL_STATES,
    PLACEBO_BREAK_YEAR,
    POST_TREATMENT_START_YEAR,
)


@dataclass(frozen=True)
class ModelRow:
    model_id: str
    scope: str
    label_type: str  # "pre_registered" or "exploratory"
    dependent_var: str
    term: str
    coef: float
    se_hac: float
    t_stat: float
    p_value: float
    ci_low: float
    ci_high: float
    n_obs: int
    r_squared: float
    notes: str


def _fit_hac(df: pd.DataFrame, formula: str, maxlags: int = HAC_MAXLAGS_MONTHLY):
    """Fit OLS with Newey-West HAC covariance robust to monthly autocorrelation."""
    clean = df.dropna().copy()
    model = smf.ols(formula=formula, data=clean)
    return model.fit(cov_type="HAC", cov_kwds={"maxlags": min(maxlags, max(1, len(clean) // 4))})


def _extract_row(
    res,
    *,
    model_id: str,
    scope: str,
    label_type: str,
    dependent_var: str,
    term: str,
    notes: str,
) -> ModelRow:
    ci = res.conf_int().loc[term]
    return ModelRow(
        model_id=model_id,
        scope=scope,
        label_type=label_type,
        dependent_var=dependent_var,
        term=term,
        coef=float(res.params[term]),
        se_hac=float(res.bse[term]),
        t_stat=float(res.tvalues[term]),
        p_value=float(res.pvalues[term]),
        ci_low=float(ci.iloc[0]),
        ci_high=float(ci.iloc[1]),
        n_obs=int(res.nobs),
        r_squared=float(res.rsquared),
        notes=notes,
    )


def load_monthly_spread_frame(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Load the pre-registered monthly VA-vs-Peer panel with status & interpolation fields."""
    df = con.execute(
        """
        SELECT
            v.month_date,
            v.year,
            v.month,
            v.post_2019,
            v.base_cpi_year,
            v.va_res_nominal,
            v.va_res_real,
            va_s.res_price_real_interp AS va_res_real_interp,
            va_s.cpi_is_interpolated,
            v.peer_mean_res_nominal,
            v.peer_mean_res_real,
            peer_i.peer_mean_res_real_interp,
            v.va_minus_peer_res_real,
            va_s.res_price_real_interp - peer_i.peer_mean_res_real_interp AS va_minus_peer_res_real_interp,
            v.va_com_share,
            v.peer_mean_com_share,
            v.va_nonres_share,
            v.peer_mean_nonres_share,
            v.va_com_idx_2019,
            v.peer_mean_com_idx_2019,
            v.va_nonres_idx_2019,
            v.peer_mean_nonres_idx_2019,
            v.oh_res_price_real,
            v.oh_com_mwh_share,
            v.oh_nonres_mwh_share,
            v.oh_com_idx_2019,
            v.oh_nonres_idx_2019,
            v.henry_hub_usd_mmbtu,
            v.real_henry_hub_usd_mmbtu,
            v.real_henry_hub_interp,
            v.real_henry_hub_lag1,
            v.real_henry_hub_lag3,
            st.data_status
        FROM v_va_vs_peer_monthly v
        INNER JOIN v_state_monthly_panel va_s
            ON v.month_date = va_s.month_date AND va_s.state = 'VA'
        INNER JOIN (
            SELECT
                month_date,
                AVG(res_price_real_interp) AS peer_mean_res_real_interp
            FROM v_state_monthly_panel
            WHERE cohort = 'peer_control'
            GROUP BY 1
        ) peer_i ON v.month_date = peer_i.month_date
        INNER JOIN (
            SELECT DISTINCT month_date, data_status
            FROM v_eia861m_monthly
            WHERE state = 'VA' AND sector = 'residential'
        ) st ON v.month_date = st.month_date
        ORDER BY v.month_date
        """
    ).df()
    df["month_date"] = pd.to_datetime(df["month_date"])
    df["is_final"] = df["data_status"].str.lower() == "final"
    df["regime_2020_2025pre"] = (
        (df["month_date"] >= pd.Timestamp("2020-01-01"))
        & (df["month_date"] <= pd.Timestamp("2025-05-01"))
    ).astype(int)
    df["regime_post_pjm2526"] = (df["month_date"] >= pd.Timestamp("2025-06-01")).astype(int)
    return df


def load_state_panel(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    df = con.execute("SELECT * FROM v_state_monthly_panel ORDER BY state, month_date").df()
    df["month_date"] = pd.to_datetime(df["month_date"])
    return df


def load_utility_panel(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.execute("SELECT * FROM v_va_utility_annual ORDER BY year, utility_group").df()


def load_pjm_bra(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.execute("SELECT * FROM v_pjm_bra ORDER BY start_year").df()


def run_all_models(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    """Execute pre-registered HAC models, robustness battery, state summaries, and utility summaries."""
    df = load_monthly_spread_frame(con)
    state_df = load_state_panel(con)
    util_df = load_utility_panel(con)
    pjm_df = load_pjm_bra(con)

    base_controls = "real_henry_hub_usd_mmbtu + real_henry_hub_lag1 + real_henry_hub_lag3 + C(month)"
    interp_controls = "real_henry_hub_interp + real_henry_hub_lag1 + real_henry_hub_lag3 + C(month)"
    model_rows: list[ModelRow] = []

    # --- 1. Pre-registered primary DiD (VA - Peer real residential spread, Full sample) ---
    cols_core = [
        "va_minus_peer_res_real",
        "post_2019",
        "real_henry_hub_usd_mmbtu",
        "real_henry_hub_lag1",
        "real_henry_hub_lag3",
        "month",
    ]
    res_m1 = _fit_hac(df[cols_core], f"va_minus_peer_res_real ~ post_2019 + {base_controls}")
    model_rows.append(
        _extract_row(
            res_m1,
            model_id="M1_primary_did_full",
            scope="2015-01..2026-09 (excl. Oct 2025 missing CPI)",
            label_type="pre_registered",
            dependent_var="va_minus_peer_res_real",
            term="post_2019",
            notes="Primary pre-registered HAC-12 DiD: VA minus 4-peer mean (MD, PA, NC, WV), 2024 constant cents/kWh",
        )
    )

    # --- 2. Pre-registered Finalized-Only EIA-861M robustness (2015-01..2025-12) ---
    df_final = df[df["is_final"]].copy()
    res_m2 = _fit_hac(df_final[cols_core], f"va_minus_peer_res_real ~ post_2019 + {base_controls}")
    model_rows.append(
        _extract_row(
            res_m2,
            model_id="M2_primary_did_final_only",
            scope="2015-01..2025-12 (Finalized EIA-861M only)",
            label_type="pre_registered",
            dependent_var="va_minus_peer_res_real",
            term="post_2019",
            notes="Excludes 2026 Preliminary EIA-861M months",
        )
    )

    # --- 3. Missing Oct-2025 BLS CPI sensitivity (midpoint-interpolated vs. excluded) ---
    cols_interp = [
        "va_minus_peer_res_real_interp",
        "post_2019",
        "real_henry_hub_interp",
        "real_henry_hub_lag1",
        "real_henry_hub_lag3",
        "month",
    ]
    res_m3_interp = _fit_hac(
        df[cols_interp], f"va_minus_peer_res_real_interp ~ post_2019 + {interp_controls}"
    )
    model_rows.append(
        _extract_row(
            res_m3_interp,
            model_id="M3_oct2025_cpi_interp",
            scope="2015-01..2026-09 (Oct 2025 CPI midpoint-interpolated)",
            label_type="pre_registered",
            dependent_var="va_minus_peer_res_real_interp",
            term="post_2019",
            notes="Verifies Oct 2025 missing BLS CPI has negligible impact on DiD estimate",
        )
    )

    # --- 4. Pre-registered Placebo Pre-Trend Test (2015-01..2019-12, fake break >= 2018-01) ---
    df_pre = df[df["year"] < POST_TREATMENT_START_YEAR].copy()
    df_pre["placebo_post"] = (df_pre["year"] >= PLACEBO_BREAK_YEAR).astype(int)
    res_placebo = _fit_hac(
        df_pre[
            [
                "va_minus_peer_res_real",
                "placebo_post",
                "real_henry_hub_usd_mmbtu",
                "real_henry_hub_lag1",
                "real_henry_hub_lag3",
                "month",
            ]
        ],
        f"va_minus_peer_res_real ~ placebo_post + {base_controls}",
    )
    model_rows.append(
        _extract_row(
            res_placebo,
            model_id="M4_placebo_pretrend_2018",
            scope="2015-01..2019-12 (Pre-period only, fake break >= 2018)",
            label_type="pre_registered",
            dependent_var="va_minus_peer_res_real",
            term="placebo_post",
            notes="Parallel-trends falsification check prior to 2020 hyperscale surge",
        )
    )

    # --- 5. Exploratory Regime Split: Pre-PJM-25/26 (2020-01..2025-05) vs. Post-PJM-25/26 (2025-06..2026-09) ---
    cols_regime = [
        "va_minus_peer_res_real",
        "va_res_real",
        "peer_mean_res_real",
        "regime_2020_2025pre",
        "regime_post_pjm2526",
        "real_henry_hub_usd_mmbtu",
        "real_henry_hub_lag1",
        "real_henry_hub_lag3",
        "month",
    ]
    for dep_var, prefix in [
        ("va_minus_peer_res_real", "E1_regime_spread"),
        ("va_res_real", "E2_regime_va_level"),
        ("peer_mean_res_real", "E3_regime_peer_level"),
    ]:
        res_reg = _fit_hac(
            df[cols_regime],
            f"{dep_var} ~ regime_2020_2025pre + regime_post_pjm2526 + {base_controls}",
        )
        for term, label in [
            ("regime_2020_2025pre", "2020-01..2025-05 vs. 2015-2019"),
            ("regime_post_pjm2526", "2025-06..2026-09 (Post PJM 25/26 DY) vs. 2015-2019"),
        ]:
            model_rows.append(
                _extract_row(
                    res_reg,
                    model_id=f"{prefix}_{term}",
                    scope="2015-01..2026-09 (excl. Oct 2025 missing CPI)",
                    label_type="exploratory",
                    dependent_var=dep_var,
                    term=term,
                    notes=label,
                )
            )

    # --- 6. Leave-One-Peer-Out + Secondary OH + PJM-Only vs. Non-PJM (NC) Sensitivity ---
    peer_subsets: list[tuple[str, tuple[str, ...], str]] = [
        ("Base 4 Peers (MD, PA, NC, WV)", PEER_CONTROL_STATES, "pre_registered"),
        ("Drop MD (PA, NC, WV)", ("PA", "NC", "WV"), "pre_registered"),
        ("Drop PA (MD, NC, WV)", ("MD", "NC", "WV"), "pre_registered"),
        ("Drop NC (PJM-Only Peers: MD, PA, WV)", ("MD", "PA", "WV"), "pre_registered"),
        ("Drop WV (MD, PA, NC)", ("MD", "PA", "NC"), "pre_registered"),
        ("Add OH (MD, PA, NC, WV, OH)", ("MD", "PA", "NC", "WV", "OH"), "pre_registered"),
        ("Non-PJM Neighbor Only (NC / SERC)", ("NC",), "exploratory"),
    ]
    sensitivity_rows: list[dict[str, Any]] = []
    va_base = state_df[state_df["state"] == "VA"][
        [
            "month_date",
            "year",
            "month",
            "post_2019",
            "res_price_real",
            "real_henry_hub_usd_mmbtu",
            "real_henry_hub_lag1",
            "real_henry_hub_lag3",
        ]
    ].rename(columns={"res_price_real": "va_res_real"})
    va_base["regime_2020_2025pre"] = (
        (va_base["month_date"] >= pd.Timestamp("2020-01-01"))
        & (va_base["month_date"] <= pd.Timestamp("2025-05-01"))
    ).astype(int)
    va_base["regime_post_pjm2526"] = (va_base["month_date"] >= pd.Timestamp("2025-06-01")).astype(int)

    for subset_name, states, ltype in peer_subsets:
        peer_sub = (
            state_df[state_df["state"].isin(states)]
            .groupby("month_date", as_index=False)["res_price_real"]
            .mean()
            .rename(columns={"res_price_real": "peer_sub_real"})
        )
        merged = va_base.merge(peer_sub, on="month_date", how="inner")
        merged["spread"] = merged["va_res_real"] - merged["peer_sub_real"]

        r_post = _fit_hac(
            merged[
                [
                    "spread",
                    "post_2019",
                    "real_henry_hub_usd_mmbtu",
                    "real_henry_hub_lag1",
                    "real_henry_hub_lag3",
                    "month",
                ]
            ],
            f"spread ~ post_2019 + {base_controls}",
        )
        r_split = _fit_hac(
            merged[
                [
                    "spread",
                    "regime_2020_2025pre",
                    "regime_post_pjm2526",
                    "real_henry_hub_usd_mmbtu",
                    "real_henry_hub_lag1",
                    "real_henry_hub_lag3",
                    "month",
                ]
            ],
            f"spread ~ regime_2020_2025pre + regime_post_pjm2526 + {base_controls}",
        )
        sensitivity_rows.append(
            {
                "subset": subset_name,
                "label_type": ltype,
                "post_2019_coef": round(float(r_post.params["post_2019"]), 3),
                "post_2019_se": round(float(r_post.bse["post_2019"]), 3),
                "post_2019_p": round(float(r_post.pvalues["post_2019"]), 4),
                "pre_pjm2526_coef": round(float(r_split.params["regime_2020_2025pre"]), 3),
                "pre_pjm2526_p": round(float(r_split.pvalues["regime_2020_2025pre"]), 4),
                "post_pjm2526_coef": round(float(r_split.params["regime_post_pjm2526"]), 3),
                "post_pjm2526_p": round(float(r_split.pvalues["regime_post_pjm2526"]), 4),
            }
        )

    # --- 7. Individual State Summary Table (2015, 2019, 2025, 2026 YTD) ---
    state_summary_rows = []
    for st in ("VA", "MD", "PA", "NC", "WV", "OH"):
        sub = state_df[state_df["state"] == st]
        vals: dict[str, Any] = {"state": st}
        for yr in (2015, 2019, 2025, 2026):
            yr_sub = sub[sub["year"] == yr]
            vals[f"res_real_{yr}"] = float(yr_sub["res_price_real"].mean())
            vals[f"com_share_{yr}"] = float(yr_sub["com_mwh_share"].mean() * 100.0)
            vals[f"nonres_share_{yr}"] = float(yr_sub["nonres_mwh_share"].mean() * 100.0)
            vals[f"com_idx_{yr}"] = float(yr_sub["com_mwh_idx_2019"].mean())
            vals[f"nonres_idx_{yr}"] = float(yr_sub["nonres_mwh_idx_2019"].mean())
        vals["res_real_pct_19_25"] = (vals["res_real_2025"] / vals["res_real_2019"] - 1.0) * 100.0
        vals["res_real_pct_19_26"] = (vals["res_real_2026"] / vals["res_real_2019"] - 1.0) * 100.0
        state_summary_rows.append(vals)

    # --- 8. Within-Virginia Utility Natural Experiment Summary (2015, 2019, 2025) ---
    util_summary_rows = []
    for grp in sorted(util_df["utility_group"].unique()):
        sub = util_df[util_df["utility_group"] == grp]
        u2015 = sub[sub["year"] == 2015].iloc[0]
        u2019 = sub[sub["year"] == 2019].iloc[0]
        u2025 = sub[sub["year"] == 2025].iloc[0]
        util_summary_rows.append(
            {
                "utility_group": grp,
                "nonres_twh_2019": round(float(u2019["nonres_sales_mwh"] / 1e6), 2),
                "nonres_twh_2025": round(float(u2025["nonres_sales_mwh"] / 1e6), 2),
                "nonres_growth_x_19_25": round(float(u2025["nonres_sales_mwh"] / u2019["nonres_sales_mwh"]), 2),
                "nonres_share_2019_pct": round(float(u2019["nonres_mwh_share"] * 100.0), 1),
                "nonres_share_2025_pct": round(float(u2025["nonres_mwh_share"] * 100.0), 1),
                "com_twh_2019": round(float(u2019["com_sales_mwh"] / 1e6), 2),
                "com_twh_2025": round(float(u2025["com_sales_mwh"] / 1e6), 2),
                "ind_twh_2019": round(float(u2019["ind_sales_mwh"] / 1e6), 2),
                "ind_twh_2025": round(float(u2025["ind_sales_mwh"] / 1e6), 2),
                "res_real_2015": round(float(u2015["res_price_real"]), 2),
                "res_real_2019": round(float(u2019["res_price_real"]), 2),
                "res_real_2025": round(float(u2025["res_price_real"]), 2),
                "res_real_pct_19_25": round(float((u2025["res_price_real"] / u2019["res_price_real"] - 1.0) * 100.0), 1),
                "res_nom_2025": round(float(u2025["res_price_nominal"]), 2),
            }
        )

    return {
        "base_cpi_year": int(df["base_cpi_year"].iloc[0]),
        "monthly_window": {
            "start": str(df["month_date"].min().date()),
            "end": str(df["month_date"].max().date()),
            "total_months": int(len(df)),
            "final_months": int(df["is_final"].sum()),
            "prelim_months": int((~df["is_final"]).sum()),
            "missing_bls_cpi_months": [
                str(d.date()) for d in df.loc[df["va_res_real"].isna(), "month_date"]
            ],
        },
        "models": [asdict(r) for r in model_rows],
        "peer_sensitivity": sensitivity_rows,
        "state_summary": state_summary_rows,
        "utility_summary": util_summary_rows,
        "pjm_bra": pjm_df.to_dict(orient="records"),
    }


def run_from_db(db_path: Path = DUCKDB_PATH) -> dict[str, Any]:
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        return run_all_models(con)
    finally:
        con.close()
