"""Summary statistics, per-market rollups, and threshold-sensitivity analysis.

These statistics were also coded with the help of Claude since i ran into issus and wanted to be comparable to the results of Cheng et al. (2026). 
So to compare the stats i need to print the same stats like Cheng et al. 

These are the descriptive-statistics analogs of the reference papers' summary tables
(e.g. Cheng et al. Table 3.2/4.3, Yang's Table 5.1 cutoff-sensitivity check) applied to
whatever `detection.run_detection` produces for this trade-fill dataset. See
METHODOLOGY.md §3.2/§3.3 for what each of the underlying columns actually measures.
"""

from __future__ import annotations

import pandas as pd

from . import detection

EPISODES_SUMMARY_COLUMNS = [
    "n_markets_analyzed",
    "n_markets_with_episodes",
    "n_episodes_total",
    "n_long",
    "n_short",
    "median_duration_s",
    "mean_duration_s",
    "median_max_abs_spread",
    "total_capped_profit_usd",
    "total_uncapped_profit_usd",
]

TOP_MARKETS_COLUMNS = [
    "condition_id",
    "n_episodes",
    "n_long",
    "n_short",
    "median_duration_s",
    "total_capped_profit_usd",
    "total_uncapped_profit_usd",
    "n_trades",
    "total_usd_volume",
]


def summarize_episodes(episodes: pd.DataFrame, n_markets_analyzed: int) -> pd.DataFrame:
    """One-row top-line summary of the full episodes table.

    `n_markets_analyzed` is passed in separately (rather than inferred from `episodes`)
    because a market can clear the liquidity/trade-count selection in `data.py` and
    still contribute zero episodes -- that market is part of "analyzed" but not part
    of "with episodes".
    """
    if episodes.empty:
        return pd.DataFrame(
            [
                {
                    "n_markets_analyzed": n_markets_analyzed,
                    "n_markets_with_episodes": 0,
                    "n_episodes_total": 0,
                    "n_long": 0,
                    "n_short": 0,
                    "median_duration_s": float("nan"),
                    "mean_duration_s": float("nan"),
                    "median_max_abs_spread": float("nan"),
                    "total_capped_profit_usd": 0.0,
                    "total_uncapped_profit_usd": 0.0,
                }
            ],
            columns=EPISODES_SUMMARY_COLUMNS,
        )

    direction_counts = episodes["direction"].value_counts()
    return pd.DataFrame(
        [
            {
                "n_markets_analyzed": n_markets_analyzed,
                "n_markets_with_episodes": int(episodes["condition_id"].nunique()),
                "n_episodes_total": int(len(episodes)),
                "n_long": int(direction_counts.get("long", 0)),
                "n_short": int(direction_counts.get("short", 0)),
                "median_duration_s": float(episodes["duration_s"].median()),
                "mean_duration_s": float(episodes["duration_s"].mean()),
                "median_max_abs_spread": float(episodes["max_abs_spread"].median()),
                "total_capped_profit_usd": float(episodes["capped_profit_usd"].sum()),
                "total_uncapped_profit_usd": float(episodes["uncapped_profit_usd"].sum()),
            }
        ],
        columns=EPISODES_SUMMARY_COLUMNS,
    )


def top_markets_table(episodes: pd.DataFrame, liquidity: pd.DataFrame, top_n: int = 20) -> pd.DataFrame:
    """Per-market rollup of episode counts/profit, joined with liquidity, sorted by capped profit.

    `liquidity` is the same shape as `data.compute_market_liquidity`'s output (indexed
    by condition_id, with at least `n_trades` and `total_usd_volume` columns) -- callers
    typically pass the `selected` liquidity table from `data.select_liquid_markets` so
    this only ever covers the analyzed universe.
    """
    if episodes.empty:
        return pd.DataFrame(columns=TOP_MARKETS_COLUMNS)

    grouped = episodes.groupby("condition_id").agg(
        n_episodes=("condition_id", "size"),
        n_long=("direction", lambda s: int((s == "long").sum())),
        n_short=("direction", lambda s: int((s == "short").sum())),
        median_duration_s=("duration_s", "median"),
        total_capped_profit_usd=("capped_profit_usd", "sum"),
        total_uncapped_profit_usd=("uncapped_profit_usd", "sum"),
    )
    joined = grouped.join(liquidity[["n_trades", "total_usd_volume"]], how="left")
    ordered = joined.sort_values("total_capped_profit_usd", ascending=False).head(top_n)
    return ordered.reset_index()[TOP_MARKETS_COLUMNS]


def sensitivity_table(
    df: pd.DataFrame,
    thresholds: list[float],
    max_staleness_s: int = 3600,
    min_liquidity_usd: float = 10.0,
) -> pd.DataFrame:
    """Rerun detection at several `threshold` values to check sensitivity of the results.

    `df` should be the already-selected (top-n / min-trades filtered) trades, i.e. the
    same input `run_detection` is normally called on -- reusing that narrowed universe
    keeps each rerun cheap even though it repeats the state-reconstruction step.
    """
    rows = []
    for threshold in thresholds:
        episodes = detection.run_detection(
            df,
            threshold=threshold,
            max_staleness_s=max_staleness_s,
            min_liquidity_usd=min_liquidity_usd,
        )
        rows.append(
            {
                "threshold": threshold,
                "n_episodes": int(len(episodes)),
                "n_markets_with_episodes": int(episodes["condition_id"].nunique()) if not episodes.empty else 0,
                "median_duration_s": float(episodes["duration_s"].median()) if not episodes.empty else float("nan"),
                "total_capped_profit_usd": float(episodes["capped_profit_usd"].sum()) if not episodes.empty else 0.0,
                "total_uncapped_profit_usd": float(episodes["uncapped_profit_usd"].sum())
                if not episodes.empty
                else 0.0,
            }
        )
    return pd.DataFrame(rows).sort_values("threshold").reset_index(drop=True)
