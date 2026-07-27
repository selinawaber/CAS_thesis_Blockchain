"""Early exploratory sanity check -- NOT part of the analysis pipeline.

This was the first sketch of a Yes/No price-sum check (merge_asof with a fixed 60s
tolerance), written before the methodology in METHODOLOGY.md was developed. It uses a
materially different, less careful approach than polymarket_arbitrage/detection.py
(no unified-timeline forward-fill, no staleness cap, no episode grouping, no liquidity
filter) and its output was never used in any reported result. Kept for reference only;
see run_analysis.py for the actual, current pipeline.
"""

import pandas as pd
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent
FILENAME = DATA_DIR / "trades0.parquet"

df = pd.read_parquet(FILENAME)

#Map each asset_id to its market and side. Your trades table has condition_id (the market) and asset_id (the specific outcome token), but not a "Yes/No" label. nonusdc_side (token1/token2) is the label.
pairs = (df.groupby("condition_id")["asset_id"]
           .unique().apply(lambda x: sorted(x)))
# sanity check: almost every condition_id should have exactly 2 unique asset_ids
n_outcomes = pairs.apply(len)
print(n_outcomes.value_counts())


def check_market(g):
    a = g[g.nonusdc_side == "token1"][["timestamp", "price"]].sort_values("timestamp")
    b = g[g.nonusdc_side == "token2"][["timestamp", "price"]].sort_values("timestamp")
    merged = pd.merge_asof(a, b, on="timestamp", direction="nearest",
                            tolerance=60, suffixes=("_1", "_2"))
    merged["price_sum"] = merged.price_1 + merged.price_2
    merged["spread"] = merged.price_sum - 1.0
    return merged

results = df.groupby("condition_id").apply(check_market)