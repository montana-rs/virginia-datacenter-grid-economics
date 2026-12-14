"""Stage 2a: Run pre-registered HAC econometrics & robustness checks, saving JSON/CSV scorecards."""

from __future__ import annotations

import json

import pandas as pd

from va_grid.config import RESULTS_DIR
from va_grid.models import run_from_db


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    results = run_from_db()

    out_json = RESULTS_DIR / "econometric_summary.json"
    out_json.write_text(json.dumps(results, indent=2, default=str) + "\n", encoding="utf-8")

    pd.DataFrame(results["models"]).to_csv(RESULTS_DIR / "hac_models.csv", index=False)
    pd.DataFrame(results["peer_sensitivity"]).to_csv(RESULTS_DIR / "peer_sensitivity.csv", index=False)
    pd.DataFrame(results["state_summary"]).to_csv(RESULTS_DIR / "state_summary.csv", index=False)
    pd.DataFrame(results["utility_summary"]).to_csv(RESULTS_DIR / "utility_summary.csv", index=False)

    print(f"Base CPI constant-dollar year: {results['base_cpi_year']}")
    print("Monthly window:", results["monthly_window"])
    print("\n=== HAC Regression Results (2024 constant cents/kWh) ===")
    m_df = pd.DataFrame(results["models"])[
        ["model_id", "label_type", "coef", "se_hac", "p_value", "ci_low", "ci_high", "n_obs"]
    ]
    print(m_df.to_string(index=False))

    print("\n=== Peer Subset Sensitivity (VA minus Peer Subset) ===")
    print(pd.DataFrame(results["peer_sensitivity"]).to_string(index=False))

    print("\n=== Individual State Summary (Real 2024 cents/kWh & Non-Residential Load) ===")
    s_df = pd.DataFrame(results["state_summary"])[
        [
            "state",
            "nonres_share_2019",
            "nonres_share_2026",
            "nonres_idx_2025",
            "nonres_idx_2026",
            "com_idx_2026",
            "res_real_2019",
            "res_real_2025",
            "res_real_2026",
            "res_real_pct_19_25",
            "res_real_pct_19_26",
        ]
    ].round(2)
    print(s_df.to_string(index=False))

    print("\n=== Within-Virginia Utility Natural Experiment (EIA-861 Finalized 2015-2025) ===")
    print(pd.DataFrame(results["utility_summary"]).to_string(index=False))


if __name__ == "__main__":
    main()
