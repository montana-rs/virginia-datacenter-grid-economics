"""Verify pre-registered config invariants and PJM BRA reference CSV integrity."""

from __future__ import annotations

import pandas as pd

from va_grid import config


def test_preregistered_state_cohorts_disjoint() -> None:
    peers = set(config.PEER_CONTROL_STATES)
    secondary = set(config.SECONDARY_DC_PEER_STATES)
    assert config.TREATMENT_STATE == "VA"
    assert config.TREATMENT_STATE not in peers
    assert config.TREATMENT_STATE not in secondary
    assert peers.isdisjoint(secondary)
    assert peers == {"MD", "PA", "NC", "WV"}


def test_pjm_bra_reference_table_integrity() -> None:
    df = pd.read_csv(config.PJM_BRA_CSV)
    assert len(df) == 13
    assert df["start_year"].tolist() == list(range(2015, 2028))
    assert (df["rto_price_usd_mw_day"] > 0).all()

    # Dominion FRR years (2022/23 - 2024/25) must have null DOM auction price
    frr_rows = df[df["dom_in_frr"] == True]  # noqa: E712
    assert frr_rows["start_year"].tolist() == [2022, 2023, 2024]
    assert frr_rows["dom_lda_price_usd_mw_day"].isna().all()

    # 2025/2026 DOM constrained LDA check
    dy25 = df[df["delivery_year"] == "2025/2026"].iloc[0]
    assert bool(dy25["dom_constrained_lda"]) is True
    assert dy25["dom_lda_price_usd_mw_day"] == 444.26
    assert dy25["rto_price_usd_mw_day"] == 269.92

    # 2026/2027 and 2027/2028 FERC price cap collar checks
    collar_years = df[df["ferc_collar_binding"] == True]["delivery_year"].tolist()  # noqa: E712
    assert collar_years == ["2026/2027", "2027/2028"]
