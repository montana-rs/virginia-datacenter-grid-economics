"""Unit tests verifying HAC econometric fitting and sensitivity math on synthetic data."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from va_grid.models import _fit_hac


def test_hac_recovers_known_shift_with_seasonality() -> None:
    rng = np.random.default_rng(42)
    n_years = 8
    rows = []
    for y in range(2015, 2015 + n_years):
        for m in range(1, 13):
            post = 1 if y >= 2020 else 0
            gas = 3.0 + 0.5 * np.sin(m) + rng.normal(0, 0.2)
            seasonal = 0.8 if m in (7, 8) else 0.0
            y_val = -1.0 + (-0.75 * post) + 0.2 * gas + seasonal + rng.normal(0, 0.05)
            rows.append(
                {
                    "y": y_val,
                    "post": post,
                    "gas": gas,
                    "month": m,
                }
            )
    df = pd.DataFrame(rows)
    res = _fit_hac(df, "y ~ post + gas + C(month)", maxlags=6)
    assert res.params["post"] == pytest.approx(-0.75, abs=0.05)
    assert res.pvalues["post"] < 1e-6
