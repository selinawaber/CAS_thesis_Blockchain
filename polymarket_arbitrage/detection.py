"""Trade-price sum-to-1 arbitrage proxy detection.

Cheng et al. (2026) detect arbitrage from Level-1 order book snapshots: an opportunity
exists when Ask_A + Ask_B < $1.00 (buy path) or Bid_A + Bid_B > $1.00 (mint-and-sell
path). Our dataset has neither Ask nor Bid quotes, only executed trade prices, so we
adapt their *state reconstruction* technique (and Yang's Unified State Machine from
Ch. 4, there used to align two related markets) to align the two complementary outcome
tokens of a single binary market instead:

  1. Build the unified timeline T_U = T_token1 ∪ T_token2 of all trade timestamps.
  2. Forward-fill each token's last traded price onto T_U (never look ahead).
  3. price_sum(t) = price_token1(t) + price_token2(t); spread(t) = price_sum(t) - 1.
  4. Flag t where |spread(t)| exceeds `threshold`, group consecutive flags into
     "episodes", and size each episode's executable profit from the fill sizes of the
     underlying trades (our proxy for order book depth).

This is deliberately closer to Saguillo et al. (2025) -- which Cheng et al. explicitly
contrast themselves against for using executed-trade data rather than order-book
snapshots -- than to Cheng et al.'s own method. See METHODOLOGY.md for the full
discussion and its implications for interpreting "duration" and "profit" below.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

ONE_SHOT_BUDGET_USD = 100.0


@dataclass
class Episode:
    condition_id: str
    start_ts: int
    end_ts: int
    duration_s: float
    direction: str  # 'long' (price_sum < 1, buy-both-cheap) or 'short' (price_sum > 1)
    max_abs_spread: float
    n_state_changes: int
    bottleneck_shares: float
    capped_profit_usd: float
    uncapped_profit_usd: float


def build_unified_price_series(
    market_trades: pd.DataFrame, max_staleness_s: int = 3600
) -> tuple[pd.DataFrame, float]:
    """Reconstruct a synchronized price_sum series for one binary market.

    `market_trades` must contain only one condition_id's trades, with columns
    timestamp, price, token_amount, nonusdc_side, and both 'token1' and 'token2'
    present (this precondition is guaranteed by `data.filter_binary_ctf_markets`).

    A forward-filled price is discarded (set to NaN) once more than `max_staleness_s`
    seconds have elapsed since that token's last actual trade -- our analog of the
    papers' phase-dependent "Trust Ceiling", which prevents a single stale fill from
    being projected across an arbitrarily long gap and manufacturing a fake episode.

    Returns (unified_df, median_update_gap_s); the latter is the market's typical
    time between state changes, used as the duration fallback for single-row episodes
    (mirroring the papers' "Dynamic Polling Fallback").
    """
    sides = {}
    for side in ("token1", "token2"):
        one_side = (
            market_trades.loc[market_trades["nonusdc_side"] == side, ["timestamp", "price", "token_amount"]]
            .groupby("timestamp", as_index=True)
            .last()
            .sort_index()
        )
        sides[side] = one_side

    all_ts = np.array(sorted(set(sides["token1"].index) | set(sides["token2"].index)), dtype="int64")
    unified = pd.DataFrame({"timestamp": all_ts})

    for side in ("token1", "token2"):
        one_side = sides[side]
        price = one_side["price"].reindex(all_ts).ffill()
        size = one_side["token_amount"].reindex(all_ts).ffill()
        last_update_ts = pd.Series(one_side.index, index=one_side.index).reindex(all_ts).ffill()
        staleness = all_ts - last_update_ts.to_numpy()
        stale_mask = staleness > max_staleness_s
        price = price.mask(stale_mask)
        size = size.mask(stale_mask)
        unified[f"price_{side}"] = price.to_numpy()
        unified[f"size_{side}"] = size.to_numpy()

    unified["price_sum"] = unified["price_token1"] + unified["price_token2"]
    unified["spread"] = unified["price_sum"] - 1.0
    unified["usd_bottleneck"] = np.minimum(
        unified["size_token1"] * unified["price_token1"],
        unified["size_token2"] * unified["price_token2"],
    )

    gaps = np.diff(all_ts)
    median_gap_s = float(np.median(gaps)) if len(gaps) else float("nan")
    return unified, median_gap_s


def detect_episodes(
    unified: pd.DataFrame,
    condition_id: str,
    median_gap_s: float,
    threshold: float = 0.02,
    min_liquidity_usd: float = 10.0,
) -> list[Episode]:
    """Group consecutive mispriced states into episodes and size their profit.

    A state is "flagged" when |spread| > threshold AND usd_bottleneck >= min_liquidity_usd
    (the trade-fill analog of the papers' Level-1 + $10 minimum-liquidity filters).
    Consecutive flagged states in the *same* direction (long vs short) are merged into
    one episode; a sign flip starts a new episode even with no gap in between, since it
    represents a different, non-additive trading opportunity.

    Within each episode, profit is taken at the single most-mispriced state (the "One-
    Shot" execution paradigm from Section 3.2.5 of the papers): summing profit across
    multiple states in one episode would assume liquidity regenerates between them.
    """
    valid = unified["spread"].notna() & (unified["usd_bottleneck"] >= min_liquidity_usd)
    flagged = valid & (unified["spread"].abs() > threshold)
    direction = np.where(unified["spread"] < 0, "long", "short")
    regime = np.where(flagged, direction, None)

    regime_series = pd.Series(regime)
    group_id = (regime_series != regime_series.shift()).cumsum()

    episodes: list[Episode] = []
    for gid, rows in unified.groupby(group_id.values):
        idx0 = rows.index[0]
        if regime[idx0] is None:
            continue

        profit_per_share = (1.0 - rows["price_sum"]) if regime[idx0] == "long" else (rows["price_sum"] - 1.0)
        best_pos = profit_per_share.values.argmax()
        best_row = rows.iloc[best_pos]

        bottleneck_shares = float(min(best_row["size_token1"], best_row["size_token2"]))
        price_sum = float(best_row["price_sum"])
        # Capital cost per pair differs by direction: buying both outcomes (long) costs
        # price_sum dollars per pair, but minting a pair (short) always costs exactly
        # $1.00 of USDC collateral regardless of price_sum (Cheng et al. Section 3.1,
        # "Locking $1.00 of USDC collateral... to mint shares of both outcomes"). Using
        # price_sum as the divisor for both directions understates the short-side capped
        # profit whenever the budget is the binding constraint.
        cost_per_pair_usd = price_sum if regime[idx0] == "long" else 1.0
        shares_afforded = ONE_SHOT_BUDGET_USD / cost_per_pair_usd if cost_per_pair_usd > 0 else 0.0
        capped_shares = min(bottleneck_shares, shares_afforded)
        best_profit_per_share = float(profit_per_share.iloc[best_pos])

        start_ts = int(rows["timestamp"].iloc[0])
        end_ts = int(rows["timestamp"].iloc[-1])
        if end_ts > start_ts:
            duration_s = float(end_ts - start_ts)
        elif not np.isnan(median_gap_s):
            duration_s = median_gap_s
        else:
            # Degenerate market: every trade (both tokens) landed on a single unified
            # timestamp, so there is no inter-trade gap to fall back on either. Without
            # this branch duration_s would silently become NaN and leak into
            # episodes.csv / summary stats.
            duration_s = 0.0

        episodes.append(
            Episode(
                condition_id=condition_id,
                start_ts=start_ts,
                end_ts=end_ts,
                duration_s=duration_s,
                direction=regime[idx0],
                max_abs_spread=float(rows["spread"].abs().max()),
                n_state_changes=len(rows),
                bottleneck_shares=bottleneck_shares,
                capped_profit_usd=best_profit_per_share * capped_shares,
                uncapped_profit_usd=best_profit_per_share * bottleneck_shares,
            )
        )
    return episodes


def run_detection(
    df: pd.DataFrame,
    threshold: float = 0.02,
    max_staleness_s: int = 3600,
    min_liquidity_usd: float = 10.0,
) -> pd.DataFrame:
    """Run detection across every condition_id in `df` and return one row per episode.

    `df` should already be the output of `data.filter_binary_ctf_markets` (optionally
    narrowed further by `data.select_liquid_markets`): every condition_id must have
    both 'token1' and 'token2' trades.
    """
    all_episodes: list[Episode] = []
    for condition_id, market_trades in df.groupby("condition_id"):
        unified, median_gap_s = build_unified_price_series(market_trades, max_staleness_s=max_staleness_s)
        all_episodes.extend(
            detect_episodes(
                unified,
                condition_id,
                median_gap_s,
                threshold=threshold,
                min_liquidity_usd=min_liquidity_usd,
            )
        )

    if not all_episodes:
        return pd.DataFrame(
            columns=[
                "condition_id",
                "start_ts",
                "end_ts",
                "duration_s",
                "direction",
                "max_abs_spread",
                "n_state_changes",
                "bottleneck_shares",
                "capped_profit_usd",
                "uncapped_profit_usd",
            ]
        )
    return pd.DataFrame([e.__dict__ for e in all_episodes])
