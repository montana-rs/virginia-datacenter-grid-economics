"""Stage 2b: Generate 3 publication-grade annotated figures from verified DuckDB views."""

from __future__ import annotations

import duckdb
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from va_grid.config import CHARTS_DIR, DUCKDB_PATH

BG_COLOR = "#FCFBF9"
GRID_COLOR = "#E2E8F0"
TEXT_DARK = "#0F172A"
TEXT_MUTED = "#475569"

PALETTE = {
    "VA": "#0B4F6C",      # Deep slate-blue (primary focus)
    "MD": "#B91C1C",      # Crimson (PJM deregulated)
    "PA": "#E05A47",      # Muted coral (PJM deregulated)
    "OH": "#D97706",      # Amber (emerging DC peer)
    "NC": "#0F766E",      # Teal (Non-PJM / SERC control)
    "PEERS": "#64748B",   # Neutral slate
    "DOM": "#0B4F6C",     # Dominion Energy VA
    "APCO": "#B91C1C",    # Appalachian Power
    "NOVEC": "#0F766E",   # NOVEC
    "REC": "#94A3B8",     # Rappahannock Electric Coop
}


def _configure_style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": BG_COLOR,
            "axes.facecolor": BG_COLOR,
            "axes.edgecolor": "#CBD5E1",
            "axes.linewidth": 0.8,
            "axes.grid": True,
            "axes.axisbelow": True,
            "grid.color": GRID_COLOR,
            "grid.linewidth": 0.7,
            "font.family": "DejaVu Sans",
            "text.color": TEXT_DARK,
            "axes.labelcolor": TEXT_DARK,
            "xtick.color": TEXT_MUTED,
            "ytick.color": TEXT_MUTED,
            "savefig.facecolor": BG_COLOR,
            "savefig.dpi": 220,
        }
    )


def _clean_spines(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def build_fig1_load_vs_rates(con: duckdb.DuckDBPyConnection) -> None:
    df = con.execute(
        """
        SELECT
            month_date,
            year,
            state,
            nonres_mwh_idx_2019,
            res_price_real_interp AS res_real
        FROM v_state_monthly_panel
        WHERE state IN ('VA', 'MD', 'PA', 'NC', 'WV', 'OH')
        ORDER BY state, month_date
        """
    ).df()
    df["month_date"] = pd.to_datetime(df["month_date"])

    # Compute 12-month trailing averages for clean seasonal smoothing
    smoothed = {}
    for st in ("VA", "MD", "PA", "NC", "WV", "OH"):
        sub = df[df["state"] == st].sort_values("month_date").copy()
        sub["nonres_idx_12m"] = sub["nonres_mwh_idx_2019"].rolling(12, min_periods=12).mean()
        sub["res_real_12m"] = sub["res_real"].rolling(12, min_periods=12).mean()
        smoothed[st] = sub.dropna(subset=["nonres_idx_12m", "res_real_12m"])

    peer_load = pd.concat(
        [smoothed[s][["month_date", "nonres_idx_12m"]].assign(state=s) for s in ("MD", "PA", "NC", "WV")]
    )
    peer_load_agg = peer_load.groupby("month_date")["nonres_idx_12m"].agg(["mean", "min", "max"]).reset_index()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.5, 6.8))
    fig.subplots_adjust(left=0.06, right=0.88, top=0.80, bottom=0.14, wspace=0.30)

    # --- Left panel: Non-Residential (Commercial + Industrial) Load Index (2019 = 100) ---
    ax1.axhline(100, color="#94A3B8", linestyle=":", linewidth=1.0, zorder=1)
    ax1.fill_between(
        peer_load_agg["month_date"],
        peer_load_agg["min"],
        peer_load_agg["max"],
        color=PALETTE["PEERS"],
        alpha=0.13,
        label="Peer min-max (MD, PA, NC, WV)",
    )
    ax1.plot(
        peer_load_agg["month_date"],
        peer_load_agg["mean"],
        color=PALETTE["PEERS"],
        linewidth=2.0,
    )
    ax1.plot(
        smoothed["OH"]["month_date"],
        smoothed["OH"]["nonres_idx_12m"],
        color=PALETTE["OH"],
        linewidth=2.0,
        linestyle="--",
    )
    ax1.plot(
        smoothed["VA"]["month_date"],
        smoothed["VA"]["nonres_idx_12m"],
        color=PALETTE["VA"],
        linewidth=3.0,
    )

    last_dt = smoothed["VA"]["month_date"].iloc[-1]
    va_end = smoothed["VA"]["nonres_idx_12m"].iloc[-1]
    oh_end = smoothed["OH"]["nonres_idx_12m"].iloc[-1]
    peer_end = peer_load_agg["mean"].iloc[-1]
    peer_sign = "+" if (peer_end - 100) >= 0 else ""

    pad_x = pd.Timedelta(days=45)
    ax1.text(
        last_dt + pad_x,
        va_end,
        f"Virginia\n{va_end:.1f} (+{va_end-100:.0f}%)",
        color=PALETTE["VA"],
        fontsize=9.5,
        fontweight="bold",
        va="center",
    )
    ax1.text(
        last_dt + pad_x,
        oh_end,
        f"Ohio (DC peer)\n{oh_end:.1f} (+{oh_end-100:.0f}%)",
        color=PALETTE["OH"],
        fontsize=9.0,
        fontweight="bold",
        va="center",
    )
    ax1.text(
        last_dt + pad_x,
        peer_end - 1.2,
        f"4-Peer Mean\n{peer_end:.1f} ({peer_sign}{peer_end-100:.0f}%)",
        color=PALETTE["PEERS"],
        fontsize=9.0,
        fontweight="bold",
        va="center",
    )

    ax1.set_title(
        "A. Non-Residential Load: Com. + Ind. (12-mo avg, 2019 = 100)",
        fontsize=11.2,
        fontweight="bold",
        loc="left",
        pad=10,
    )
    ax1.set_ylabel("Index (2019 Average = 100)", fontsize=10)
    ax1.set_ylim(85, 155)
    ax1.set_xlim(pd.Timestamp("2016-01-01"), pd.Timestamp("2027-02-01"))
    ax1.xaxis.set_major_locator(mdates.YearLocator(2))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    _clean_spines(ax1)

    # --- Right panel: Real Residential Price (2024 constant cents/kWh) ---
    pjm_start = pd.Timestamp("2025-06-01")
    ax2.axvspan(pd.Timestamp("2026-01-01"), last_dt, color="#FEF3C7", alpha=0.45, zorder=0)
    ax2.axvline(pjm_start, color="#475569", linestyle="--", linewidth=1.2, zorder=2)
    ax2.text(
        pjm_start - pd.Timedelta(days=60),
        20.9,
        "PJM 25/26\nDelivery Starts\n(Jun 2025)",
        fontsize=8.2,
        color=TEXT_MUTED,
        ha="right",
        va="top",
    )
    ax2.text(
        pd.Timestamp("2026-05-15"),
        12.7,
        "2026\nPrelim.",
        fontsize=7.8,
        color="#92400E",
        ha="center",
        va="bottom",
    )

    series_specs = [
        ("MD", "Maryland (PJM)", 2.2, "-", +0.45),
        ("PA", "Pennsylvania (PJM)", 1.9, "--", -0.55),
        ("VA", "Virginia (PJM)", 3.0, "-", +0.15),
        ("NC", "North Carolina (Non-PJM)", 2.2, "-", -0.15),
    ]
    for st, label, lw, ls, dy in series_specs:
        s = smoothed[st]
        ax2.plot(s["month_date"], s["res_real_12m"], color=PALETTE[st], linewidth=lw, linestyle=ls)
        end_val = s["res_real_12m"].iloc[-1]
        base_2019 = df[(df["state"] == st) & (df["year"] == 2019)]["res_real"].mean()
        ytd_2026 = df[(df["state"] == st) & (df["year"] == 2026)]["res_real"].mean()
        pct = (ytd_2026 / base_2019 - 1.0) * 100.0
        sign = "+" if pct >= 0 else ""
        ax2.text(
            last_dt + pad_x,
            end_val + dy,
            f"{label}\n{ytd_2026:.2f}¢ ({sign}{pct:.1f}%)",
            color=PALETTE[st],
            fontsize=8.8 if st != "VA" else 9.3,
            fontweight="bold" if st in ("VA", "MD", "NC") else "normal",
            va="center",
        )

    ax2.set_title(
        "B. Real Residential Price (12-mo avg, 2024 constant ¢/kWh)",
        fontsize=11.2,
        fontweight="bold",
        loc="left",
        pad=10,
    )
    ax2.set_ylabel("Real Price (2024 Constant ¢/kWh)", fontsize=10)
    ax2.set_ylim(12.4, 21.3)
    ax2.set_xlim(pd.Timestamp("2016-01-01"), pd.Timestamp("2027-02-01"))
    ax2.xaxis.set_major_locator(mdates.YearLocator(2))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    _clean_spines(ax2)

    fig.suptitle(
        f"Virginia's non-residential load surged +{va_end-100:.0f}% (12-mo avg) since 2019, yet real residential rates\n"
        "stayed flat through 2025 before jumping alongside PJM neighbors after mid-2025",
        fontsize=13.2,
        fontweight="bold",
        x=0.06,
        y=0.96,
        ha="left",
    )
    fig.text(
        0.06,
        0.855,
        "12-month trailing averages (EIA-861M, Jan 2015-Sep 2026; deflated to constant 2024 dollars via BLS CPI-U). Panel A combines Commercial + Industrial MWh to avoid reclassification distortion.",
        fontsize=9.1,
        color=TEXT_MUTED,
        ha="left",
    )
    fig.text(
        0.06,
        0.03,
        "Sources: U.S. EIA Form EIA-861M (Final 2015-2025, Preliminary Jan-Sep 2026); BLS CPI-U (FRED: CPIAUCSL; Oct 2025 missing official BLS observation midpoint-smoothed for 12-mo rolling line only).\n"
        "Pre-registered 4-peer control group: MD, PA, NC, WV. Secondary emerging data-center peer: OH. Right-panel labels show 2026 YTD real average and % change vs. 2019.",
        fontsize=8.0,
        color=TEXT_MUTED,
        ha="left",
    )

    out_path = CHARTS_DIR / "fig1_va_load_vs_real_rates.png"
    fig.savefig(out_path)
    plt.close(fig)


def build_fig2_utility_natural_experiment(con: duckdb.DuckDBPyConnection) -> None:
    df = con.execute("SELECT * FROM v_va_utility_annual ORDER BY year, utility_group").df()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.8, 6.4))
    fig.subplots_adjust(left=0.06, right=0.87, top=0.79, bottom=0.14, wspace=0.44)

    specs = [
        ("NOVEC", "NOVEC", PALETTE["NOVEC"], 2.8, "-", 0.0, 0.0),
        ("Dominion Energy VA (VEPCO)", "Dominion VA", PALETTE["DOM"], 2.8, "-", +0.8, -0.22),
        ("Appalachian Power (APCo)", "Appalachian Power", PALETTE["APCO"], 2.8, "-", -1.5, +0.10),
        ("Rappahannock Electric Coop", "Rappahannock EC", PALETTE["REC"], 1.9, "--", 0.0, +0.28),
    ]

    for grp, short_lbl, color, lw, ls, dy_left, dy_right in specs:
        sub = df[df["utility_group"] == grp].sort_values("year")
        ax1.plot(
            sub["year"],
            sub["nonres_mwh_share"] * 100.0,
            color=color,
            linewidth=lw,
            linestyle=ls,
            marker="o",
            markersize=4.5,
        )
        ax2.plot(
            sub["year"],
            sub["res_price_real"],
            color=color,
            linewidth=lw,
            linestyle=ls,
            marker="o",
            markersize=4.5,
        )

        y2019 = sub[sub["year"] == 2019].iloc[0]
        y2025 = sub[sub["year"] == 2025].iloc[0]
        nonres_mult = y2025["nonres_sales_mwh"] / y2019["nonres_sales_mwh"]
        res_pct = (y2025["res_price_real"] / y2019["res_price_real"] - 1.0) * 100.0
        sign = "+" if res_pct >= 0 else ""

        ax1.text(
            2025.25,
            y2025["nonres_mwh_share"] * 100.0 + dy_left,
            f"{short_lbl}\n{y2025['nonres_mwh_share']*100:.1f}% ({nonres_mult:.2f}x TWh)",
            color=color,
            fontsize=8.6,
            fontweight="bold" if grp != "Rappahannock Electric Coop" else "normal",
            va="center",
        )
        ax2.text(
            2025.25,
            y2025["res_price_real"] + dy_right,
            f"{short_lbl}\n{y2025['res_price_real']:.2f}¢ ({sign}{res_pct:.1f}%)",
            color=color,
            fontsize=8.6,
            fontweight="bold" if grp != "Rappahannock Electric Coop" else "normal",
            va="center",
        )

    for ax in (ax1, ax2):
        ax.axvline(2019, color="#94A3B8", linestyle=":", linewidth=1.1)
        ax.set_xlim(2014.8, 2025.5)
        ax.set_xticks(range(2015, 2026, 2))
        _clean_spines(ax)

    ax1.set_title(
        "A. Non-Residential Share of Delivered Grid Load (Com. + Ind. %)",
        fontsize=11.0,
        fontweight="bold",
        loc="left",
        pad=10,
    )
    ax1.set_ylabel("Non-Residential MWh / Total MWh (%)", fontsize=10)
    ax1.set_ylim(30, 92)

    ax2.set_title(
        "B. Real Bundled Residential Rate (2024 constant ¢/kWh)",
        fontsize=11.0,
        fontweight="bold",
        loc="left",
        pad=10,
    )
    ax2.set_ylabel("Real Residential Price (2024 Constant ¢/kWh)", fontsize=10)
    ax2.set_ylim(10.8, 18.0)

    fig.suptitle(
        "Within-Virginia Natural Experiment (2015-2025): Data-center utilities had flat or falling\n"
        "real residential rates, while contracting Appalachian Power surged +24%",
        fontsize=13.5,
        fontweight="bold",
        x=0.06,
        y=0.96,
        ha="left",
    )
    fig.text(
        0.06,
        0.85,
        "Finalized annual EIA Form 861 filings (2015-2025). Panel A uses Non-Residential (Commercial + Industrial) MWh to eliminate NOVEC's 2022/2024 Industrial-to-Commercial reclassification.",
        fontsize=9.1,
        color=TEXT_MUTED,
        ha="left",
    )
    fig.text(
        0.06,
        0.03,
        "Sources: U.S. EIA Form 861 Annual Utility Files (2015-2025, matched on exact EIA Utility IDs: 19876, 733, 13640, 40228); BLS CPI-U (2024 constant dollars). Prices use Part A (Bundled) strictly.\n"
        "Caveat: Annual EIA-861 filings end at CY 2025 and do not yet capture 2026 retail adjustments following PJM's 2025/2026 capacity delivery year.",
        fontsize=8.0,
        color=TEXT_MUTED,
        ha="left",
    )

    out_path = CHARTS_DIR / "fig2_dominion_vs_apco_utility_panel.png"
    fig.savefig(out_path)
    plt.close(fig)


def build_fig3_pjm_capacity_shock(con: duckdb.DuckDBPyConnection) -> None:
    df = con.execute("SELECT * FROM v_pjm_bra ORDER BY start_year").df()
    x = np.arange(len(df))
    width = 0.38

    fig, ax = plt.subplots(figsize=(14.0, 6.4))
    fig.subplots_adjust(left=0.07, right=0.96, top=0.80, bottom=0.18)

    # Shade FRR opt-out years (2022/23 - 2024/25 -> indices 7, 8, 9)
    ax.axvspan(6.5, 9.5, color="#E2E8F0", alpha=0.55, zorder=0)
    ax.text(
        8.0,
        420,
        "Dominion FRR Opt-Out\n(2022/23-2024/25)\nCovered capacity outside\nPJM RPM auction",
        ha="center",
        va="top",
        fontsize=8.8,
        color=TEXT_MUTED,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#F8FAFC", edgecolor="#CBD5E1"),
    )

    ax.bar(
        x - width / 2,
        df["rto_price_usd_mw_day"],
        width=width,
        color="#94A3B8",
        label="Rest of PJM RTO",
        zorder=2,
    )

    dom_vals = df["dom_lda_price_usd_mw_day"].fillna(0.0).to_numpy()
    dom_colors = [
        "#B91C1C" if row["dom_constrained_lda"] else ("#D97706" if row["ferc_collar_binding"] else PALETTE["DOM"])
        for _, row in df.iterrows()
    ]
    bars_dom = ax.bar(
        x + width / 2,
        dom_vals,
        width=width,
        color=dom_colors,
        zorder=3,
    )
    for idx, is_frr in enumerate(df["dom_in_frr"]):
        if is_frr:
            bars_dom[idx].set_visible(False)

    ax.text(9 - width / 2, 28.92 + 10, "$28.92", ha="center", va="bottom", fontsize=8.3, color=TEXT_MUTED)
    ax.text(10 - width / 2 - 0.06, 269.92 + 10, "$269.92", ha="right", va="bottom", fontsize=8.3, fontweight="bold", color="#475569")
    ax.text(10 + width / 2, 444.26 + 10, "$444.26", ha="center", va="bottom", fontsize=9.2, fontweight="bold", color="#B91C1C")
    ax.text(11, 329.17 + 10, "$329.17\n(Cap)", ha="center", va="bottom", fontsize=8.4, fontweight="bold", color="#B45309")
    ax.text(12, 333.44 + 10, "$333.44\n(Cap)", ha="center", va="bottom", fontsize=8.4, fontweight="bold", color="#B45309")

    ax.annotate(
        "Dominion returns from FRR:\nclears short as constrained LDA\n(first time in PJM history)",
        xy=(10 + width / 2 - 0.08, 446),
        xytext=(5.2, 488),
        fontsize=8.7,
        fontweight="bold",
        color="#991B1B",
        arrowprops=dict(arrowstyle="->", color="#991B1B", lw=1.2, connectionstyle="arc3,rad=-0.10"),
    )
    ax.annotate(
        "FERC price cap collar binds\nRTO-wide through May 2028",
        xy=(11.5, 388),
        xytext=(11.45, 488),
        fontsize=8.6,
        fontweight="bold",
        color="#92400E",
        ha="center",
        arrowprops=dict(arrowstyle="->", color="#B45309", lw=1.2),
    )

    from matplotlib.patches import Patch

    legend_handles = [
        Patch(facecolor="#94A3B8", label="Rest of PJM RTO"),
        Patch(facecolor=PALETTE["DOM"], label="Dominion (DOM): Unconstrained at RTO"),
        Patch(facecolor="#B91C1C", label="Dominion (DOM): Constrained LDA (2025/26)"),
        Patch(facecolor="#D97706", label="DOM & RTO: FERC Price Cap Collar Binding (2026/27-2027/28)"),
    ]
    ax.legend(handles=legend_handles, loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor="#E2E8F0", fontsize=8.5)

    ax.set_xticks(x)
    ax.set_xticklabels(df["delivery_year"], rotation=32, ha="right", fontsize=9)
    ax.set_ylabel("Capacity Clearing Price ($ / MW-day UCAP)", fontsize=10.5)
    ax.set_ylim(0, 565)
    ax.set_xlim(-0.7, 12.8)
    _clean_spines(ax)

    fig.suptitle(
        "Why 2026+ Looks Different: PJM Forward Capacity Prices Jumped 9-15x Once\n"
        "Regional Load Growth & Retirements Hit Grid Headroom Limits",
        fontsize=13.5,
        fontweight="bold",
        x=0.07,
        y=0.96,
        ha="left",
    )
    fig.text(
        0.07,
        0.855,
        "PJM Base Residual Auction (BRA) Resource Clearing Prices ($/MW-day UCAP) by June-May Delivery Year, 2015/16 through 2027/28.",
        fontsize=9.3,
        color=TEXT_MUTED,
        ha="left",
    )
    fig.text(
        0.07,
        0.03,
        "Sources: PJM Interconnection RPM Base Residual Auction Reports (2015/16-2027/28) & Monitoring Analytics FRR records.\n"
        "Note: BRA clearing prices lock in forward wholesale capacity procurement (June-May delivery); retail pass-through timing depends on state regulation (deregulated vs. vertically integrated).",
        fontsize=8.0,
        color=TEXT_MUTED,
        ha="left",
    )

    out_path = CHARTS_DIR / "fig3_pjm_bra_capacity_shock.png"
    fig.savefig(out_path)
    plt.close(fig)


def main() -> None:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    _configure_style()
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        build_fig1_load_vs_rates(con)
        build_fig2_utility_natural_experiment(con)
        build_fig3_pjm_capacity_shock(con)
    finally:
        con.close()
    print("Generated 3 publication figures in:", CHARTS_DIR)


if __name__ == "__main__":
    main()
