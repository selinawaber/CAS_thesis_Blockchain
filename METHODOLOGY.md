# Methodology: CAS Blockchain UZH Selina Waber: a trade-price arbitrage analysis for Polymarket

This note documents how I wrote the code  `polymarket_arbitrage/` and what my methods/statisitcs were. I basically tried to adapts the methodology of
two reference papers Cheng et all (2026) and Sanguillo et all (2025) as close as possible. Due to the scope of this Thesis the limited resoucres for computing power on my laptop and the limited time resoucres I only compread the 3 papers listed below and I limited my whole research on the papers below. So one can say my whole scope was to adapt and reproduce the methods and results from thoese 3 papers. 

Reference papers (both on the Desktop):
- Cheng, Yang & Zou (2026), *Arbitrage Analysis in Polymarket NBA Markets* 
- Yang (2026), *An Empirical Analysis of Arbitrage and Insider Trading on Polymarket NBA
  Markets* 
- Saguillo, Ghafouri, Kiffer & Suarez-Tangil (2025), *Unravelling the Probabilistic
  Forest: Arbitrage in Prediction Markets* 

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

The full `trades.parquet` (`SII-WANGZJ/Polymarket_data` on Hugging Face, 1,028,646,108
rows) is a **trade-fill ledger**: one row per executed match between a maker and a
taker, with columns `timestamp, block_number, transaction_hash, log_index, contract,
market_id, condition_id, event_id, maker, taker, price, usd_amount, token_amount,
maker_direction, taker_direction, nonusdc_side, asset_id`. (A smaller
sample, `trades0.parquet`, was used for early development and is still useful for quick
smoke-testing, but every number in this document and in `output/` is now computed from
the full file via `data.load_and_select_liquid_markets`, which pushes the filtering down
into DuckDB rather than loading the file whole — see §4.)

Four properties of this data drove every methodological choice below:

1. **No bid/ask, only trade prints.** `price` is the price at which a trade actually
   executed — it is not a live two-sided quote. There is no way to reconstruct "the
   best ask right now" from fills alone.


2. **No market-type or category metadata.** There is no question text, sport, or
   market-type (Moneyline/Spread/Total) field, and no way to identify which markets
   belong to the same real-world event in a structured way beyond the opaque
   `event_id`. Combinatorial arbitrage (Moneyline vs. Spread) in the
   reference papers depends entirely on knowing that relationship, so it is **out of
   scope** for this dataset!!!!!!!!!!!!!!!


3. **Four exchange contracts, not two.** 

  The problem: I originally thought Polymarket's "Yes/No" markets only ever used one smart contract, called CTF_EXCHANGE. Turns out there are actually two versions of it, because Polymarket switched to a new contract (CTF_EXCHANGE_V2) on 2026-04-28. My code was only looking at the old one, CTF_EXCHANGE, so it was blind to everything that happened after the switch — that's 27% of all the trades in the dataset, and basically all of the most recent activity, since after the switch nothing uses the old contract anymore.

  How I fixed: The last trade on the old contract and the first trade on the new one are only 16 minutes apart — that's a clear, one-time cutover, not two contracts running in parallel for a while. And the row counts of all four contract types add up exactly to the whole file, so I'm not missing some fifth thing either. I did check the row counts in my funciton. So I just included both CTF_EXCHANGE and CTF_EXCHANGE_V2 as "the same kind of market," and merged their trades together. therefore I pooled `CTF_EXCHANGE` and  `CTF_EXCHANGE_V2` together as one "standard binary exchange" population `data.CTF_BINARY_CONTRACTS`

  How I checked: Each market has two sides — token1 and token2 in the data. Before merging the old and new contract's data, I needed to make sure token1 in the old contract is still the same actual token as token1 in the new contract for the same market (and not accidentally swapped). I checked this for every one of the 8,034 markets that traded on both contracts, and it held perfectly every time — zero mix-ups. So merging them is safe: I'm not accidentally combining two different tokens' prices into one. The check was the following: `nonusdc_side` maps to the same `asset_id` under both contract versions for every one of the 8,034 `condition_id`s that traded on both (verified empirically, zero mismatches) — i.e. a market's "token1"/"token2" identity survives the migration, so forward-filling a price series across the cutover does not silently splice together two different tokens.

  Within the pooled `CTF_EXCHANGE` + `CTF_EXCHANGE_V2` population, every `condition_id` still maps its two `asset_id`s 1:1 onto `nonusdc_side ∈ {token1, token2}` with no crossover (verified empirically — see `data.filter_binary_ctf_markets`).

  Out of Scope: Categorical Markets: The NEGRISK_CTF_EXCHANGE contracts are a different, unrelated thing — multi-outcome markets, not Yes/No — and stay excluded either way, old or new version.




4. **`timestamp` is a block timestamp, not a per-trade clock.** 
  
  Background: blockchain transactions get grouped into "blocks," and every trade in the data only records which block it happened in — not a precise time within that block. So if two trades land in the same block, they get the exact same timestamp in the data, even though one technically happened microseconds before the other on-chain.

  Why that's a problem here: my code needs one price per token per moment in time. If two trades on the same side of a market (e.g. two token1 trades) share a timestamp because they landed in the same block, I can only keep one of them as "the" price at that instant — the other gets thrown away.

    How often this actually happens: I checked, across all 250 markets I analyze (11.65 million trades total), and 57% of all trades share their timestamp with at least one other trade on the same side of the same market. That's a lot higher than I expected from an earlier, smaller test (which suggested only ~25%) — it's higher here because the busiest markets in the full dataset trade extremely fast (some do 6,000+ trades a day for weeks straight), so lots of trades land in the same block just from sheer speed.

  Why this matters, not just as a technicality: these aren't rare, throwaway duplicate trades — the single worst case is one block containing 750 separate trades, all getting collapsed down to just 1. That's real trading activity being discarded, which affects how I estimate market liquidity and trade sizes (Section 3.3). This isn't a bug in my code — it's a genuine limitation of how the blockchain data is timestamped — but it's a limitation big enough that the thesis needs to actually state the number (57%, worst case 750-in-one-block), not just mention in passing that "this can happen."

  56.9% of raw trade rows (6,635,983 of 11,653,040) share a `(condition_id, timestamp, side)` key with at least one other row and are collapsed into one 
  
   This is a structural property of block-level timestamping. 


5. **No trading fees, gas costs, or execution slippage are modeled anywhere in this
   pipeline.** `capped_profit_usd` and `uncapped_profit_usd`  are gross of any
   cost!!! The profit numbers my code reports (capped_profit_usd and uncapped_profit_usd) are before costs — they don't subtract anything it would actually cost to execute the trade in real life.

  What's missing, specifically:
  Trading fees Polymarket might charge
  Gas fees — the blockchain transaction cost for actually minting/redeeming the tokens and swapping them
  Slippage — the code assumes you could trade at exactly the last historical price, for exactly the size of that one historical trade, and no worse. In reality, trying to actually execute would likely move the price against you at least a little beyond that.

  Why I'm flagging this as its own separate point: I already say elsewhere in the doc that these profit numbers are an "optimistic upper bound" — but that earlier caveat is about a different issue (whether the trade size / liquidity assumption is realistic). This one is about costs, which is independent: even in the best case, where the mispricing is 100% real and exactly as tradeable as the code assumes, you'd still walk away with less money than the reported number once you pay fees and gas.

  Why I can't just estimate and subtract it: I don't have the data I'd need to do that — no record of Polymarket's fee schedule, no record of what gas cost on the Polygon blockchain at the time of each trade. So instead of guessing, I'm stating plainly that this cost exists and isn't accounted for, rather than letting the reader assume the profit numbers are close to "real" take-home profit.


## 3 My Adaption/Method

Because we cannot observe live bid/ask, we treat the **most recently traded price of
each outcome token as a proxy for its current price**, and look for moments where the
two complementary tokens' proxy prices sum away from $1.00. 

I tried to follow Saguillo et al. (2025) here — which contrast against Cheng et al. for using executed-trade data instead of order-book snapshots.

!!!!!!!!!!!!! This should be stated explicitly in the thesis: we
are measuring a **price-efficiency / mispricing signal**, not a certified,
immediately-executable arbitrage bound the way Level-1 quotes would give.!!!!!!!!!!!

###  3.1 State reconstruction (`detection.build_unified_price_series`)


The problem being solved: a binary market has two tokens — say "Yes" and "No." Each trades independently, and they don't necessarily trade at the same moments. So at any given instant, I might know the last price of "Yes" but not have a matching, same-instant price for "No." To check whether Yes-price + No-price sums to $1, I need some price for both, at the same time.


This is a direct adaptation of two techniques from the reference papers:

Fix #1 — borrowing "Yang's Unified State Machine": in the original paper, this technique was used to line up two different markets (like a Moneyline bet and a Spread bet on the same game) that update at different times. I'm reusing the same trick, but instead of lining up two different markets, I line up the two tokens of one market against each other. Concretely: I take every timestamp either token traded at, combine them into one master timeline, and for any timestamp where a token didn't just trade, I carry forward its most recent known price ("forward-fill"). That way, at every point on the timeline, I have a price for both tokens to add together — even if only one of them just traded.

The risk this creates, and fix #2 — the "Trust Ceiling": carrying a price forward is fine for a few seconds or minutes, but if a token hasn't traded in, say, 5 hours, treating that old price as still "current" is misleading — the market may have moved on completely. So I cap it: if more than max_staleness_s (1 hour, by default) has passed since a token's last actual trade, I stop trusting that carried-forward price and treat it as unknown instead of pretending it's still valid. The original papers did something similar but with a schedule that depended on game phase (looser before/after a game, tighter during it); since I have no concept of "game phase" here, I just use one fixed 1-hour cutoff, and I made it an adjustable setting so I can test whether the results are sensitive to that choice.

One more Problem block-timestamp issue: if two trades on the same token land at the exact same timestamp (because they were in the same blockchain block), I can only carry forward one price for that instant — so I keep whichever trade appears last in the data for that moment. That's a practical necessity given the data only has one timestamp per block, but it does mean the price/size I end up using for that instant isn't necessarily the trade that mattered most economically (e.g. the biggest one) — just the one that happened to be recorded last.

Summary:

  1)  `T_U = T_token1 ∪ T_token2`, the union of both tokens'
  trade timestamps, 

  2) forward-fill (`ffill`) each token's last traded price onto
  `T_U`. This mirrors both papers' *within-market* state alignment (§3.1.3 in Cheng et
  al., §A.2) and Yang's *cross-market* forward-fill (§4.2.2) at once, since in our
  setting the "two markets" being aligned are the two outcome tokens.
  
  3) the papers cap how long a stale order-book state can be credited as still valid, so an exchange outage isn't mistaken for an hours-long arbitrage. I adapted this as `max_staleness_s`: once more
  than `max_staleness_s` seconds have elapsed since a token's own last trade, its
  forward-filled price is masked back to `NaN` rather than projected indefinitely. The
  papers use a game-phase-dependent ceiling (1800s pre/post-game, 300s in-game); I
  have no game-phase concept, so I used one flat parameter (default 3600s = 1 hour),
  exposed via `--max-staleness-s` so its sensitivity can be checked.

  4) When two same-side trades share a block timestamp, they are collapsed
  via `groupby(timestamp).last()` before the forward-fill step, keeping only the
  chronologically-last row in the source file for that instant. This is a necessary
  simplification given block-level timestamp granularity, but it means the price/size
  credited to a collapsed instant is not necessarily the economically most significant
  trade that occurred then — see §2 for the measured magnitude of this effect.

### 3.2 Flagging and filters (`detection.detect_episodes`)


The basic check: at every moment on the combined timeline, add the two tokens' prices together (price_sum) and see how far that is from $1.00 (spread). If Yes+No should always equal $1, any deviation is a potential mispricing.

`|spread| > threshold` (default 0.02, i.e. 2 cents)
Why 2 cents, not exactly $0?  
The original papers could use a strict "anything other than exactly $1.00 counts" rule, because they were working with live, tradeable quotes — if the book shows $1.00 isn't exactly met, that's real. I'm working with past trade prices, though, which naturally wobble around a bit even in a healthy, non-mispriced market (buyers and sellers don't trade at literally identical prices second to second). So flagging every tiny deviation would just be flagging normal noise, not real mispricing. I use a 2-cent buffer instead, and I made it adjustable so I could test how sensitive the results are to that specific choice.

Testing that choice — and what I found when I actually tried it on the full dataset: My first instinct was: if I try looser and stricter thresholds and the number of flagged cases changes smoothly (no sudden jump), that's reassuring — it suggests 2 cents isn't some arbitrary, lucky cutoff. But that reasoning turns out to be weaker than it sounds: pure random noise can also produce a smooth curve, so "smooth" doesn't actually prove the threshold is meaningful. When I reran this on the full dataset, though, I found something more interesting: there's an actual sharp cliff between 1.0 cent and 1.5 cents — tightening the threshold by just half a cent drops the number of flagged cases by 76%. That's a real, sudden break, not a smooth slope. That's a good sign something real might be happening right around there, though I can't yet say exactly why (I checked whether it's just a rounding artifact of Polymarket's price granularity, but that doesn't seem to explain it). To actually prove it's meaningful rather than a coincidence, I'd need to run a test that shuffles the data around and checks how many "fake" mispricings a random shuffle would produce at the same threshold — I haven't done that yet, so this remains an open question, not a settled one.

Does one flat threshold work equally well for every market? Not quite. I checked, for the 15 markets with the most trades, what fraction of their legitimately-tradeable moments actually get flagged at 2 cents. It ranges from 0% (never flagged) to 11.6% (flagged about 1 in 9 times) — so a flat cent-based cutoff clearly doesn't treat every market the same way; some are just noisier than others. (For context, an earlier, smaller test suggested a much bigger swing, 0.3% to 58%, but that extreme case doesn't show up anymore on the full dataset — so that specific number should be treated as an oddity of the smaller sample, not a reliable finding.)

The liquidity check: on top of the price check, I also require that at least $10 worth of tokens were actually traded on the smaller side of the pair. This mirrors the original papers' requirement that there be enough real size available to trade against — since I can't see the order book, I approximate "available size" using the size of the two most recent actual trades instead.



More mathematically formulated:

At every state in the unified timeline we compute `price_sum = price_token1 +
price_token2` and `spread = price_sum - 1.0`, and flag a state when:

- `|spread| > threshold` (default 0.02, i.e. 2 cents)
- `usd_bottleneck >= min_liquidity_usd` (default $10), where `usd_bottleneck` is the
  smaller of the two legs' `token_amount × price` — substituting "the
  size of the two most recent fills" for "resting size at the best price," since we
  have no book depth to measure directly.
  
  
  ** Improvement/Correction from Claude **
  the smoothness of a sensitivity curve should *not*, on its own, be read as evidence that a
  given cutoff is a principled, non-arbitrary choice — a smooth, cliff-free decay is
  equally consistent with pure heavy-tailed noise and no real signal/noise separation at
  all. On the full dataset, the curve is in fact *not* smooth: episode count falls from
  310,866 at 1.0¢ to 74,042 at 1.5¢, a 76% drop for a half-cent tightening, versus a
  much gentler decay on either side of that gap (see `INTERPRETATION.md` ).
  This is a genuinely different shape than an earlier, smaller-sample version of
  this analysis found (which showed a uniformly smooth decay throughout), and is at
  least consistent with a real separation somewhere between 1.0 and 1.5 cents, though we
  do not have a confirmed mechanism for it (Polymarket's price tick size did not appear
  to be the explanation on inspection) and a permutation/placebo test would be needed to
  confirm it is signal rather than a coincidence of this particular market set. Separately,
  a flat, absolute-cents threshold still does not behave uniformly across markets:
  measured on the 15 highest-trade-count markets in the analyzed universe, restricted to
  each market's own valid states (spread observed and `usd_bottleneck >= $10`, the same
  population `detect_episodes` itself flags from), the fraction flagged at 2 cents ranges
  from 0.0% to 11.6% (see `INTERPRETATION.md` §2 for the full table) — a narrower range
  than an earlier, smaller-sample version of this analysis found (0.3%–58.0%, including a
  single 58%-outlier market that does not reappear at this scale), but still non-uniform:
  one of the fifteen busiest markets in the entire analyzed universe never once crosses
  the 2-cent threshold. A market-relative threshold (e.g. a percentile of that market's
  own historical spread) or a permutation/placebo test (shuffling timestamps within a
  market to see how many "episodes" 2 cents manufactures from noise alone) would be
  needed to actually validate the specific cutoff; neither is implemented here, and this
  should be stated as a limitation rather than implied to be resolved by the sensitivity
  table.

### 3.3 Episodes and profit sizing

What counts as one "episode": whenever the market stays mispriced in the same direction for a stretch (either "both tokens look too cheap" or "both look too expensive"), I group that whole stretch into one episode, rather than counting every single flagged moment separately. But if the mispricing flips direction — say, from "too cheap" to "too expensive" — that's treated as the end of one episode and the start of a new one, even if there's no time gap, because that's economically a completely different opportunity, not a continuation of the same one.

How I size the profit for an episode: I don't add up profit across every flagged moment in the episode — I just take the single best (most-mispriced) moment within it. 

Why: if I summed across multiple moments, I'd be assuming you could execute the SAME trade over and over as new liquidity magically reappears each time, which isn't realistic. I report two versions of profit:

capped_profit_usd — profit assuming you only had $100 to work with. There's an important difference in how that $100 gets used depending on direction: if you're buying both tokens (because they look underpriced), it costs you price_sum dollars per pair. If you're minting a pair instead (the "print your own tokens" mechanism, used when they look overpriced), that always costs exactly $1.00 flat, regardless of the price. Bug I found and fixed: an earlier version of the code used the "buy both tokens" cost formula for both cases, which was wrong for the minting case — it made the reported profit look smaller than it actually was, for roughly a third of the "overpriced" episodes where the $100 budget was the limiting factor. On average this only understated profit by a few percent, but for the single worst-affected episode, the true profit was 42% higher than what the buggy code reported ($73 vs. the wrongly-reported $42.20). I verified the fix with a hand-worked example and it's now correct throughout.

uncapped_profit_usd — profit if you ignore the $100 budget entirely and assume you could trade the full size of the smaller historical trade instead. Worth being honest about how optimistic this is: that "full size" was a real trade between two other people that already happened — it's not sitting there waiting for a third person. Assuming you could trade that same amount again, with someone else, for free, is a genuinely optimistic assumption, not just "we don't have perfect data." Both profit numbers should be read as best-case ceilings, not numbers you could actually expect to earn.

One more optimistic assumption, worth naming separately: I pick the single best moment anywhere in the episode to calculate profit from — but a real trader watching live wouldn't know in advance that the mispricing was about to get even better, so they couldn't necessarily have timed it that well. This is a different kind of optimism than the one above — that one is about whether you could get the size you want; this one is about how good a price you could realistically have caught in real time.

how long an episode "lasts": ideally, duration is just the time between the first and last mispriced moment I actually observed. But if an episode only ever has ONE flagged moment (no "last" moment to measure against), I can't compute a real duration — so instead I substitute that market's typical gap between trades as a rough stand-in. This substitution isn't a rare edge case — it's actually the majority case: almost 70% of all episodes (48,429 of 69,637) only have one flagged moment, meaning for most episodes, the "duration" I report isn't measured from that specific mispricing at all — it's just a guess based on how often that market trades in general. When I look only at the episodes where I could measure a real duration, the typical (median) length roughly doubles (28 seconds → 38 seconds), and the gap grows even more at the higher end. So really there are two honest numbers here, not one — and I report both rather than blending them into a single misleading average.

In more details: 
Consecutive flagged states **in the same direction** (`long` if `spread < 0`, i.e.
both outcomes look underpriced; `short` if `spread > 0`) are grouped into one
"episode," directly following the papers' definition of an episode as a contiguous
run of a satisfied arbitrage condition. A sign flip starts a new episode even
without a time gap, since a flip from long to short is a different, non-additive
opportunity, not a continuation.

Within an episode, profit is taken at the **single most-mispriced state**, not summed
across the episode — this is the papers' **"One-Shot" execution paradigm**:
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
edge case**: 69.5% of all detected episodes (48,429 of 69,637) are single-state, meaning
over two-thirds of reported durations are imputed from a market's general trading
cadence rather than directly measured from that specific episode — a larger imputed
share than an earlier, smaller-sample version of this analysis found (64.9%), consistent
with the full dataset's much higher typical trading frequency (§2, point 4). Restricting
to the 30.5% of episodes with a genuinely observed duration shifts most percentiles
substantially upward (median 28s → 38s, 90th percentile 192s → 588s), though not
uniformly at every percentile (the 25th percentile is actually *lower* for observed-only
episodes than for the blended figure, since very short but genuinely multi-state
episodes exist too). See `INTERPRETATION.md` for the full breakdown; this should be
reported as two figures (imputed vs. observed), not one blended median.

### 3.4 Additional statistical caveats (from an independent audit)



Do episodes cluster on specific days, or spread out evenly?

 If episodes happened at a steady, random rate, you'd expect a certain statistical pattern (variance roughly equal to the average fano factor of 1). 
 
Instead, I measured a typical Fano factor of about 21 across markets with enough history to check — meaning episodes are hugely "bursty": a market might go quiet for days and then produce a pile of episodes all on one day, rather than a few here and there throughout. Over 80% of markets show this bursty pattern strongly.

Are some "episodes" really just one event counted twice? I checked how often a new episode starts within 30 seconds of the previous one (same market, same direction) ending. That happens for about 1 in 9 episodes — suggesting a meaningful chunk of what I'm counting as "two separate episodes" might actually be one ongoing mispricing that briefly dipped below the threshold and got split into two.

Why this matters: because of both effects, the "real" number of independent things I'm observing is smaller than the raw count of 69,637 episodes makes it look — a lot of that count is really just a few bursty markets producing many closely-related episodes in a row, not 69,637 unrelated events.

Point 2 — my earlier finding about what drives episode counts doesn't hold up, and actually flips

Earlier (on a smaller sample of the data), I found: (a) markets that trade a lot produce noticeably more episodes (a fairly strong relationship), and (b) markets that have been around for a shorter time also produce more episodes, even after accounting for how much they trade.

On the full, corrected dataset, both of these change:

The "trades more → more episodes" relationship is still there, but weaker than I first found — real, but more modest than originally reported.

The lifespan finding flips entirely. Before, shorter-lived markets seemed to produce more episodes. Now, if anything, it's the opposite (though weak) — and once I control for how much a market trades and its dollar volume, a market's age has basically no independent effect at all, in either direction.

Dollar volume now matters on its own, which it didn't before (previously its effect disappeared once you accounted for trade count; now it holds up as its own separate driver alongside trade count).

The honest way to describe this: this isn't just "the same finding, slightly more precise now" — it's a genuinely different conclusion. On the full dataset, both trading activity and dollar volume drive episode counts, but a market's age/lifespan doesn't meaningfully drive anything on its own — which is a real reversal from what I originally reported, not a refinement of


In More details: 
Two further caveats affect how confidently the pooled episode statistics (medians,
correlations, the market-concentration table) can be stated, beyond the trading-activity
confound already noted in `INTERPRETATION.md`:

- **Episodes are not independent draws.** Computing a Fano factor (variance-to-mean
  ratio of episodes-per-day; 1.0 for a memoryless/Poisson process) per market (restricted
  to the 179 markets with at least 7 days of history and at least 2 episodes) gives a
  median of 21.3 and a mean of 37.6, with 84% of markets above a Fano factor of 5 and 71%
  above 10 — even stronger evidence of bursty arrival than an earlier, smaller-sample
  version of this analysis found (median 11.5, 72% above 5). Separately, 11.6% of all
  episodes (8,082 of 69,637) start within 30 seconds of the same-direction previous
  episode ending in the same market (up from 7.2% previously), consistent with a
  meaningful minority being one continuous mispricing mechanically split in two — and
  with the full dataset's markets trading, and therefore re-flagging, much faster
  overall. The effective sample size behind any statistic computed by pooling all
  episodes is therefore materially smaller than the raw count of 69,637 suggests.
- **The trading-activity correlation (`n_trades` vs. `n_episodes`) is weaker on the full
  dataset than an earlier, smaller-sample version of this analysis found, under every
  measure**: Pearson r = 0.40 (previously 0.70), Spearman ρ = 0.42 (previously 0.51),
  log1p-log1p Pearson = 0.36 (previously 0.46) — the relationship is real but more modest
  than first reported. The lifespan finding **reverses direction**: a market's calendar
  lifespan is now *positively*, not negatively, associated with episode count (Pearson r
  = 0.12, not significant at the 5% level; Spearman ρ = 0.24, significant), the opposite
  sign from the smaller-sample result. In a multivariate log-log regression of episode
  count on log(trade count), log(dollar volume), and lifespan jointly (R² = 0.21), both
  log(n_trades) (coefficient 123.6, t = 5.55) and log(total_usd_volume) (coefficient
  55.1, t = 2.10) are significant positive predictors, while lifespan is *not*
  significant (coefficient −0.066, t = −0.38) — the opposite pattern from the
  smaller-sample result, where volume's effect vanished once trade count was included and
  lifespan carried a highly significant negative coefficient. **This should be reported
  as a genuine change in finding, not a numbers update to the same conclusion**: on this
  larger and more complete dataset, both how much a market trades and how much dollar
  volume it does drive detected episode counts, and a market's age or lifespan does not
  have a robust independent effect either way. See `INTERPRETATION.md` §6 for the full
  numbers and discussion.

## 4. Market universe selection (`data.py`)

We restrict to `CTF_EXCHANGE` + `CTF_EXCHANGE_V2` pooled (binary, see §2 point 3),
two-sided markets (938,997 such markets in the full dataset), then rank by total USD
volume and keep the `top_n` most liquid markets that clear a `min_trades` floor
(defaults: `top_n=250`, `min_trades=50`). This is a pragmatic substitute for the
papers' domain-driven scope (NBA game markets specifically): since our dataset has no
category labels, "most liquid markets" is the closest analog we have to "markets
active and structurally regular enough to support meaningful statistical analysis."
`data.load_and_select_liquid_markets` implements this as a two-pass DuckDB query
(aggregate first, then re-scan only for the selected markets' rows) rather than
loading the full ~1B-row file into pandas, which does not fit in memory whole; see
`run_analysis.py`'s docstring for the mechanics.

## 5. Explicitly out of scope, and why

1. I'm not looking for arbitrage across related markets — only within a single market.

The reference papers also look at a more advanced kind of arbitrage: comparing two different but related markets on the same real-world event — e.g. a "Moneyline" bet (who wins) versus a "Spread" bet (wins by how much) on the same game, where the two are logically linked. To do that, you first need to know which markets are linked to which — which requires knowing what each market is actually asking about.

My dataset doesn't give me that — no question text, no category, just anonymous IDs. I could try to guess the links from an external source (Polymarket's own API), but even then I'd be guessing the relationships rather than reading them directly, which is a much bigger project than fits in a semester thesis. So I'm explicitly leaving this out — not because I overlooked it, but because the data (and the time available) doesn't support doing it properly.

2. "Duration" and "liquidity" are estimates, not the real thing.

I don't have access to a live order book (which would show exactly how much is available to trade, and let me measure a mispricing's true lifetime precisely). Instead I'm inferring both from trade history — which creates a specific distortion: if a market barely trades, a mispricing might look like it lasted a long time in my data, simply because nothing came along to prove it had ended. I do cap this somewhat (a stale price eventually stops counting after an hour by default), but that cap only limits the damage — it doesn't fully solve the underlying problem. The original papers have a related but different limitation: because they only check the order book every few seconds rather than continuously, they can systematically miss very short/frequent mispricings and slightly overestimate how long ones they do catch actually last.

3. I'm not analyzing wallet behavior for insider trading — even though I technically could.

The data does include which wallet address made each trade, which is exactly what you'd need to look for suspicious trading patterns (e.g., someone trading right before news breaks) — that's what one of the reference papers does in its own separate chapter. That's a completely different kind of analysis, though, and it wasn't part of what this thesis set out to do, so I haven't built it.



## 6. How to run it

```bash
cd "/Users/selinawaber/Desktop/Thesis CAS copy"
source .venv/bin/activate
python3 run_analysis.py                       # full run, defaults as above
python3 run_analysis.py --top-n 20            # fast smoke run
python3 run_analysis.py --threshold 0.01 --out-dir output_thr01   # sensitivity check
```

Outputs land in `output/`: `summary.csv`, `top_markets.csv`, `sensitivity.csv`,
`episodes.csv` (one row per detected episode), and four plots
(`duration_distribution.png`, `spread_distribution.png`, `episodes_over_time.png`,
`profit_by_market.png`).

## 7. Framing of my thesis: 

Cheng et al. (2026) and Yang (2026) detect arbitrage using live order-book snapshots taken every few seconds. My dataset only has executed trades — no live quotes — so I adapted their approach instead: I line up each binary market's two outcome tokens on one timeline by carrying forward each one's last traded price (borrowing Yang's "Unified State Machine" idea, originally used to align two different markets, and both papers' staleness cap and one-shot profit-sizing conventions). This makes my method closer to Saguillo et al. (2025), who also worked from trade data rather than order books. Because of this, my results should be read as a measure of price-efficiency and mispricing frequency — not a certified, tradeable arbitrage figure — and the reported profits don't subtract any trading fees, gas costs, or slippage a real trader would face.

An independent review of this analysis also found that the numbers carry more uncertainty than they first appear to: over two-thirds of reported episode durations are estimated rather than directly measured; episodes tend to arrive in clusters within a market rather than independently; and episode counts are driven by how much a market trades and its dollar volume, but not by how long it has existed. So these numbers are best read as a noisy upper bound on real mispricing, not a precise count.

Finally, while preparing the full dataset, I discovered Polymarket switched to a new exchange contract partway through the sample period. I merged both contract versions together after confirming that each token's identity carries over correctly across the switch — treating the newer contract as out of scope, as an earlier pass at this data did, would have silently discarded about a quarter of all trades and nearly all of the most recent activity.


