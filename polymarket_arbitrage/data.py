"""Loading and market selection.

The source table (`trades0.parquet`, sampled from SII-WANGZJ/Polymarket_data) is a
trade-fill ledger: one row per executed match between a maker and a taker. It has no
order-book bid/ask columns, so market selection here is driven by trade count / USD
volume rather than by book depth.
"""

from __future__ import annotations

import pandas as pd

TRADE_COLUMNS = [
    "timestamp",
    "contract",
    "condition_id",
    "asset_id",
    "price",
    "usd_amount",
    "token_amount",
    "nonusdc_side",
]


def load_trades(path: str, columns: list[str] | None = None) -> pd.DataFrame:
    """Load the raw trades parquet file, restricted to the columns this package needs."""
    return pd.read_parquet(path, columns=columns or TRADE_COLUMNS)


def filter_binary_ctf_markets(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only standard (non-NegRisk) two-sided binary Yes/No markets.

    NEGRISK_CTF_EXCHANGE markets are N-way categorical markets whose "sum to $1"
    condition spans more than two outcomes, so they are excluded (see METHODOLOGY.md).
    A CTF_EXCHANGE market is kept only if it has trades on both complementary outcome
    tokens (nonusdc_side == 'token1' and 'token2'); a one-sided market can never
    produce a price_sum signal.
    """
    ctf = df[df["contract"] == "CTF_EXCHANGE"].copy()
    sides_per_market = ctf.groupby("condition_id")["nonusdc_side"].nunique()
    two_sided = sides_per_market[sides_per_market == 2].index
    ctf = ctf[ctf["condition_id"].isin(two_sided)]
    return ctf.sort_values(["condition_id", "timestamp"]).reset_index(drop=True)


def compute_market_liquidity(df: pd.DataFrame) -> pd.DataFrame:
    """One row per condition_id summarizing trade count, USD volume, and time span.

    Sorted by total_usd_volume descending, so `.head(n)` gives the n most liquid markets.
    """
    liquidity = df.groupby("condition_id").agg(
        n_trades=("price", "size"),
        total_usd_volume=("usd_amount", "sum"),
        first_ts=("timestamp", "min"),
        last_ts=("timestamp", "max"),
    )
    liquidity["span_days"] = (liquidity["last_ts"] - liquidity["first_ts"]) / 86400
    return liquidity.sort_values("total_usd_volume", ascending=False)


def select_liquid_markets(
    df: pd.DataFrame,
    liquidity: pd.DataFrame,
    top_n: int = 250,
    min_trades: int = 50,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Restrict to the `top_n` most liquid markets that also clear `min_trades`.

    Returns (filtered_trades, selected_liquidity) so callers can report on the exact
    market universe the rest of the pipeline runs against.
    """
    eligible = liquidity[liquidity["n_trades"] >= min_trades]
    selected = eligible.head(top_n)
    filtered = df[df["condition_id"].isin(selected.index)]
    return filtered.sort_values(["condition_id", "timestamp"]).reset_index(drop=True), selected
