# Interpreting the results

This is a Results/Discussion write-up for the top-250-market run (`output/`, threshold =
0.02, min-trades = 50, max-staleness = 3600s). Numbers below are computed directly from
`output/episodes.csv`, `output/summary.csv`, `output/sensitivity.csv`, and several ad-hoc
queries against the full `trades.parquet` (documented inline where used). See
`METHODOLOGY.md` first if you haven't — this builds on the adaptation explained there.

**Note on this revision (read this first):** every number in this document was
recomputed from scratch after two changes. First, the analysis now runs against the
**full** ~1 billion-row trade ledger via a DuckDB-pushdown loader
(`data.load_and_select_liquid_markets`), rather than a smaller, pre-existing 1.18GB
sample file (`trades0.parquet`) that a previous version of this analysis used because
the full file did not fit in memory with the original pandas-only loader. Second, and
found only while making that change: the full file contains a second, newer standard
binary exchange contract, `CTF_EXCHANGE_V2` (Polymarket migrated to it on 2026-04-28),
which an earlier pass at this dataset missed entirely — silently excluding 27% of all
trade rows and essentially all of the dataset's most recent activity. Both contract
versions are now pooled together (verified safe — see `METHODOLOGY.md` §2, point 3).

Because the market-selection step ranks by total historical USD volume, using the full,
corrected dataset does not just add precision to the old numbers — it changes which 250
markets are analyzed at all, since the sample file only covered activity through
roughly the end of 2024 and substantially understated later markets' true volume. Some
findings below are directionally the same as an earlier version of this analysis;
several are materially different, or reverse in sign. Both are reported plainly; this
document does not force the new numbers to fit the old narrative.

## 1. Headline numbers, and why they look nothing like Cheng et al.'s

| | This analysis (proxy) | Cheng et al. (order book) |
|---|---|---|
| Episodes | 69,637 | 7 (single-market, in-game) |
| Markets | 250 (binary, all categories) | 3,042 (NBA only) |
| Analyzed-universe window | ~2.8 years (Sep 2023 – Jul 2026) | ~1 month |
| Detection threshold | \|price_sum − 1\| > 2 cents (trade prints) | Ask+Ask < $1.00 exactly (live quotes) |

The four-order-of-magnitude gap follows from the methodological adaptation (see
`METHODOLOGY.md`), not from Polymarket being tens of thousands of times less efficient
than the reference papers' NBA sample: a trade print is not a live quote, so two
historical prints can sum away from $1.00 by a couple of cents from ordinary bid-ask
bounce with nothing executable ever actually resting on the book; the 2-cent threshold
is deliberately looser than the papers' exact zero threshold to accommodate that noise;
and the analyzed sample spans nearly three years across all market categories, at much
higher trading frequency than the reference papers' one month of NBA games (see §2 for
just how much higher). This analysis and Cheng et al.'s answer two different questions
with two different instruments: this thesis measures price-efficiency noise as seen in
trade prints, not certified executable arbitrage — and, per §2 below, even that
description turns out to be more generous than the evidence fully supports.

## 2. The threshold sensitivity table now shows an actual cliff — a different finding than before

| threshold (¢) | episodes | markets w/ ≥1 | median duration (s) | total capped profit ($) |
|---|---|---|---|---|
| 0.5 | 327,732 | 250 | 26 | 292,665 |
| 1.0 | 310,866 | 246 | 28 | 285,361 |
| 1.5 | 74,042 | 241 | 28 | 138,486 |
| **2.0** | **69,637** | **239** | **28** | **133,500** |
| 3.0 | 23,732 | 234 | 28 | 76,092 |
| 5.0 | 6,863 | 222 | 26 | 40,131 |
| 7.5 | 2,815 | 203 | 27 | 25,121 |
| 10.0 | 1,506 | 180 | 27 | 17,930 |

An earlier, smaller-sample version of this document reported (and then corrected to
"not proof of anything") a perfectly smooth, cliff-free decay across this table. On the
full dataset, the curve is **not** smooth: episode count drops 76% between 1.0¢ and
1.5¢ (310,866 → 74,042), a far sharper break than the gentler decay on either side of
it. This is worth reporting as a genuinely different empirical shape, not a numbers
refresh of the old finding. A cliff is at least *consistent with* a real separation
somewhere between 1.0 and 1.5 cents — more consistent with "small noise below this
line, real dispersion above it" than the earlier smooth curve was — but this analysis
does not have a confirmed mechanism for it. Polymarket's price tick size was checked as
a candidate explanation (trade prices in this dataset carry three decimal places, i.e.
tenth-of-a-cent granularity) and does not obviously explain a break specifically between
10 and 15 ticks. A permutation/placebo test (shuffling timestamps within a market and
counting how many "episodes" appear from noise alone at each threshold) would be needed
to confirm this is signal rather than a coincidence of this particular market set;
neither that test nor a market-relative threshold is implemented here.

Compounding this: a flat, absolute 2-cent threshold still does not behave uniformly
across markets, though the magnitude of the effect is much smaller than an earlier,
smaller-sample version of this analysis found. Measuring the fraction of each market's
own *valid* states (spread observed AND usd_bottleneck ≥ $10, i.e. the same population
`detect_episodes` itself flags from) that get flagged at 2 cents, across the 15
highest-trade-count markets in the analyzed universe, gives:

| Market (condition_id, truncated) | n_trades | Valid states | Flagged @ 2¢ | Rate |
|---|---|---|---|---|
| 0x0b4cc3b7… | 209,399 | 5,960 | 0 | 0.0% |
| 0xd9fb1184… | 222,493 | 9,654 | 83 | 0.9% |
| 0xf2ce8d38… | 187,168 | 8,737 | 83 | 0.9% |
| 0x61ce3773… | 179,502 | 10,165 | 108 | 1.1% |
| 0x6d0e09d0… | 137,414 | 14,124 | 488 | 3.5% |
| 0xc5300759… | 136,153 | 8,402 | 360 | 4.3% |
| 0xd4bbf7f6… | 134,322 | 11,449 | 530 | 4.6% |
| 0x3488f31e… | 130,914 | 20,653 | 972 | 4.7% |
| 0x9352c559… | 181,210 | 9,612 | 549 | 5.7% |
| 0x306d10d4… | 156,746 | 16,567 | 948 | 5.7% |
| 0x43ec7852… | 174,073 | 22,361 | 1,534 | 6.9% |
| 0x924a2942… | 137,913 | 11,249 | 778 | 6.9% |
| 0x8ee2f164… | 147,434 | 18,012 | 1,480 | 8.2% |
| 0xabb86b08… | 128,316 | 17,234 | 1,432 | 8.3% |
| 0xa5ac4cdc… | 164,019 | 21,116 | 2,445 | 11.6% |

**This range (0.0%–11.6%) is much narrower than an earlier, smaller-sample version of
this analysis found (0.3%–58.0%, a roughly 190-fold spread including one 58% outlier
market)** — that extreme outlier does not reappear at this scale and was very plausibly
an idiosyncrasy of the smaller sample rather than a robust feature of Polymarket
generally. The qualitative point still holds, though more mildly: one of the fifteen
busiest markets in the entire analyzed universe (209,399 trades) never once crosses the
2-cent threshold, while the busiest-relative-rate market crosses it in roughly 1 of
every 9 valid states — still a meaningfully non-uniform picture, just not the dramatic
one previously reported. A market-relative threshold or a placebo test (as above) would
still be needed to validate the specific 2-cent cutoff; the honest description is "a
reasonable, round-number screening threshold," not "validated by the sensitivity table."

## 3. Duration: the imputed share is larger than before, and durations are much shorter

`duration_s` is only directly measured (`end_ts − start_ts`) when an episode spans more
than one flagged state; for a single-state episode there is no second timestamp to
measure against, so the code falls back to that market's own median gap between
unrelated state changes (`METHODOLOGY.md` §3.3, the "Dynamic Polling Fallback" analog).

| | Episodes | Share |
|---|---|---|
| Single-state (duration is imputed, not observed) | 48,429 | 69.5% |
| Multi-state (duration is directly measured) | 21,208 | 30.5% |

The imputed share is larger than an earlier, smaller-sample version of this analysis
found (64.9%), consistent with the full dataset's markets trading at much higher
frequency overall (see the trade-rate context in §6) — faster trading leaves less room
for a genuinely multi-state episode to form before the price moves on. Splitting the
duration percentiles by which group they come from:

| Percentile | All episodes (blended) | Observed only (multi-state) |
|---|---|---|
| Minimum | 1 | 1 |
| 25% | 13 | 8 |
| 50% (median) | 28 | 38 |
| 75% | 70 | 174 |
| 90% | 192 | 588 |
| 95% | 328 | 1,143 |
| 99% | 1,547 | 2,619 |
| Maximum | 36,864 (~10.2 h) | 36,864 (~10.2 h) |

Most percentiles shift substantially upward once restricted to genuinely observed
durations, as before — nearly triple at the 90th percentile — but **not uniformly at
every percentile this time**: the 25th percentile is actually *lower* for observed-only
episodes (8s) than for the blended figure (13s), because very short but genuinely
multi-state episodes exist in large numbers in this higher-frequency dataset. The
overall honest headline is unchanged in spirit: median duration is 38 seconds for
episodes where duration was actually measured, and 28 seconds once over two-thirds of
the sample is silently backfilled with each market's general trading frequency instead
— both figures are much shorter in absolute terms than an earlier, smaller-sample
version of this analysis reported (62s / 72s), reflecting a faster-moving market overall
rather than a methodology change. The single longest episode in the dataset (10.2 hours)
is a genuinely observed, multi-state episode, not an imputed one.

## 4. Profitability is retail-scale, right-skewed, and smaller in absolute terms than before

| percentile | capped profit ($100 budget) | uncapped profit |
|---|---|---|
| 25% | 0.75 | 0.75 |
| 50% (median) | 1.50 | 1.50 |
| 75% | 2.04 | 3.39 |
| 90% | 3.20 | 7.84 |
| 95% | 4.90 | 13.72 |
| 99% | 10.57 | 41.48 |
| max | 270.37 | 4,521.62 |

The typical (median) episode is worth $1.50 — retail scale, and if anything smaller than
an earlier, smaller-sample version of this analysis found ($2.00), consistent with the
threshold now being crossed by many more, typically smaller, faster-moving mispricings
(§2, §3) rather than a shift in what counts as mispriced. The distribution is still
heavily right-skewed (max more than two orders of magnitude above the median), but the
single largest episode is far smaller in absolute terms than before ($270.37 vs. an
earlier $907.99), and traces back to a different mechanism. Tracing this episode
(condition_id `0x4b78de44…`, 2026-02-13 06:25:57–06:26:11, 14 seconds, `max_abs_spread`
= 0.73) directly to its raw trades shows a market in the middle of an extremely fast,
extremely volatile repricing: both complementary tokens traded dozens of times within
the same one- and two-second windows, with prices swinging across most of the $0–$1
range (roughly $0.05 to $0.95) within under a minute. At the specific flagged instant,
one token's price had just moved sharply (from roughly $0.90 down toward $0.18–$0.22
within a handful of seconds) while its complementary token's most recent trade was
several seconds old, momentarily producing a large forward-filled spread before the
complement caught up. This is a genuinely different mechanism from an earlier,
smaller-sample version of this analysis, which found its largest outlier caused by one
side going fully stale for roughly 14 *minutes*; here, both sides are actively trading
throughout, and the artifact is instead a symptom of one-second timestamp resolution
being too coarse relative to how fast this specific market was repricing. Both
mechanisms point to the same underlying limitation from a different angle: forward-fill
state reconstruction can manufacture a large apparent mispricing whenever price
discovery on one side outruns the timestamp granularity available to synchronize it
against the other, whether that gap is measured in minutes or in single seconds. The
uncapped column separating from the capped column above the 75th percentile reflects the
$100 budget constraint beginning to bind, as in the reference papers.

## 5. Long versus short: still an asymmetry, now roughly 2.4-to-1 rather than 2-to-1

| direction | episodes (share) | median profit ($) | median duration (s) |
|---|---|---|---|
| long (price_sum < 1) | 49,348 (70.9%) | 1.52 | 28 |
| short (price_sum > 1) | 20,289 (29.1%) | 1.39 | 28 |

"Long" states outnumber "short" states by a wider margin than an earlier, smaller-sample
version of this analysis found (70.9%/29.1% vs. 65%/35%), and the two directions now
show identical median durations (28 seconds each), where they previously differed
(66s/56s). As before, a plausible mechanical explanation is staleness-direction
asymmetry under forward-filling rather than a genuine economic bias; this is reported as
an interesting pattern, not a firm claim, and the exact split should not be treated as a
stable, precisely-estimated economic constant given how much it moved between the
smaller sample and the full dataset.

## 6. Market concentration and the trading-activity relationship: a materially different picture

| Top N markets (of 250) | Share of total capped profit |
|---|---|
| 1 | 2.1% |
| 5 | 9.2% |
| 10 | 16.6% |
| 20 | 28.4% |
| 50 (20% of markets) | 55.1% |

239 of 250 markets (95.6%) register at least one episode — similar to before — and
concentration among the top markets is essentially unchanged (top-20% still capture
roughly 55–57% of total profit either way). What changed substantially is *which*
markets dominate, and what drives episode counts across them.

**The market universe itself shifted forward in time.** The analyzed universe now spans
2023-09-22 to 2026-07-20, and the busiest markets by both trade count and dollar volume
are overwhelmingly recent: the top-15 markets by trade count sustain 600 to over 6,400
trades *per day*, several over spans of only a few weeks (see the table in §2 — for
context, `0x6d0e09d0…` alone logs 137,414 trades across just 21.3 days, and
`0x924a2942…` logs 137,913 trades across 63.9 days). The single highest-volume market
in the sample (`0x3733a1b6…`) trades $190.9 million over just 29 days, from 2026-05-05
to 2026-06-04. Episode timing follows the same pattern: only 15.3% of all 69,637
episodes fall in Q3–Q4 2024 — the window an earlier, smaller-sample version of this
analysis found dominant and speculated was election-related — while the majority now
falls in 2025–2026 (11,737 episodes in 2024, 26,367 in 2025, 31,522 in the first seven
months of 2026 alone). **This dataset has no market-question or category metadata (see
`METHODOLOGY.md` §2), so unlike the earlier election-timing observation, this analysis
cannot identify what these newer high-volume markets are about, and does not
speculate.** The concentration finding itself is unchanged in kind — ranking by total
historical USD volume over a multi-year window surfaces a handful of very large,
short-lived, extremely high-frequency markets rather than a broad, representative
cross-section of "active Polymarket markets" — but the specific markets responsible, and
any narrative about *why*, have both changed, and should not be carried over from an
earlier version of this analysis.

**The relationship between trading activity and episode count is real but more modest
than previously reported, under every measure:**

| Measure | n_trades vs. n_episodes |
|---|---|
| Pearson r (raw counts) | 0.40 |
| Spearman ρ (rank) | 0.42 |
| Pearson r (log1p-transformed) | 0.36 |

An earlier, smaller-sample version of this analysis reported a raw Pearson r of 0.70;
the corrected figure of 0.40 is a materially weaker relationship, not merely a
recomputation. **The lifespan finding reverses sign.** That earlier version reported
(after its own correction) that a market's calendar lifespan (`span_days`) is
*negatively* associated with episode count, with a highly significant coefficient in a
multivariate regression. On the full dataset:

| Measure | span_days vs. n_episodes |
|---|---|
| Pearson r | 0.12 (not significant, p = 0.06) |
| Spearman ρ | 0.24 (significant, p < 0.001) |
| Multivariate log-log regression coefficient on span_days, controlling for log(n_trades) and log(total_usd_volume) | −0.066, t = −0.38 (not significant) |

The sign of the simple correlation flips from negative to positive, and the previously
highly significant negative regression coefficient (t = −7.76) is not significant at all
here (t = −0.38). In the same regression (R² = 0.21), `total_usd_volume`'s coefficient
is now significant (55.1, t = 2.10) — the opposite of the earlier finding, where volume's
effect vanished once trade count was included. **This should be read as a genuine change
in finding, not an update of the same conclusion**: on the full dataset, both how much a
market trades and how much dollar volume it does are independently associated with more
detected episodes, and a market's age or lifespan carries no robust independent
association either way. This does not overturn the broader concentration story above
(a small number of very active, very high-volume markets still generate a
disproportionate share of episodes), but the specific mechanism — and the earlier
"shorter-lived markets generate more episodes" claim — does not survive on the larger,
corrected dataset and should not be repeated.

## 7. Episodes are not independent draws — the clustering finding strengthens

Pooling all 69,637 episodes to compute medians, percentiles, and the concentration table
above implicitly treats each one as an independent observation. Checking this directly:
computing a Fano factor (variance-to-mean ratio of episodes-per-day; equal to 1 for a
memoryless/Poisson arrival process) per market with sufficient history (span ≥ 7 days
and at least 2 episodes; 179 of 250 markets qualify) gives a **median of 21.3 and a mean
of 37.6**, with **84% of markets showing a Fano factor above 5** and **71% above 10** —
even more decisive evidence of bursty arrival than an earlier, smaller-sample version of
this analysis found (median 11.5, 72% above 5). Separately, **11.6% of all episodes
(8,082 of 69,637)** are a same-direction episode starting within 30 seconds of the
previous one ending in the same market (up from 7.2%), consistent with a meaningful
minority of "episodes" being one continuous mispricing mechanically split into two —
and consistent with the full dataset's markets simply cycling through flagged states
faster overall (§3).

This does not overturn the qualitative story, but it means the *effective* sample size
behind every pooled statistic in this document (medians, the concentration table, the
correlations above) is materially smaller than N = 69,637 suggests, more so than an
earlier, smaller-sample version of this analysis already cautioned. This is a distinct
statistical caveat from the trading-activity relationship in §6 (that one is about *what
drives* episode counts across markets; this one is about *whether episodes within a
market* can be treated as independent once detected).

## 8. What "capped/uncapped profit" can honestly claim to represent

Three conceptual limits on the profit metrics, beyond the "not certified executable
arbitrage" framing already used throughout — the first two carried over from an earlier
version of this analysis, the third new to this revision:

1. `bottleneck_shares` (the basis for both profit figures) is the size of a specific
   historical trade between two other counterparties — a quantity of shares that
   already changed hands once. Treating it as available to a third, hypothetical
   arbitrageur at a later, chosen state implicitly assumes that quantity could change
   hands a second time, for free, with a different party.
2. Sizing profit at the single most-mispriced state within an episode (the papers'
   "One-Shot" convention, §3.3 of `METHODOLOGY.md`) means the reported profit is the
   best point available anywhere in the episode *in hindsight* — a real-time trader
   observing the first flagged state has no way to know whether the mispricing will
   deepen, resolve immediately, or reverse. This is a mild look-ahead assumption on the
   profit side of the estimate, distinct from the liquidity-side assumption above.
3. **No trading fees, gas costs, or execution slippage beyond the modeled bottleneck are
   subtracted anywhere in this pipeline** (`METHODOLOGY.md` §2, point 5). Both profit
   figures are gross, not net, of whatever it would actually cost to capture the
   mispricing on-chain. This is a real, unquantified gap in this analysis — the dataset
   used here has no fee schedule or gas-price data from which to estimate it — and
   should be listed alongside, not folded into, the two assumptions above.

None of these change the reported numbers, but all three mean `capped_profit_usd` should
be read as an optimistic, pre-cost upper bound on what a real-time trader could
plausibly have captured, not as a realized or realizable P&L figure.

## 9. Bottom line — suggested framing for the thesis

> "Trade-price sum-to-1 deviations are common (69,637 detected across 250 markets,
> spanning nearly three years of the fullest available trade ledger) and retail-scale in
> the typical case (median $1.50, gross of any trading fees, gas costs, or execution
> slippage, which this analysis does not model), consistent with the reference papers'
> picture of a market that is efficient in the typical case but not frictionless.
> However, several findings limit how literally the headline numbers should be read, and
> some reverse conclusions drawn from an earlier, smaller sample of this same dataset:
> over two-thirds of reported episode durations are imputed from a market's general
> trading cadence rather than directly observed; the sensitivity table shows an actual
> cliff in episode count between 1.0 and 1.5 cents rather than a smooth decay, whose
> mechanism is not yet confirmed; the largest profit outliers trace to sub-minute
> repricing events where trade-timestamp resolution could not keep pace with genuine
> volatility, not to a single mechanism as previously reported; episodes cluster in
> bursts within markets (Fano factor commonly above 20) more strongly than previously
> found; and both a market's trade count and its dollar volume, but not its calendar
> lifespan, are associated with how many episodes it generates — the opposite of an
> earlier finding that lifespan was the more significant driver. The dataset's most
> active markets are also heavily concentrated in the final year of the sample window,
> for reasons this analysis cannot identify without market-category metadata. Together,
> these findings mean the reported counts should be read as a noisy, gross-of-costs
> upper bound on genuine mispricing frequency — and one whose specific numbers shifted
> meaningfully once a data-completeness gap (a second exchange contract silently
> excluded from an earlier version of this analysis) was found and corrected, which is
> itself worth stating plainly rather than only the caveats that were visible from the
> smaller sample."

That paragraph — or your own version of it — is the honest, audited bridge between
"here are 69,637 episodes" and "here is exactly how much weight that number can bear,"
including being explicit that this revision's numbers differ from an earlier version of
this analysis for a data-completeness reason, not only a sample-size one.
