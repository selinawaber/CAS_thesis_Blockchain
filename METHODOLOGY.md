# Methodology: a trade-price arbitrage proxy for Polymarket

This note documents how the code in `polymarket_arbitrage/` adapts the methodology of
two reference papers to the dataset actually available for this thesis, and what that
adaptation means for how the results should be interpreted and written up. It is meant
to be read alongside the code and lifted from directly when writing the thesis's
Methodology and Limitations sections.

Reference papers (both on the Desktop):
- Cheng, Yang & Zou (2026), *Arbitrage Analysis in Polymarket NBA Markets* — referred to
  below as **Cheng et al.**
- Yang (2026), *An Empirical Analysis of Arbitrage and Insider Trading on Polymarket NBA
  Markets* (UCLA MSc thesis) — referred to below as **Yang's thesis**
- Saguillo, Ghafouri, Kiffer & Suarez-Tangil (2025), *Unravelling the Probabilistic
  Forest: Arbitrage in Prediction Markets* — referred to below as **Saguillo et al.**,
  cited by the other two papers as the prior work that uses executed-trade data rather
  than order books.

## 1. What the two reference papers actually measure

Cheng et al. and Yang's thesis detect arbitrage from **Level-1 limit order book
snapshots**, polled every 3.6–5.5 seconds via Polymarket's CLOB `GET /book` endpoint.
Their core condition is:

- **Long arbitrage**: `Ask_A + Ask_B < $1.00` (buy both outcomes cheaper than the
  guaranteed $1.00 payout)
- **Short arbitrage**: `Bid_A + Bid_B > $1.00` (mint one share of each for $1.00,
  immediately sell both)

Crucially, this requires *live, resting, two-sided quotes* at every point in time —
which is precisely what an order book gives you and a trade ledger does not.

## 2. What our dataset actually contains

`trades0.parquet` (sampled from `SII-WANGZJ/Polymarket_data` on Hugging Face) is a
**trade-fill ledger**: one row per executed match between a maker and a taker, with
columns `timestamp, block_number, transaction_hash, log_index, contract, market_id,
condition_id, event_id, maker, taker, price, usd_amount, token_amount,
maker_direction, taker_direction, nonusdc_side, asset_id`.

Three properties of this data drove every methodological choice below:

1. **No bid/ask, only trade prints.** `price` is the price at which a trade actually
   executed — it is not a live two-sided quote. There is no way to reconstruct "the
   best ask right now" from fills alone.
2. **No market-type or category metadata.** There is no question text, sport, or
   market-type (Moneyline/Spread/Total) field, and no way to identify which markets
   belong to the same real-world event in a structured way beyond the opaque
   `event_id`. Chapter 4-style combinatorial arbitrage (Moneyline vs. Spread) in the
   reference papers depends entirely on knowing that relationship, so it is **out of
   scope** for this dataset (see §5).
3. **Two exchange types.** `CTF_EXCHANGE` rows are standard two-outcome (Yes/No)
   binary markets; `NEGRISK_CTF_EXCHANGE` rows are N-way categorical markets bundled
   via Polymarket's "negative risk" adapter, where the sum-to-$1 condition spans more
   than two outcomes. We restrict to `CTF_EXCHANGE` binary markets so the arbitrage
   condition stays a clean two-outcome sum, matching the reference papers' framework
   (verified empirically: within `CTF_EXCHANGE`, every `condition_id` maps its two
   `asset_id`s 1:1 onto `nonusdc_side ∈ {token1, token2}` with no crossover — see the
   invariant check in the project history / `data.filter_binary_ctf_markets`).
4. **`timestamp` is a block timestamp, not a per-trade clock.** Confirmed via
   `block_number`: every trade in the same block shares the exact same `timestamp`.
   Consequently, when two same-side trades land in the same block, only one can be
   kept as "the" state at that instant (see §3.1). Measured directly across the
   250-market analyzed universe: **25.4% of raw trade rows (570,702 of 2,243,015)
   share a `(condition_id, timestamp, side)` key with at least one other row** and are
   collapsed into one. The discarded rows are not dust: the single largest collapsed
   bucket in the analyzed universe has **137 trades sharing one block** (sizes 5.0 to
   2,357.0 tokens); a separate, smaller 42-trade bucket illustrates the size-distortion
   risk even more starkly, with sizes ranging 1.6 to 15,622 tokens where the trade kept
   was not the largest one. This is a structural property of block-level timestamping,
   not a code defect, but it materially affects the liquidity/size proxies described in
   §3.3 and should be quantified, not just noted, in the thesis.

## 3. The adapted method: trade-price sum-to-1 proxy

Because we cannot observe live bid/ask, we treat the **most recently traded price of
each outcome token as a proxy for its current price**, and look for moments where the
two complementary tokens' proxy prices sum away from $1.00. This is deliberately
**closer to Saguillo et al. (2025)** — which Cheng et al. explicitly contrast
themselves against for using executed-trade data instead of order-book snapshots —
than to Cheng et al.'s own method. This should be stated explicitly in the thesis: we
are measuring a **price-efficiency / mispricing signal**, not a certified,
immediately-executable arbitrage bound the way Level-1 quotes would give.

### 3.1 State reconstruction (`detection.build_unified_price_series`)

This is a direct adaptation of two techniques from the reference papers:

- **Yang's Unified State Machine (Ch. 4, §4.2.1–4.2.2)**, there used to synchronize two
  *different, related* markets (Moneyline and Spread) that update asynchronously. We
  apply the same idea to synchronize the *two complementary outcome tokens of one
  binary market* instead: build `T_U = T_token1 ∪ T_token2`, the union of both tokens'
  trade timestamps, then forward-fill (`ffill`) each token's last traded price onto
  `T_U`. This mirrors both papers' *within-market* state alignment (§3.1.3 in Cheng et
  al., §A.2) and Yang's *cross-market* forward-fill (§4.2.2) at once, since in our
  setting the "two markets" being aligned are the two outcome tokens.
- **The "Trust Ceiling" (§3.1.4 / §A.4 in Cheng et al.)**: the papers cap how long a
  stale order-book state can be credited as still valid, so an exchange outage isn't
  mistaken for an hours-long arbitrage. We adapt this as `max_staleness_s`: once more
  than `max_staleness_s` seconds have elapsed since a token's own last trade, its
  forward-filled price is masked back to `NaN` rather than projected indefinitely. The
  papers use a game-phase-dependent ceiling (1800s pre/post-game, 300s in-game); we
  have no game-phase concept, so we use one flat parameter (default 3600s = 1 hour),
  exposed via `--max-staleness-s` so its sensitivity can be checked.

When two same-side trades share a block timestamp (see §2, point 4), they are collapsed
via `groupby(timestamp).last()` before the forward-fill step, keeping only the
chronologically-last row in the source file for that instant. This is a necessary
simplification given block-level timestamp granularity, but it means the price/size
credited to a collapsed instant is not necessarily the economically most significant
trade that occurred then — see §2 for the measured magnitude of this effect.

### 3.2 Flagging and filters (`detection.detect_episodes`)

At every state in the unified timeline we compute `price_sum = price_token1 +
price_token2` and `spread = price_sum - 1.0`, and flag a state when:

- `|spread| > threshold` (default 0.02, i.e. 2 cents) — this replaces the papers'
  strict `> 0.00`/`< $1.00` threshold. A strict zero threshold is appropriate for
  live, executable quotes; it is *not* appropriate for last-trade-price proxies, which
  carry inherent noise from bid/ask bounce and the time elapsed since each side's last
  fill. The threshold is a tunable parameter (`--threshold`), and `stats.
  sensitivity_table` reruns detection at several thresholds (mirroring the spirit of
  the papers' cutoff-sensitivity analysis, e.g. Yang's Table 5.1, applied here to our
  mispricing threshold instead of an ML anomaly cutoff).

  **Correction (from an independent audit):** the smoothness of that sensitivity curve
  should *not* be read as evidence that 2 cents is a principled, non-arbitrary choice —
  a smooth, cliff-free decay is equally consistent with pure heavy-tailed noise and no
  real signal/noise separation at all, since nothing about a heterogeneous 250-market
  cross-section guarantees a cliff would appear even if the threshold were arbitrary.
  The sensitivity table demonstrates only that results aren't a knife-edge artifact of
  one specific cutoff, which is a narrower and more defensible claim. Separately, a
  flat, absolute-cents threshold does not behave uniformly across markets: measured
  directly on the 15 highest-trade-count markets in the sample, restricted to each
  market's own valid states (spread observed and `usd_bottleneck >= $10`, the same
  population `detect_episodes` itself flags from), the fraction flagged at 2 cents
  ranges from 0.3% to 58.0% — a roughly 190x spread, and not a smooth gradient: one
  market is a clear outlier at 58%, not a gentle extension of the rest (see
  `INTERPRETATION.md` §2 for the full table). A market-relative threshold (e.g. a
  percentile of that market's own historical spread) or a permutation/placebo test
  (shuffling timestamps within a market to see how many "episodes" 2 cents manufactures
  from noise alone) would be needed to actually validate the specific cutoff; neither
  is implemented here, and this should be stated as a limitation rather than implied to
  be resolved by the sensitivity table.
- `usd_bottleneck >= min_liquidity_usd` (default $10), where `usd_bottleneck` is the
  smaller of the two legs' `token_amount × price` — our trade-fill analog of the
  papers' **Minimum Liquidity Constraint** (§3.2.4 in Cheng et al.), substituting "the
  size of the two most recent fills" for "resting size at the best price," since we
  have no book depth to measure directly.

### 3.3 Episodes and profit sizing

Consecutive flagged states **in the same direction** (`long` if `spread < 0`, i.e.
both outcomes look underpriced; `short` if `spread > 0`) are grouped into one
"episode," directly following the papers' definition of an episode as a contiguous
run of a satisfied arbitrage condition (§3.2.5). A sign flip starts a new episode even
without a time gap, since a flip from long to short is a different, non-additive
opportunity, not a continuation.

Within an episode, profit is taken at the **single most-mispriced state**, not summed
across the episode — this is the papers' **"One-Shot" execution paradigm** (§3.2.5):
summing profit over multiple snapshots of one episode would falsely assume liquidity
regenerates between them. We report both:

- `capped_profit_usd`: profit assuming a $100 execution budget (`ONE_SHOT_BUDGET_USD`).
  The capital cost per pair differs by direction: buying both outcomes (**long**) costs
  `price_sum` dollars per pair, so `shares_afforded = 100 / price_sum`; minting a pair
  (**short**) always costs exactly $1.00 of USDC collateral regardless of `price_sum`
  (Cheng et al. §3.1: *"Locking $1.00 of USDC collateral... to mint shares of both
  outcomes"*), so `shares_afforded = 100 / 1.00`. **Correction:** an earlier version of
  `detection.py` used `100 / price_sum` for both directions, which understated capped
  profit for the ~36% of short episodes where the $100 budget was the binding
  constraint. Recomputing the old-vs-new formula on the real, affected episodes: median
  understatement 2.8%, 95th percentile 8.6%, but as much as **42% for the single
  worst-affected episode** (old value $42.20 vs. corrected $73.00) — a substantially
  larger tail than a first-pass estimate suggested, though the aggregate effect
  (+1.35% to the headline total once fixed) is small since only a minority of episodes
  are affected at all. This was found by an independent audit, verified against a
  synthetic worked example, and corrected; `output/` reflects the corrected figures.
  `capped_shares = min(bottleneck_shares, shares_afforded)`.
- `uncapped_profit_usd`: profit using the *full* bottleneck fill size (the smaller of
  the two legs' traded quantity), analogous to the papers' "assuming unlimited
  liquidity" theoretical profit — except our ceiling is "the size of the actual trade
  that set the price," not full order-book depth, since we cannot observe the latter.
  **This is a stronger assumption than it sounds.** `bottleneck_shares` is the size of a
  specific historical trade between two *other* counterparties — a quantity that
  already changed hands once. Treating it as available to a third, hypothetical
  arbitrageur at a later state implicitly assumes that quantity could change hands a
  second time, for free, with a different party, which is a more optimistic assumption
  than simply "we lack full order-book depth." Both `capped_profit_usd` and
  `uncapped_profit_usd` should therefore be read as an optimistic upper bound on
  plausibly executable value, not a realizable P&L figure.
- Selecting the *single most-mispriced* state within an episode (via `argmax` over
  `profit_per_share`) is also a mild look-ahead assumption: it reports the best point
  available anywhere in the episode in hindsight, which a real-time trader observing
  only the first flagged state could not have known to wait for or act on with
  certainty. This is distinct from the liquidity-side assumption above — it affects the
  profit *magnitude* rather than the profit *executability*.

`duration_s` is the gap between an episode's first and last flagged timestamp; for a
single-state episode (`start == end`), we fall back to that market's median gap
between consecutive state changes, mirroring the papers' **Dynamic Polling Fallback**
(§3.1.4) — except our "polling interval" is simply how often that specific market
happens to trade, not a fixed API cadence. **This fallback is the majority case, not an
edge case**: 64.9% of all detected episodes (26,374 of 40,666) are single-state, meaning
nearly two-thirds of reported durations are imputed from a market's general trading
cadence rather than directly measured from that specific episode. Restricting to the
35.1% of episodes with a genuinely observed duration shifts every percentile
substantially upward (median 62s → 72s, 90th percentile 472s → 900s). See
`INTERPRETATION.md` §3 for the full breakdown; this should be reported as two figures
(imputed vs. observed), not one blended median.

### 3.4 Additional statistical caveats (from an independent audit)

Two further caveats affect how confidently the pooled episode statistics (medians,
correlations, the market-concentration table) can be stated, beyond the trading-activity
confound already noted in `INTERPRETATION.md`:

- **Episodes are not independent draws.** Computing a Fano factor (variance-to-mean
  ratio of episodes-per-day; 1.0 for a memoryless/Poisson process) per market gives a
  median of 11.5 and a mean of 27.5 across 207 markets with sufficient history, with 72%
  of markets above a Fano factor of 5 — strong evidence that episodes arrive in bursts
  on specific days rather than at a steady rate. Separately, 7.2% of all episodes start
  within 30 seconds of the previous same-direction episode ending in the same market,
  consistent with a meaningful minority being one continuous mispricing mechanically
  split in two. The effective sample size behind any statistic computed by pooling all
  episodes is therefore materially smaller than the raw count of 40,666 suggests.
- **The reported trading-activity correlation (r = 0.70, `n_trades` vs. `n_episodes`)
  is a raw Pearson correlation on a heavily right-skewed count variable, and overstates
  the relationship relative to rank- or log-based measures**: Spearman ρ = 0.51,
  log1p-log1p Pearson = 0.46. A companion claim in an earlier version of
  `INTERPRETATION.md` — that a market's calendar lifespan is "essentially uncorrelated"
  with episode count (Pearson r = −0.14) — does not survive a Spearman test (ρ = −0.31)
  or a multivariate log-log regression controlling for trade count and dollar volume
  (coefficient −0.0058, t = −7.76, highly significant, with `total_usd_volume`'s own
  effect becoming insignificant once trade count is included). The corrected reading
  strengthens, rather than weakens, the sample-generalizability concern: shorter-lived,
  high-intensity markets generate significantly more episodes even after controlling
  for how much they trade. See `INTERPRETATION.md` §6 for the full numbers and
  discussion.

## 4. Market universe selection (`data.py`)

We restrict to `CTF_EXCHANGE` (binary), two-sided markets, then rank by total USD
volume and keep the `top_n` most liquid markets that clear a `min_trades` floor
(defaults: `top_n=250`, `min_trades=50`). This is a pragmatic substitute for the
papers' domain-driven scope (NBA game markets specifically): since our dataset has no
category labels, "most liquid markets" is the closest analog we have to "markets
active and structurally regular enough to support meaningful statistical analysis."

## 5. Explicitly out of scope, and why

- **Combinatorial (cross-market) arbitrage** (Chapter 4 in both reference papers):
  requires knowing which markets are Moneyline vs. Spread pairs for the same event.
  This dataset has no question text or market-type field, only opaque IDs, so that
  relationship cannot be reconstructed without external metadata (e.g. Polymarket's
  Gamma API) — and even with it, pairing would have to be inferred heuristically from
  market question text rather than read directly, which is a materially larger scope
  than a short semester thesis warrants. State this explicitly as a scoping decision
  in the thesis, not an oversight.
- **True order-book depth / duration**: our "duration" and "liquidity" are both proxies
  built from trade fills, not from resting orders. A market that trades rarely can show
  an artificially long "episode" simply because no new trade arrived to update the
  price — the `max_staleness_s` cap bounds this but does not eliminate it. This should
  be stated as a limitation, analogous to (but distinct from) the reference papers'
  own point that discrete polling produces a systematic lower bound on frequency and
  upper bound on duration (Cheng et al. §3.1.2, §6.1.2 in Yang's thesis).
- **Insider trading detection** (Yang's Ch. 5): entirely separate methodology
  (Isolation Forest over wallet behavioral features) that this dataset could in
  principle support (it has `maker`/`taker` wallet addresses), but was not requested
  for this thesis and is not implemented here.

## 6. How to run it

```bash
cd "/Users/selinawaber/Desktop/Thesis CAS"
source .venv/bin/activate
python3 run_analysis.py                       # full run, defaults as above
python3 run_analysis.py --top-n 20            # fast smoke run
python3 run_analysis.py --threshold 0.01 --out-dir output_thr01   # sensitivity check
```

Outputs land in `output/`: `summary.csv`, `top_markets.csv`, `sensitivity.csv`,
`episodes.csv` (one row per detected episode), and four plots
(`duration_distribution.png`, `spread_distribution.png`, `episodes_over_time.png`,
`profit_by_market.png`).

## 7. Suggested framing for the thesis text

When writing the Methodology chapter, the honest and defensible framing is:

> "Cheng et al. (2026) and Yang (2026) detect arbitrage from Level-1 order-book
> snapshots polled at 3.6–5.5 second intervals. The dataset available for this thesis
> instead consists of executed trade fills, without resting bid/ask quotes. We
> therefore adapt their state-reconstruction methodology — specifically Yang's
> Unified State Machine (used there to align two related markets) and both papers'
> Trust Ceiling and One-Shot execution conventions — to align the two complementary
> outcome tokens of a single binary market via forward-filled last-trade prices. This
> approach is methodologically closer to Saguillo et al. (2025), whose use of executed
> trade data both reference papers explicitly position their own order-book approach
> against. Consequently, our results should be read as a proxy for price-efficiency
> and mispricing frequency rather than as certified, immediately-executable arbitrage
> bounds. An independent audit of this analysis further found that the reported
> frequency and duration figures carry more uncertainty than a first read suggests:
> roughly two-thirds of episode durations are imputed rather than directly observed,
> episodes cluster in bursts within a market rather than arriving independently, and a
> market's raw trade count is a stronger driver of detected episode counts than either
> its dollar volume or how long it has existed — meaning the reported numbers should be
> read as a noisy upper bound on genuine mispricing frequency, not a precise
> measurement."

This framing is what makes the adaptation defensible in a thesis: it does not claim to
replicate Cheng et al.'s precision, it explains *exactly* which of their techniques
were reused and where, it cites the honest reason (data availability) rather than
overstating what trade-fill data can support, and — per §3.3 and §3.4 above — it
reports the caveats an independent audit surfaced rather than only the caveats known at
first writing. A thesis that documents its own corrections this explicitly is stronger,
not weaker, for it: it demonstrates the analysis was pressure-tested rather than taken
on faith.
