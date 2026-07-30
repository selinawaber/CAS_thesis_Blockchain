"""Loading and market selection.

Data source: SII-WANGZJ/Polymarket_data from https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data
Tabel is basically a row per executed match between a maker and a taker. It has no order-book bid/ask
columns, so market selection here is driven by trade count / USD volume rather than by
book depth.
"""

from __future__ import annotations

import duckdb # need to use duckdb as pandas is waaaaaayyy to fucking slow here! 
import pandas as pd # dont use pandas wont load - waaay to fucking much of memory space it uses! 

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

# Problems and Findings I run into while analyzing:

# Polymarket's binary Yes/No markets run through a specific smart contract on the blockchain.
# On 2026-04-28 Polymarket switched to a new version of that contract (deployed at a new address). 
# The raw data labels trades by which contract they went through: 
# 
# CTF_EXCHANGE (the old one) and 
# CTF_EXCHANGE_V2 (the new one).
# 
# need to check the timestamps: 
# the very last trade on the old contract and the very first trade on the new one are only 16 minutes apart. 
# --> That's evidence this was a deliberate, one-time switch-over, not two contracts running side-by-side for a while. 
# # a market that was still trading at the moment of the switch continued under the new contract,
# but kept the same identifier (condition_id), rather than becoming a "new" market.

# --> the row counts of the two contracts have to add up to the total!!
# -->  confirming there's no missing third contract or overlap (non-NegRisk CTF)
# 

# safety checks: 
# 
# Each binary market has two outcome tokens, labeled token1/token2 in the data. 
# I verified that for every market that traded on both the old and new contract, token1 refers to the exact same token (asset_id) on both
#  — i.e., the labels didn't get shuffled during the migration. 
# Without this check, merging the two contracts' data could accidentally mix up two different tokens under one label, 
# corrupting the price series.
# Check:  nonusdc_side maps to the same asset_id under both contract versions zero mismatches across all 8,034 overlapping condition_ids

# Original Bug: the original code only looked at CTF_EXCHANGE, meaning it was blind to ~27% of the data and to almost all recent trading 
# (everything after the April migration went through V2 only). 



CTF_BINARY_CONTRACTS = ["CTF_EXCHANGE", "CTF_EXCHANGE_V2"]


def load_trades(path: str, columns: list[str] | None = None) -> pd.DataFrame:
    """Load the raw trades parquet file, restricted to the columns this package needs. Pandas still waaay to fucking slow. Need to improve this with new class/library/code
    """
    return pd.read_parquet(path, columns=columns or TRADE_COLUMNS)


def load_and_select_liquid_markets(
    path: str,
    top_n: int = 250,
    min_trades: int = 50,
    columns: list[str] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """DuckDB-backed equivalent of load_trades -> filter_binary_ctf_markets ->
    compute_market_liquidity -> select_liquid_markets, for files too large to load
    into pandas whole (the full ~1B-row / 28GB trades ledger).

    Pass 1 streams the file once to aggregate per-condition_id stats (n_trades,
    volume, span, side count) -- a tiny result regardless of input size. Eligibility
    (two-sided, min_trades) and the top-n ranking are then done on that small table in
    pandas. Pass 2 re-scans with a `condition_id = ANY(...)` predicate to pull back
    only the trades belonging to the selected markets, which in practice is a small
    fraction of the full file.

    Ties within the same (condition_id, timestamp, nonusdc_side) -- multiple trades in
    the same second on the same side, at different prices -- are broken by on-chain
    execution order (block_number, log_index) rather than incidental file/scan order,
    so `detection.build_unified_price_series`'s "last price wins" forward-fill is
    reproducible run to run.

    Note: This function was wrriten with Claude. Since Pandas was way to slove and I somehow needed a solution to load and analyze the data set quicker!
    """
    cols = columns or TRADE_COLUMNS
    con = duckdb.connect()

    liquidity = con.execute(
        """
        SELECT
            condition_id,
            count(*) AS n_trades,
            sum(usd_amount) AS total_usd_volume,
            min(timestamp) AS first_ts,
            max(timestamp) AS last_ts,
            count(DISTINCT nonusdc_side) AS n_sides
        FROM read_parquet(?)
        WHERE contract = ANY(?)
        GROUP BY condition_id
        """,
        [path, CTF_BINARY_CONTRACTS],
    ).df()
    liquidity["span_days"] = (liquidity["last_ts"] - liquidity["first_ts"]) / 86400

    eligible = liquidity[(liquidity["n_sides"] == 2) & (liquidity["n_trades"] >= min_trades)]
    selected = (
        eligible.sort_values("total_usd_volume", ascending=False)
        .head(top_n)
        .set_index("condition_id")[["n_trades", "total_usd_volume", "first_ts", "last_ts", "span_days"]]
    )

    selected_ids = selected.index.tolist()
    filtered = con.execute(
        f"""
        SELECT {", ".join(cols)}
        FROM read_parquet(?)
        WHERE contract = ANY(?) AND condition_id = ANY(?)
        ORDER BY condition_id, timestamp, block_number, log_index
        """,
        [path, CTF_BINARY_CONTRACTS, selected_ids],
    ).df()

    return filtered.reset_index(drop=True), selected


def filter_binary_ctf_markets(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only standard (non-NegRisk) two-sided binary Yes/No markets.

    Imporant: NEGRISK_CTF_EXCHANGE(_V2) markets are N-way categorical markets whose "sum to $1"
    condition spans more than two outcomes, so they are excluded 
    (this would require the bigger dataset and I have no time and no memory space on my computer).
    Also N-way categorical markets need a whole different approach!!!!

    Important I will be only looking at Binary Market Events Only but Porblem was CTF and CTF Exchange 2: 
    CTF_EXCHANGE and CTF_EXCHANGE_V2 (the contract Polymarket migrated to on
    2026-04-28) are both standard two-outcome exchanges and are pooled together, since
    nonusdc_side maps to the same asset_id under both versions for every market open
    across the migration. 
    
    Binary Events A+B = 1 market A and B need to have complementary output: --> A market is kept only if it has trades on both complementary
    outcome tokens (nonusdc_side == 'token1' and 'token2'); a one-sided market can never
    produce a price_sum signal.
    """
    ctf = df[df["contract"].isin(CTF_BINARY_CONTRACTS)].copy()
    sides_per_market = ctf.groupby("condition_id")["nonusdc_side"].nunique()
    two_sided = sides_per_market[sides_per_market == 2].index
    ctf = ctf[ctf["condition_id"].isin(two_sided)]
    return ctf.sort_values(["condition_id", "timestamp"]).reset_index(drop=True)


def compute_market_liquidity(df: pd.DataFrame) -> pd.DataFrame:
    """One row per condition_id summarizing trade count, USD volume, and time span.

    Remark for me: Sorted by total_usd_volume descending, so `.head(n)` gives the n most liquid markets.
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
    Because again I ran into a lot of memory space issues while analyzing code

    Note to me: Returns (filtered_trades, selected_liquidity) so that I can report on the exact
    market universe the rest of the pipeline runs against.
    """
    eligible = liquidity[liquidity["n_trades"] >= min_trades]
    selected = eligible.head(top_n)
    filtered = df[df["condition_id"].isin(selected.index)]
    return filtered.sort_values(["condition_id", "timestamp"]).reset_index(drop=True), selected
