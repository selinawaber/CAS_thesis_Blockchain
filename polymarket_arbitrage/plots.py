"""Figures for the trade-price sum-to-1 arbitrage proxy.

These plots are our analogs of the descriptive figures in Cheng et al. (2026) and
Yang (2026) -- Figure 3.1/4.3 "Distribution of Arbitrage Episode Durations" and
Figure 3.2/4.2 "Distribution of arbitrage opportunities relative to game start" --
adapted to what `detection.run_detection` actually produces. Two adaptations are
worth flagging:

  * The papers plot opportunities relative to *game start*, since their NBA markets
    have a well-defined kickoff time. Our dataset has no such reference point (no
    market-type labels at all, see METHODOLOGY.md), so `plot_episodes_over_time`
    plots against absolute calendar time instead.
  * Everything here is single-market (Yes/No sum-to-1) only -- the papers' Chapter 4
    combinatorial (cross-market) arbitrage is out of scope, so there is no
    market-pair or category breakdown, only a per-market (condition_id) one.

Runs headless (no display), so the 'Agg' backend is selected before pyplot is
imported.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

N_HIST_BINS = 30


def plot_duration_distribution(episodes: pd.DataFrame, out_path: str) -> None:
    """Log-x histogram of episodes['duration_s'], analogous to the papers' Figure 3.1/4.3.

    np.logspace requires strictly positive, non-degenerate bounds, so the bins are
    built from the positive subset of duration_s; if fewer than two distinct positive
    durations exist (e.g. `episodes` is empty, or every episode has the same duration),
    plotting is skipped rather than raising.
    """
    positive = episodes["duration_s"][episodes["duration_s"] > 0]
    if positive.nunique() < 2:
        return None

    bins = np.logspace(np.log10(positive.min()), np.log10(positive.max()), N_HIST_BINS)

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(positive, bins=bins)
    ax.set_xscale("log")
    ax.set_xlabel("Duration (seconds, log scale)")
    ax.set_ylabel("Number of Episodes")
    ax.set_title("Distribution of Arbitrage Episode Durations")
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_spread_distribution(episodes: pd.DataFrame, out_path: str) -> None:
    """Histogram of episodes['max_abs_spread'], expressed in cents for readability."""
    if episodes.empty:
        return None

    spread_cents = episodes["max_abs_spread"] * 100.0

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(spread_cents, bins=N_HIST_BINS)
    ax.set_xlabel("Max |price_sum - 1| (cents)")
    ax.set_ylabel("Number of Episodes")
    ax.set_title("Distribution of Episode Mispricing Magnitude")
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_episodes_over_time(episodes: pd.DataFrame, out_path: str) -> None:
    """Histogram of episode start times over absolute calendar time.

    The papers plot opportunities relative to game start; our data has no such
    reference point, so this is plotted against calendar time instead (see module
    docstring).
    """
    if episodes.empty:
        return None

    start_dates = pd.to_datetime(episodes["start_ts"], unit="s")
    date_nums = mdates.date2num(start_dates.to_numpy())

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.hist(date_nums, bins=N_HIST_BINS)
    ax.xaxis_date()
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    fig.autofmt_xdate()
    ax.set_xlabel("Calendar Time")
    ax.set_ylabel("Number of Episodes")
    ax.set_title("Distribution of Arbitrage Episodes Over Calendar Time")
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_profit_by_market(episodes: pd.DataFrame, out_path: str, top_n: int = 15) -> None:
    """Horizontal bar chart of total capped profit (USD) for the top_n markets."""
    if episodes.empty:
        return None

    totals = (
        episodes.groupby("condition_id")["capped_profit_usd"]
        .sum()
        .sort_values(ascending=False)
        .head(top_n)
    )
    labels = [cid[:10] + "..." for cid in totals.index]

    fig, ax = plt.subplots(figsize=(8, max(4, 0.4 * len(totals))))
    ax.barh(labels, totals.to_numpy())
    ax.invert_yaxis()  # largest total profit at the top
    ax.set_xlabel("Total Capped Profit (USD, $100 One-Shot budget)")
    ax.set_ylabel("Market (condition_id, truncated)")
    ax.set_title(f"Top {len(totals)} Markets by Total Capped Profit")
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
