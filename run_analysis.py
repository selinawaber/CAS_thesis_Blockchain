"""CLI entry point for the trade-price sum-to-1 arbitrage proxy analysis.

See METHODOLOGY.md for the full write-up of the methodology this implements and
§6 "How to run it" for example invocations. This script wires together
`polymarket_arbitrage.data`, `.detection`, `.stats`, and `.plots`:

  1. Load trades, restrict to two-sided CTF_EXCHANGE binary markets (`data.py`).
  2. Rank markets by USD volume and keep the top-n that clear `min_trades` (`data.py`).
  3. Run episode detection at the requested threshold over that market universe
     (`detection.py`).
  4. Summarize results, per-market rollups, and a threshold-sensitivity table
     (`stats.py`).
  5. Write CSVs and figures to `--out-dir`.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from polymarket_arbitrage import data, detection, plots, stats

DEFAULT_SENSITIVITY_THRESHOLDS = [0.005, 0.01, 0.015, 0.02, 0.03, 0.05, 0.075, 0.10]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data",
        default="trades0.parquet",
        help="Path to the raw trades parquet file (default: trades0.parquet).",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=250,
        help="Number of most-liquid markets to analyze (default: 250).",
    )
    parser.add_argument(
        "--min-trades",
        type=int,
        default=50,
        help="Minimum trade count for a market to be eligible (default: 50).",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.02,
        help="|spread| threshold for flagging a mispriced state (default: 0.02).",
    )
    parser.add_argument(
        "--max-staleness-s",
        type=int,
        default=3600,
        help="Max seconds a forward-filled price stays valid (default: 3600).",
    )
    parser.add_argument(
        "--min-liquidity-usd",
        type=float,
        default=10.0,
        help="Minimum usd_bottleneck for a state to be flagged (default: 10.0).",
    )
    parser.add_argument(
        "--out-dir",
        default="output",
        help="Directory to write CSV/PNG outputs to (default: output).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    print(f"Loading trades from {args.data} ...")
    raw = data.load_trades(args.data)
    print(f"  {len(raw):,} rows loaded in {time.time() - t0:.1f}s")

    print("Filtering to two-sided CTF_EXCHANGE binary markets ...")
    binary = data.filter_binary_ctf_markets(raw)
    del raw
    print(f"  {len(binary):,} rows across {binary['condition_id'].nunique():,} candidate markets")

    liquidity = data.compute_market_liquidity(binary)
    filtered, selected = data.select_liquid_markets(
        binary, liquidity, top_n=args.top_n, min_trades=args.min_trades
    )
    del binary
    n_markets_analyzed = len(selected)
    print(f"  selected {n_markets_analyzed:,} markets (top-n={args.top_n}, min-trades={args.min_trades})")

    print(f"Running episode detection at threshold={args.threshold} ...")
    t1 = time.time()
    episodes = detection.run_detection(
        filtered,
        threshold=args.threshold,
        max_staleness_s=args.max_staleness_s,
        min_liquidity_usd=args.min_liquidity_usd,
    )
    print(f"  {len(episodes):,} episodes detected in {time.time() - t1:.1f}s")

    summary = stats.summarize_episodes(episodes, n_markets_analyzed=n_markets_analyzed)
    top_markets = stats.top_markets_table(episodes, selected, top_n=20)

    thresholds = sorted(set(DEFAULT_SENSITIVITY_THRESHOLDS) | {args.threshold})
    print(f"Running sensitivity table over thresholds={thresholds} ...")
    t2 = time.time()
    sensitivity = stats.sensitivity_table(
        filtered,
        thresholds=thresholds,
        max_staleness_s=args.max_staleness_s,
        min_liquidity_usd=args.min_liquidity_usd,
    )
    print(f"  sensitivity table done in {time.time() - t2:.1f}s")

    episodes.to_csv(out_dir / "episodes.csv", index=False)
    summary.to_csv(out_dir / "summary.csv", index=False)
    top_markets.to_csv(out_dir / "top_markets.csv", index=False)
    sensitivity.to_csv(out_dir / "sensitivity.csv", index=False)

    print("Writing plots ...")
    plots.plot_duration_distribution(episodes, str(out_dir / "duration_distribution.png"))
    plots.plot_spread_distribution(episodes, str(out_dir / "spread_distribution.png"))
    plots.plot_episodes_over_time(episodes, str(out_dir / "episodes_over_time.png"))
    plots.plot_profit_by_market(episodes, str(out_dir / "profit_by_market.png"))

    print(f"\nDone in {time.time() - t0:.1f}s total. Outputs written to {out_dir}/")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # pragma: no cover
        print(f"run_analysis.py failed: {exc}", file=sys.stderr)
        raise
