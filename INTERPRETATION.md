# Interpreting the results

This is a Results/Discussion write-up for the top-250-market run (`output/`, threshold =
0.02, min-trades = 50, max-staleness = 3600s). Numbers below are computed directly from
`output/episodes.csv`, `output/top_markets.csv`, `output/sensitivity.csv`, and several
ad-hoc queries against `trades0.parquet` (documented inline where used). See
`METHODOLOGY.md` first if you haven't — this builds on the adaptation explained there.

**Note on corrections (read this first):** an independent adversarial code/methodology
audit was run against this analysis after the first version of this document was written.
It found and fixed one real bug — `polymarket_arbitrage/detection.py` used the wrong
capital-cost divisor for "short" (mint-and-sell) episodes when computing capped profit,
understating it for 36% of short episodes. All numbers below reflect the corrected code
(`total_capped_profit_usd` moved from $106,763.19 to $108,205.70, +1.35%). The audit also
surfaced several statistical caveats that were not in the original version of this
document — these are integrated below (§3, §6, §7) rather than bolted on separately,
since they materially change how confidently some of the headline numbers can be stated.

## 1. Headline numbers, and why they look nothing like Cheng et al.'s

| | This analysis (proxy) | Cheng et al. (order book) |
|---|---|---|
| Episodes | 40,666 | 7 (single-market, in-game) |
| Markets | 250 (binary, all categories) | 3,042 (NBA only) |
| Sample window | ~2 years (Nov 2022 – Dec 2024) | ~1 month |
| Detection threshold | \|price_sum − 1\| > 2 cents (trade prints) | Ask+Ask < $1.00 exactly (live quotes) |

The three-order-of-magnitude gap follows from the methodological adaptation (see
`METHODOLOGY.md`), not from Polymarket being thousands of times less efficient than the
reference papers' NBA sample: a trade print is not a live quote, so two historical prints
can sum away from $1.00 by a couple of cents from ordinary bid-ask bounce with nothing
executable ever actually resting on the book; the 2-cent threshold is deliberately looser
than the papers' exact zero threshold to accommodate that noise; and the sample spans
roughly two years across all market categories rather than one month of NBA games. This
analysis and Cheng et al.'s answer two different questions with two different instruments:
this thesis measures price-efficiency noise as seen in trade prints, not certified
executable arbitrage — and, per §2 below, even that description turns out to be more
generous than the evidence fully supports.

## 2. The threshold isn't doing the work the original sensitivity table implied — a correction

| threshold (¢) | episodes | markets w/ ≥1 | median duration (s) | total capped profit ($) |
|---|---|---|---|---|
| 0.5 | 99,856 | 248 | 64 | 146,784 |
| 1.0 | 94,514 | 246 | 64 | 144,106 |
| 1.5 | 42,744 | 241 | 62 | 110,867 |
| **2.0** | **40,666** | **241** | **62** | **108,206** |
| 3.0 | 20,135 | 232 | 64 | 81,237 |
| 5.0 | 7,123 | 222 | 74 | 51,680 |
| 7.5 | 3,059 | 204 | 84 | 35,313 |
| 10.0 | 1,836 | 194 | 90 | 27,524 |

The original version of this document argued that the smooth, cliff-free decay above was
"the sign you want" — evidence that 2 cents isn't an arbitrary pick. **That inference does
not hold up and has been corrected.** A smooth monotonic decay in count-vs-cutoff is
exactly what you would *also* see from pure heavy-tailed noise with no real signal/noise
separation at all: nothing about a heterogeneous cross-section of 250 markets with
different noise floors guarantees a cliff would appear even if 2 cents were arbitrary. The
sensitivity table shows what it can show — that results aren't a knife-edge artifact of one
specific number — but it cannot, by itself, establish that 2 cents specifically separates
real mispricing from noise.

Compounding this: a flat, absolute 2-cent threshold does not behave uniformly across
markets. Measuring the fraction of each market's own *valid* states (spread observed AND
usd_bottleneck ≥ $10, i.e. the same population `detect_episodes` itself flags from) that
get flagged at 2 cents, across the 15 highest-trade-count markets in the sample, gives:

**Correction**: an earlier version of this table computed the denominator without the
$10 liquidity filter, which understated several rows (most severely the 15th row, originally
reported as 2.7% instead of the correct 58.0%). The table below uses the filter
consistently, matching `detect_episodes`'s own definition of "valid."

| Market (condition_id, truncated) | n_trades | Valid states | Flagged @ 2¢ | Rate |
|---|---|---|---|---|
| 0xbd3ed58e… | 66,419 | 1,154 | 4 | 0.3% |
| 0x1f1d2d92… | 31,428 | 545 | 3 | 0.6% |
| 0xbe14bea1… | 41,897 | 640 | 19 | 3.0% |
| 0x87d67272… | 34,016 | 6,252 | 734 | 11.7% |
| 0x7fd6b916… | 44,289 | 8,236 | 1,098 | 13.3% |
| 0xb803598e… | 102,341 | 21,203 | 2,875 | 13.6% |
| 0xd1e760f5… | 48,366 | 7,989 | 1,129 | 14.1% |
| 0x5401278f… | 50,619 | 7,032 | 1,031 | 14.7% |
| 0x54a1d0da… | 47,206 | 5,247 | 778 | 14.8% |
| 0x9c66114d… | 70,733 | 9,988 | 1,570 | 15.7% |
| 0x70de1b06… | 29,315 | 7,258 | 1,158 | 16.0% |
| 0x7d72074a… | 37,778 | 8,269 | 1,513 | 18.3% |
| 0xa5ac4cdc… | 47,372 | 4,940 | 1,046 | 21.2% |
| 0x393f8148… | 30,676 | 7,012 | 1,788 | 25.5% |
| 0x2c2dc19e… | 29,231 | 679 | 394 | 58.0% |

A roughly 190-fold spread (0.3% to 58.0%) among markets with broadly similar trade counts,
not a smooth gradient — one market (`0x2c2dc19e…`) is a clear outlier at 58%, not a gentle
extension of the others. A flat cent amount is not equivalent across markets with different
intrinsic price-noise scales, and a market-relative threshold (e.g. a percentile of that
market's own historical spread) or a placebo test (shuffle timestamps within a market, count
how many "episodes" 2 cents manufactures from pure noise) would be needed to actually
validate the specific cutoff —
neither is implemented here. This doesn't overturn the qualitative finding that looser
thresholds simply find more of the same kind of thing, but it does mean 2 cents should be
described as "a reasonable, round-number screening threshold," not as "validated by the
sensitivity table," which is a claim this analysis cannot support as currently designed.

## 3. Duration: the headline "median 62s" is two-thirds imputed, not observed

This is the single most consequential correction. `duration_s` is only directly measured
(`end_ts − start_ts`) when an episode spans more than one flagged state; for a single-state
episode there is no second timestamp to measure against, so the code falls back to that
market's own median gap between unrelated state changes (`METHODOLOGY.md` §3.3, the
"Dynamic Polling Fallback" analog). Checking how often that fallback actually fires:

| | Episodes | Share |
|---|---|---|
| Single-state (duration is imputed, not observed) | 26,374 | 64.9% |
| Multi-state (duration is directly measured) | 14,292 | 35.1% |

Two-thirds of all "episodes" report a *typical trading cadence for that market*, not the
*measured lifetime of that specific mispricing*. Splitting the duration percentiles by
which group they come from:

| Percentile | All episodes (as previously reported) | Observed only (multi-state) |
|---|---|---|
| Median | 58s (imputed) / **62s (blended)** | **72s** |
| 90% | 472s | 900s |
| 95% | 876s | 1,538s |
| 99% | 2,340s | 2,935s |

Every percentile shifts up substantially — nearly double at the 90th and 95th — once
restricted to episodes with an actually-measured duration. The imputed values aren't random
noise around the true value; they systematically *understate* it, because a market's
typical trading cadence is necessarily shorter than the lifetime of the specific,
filter-surviving mispricings this analysis cares about. **The honest headline is: median
duration is 72 seconds for the episodes where duration was actually measured, and 62
seconds when two-thirds of the sample is silently backfilled with each market's general
trading frequency instead.** Both figures are reported here so neither the original,
overstated-precision framing nor the corrected one is left implicit.

## 4. Profitability is retail-scale and heavily right-skewed

| percentile | capped profit ($100 budget) | uncapped profit |
|---|---|---|
| 25% | 0.97 | 0.97 |
| 50% (median) | 2.00 | 2.00 |
| 75% | 3.00 | 4.71 |
| 90% | 5.00 | 11.76 |
| 95% | 7.18 | 20.82 |
| 99% | 17.22 | 69.00 |
| max | 907.99 | 6,700.00 |

The typical (median) episode is worth about $2 — retail scale, consistent with the
reference papers' own repeated finding. The mean ($2.66 capped / $6.40 uncapped) sits well
above the median, and the max is two to three orders of magnitude above it. However, **the
audit traced the single largest episode in the dataset (the $907.99 one) directly back to
raw trades, and it is not a genuine two-sided mispricing**: one token's price collapsed
across several rapid trades (0.990 → 0.320 → 0.088) over roughly 14 minutes while its
complementary token had zero trades in that entire window — its price was simply
forward-filled from a much earlier trade — and the price reverted toward $1.00 within
minutes once the stale side traded again. This same pattern (one side whipsaws, the other
is stale, reversion follows) was confirmed in every top-tail episode independently
inspected. This means the profit tail should be read as "a small number of single-sided
price-whiplash artifacts against a stale complementary quote," not as "large, liquid
two-sided mispricings" — a materially more specific and more honest characterization than
the original framing of this section, which only invoked the generic "trade print ≠ live
quote" caveat without naming this specific mechanism.

## 5. Long versus short: an asymmetry worth flagging, not over-claiming

| direction | episodes (share) | median profit ($) | median duration (s) |
|---|---|---|---|
| long (price_sum < 1) | 26,287 (65%) | 2.00 | 66 |
| short (price_sum > 1) | 14,379 (35%) | 1.83 | 56 |

"Long" states outnumber "short" states roughly two to one. As before, a plausible mechanical
explanation is staleness-direction asymmetry under forward-filling rather than a genuine
economic bias, and this is reported as an interesting pattern, not a firm claim.

## 6. Market concentration, the trading-activity confound, and two corrected statistics

| Top N markets (of 250) | Share of total capped profit |
|---|---|
| 1 | 2.6% |
| 5 | 11.0% |
| 10 | 19.0% |
| 20 | 31.2% |
| 50 (20% of markets) | 56.9% |

241 of 250 markets (96%) register at least one episode, but the top 20% of markets by
profit account for 57% of the total. As previously reported, a market's total trade count
correlates with its episode count — but the originally-reported r = 0.70 (Pearson, on raw
counts) overstates this relative to measures better suited to a heavily right-skewed
count variable:

| Measure | n_trades vs. n_episodes |
|---|---|
| Pearson r (raw counts) | 0.70 |
| Spearman ρ (rank) | 0.51 |
| Pearson r (log1p-transformed) | 0.46 |

The relationship is real under every measure, but a handful of extreme-leverage markets (the
2024-election-adjacent ones, see below) do disproportionate work in the raw Pearson figure.

**A factual correction to the previous version of this document**: it stated that a
market's calendar lifespan (`span_days`) is "essentially uncorrelated" with episode count
(Pearson r = −0.14). That is technically true for raw Pearson but does not survive better-
suited tests, and the corrected reading **strengthens**, rather than weakens, the sample-
concentration concern below:

| Measure | span_days vs. n_episodes |
|---|---|
| Pearson r | −0.14 |
| Spearman ρ | **−0.31** (moderate, not "essentially uncorrelated") |
| Multivariate log-log regression coefficient on span_days, controlling for log(n_trades) and log(total_usd_volume) | **−0.0058, t = −7.76** (highly significant) |

In that same regression, `total_usd_volume`'s own coefficient becomes statistically
insignificant (t = 0.35) once trade count is included — i.e. **trade count, not dollar
volume, is the real driver of detected episodes**, and dollar volume's apparent effect in a
simple bivariate read is confounded through trade count. And **shorter-lived markets
generate significantly more episodes even after controlling for how much they trade** —
the opposite of "essentially uncorrelated." This is not a case where a more rigorous test
weakens the thesis's argument; it directly supports the concentration story below with a
sharper, multivariate result instead of a single raw correlation.

**The concentration finding itself, updated**: the five highest-volume markets in the
sample trade almost entirely within a single, narrow window in 2024; the single highest-
profit market's entire $12.5 million of volume falls within November 2024 (the month of the
U.S. presidential election), and 91.85% of all 40,666 episodes occur in Q3–Q4 2024 alone.
Ranking markets by total historical USD volume over a two-year window surfaces a small
number of very large, short-lived, plausibly election-related event markets, not a broad,
representative cross-section of "active Polymarket markets" — and the corrected regression
above shows this concentration is not an incidental byproduct of how volume was measured,
it is a structural feature of which markets generate detectable episodes at all.

## 7. Episodes are not independent draws — a clustering caveat not previously stated

Pooling all 40,666 episodes to compute medians, percentiles, and the concentration table
above implicitly treats each one as an independent observation. Checking this directly:
computing a Fano factor (variance-to-mean ratio of episodes-per-day; equal to 1 for a
memoryless/Poisson arrival process) per market with sufficient history gives a **median of
11.5 and a mean of 27.5** across 207 markets, with **72% of markets showing a Fano factor
above 5** and **55% above 10** — decisive evidence that episodes arrive in bursts
concentrated on specific days within a market, not at a steady rate. Separately, **7.2% of
all episodes (2,928 of 40,666)** are a same-direction episode starting within 30 seconds of
the previous one ending in the same market — consistent with a meaningful minority of
"episodes" being one continuous mispricing mechanically split into two by a single momentary
dip below the threshold, rather than two independent events.

This does not overturn the qualitative story, but it means the *effective* sample size
behind every pooled statistic in this document (medians, the concentration table, the
correlations above) is materially smaller than N = 40,666 suggests, and precise-sounding
numbers should be read with that in mind. This is a distinct statistical caveat from the
trading-activity confound in §6 (that one is about *what drives* episode counts across
markets; this one is about *whether episodes within a market* can be treated as independent
once detected) and was not stated in the original version of this document.

## 8. What "capped/uncapped profit" can honestly claim to represent

Two additional conceptual limits on the profit metrics, beyond the "not certified executable
arbitrage" framing already used throughout: first, `bottleneck_shares` (the basis for both
profit figures) is the size of a specific historical trade between two other counterparties
— a quantity of shares that already changed hands once. Treating it as available to a third,
hypothetical arbitrageur at a later, chosen state is a stronger assumption than simply "we
lack full order-book depth so we approximate with fill size" (as this was previously
framed); it implicitly assumes that quantity could change hands a second time, for free,
with a different party. Second, sizing profit at the single most-mispriced state within an
episode (the papers' "One-Shot" convention, §3.5 of `METHODOLOGY.md`) means the reported
profit is the best point available anywhere in the episode *in hindsight* — a real-time
trader observing the first flagged state has no way to know whether the mispricing will
deepen, resolve immediately, or reverse, so this is a mild look-ahead assumption on the
profit side of the estimate, distinct from the liquidity-side assumption above. Neither of
these change the reported numbers, but both mean "capped_profit_usd" should be read as an
optimistic upper bound on what a real-time trader could plausibly have captured, not as a
realized or realizable P&L figure.

## 9. Bottom line — suggested framing for the thesis

> "Trade-price sum-to-1 deviations are common (40,666 detected across 250 markets) and
> retail-scale in the typical case (median $2, corrected for a capital-cost bug that
> understated short-episode profit by up to 42% for the single worst-affected episode,
> median 2.8% across all affected episodes), consistent with the reference papers'
> picture of a market that is efficient in the typical case but not frictionless. However,
> several findings limit how literally the headline numbers should be read: roughly
> two-thirds of reported episode durations are imputed from a market's general trading
> cadence rather than directly observed, and the genuinely observed durations are
> substantially longer (median 72s, not 62s); the largest profit outliers are traceable to
> single-sided price whiplash against a stale complementary quote rather than genuine
> two-sided mispricing; episodes cluster in bursts within markets (Fano factor commonly
> above 10) rather than arriving independently; and a market's raw trade count — not its
> dollar volume or its calendar lifespan — is the dominant, and likely confounding, driver
> of how many episodes it generates, more strongly so than a simple correlation coefficient
> initially suggested. Together with the known concentration of the highest-volume markets
> in a narrow window in late 2024 (plausibly the U.S. election), these findings mean the
> reported counts should be read as a noisy, upper-bound proxy for genuine mispricing
> frequency — considerably noisier than the headline numbers alone would suggest — rather
> than a precise measurement."

That paragraph — or your own version of it — is the honest, audited bridge between "here
are 40,666 episodes" and "here is exactly how much weight that number can bear," which is
what a reviewer familiar with the reference papers, or a thesis committee, will be looking
for.
