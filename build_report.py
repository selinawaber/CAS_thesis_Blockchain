"""Render the thesis-support report (approach, methods, results) to a PDF.

Pulls its section text and tables from the content already established in
METHODOLOGY.md and INTERPRETATION.md (numbers are the same, verified figures from
output/*.csv) and lays it out with reportlab into
"Polymarket_Arbitrage_Report.pdf" at the project root, embedding the four plots
already generated in output/.

Run: source .venv/bin/activate && python3 build_report.py
"""

from __future__ import annotations

import html
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "output"
REPORT_PATH = ROOT / "Polymarket_Arbitrage_Report.pdf"

CONTENT_WIDTH = A4[0] - 2 * 2.2 * cm

# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------

base = getSampleStyleSheet()
styles = {
    "Title": ParagraphStyle("TitleX", parent=base["Title"], fontSize=20, leading=25, spaceAfter=6),
    "Subtitle": ParagraphStyle(
        "Subtitle", parent=base["Normal"], fontSize=13, leading=17, alignment=TA_CENTER, textColor=colors.HexColor("#333333")
    ),
    "Meta": ParagraphStyle(
        "Meta", parent=base["Normal"], fontSize=10.5, leading=14, alignment=TA_CENTER, textColor=colors.HexColor("#555555")
    ),
    "H1": ParagraphStyle("H1", parent=base["Heading1"], fontSize=15, leading=19, spaceBefore=16, spaceAfter=8),
    "H2": ParagraphStyle("H2", parent=base["Heading2"], fontSize=12.5, leading=16, spaceBefore=12, spaceAfter=6),
    "Body": ParagraphStyle("Body", parent=base["BodyText"], fontSize=10, leading=14.5, alignment=TA_JUSTIFY, spaceAfter=6),
    "Abstract": ParagraphStyle(
        "Abstract", parent=base["BodyText"], fontSize=9.5, leading=13.5, alignment=TA_JUSTIFY, leftIndent=1.0 * cm, rightIndent=1.0 * cm
    ),
    "Caption": ParagraphStyle(
        "Caption", parent=base["Normal"], fontSize=8.5, leading=11, alignment=TA_CENTER, textColor=colors.HexColor("#444444"), spaceAfter=10
    ),
    "Ref": ParagraphStyle("Ref", parent=base["Normal"], fontSize=9.5, leading=14, leftIndent=0.6 * cm, firstLineIndent=-0.6 * cm, spaceAfter=6),
}


def esc(s: str) -> str:
    return html.escape(s, quote=False)


def P(text: str, style: str = "Body") -> Paragraph:
    return Paragraph(esc(text), styles[style])


def H1(text: str) -> Paragraph:
    return Paragraph(esc(text), styles["H1"])


def H2(text: str) -> Paragraph:
    return Paragraph(esc(text), styles["H2"])


def make_table(header: list[str], rows: list[list[str]], col_widths=None) -> Table:
    data = [header] + rows
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2E4A6B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.7),
                ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                ("ALIGN", (0, 0), (0, -1), "LEFT"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#BBBBBB")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F5F8")]),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ]
        )
    )
    return t


def make_figure(filename: str, caption: str, max_width_cm: float = 15.0):
    path = OUT_DIR / filename
    w_px, h_px = PILImage.open(path).size
    width = max_width_cm * cm
    height = width * (h_px / w_px)
    img = Image(str(path), width=width, height=height)
    return [img, Spacer(1, 4), P(caption, "Caption")]


# ---------------------------------------------------------------------------
# Story
# ---------------------------------------------------------------------------

story = []

# ---- Title page ----
story += [
    Spacer(1, 5 * cm),
    Paragraph(esc("Arbitrage in Polymarket Prediction Markets:"), styles["Title"]),
    Paragraph(esc("A Trade-Price Proxy Approach"), styles["Title"]),
    Spacer(1, 0.6 * cm),
    Paragraph(esc("Semester Thesis — Blockchain Course, CAS Blockchain UZH"), styles["Subtitle"]),
    Spacer(1, 2.5 * cm),
    Paragraph(esc("Selina Waber"), styles["Meta"]),
    Paragraph(esc("July 2026"), styles["Meta"]),
    Spacer(1, 1.2 * cm),
    Paragraph(
        esc(
            "Code and full output accompanying this report: polymarket_arbitrage/ (Python package), "
            "run_analysis.py (CLI), METHODOLOGY.md and INTERPRETATION.md (extended write-ups, in my own words), "
            "output/ (tables and figures)."
        ),
        styles["Meta"],
    ),
    PageBreak(),
]

# ---- Abstract ----
story += [
    H1("Abstract"),
    Paragraph(
        esc(
            "For this thesis I wanted to find out whether arbitrage-style mispricing can be detected in Polymarket "
            "prediction markets, using a large historical dataset of executed trades. I adapt the order-book-based "
            "methodology of Cheng et al. (2026) and Yang (2026) as closely as I could, given the scope of a semester "
            "thesis and the limited compute and time I had available. Because my dataset gives me executed trade "
            "prints rather than live bid/ask quotes, and no market-type metadata, I could not replicate the "
            "reference papers' exact arbitrage condition directly; instead I reconstruct a synchronized price-sum "
            "series from the two complementary outcome tokens' own trade prints, forward-filling prices and capping "
            "how long a stale price stays trusted, adapted directly from the reference papers' Unified State Machine "
            "and Trust Ceiling techniques. Across the 250 most liquid binary Yes/No markets in the full trade "
            "ledger (analyzed universe spanning September 2023 to July 2026), this detects 69,637 episodes where "
            "the two tokens' executed prices summed away from $1.00 by more than two cents, with a median profit of "
            "about $1.50 per episode assuming a $100 execution budget, gross of any trading fees, gas costs, or "
            "execution slippage — none of which I model. My results are directionally consistent with the reference "
            "literature's picture of a market that is efficient in the typical case but not frictionless. I used "
            "Claude (Anthropic's AI coding assistant) to help me write the data-loading code once I ran into real "
            "performance and memory problems trying to process the full ~1-billion-row dataset with plain pandas on "
            "my laptop, and afterwards asked it to run an independent, adversarial review of my methodology and "
            "code. That review found and helped me fix one real calculation bug (an incorrect capital-cost basis "
            "for mint-and-sell episodes), and, while I was rebuilding the data pipeline to handle the full ledger, "
            "I discovered on my own that Polymarket had migrated to a new exchange contract partway through the "
            "sample window — my original filter only looked at the old contract, silently missing 27% of all trade "
            "rows and almost all of the most recent activity. Fixing both issues changed several of my findings, "
            "not just their precision: roughly two-thirds of reported episode durations are imputed rather than "
            "directly observed; episodes cluster in bursts within a market; the threshold-sensitivity table shows "
            "an actual cliff in episode count rather than the smooth decay I originally reported; and a market's "
            "trade count and dollar volume, but not its calendar lifespan, are associated with detected episode "
            "counts — the reverse of what I found the first time around. My highest-volume markets are also "
            "concentrated in the final year of the sample window, for reasons I cannot identify without "
            "market-category metadata. Taken together, I think the honest way to read my results is as a noisy, "
            "gross-of-costs upper bound on genuine mispricing frequency, not a precise or directly comparable "
            "measurement — and one whose specific numbers shifted for a data-completeness reason, not only because "
            "I used a bigger sample."
        ),
        styles["Abstract"],
    ),
]

# ---- 1. Introduction ----
story += [
    H1("1. Introduction"),
    H2("1.1 Background"),
    P(
        "Polymarket is a decentralized prediction market operating on the Polygon blockchain via a peer-to-peer "
        "central limit order book (CLOB). Each market poses a binary question and trades via complementary “Yes” "
        "and “No” outcome tokens (ERC-1155), fully collateralized so that every Yes/No pair is backed by exactly "
        "$1.00 of USDC locked in a smart contract. Token prices strictly range between $0.00 and $1.00 and represent "
        "the market’s implied probability of the corresponding outcome. Because the two outcomes are mutually "
        "exclusive and fully collateralized, their combined price should sum to $1.00 up to the bid-ask spread; when "
        "it does not, a risk-free arbitrage opportunity exists — at least in principle, and part of what I wanted "
        "to check is how far that principle survives contact with the kind of data I actually had access to."
    ),
    H2("1.2 Motivation and related work"),
    P(
        "Academic interest in Polymarket has grown alongside its trading volume, but has concentrated mostly on "
        "political forecasting and, more recently, sports markets. Cheng, Yang and Zou (2026) conduct a systematic "
        "empirical analysis of algorithmic arbitrage in Polymarket NBA markets using over 75 million Level-1 order-book "
        "snapshots, finding that single-market arbitrage is exceedingly rare (7 valid episodes across 3,042 markets, "
        "median duration 3.6 seconds) while combinatorial arbitrage across related markets (Moneyline vs. Spread) is "
        "more frequent but structurally bounded by shallow order-book depth. Yang (2026) extends this analysis in a "
        "UCLA thesis, adding an unsupervised insider-trading detection pipeline on top of the same arbitrage "
        "methodology. Both works explicitly position their order-book-snapshot approach against Saguillo, Ghafouri, "
        "Kiffer and Suarez-Tangil (2025), who conduct a related arbitrage analysis using executed trade data rather "
        "than order books — a distinction that turned out to matter a lot for what I could and couldn't do here, "
        "since my own dataset is trade data, not order-book snapshots. Given the scope of a semester thesis and the "
        "computing resources on my own laptop, I limited my reading and my whole research scope to these three "
        "papers: my goal was to adapt and, as far as the data allowed, reproduce their methods and results, not to "
        "develop a new methodology from scratch."
    ),
    H2("1.3 Scope and contribution of this thesis"),
    P(
        "I work with a different, publicly available dataset (SII-WANGZJ/Polymarket_data on Hugging Face) "
        "consisting of executed trade fills across a broad, non-sport-specific set of Polymarket binary markets over "
        "roughly two and a half years, rather than order-book snapshots for a single sport over a single month. "
        "Because this dataset provides no live bid/ask quotes and no market-type metadata, my contribution here is a "
        "careful methodological adaptation — explained in full in Section 3 — that reuses the reference papers' "
        "state-reconstruction and episode-detection techniques wherever my data supports them, is explicit about "
        "where I have to depart from them, and reports results with the caveats I think they actually deserve rather "
        "than overstating what trade-fill data can support. Combinatorial (cross-market) arbitrage, which requires "
        "knowing which markets share a real-world event and outcome relationship, is explicitly out of scope for "
        "this reason — my dataset simply doesn't tell me which markets are related."
    ),
]

# ---- 2. Data ----
story += [
    H1("2. Data"),
    H2("2.1 Source and schema"),
    P(
        "I use the full trades.parquet released as SII-WANGZJ/Polymarket_data — 1,028,646,108 individual trade "
        "fills spanning November 2022 to July 2026. Each row records one executed match between a maker and a "
        "taker, with fields including timestamp, contract (exchange type), market_id, condition_id, event_id, maker "
        "and taker addresses, price, usd_amount, token_amount, maker/taker direction, nonusdc_side, and asset_id. "
        "I actually started this analysis on a smaller, pre-existing 1.18GB sample file, because a first attempt at "
        "loading the full file with a plain pandas read_parquet() call was, in a word, way too slow, and used far "
        "more memory than my laptop has — it simply would not load. To get the full file usable at all, I switched "
        "the loading step over to DuckDB, which can filter and aggregate the file without pulling the whole thing "
        "into memory at once. I used Claude to help me write that DuckDB-based loader once I'd identified pandas as "
        "the bottleneck (see data.py's load_and_select_liquid_markets), since I needed a solution that could "
        "actually process a billion rows on the hardware I have. Every number in this report is now computed from "
        "the complete ledger via that loader, not the smaller sample file."
    ),
    H2("2.2 Binary market structure, and a contract migration I nearly missed"),
    P(
        "I restrict my attention to standard two-outcome exchanges, where the sum-to-$1 condition spans exactly two "
        "outcomes. This turned out to be more complicated than I first thought. I originally believed Polymarket's "
        "Yes/No markets only ever ran through one smart contract, CTF_EXCHANGE, and that the only other contract "
        "type in the data, NEGRISK_CTF_EXCHANGE, was the N-way categorical-market variant I already knew I needed "
        "to exclude (its sum-to-$1 condition spans more than two outcomes, so it doesn't fit my binary framework). "
        "While rebuilding the data pipeline for the full file, though, I found that the dataset actually contains "
        "four contract types, not two: CTF_EXCHANGE (602,383,815 rows) and NEGRISK_CTF_EXCHANGE (144,362,583 rows), "
        "which I already knew about, plus CTF_EXCHANGE_V2 (244,062,366 rows) and NEGRISK_CTF_EXCHANGE_V2 "
        "(37,837,344 rows), which I hadn't noticed before. It turns out Polymarket migrated its standard exchange "
        "contract to a new address on 2026-04-28: the last trade on the old contract and the first trade on the new "
        "one are only 16 minutes apart, which told me this was a clean, deliberate, one-time cutover rather than two "
        "contracts running side by side — and I checked that the four contracts' row counts add up exactly to the "
        "whole file, so I wasn't missing a fifth thing either. My original code only ever looked at CTF_EXCHANGE, "
        "meaning it was blind to CTF_EXCHANGE_V2 entirely — 27% of all trade rows, and effectively all trading "
        "activity in the last several months of the dataset, since every market still open at the migration point "
        "kept trading exclusively on the new contract afterward. Leaving that out would have been a real mistake, "
        "not a defensible scoping choice, so I now pool CTF_EXCHANGE and CTF_EXCHANGE_V2 together as one 'standard "
        "binary exchange' population before I do anything else with them. Before pooling them, I checked this was "
        "actually safe to do: each market has two sides, labeled token1 and token2 in the data, and I needed to "
        "make sure token1 under the old contract is still the same actual token (asset_id) as token1 under the new "
        "contract, for every market that traded on both — otherwise merging the two contracts could silently splice "
        "together two different tokens' price histories into one. I checked this for all 8,034 condition_ids that "
        "traded on both contract versions, and it held with zero mismatches. Within this pooled population, every "
        "condition_id still maps its two asset_id values 1:1 onto nonusdc_side values of 'token1' and 'token2', with "
        "no crossover. After keeping only markets with trades recorded on both complementary tokens, 938,997 "
        "two-sided binary markets remain as my candidate universe."
    ),
    H2("2.3 What this dataset does not provide"),
    P(
        "Relative to the reference papers, two things are absent. First, there is no order-book bid/ask column of any "
        "kind — only the price at which a trade actually executed. Second, there is no market question, category, or "
        "market-type field (no sport, no political/crypto/macro label, no Moneyline-vs-Spread distinction), and no "
        "structured way to identify which distinct condition_ids belong to the same real-world event beyond an opaque "
        "event_id. Both absences directly shape the methodology in Section 3, and the second means I cannot say what "
        "subject matter drives the high-volume markets I discuss in Section 4.6, even though I can see that "
        "concentration clearly in the data."
    ),
]

# ---- 3. Methodology ----
story += [
    H1("3. Methodology"),
    H2("3.1 Why I can't apply the reference papers' method directly"),
    P(
        "Cheng et al. (2026) and Yang (2026) detect arbitrage from Level-1 order-book snapshots, polled every 3.6–"
        "5.5 seconds via Polymarket's CLOB API. Their condition is Ask_A + Ask_B below $1.00 (buy both outcomes for "
        "less than the guaranteed payout) or Bid_A + Bid_B above $1.00 (mint one share of each and sell both for more "
        "than the $1.00 cost). Both conditions need live, resting, two-sided quotes at every point in time, which is "
        "exactly what an order book gives you and a trade-fill ledger does not. So instead, I treat each outcome "
        "token's most recently traded price as a stand-in for its current price, following Saguillo et al. (2025) — "
        "who the reference papers explicitly contrast their own order-book approach against for this exact reason — "
        "rather than trying to fake a live quote out of fills that were never a quote to begin with."
    ),
    H2("3.2 Market universe selection"),
    P(
        "Among my 938,997 two-sided binary markets, I rank markets by total USD trading volume and keep the top 250 "
        "that also clear a minimum of 50 trades as my analyzed universe. Since I have no sport- or category-specific "
        "metadata, this liquidity-based ranking is the closest thing I have to the reference papers' domain-driven "
        "scope (NBA game markets specifically): it picks out markets that are active enough to actually support "
        "meaningful statistics. Because the full ~1-billion-row ledger does not fit in memory as one pandas "
        "DataFrame — the exact problem described in Section 2.1 — I compute this ranking with a two-pass DuckDB "
        "query instead: a first pass streams the file once to aggregate per-market trade count, volume, and side "
        "count; I compute eligibility and the top-250 ranking on that small aggregate table, and only then does a "
        "second pass re-scan the file for the selected markets' actual rows."
    ),
    H2("3.3 State reconstruction: aligning two tokens that don't trade at the same time"),
    P(
        "For each binary market, I have two complementary tokens that trade independently of each other and don't "
        "necessarily trade at the same moments — at any given instant I might know the last price of 'Yes' but have "
        "no matching, same-instant price for 'No'. To check whether the two prices sum to $1, I need some price for "
        "both tokens at the same time. I solve this the same way Yang's Unified State Machine does (Chapter 4 of "
        "that thesis), just applied differently: Yang uses it to line up two different, related markets (a "
        "Moneyline bet and a Spread bet on the same game) that update asynchronously. I reuse the same idea to line "
        "up the two tokens of one market against each other instead — I build the union of every timestamp either "
        "token traded at, and forward-fill each token's last traded price onto that combined timeline, so at every "
        "point I have a defined price for both tokens even if only one of them just traded."
    ),
    P(
        "Carrying a price forward like this is fine for a few seconds or minutes, but if a token hasn't traded in, "
        "say, five hours, treating that old price as still current would be misleading — the market could have "
        "moved on completely by then. Both reference papers cap this with a 'Trust Ceiling' so a stale order-book "
        "state isn't mistaken for an hours-long arbitrage; I adapt the same idea as a flat staleness cutoff "
        "(max_staleness_s, 3,600 seconds by default): once more time than that has passed since a token's own last "
        "trade, I stop trusting its forward-filled price and treat it as unknown rather than projecting it "
        "further. The papers use a schedule that depends on game phase (looser before/after a game, tighter during "
        "it); I have no concept of 'game phase' here, so I use one flat number instead, and made it an adjustable "
        "setting so I could check how sensitive my results are to that specific choice."
    ),
    P(
        "One more wrinkle ties back to how the blockchain records timestamps: if two trades on the same token land "
        "at the exact same timestamp, because they were recorded in the same block, I can only carry forward one "
        "price for that instant, so I keep whichever trade happens to appear last in the data. That's a practical "
        "necessity given the data only has one timestamp per block, but it does mean the price and size I end up "
        "using for a collapsed instant is not necessarily the economically most significant trade that happened "
        "then — just the one recorded last. I measured how often this actually happens, and it's not rare: across "
        "the 250 markets I analyze (11,653,040 rows), 56.9% of all trade rows share their exact timestamp with at "
        "least one other trade on the same side of the same market, and the single worst case collapses 750 "
        "separate trades on one market down into just one kept row. That's real trading activity being discarded, "
        "not dust, and it's a structural property of block-level timestamping rather than a bug in my code — but "
        "one I think is important enough to actually put a number on rather than just mention in passing."
    ),
    H2("3.4 Detection and filtering: what counts as mispriced"),
    P(
        "At every point on my combined timeline I add the two tokens' prices together (price_sum) and check how "
        "far that is from $1.00 (spread). A state is flagged as mispriced when the absolute value of spread exceeds "
        "a threshold (2 cents by default) and the smaller of the two legs' traded value (fill size times price) "
        "clears a minimum liquidity floor of $10. I couldn't use the reference papers' strict zero threshold "
        "('anything other than exactly $1.00 counts'), because that only makes sense for live, tradeable quotes; "
        "trade prints naturally wobble a little even in a perfectly healthy market, simply because buyers and "
        "sellers don't trade at literally identical prices from one moment to the next. Flagging every tiny "
        "deviation would just be flagging ordinary noise, not real mispricing, so I use a 2-cent buffer instead and "
        "made it an adjustable parameter so I could test how much this specific choice matters."
    ),
    P(
        "My first instinct for testing that choice was: if I try looser and stricter thresholds and the count of "
        "flagged cases changes smoothly, with no sudden jump, that's reassuring — it suggests 2 cents isn't some "
        "arbitrary, lucky number. That reasoning is weaker than it sounds, though: pure random noise can also "
        "produce a smooth curve, so smoothness alone doesn't prove the threshold is meaningful, and I should have "
        "been more careful about claiming that the first time around. When I reran the analysis on the full "
        "dataset, I actually found something more interesting: there's a real, sharp cliff between 1.0 and 1.5 "
        "cents — tightening the threshold by half a cent alone drops the number of flagged cases by 76%, a much "
        "sharper break than the gentler decay on either side of it. That's at least consistent with a genuine "
        "separation between noise and signal somewhere in that range, though I don't have a confirmed mechanism for "
        "it yet — I checked whether Polymarket's price-tick size could explain a break specifically between 10 and "
        "15 hundredths-of-a-cent ticks, and it doesn't obviously fit. Proving this is signal rather than a "
        "coincidence of this particular set of markets would need a permutation or placebo test (shuffling "
        "timestamps within a market and checking how many fake 'episodes' 2 cents would manufacture from noise "
        "alone); I haven't built that yet, so I'm reporting this as an open question, not a settled one."
    ),
    P(
        "I also checked whether one flat threshold treats every market the same way, and it doesn't, though less "
        "dramatically than I expected: for the 15 markets with the most trades in my analyzed universe, the share "
        "of their legitimately-tradeable moments that actually get flagged at 2 cents ranges from 0.0% (never "
        "flagged) to 11.6% (flagged roughly 1 in 9 times). A market-relative threshold, or the placebo test "
        "mentioned above, would be needed to properly validate the specific cutoff; neither is implemented here, "
        "and I think that should be stated plainly as an open limitation rather than something the sensitivity "
        "table already resolves."
    ),
    H2("3.5 Episodes and profit sizing"),
    P(
        "Whenever the market stays mispriced in the same direction for a stretch — either both tokens look too "
        "cheap ('long', when price_sum is below $1.00) or both look too expensive ('short', when price_sum is above "
        "$1.00) — I group that whole stretch into one 'episode', rather than counting every flagged moment "
        "separately, directly following the reference papers' own definition of an episode. If the mispricing "
        "flips direction, that starts a new episode even without a time gap, since a flip from long to short is a "
        "different, non-additive opportunity, not a continuation of the same one."
    ),
    P(
        "Within an episode, I take profit at the single most-mispriced moment rather than summing profit across "
        "every flagged moment in it — this is the reference papers' 'One-Shot' execution convention: summing "
        "profit across multiple moments would assume the same pool of liquidity somehow regenerates between them, "
        "which isn't realistic. I report two profit figures. capped_profit_usd assumes a $100 execution budget. "
        "The capital cost per pair differs by direction: buying both outcomes (long) costs price_sum dollars per "
        "pair, while minting a pair (short) — Polymarket's mechanism for creating a complete set of both outcome "
        "tokens directly — always costs a flat $1.00 of USDC collateral regardless of price_sum. An earlier version "
        "of my code used the 'buy both tokens' cost formula for both directions, which was wrong for the minting "
        "case: it understated capped profit for roughly a third of short episodes, where the $100 budget was "
        "actually the binding constraint. On average this only understated profit by a few percent, but for the "
        "single worst-affected episode the true profit was 42% higher than what my buggy code reported ($73.00 "
        "instead of $42.20). Claude's review caught this bug; I verified the fix against a hand-worked example "
        "before trusting it, and it's corrected throughout this report."
    ),
    P(
        "uncapped_profit_usd instead uses the full size of the smaller-quantity leg's historical trade as a "
        "liquidity ceiling, rather than a fixed dollar budget. I want to be honest about how optimistic this "
        "assumption actually is: that 'full size' was a real trade between two other counterparties that already "
        "happened once — it isn't sitting there waiting for a third person. Assuming it could change hands a "
        "second time, for free, with someone else, is a stronger assumption than simply 'I lack full order-book "
        "depth.' Selecting the single most-mispriced state within an episode is its own separate optimistic "
        "assumption too: it reports the best point available anywhere in the episode in hindsight, which a "
        "real-time trader watching only the first flagged state would have no way to know to wait for. Both profit "
        "figures should therefore be read as an optimistic upper bound on plausibly executable value, not a "
        "realized or realizable trading result — and, as I explain in Section 3.7 below, that's still before "
        "subtracting any real-world costs at all."
    ),
    P(
        "duration_s is the gap between an episode's first and last flagged timestamp — but if an episode only ever "
        "has one flagged moment, there's no second timestamp to measure a gap from, so I substitute that market's "
        "own median gap between unrelated state changes instead, mirroring the reference papers' Dynamic Polling "
        "Fallback. This substitution turns out to be the majority case, not an edge case: 69.5% of all detected "
        "episodes (48,429 of 69,637) are single-state, meaning over two-thirds of my reported durations are "
        "estimated from a market's general trading cadence rather than directly measured for that specific "
        "episode. Restricting to the 30.5% of episodes with a genuinely observed duration shifts most percentiles "
        "substantially upward (median 28s to 38s, 90th percentile 192s to 588s) — though not at every percentile: "
        "the 25th percentile is actually lower for observed-only episodes, since plenty of very short but genuinely "
        "multi-state episodes exist too. I think the honest way to report this is as two numbers side by side, not "
        "one blended median that quietly hides how much of it is a guess."
    ),
    H2("3.6 What I'm explicitly not doing, and why"),
    P(
        "I'm not looking for arbitrage across related markets, only within a single market. The reference papers "
        "also study a more advanced kind of arbitrage that compares two different but related markets on the same "
        "real-world event — a Moneyline bet versus a Spread bet on the same game, say — which requires knowing "
        "which markets are linked to begin with. My dataset gives me no question text and no category, only opaque "
        "IDs; I could try to guess the links from an external source like Polymarket's Gamma API, but even then I'd "
        "be inferring relationships rather than reading them directly, which is a materially bigger project than a "
        "semester thesis warrants. I'm leaving this out on purpose, not because I overlooked it."
    ),
    P(
        "'Duration' and 'liquidity' in this report are both estimates built from trade fills, not the real thing I "
        "would get from a live order book. A market that trades rarely can show an artificially long 'episode' "
        "simply because nothing came along to prove it had ended — my staleness cap bounds how bad this gets but "
        "does not eliminate it. And while this dataset does record maker and taker wallet addresses, which is "
        "exactly what an insider-trading-style analysis (like Yang's Chapter 5) would need, that's a genuinely "
        "separate methodology that wasn't part of what I set out to do here, so I haven't built it."
    ),
    H2("3.7 What my profit numbers don't account for"),
    P(
        "Neither capped_profit_usd nor uncapped_profit_usd subtracts anything it would actually cost to execute a "
        "trade in real life: Polymarket trading fees (if any apply to a given market), gas costs for the on-chain "
        "mint/redeem and swap transactions, and any price impact beyond the single historical fill size I use as a "
        "liquidity ceiling. This is a separate point from the 'optimistic upper bound' framing in Section 3.5 — "
        "that one is about whether the trade size assumption is realistic; this one is about cost, which matters "
        "independently: even a mispricing that is genuinely real and exactly as tradeable as my code assumes would "
        "still net less money once fees and gas are paid. I don't have the data I'd need to estimate that gap — no "
        "record of Polymarket's fee schedule, no record of what gas cost on Polygon at the time of each trade — so "
        "rather than guess, I'm stating plainly that this cost exists and isn't accounted for anywhere in this "
        "pipeline."
    ),
    PageBreak(),
]

# ---- 4. Results ----
story += [H1("4. Results")]

story += [
    H2("4.1 Headline numbers and scale relative to the reference literature"),
    P(
        "Across my 250 analyzed markets, I detect 69,637 episodes at the default 2-cent threshold, versus the 7 "
        "single-market episodes Cheng et al. report across 3,042 NBA markets over roughly one month using exact, "
        "live order-book quotes. Table 1 summarizes the comparison."
    ),
    make_table(
        ["", "This analysis (proxy)", "Cheng et al. (order book)"],
        [
            ["Episodes", "69,637", "7"],
            ["Markets", "250 (binary, all categories)", "3,042 (NBA only)"],
            ["Analyzed-universe window", "~2.8 years (Sep 2023 – Jul 2026)", "~1 month"],
            ["Detection threshold", "|price_sum − 1| > 2 cents (trade prints)", "Ask+Ask < $1.00 exactly (live quotes)"],
        ],
        col_widths=[3.3 * cm, 6.2 * cm, 6.2 * cm],
    ),
    Spacer(1, 6),
    P(
        "Table 1: Comparison of the headline detection results between this analysis and Cheng et al. (2026)."
        , "Caption"
    ),
    P(
        "This four-order-of-magnitude gap follows directly from the methodological adaptation in Section 3, not "
        "from Polymarket being tens of thousands of times less efficient than the reference papers' NBA sample. "
        "Three things combine to produce it: a trade print is not a live quote, so two historical fills can easily "
        "sum away from $1.00 by a couple of cents from ordinary bid-ask bounce with no executable mispricing ever "
        "actually resting on the book; my 2-cent threshold is deliberately looser than the reference papers' exact "
        "zero threshold, precisely to accommodate that noise; and my sample spans nearly three years across all "
        "market categories, at a much higher trading frequency than one month of NBA games specifically (Section "
        "4.2). I think the fair reading is that this analysis and Cheng et al.'s answer two different questions "
        "with two different instruments: I'm measuring price-efficiency noise as seen in trade prints, not "
        "certified executable arbitrage."
    ),
    H2("4.2 Threshold sensitivity"),
    make_table(
        ["Threshold (¢)", "Episodes", "Markets with ≥1", "Median duration (s)", "Total capped profit ($)"],
        [
            ["0.5", "327,732", "250", "26", "292,665"],
            ["1.0", "310,866", "246", "28", "285,361"],
            ["1.5", "74,042", "241", "28", "138,486"],
            ["2.0 (default)", "69,637", "239", "28", "133,500"],
            ["3.0", "23,732", "234", "28", "76,092"],
            ["5.0", "6,863", "222", "26", "40,131"],
            ["7.5", "2,815", "203", "27", "25,121"],
            ["10.0", "1,506", "180", "27", "17,930"],
        ],
        col_widths=[3 * cm, 3 * cm, 3.4 * cm, 3.7 * cm, 3.6 * cm],
    ),
    Spacer(1, 6),
    P("Table 2: Detection results at eight threshold values, holding all other parameters fixed.", "Caption"),
    P(
        "Unlike what I found on an earlier, smaller sample of this data, episode count and profit do not decline "
        "smoothly across this range: there's an actual cliff between 1.0 and 1.5 cents, where episode count falls "
        "76% for a half-cent tightening, versus a much gentler decay on either side of that gap. Even at a strict "
        "10-cent cutoff, 180 of 250 markets (72%) still register at least one episode. As I discuss in Section 3.4, "
        "a cliff like this is at least consistent with a real separation between noise and signal somewhere in "
        "that range, though I don't have a confirmed mechanism for it — I checked Polymarket's price-tick "
        "granularity as a candidate explanation and it doesn't obviously fit a break specifically between 10 and 15 "
        "ticks. A flat, absolute-cents threshold also still doesn't behave the same way across markets, though far "
        "less dramatically than I found the first time: measured on the 15 highest-trade-count markets in my "
        "analyzed universe, restricted to each market's own valid states (spread observed and usd_bottleneck at "
        "least $10, the same population detect_episodes itself flags from), the share flagged at 2 cents ranges "
        "from 0.0% to 11.6% (Table 2b) — much narrower than the 0.3%–58.0% range I found on the smaller sample, "
        "including one 58%-outlier market that simply doesn't reappear at this scale. Still, one of the fifteen "
        "busiest markets in my entire analyzed universe never once crosses the 2-cent threshold, so a flat cutoff "
        "clearly doesn't treat every market the same way. A market-relative threshold or a permutation placebo test "
        "would be needed to validate the cutoff more rigorously; I haven't built either, and I'm reporting this as "
        "an open limitation of the fixed-threshold design rather than something already resolved."
    ),
    make_table(
        ["Market (condition_id, truncated)", "n_trades", "Valid states", "Flagged @ 2¢", "Rate"],
        [
            ["0x0b4cc3b7…", "209,399", "5,960", "0", "0.0%"],
            ["0xd9fb1184…", "222,493", "9,654", "83", "0.9%"],
            ["0xf2ce8d38…", "187,168", "8,737", "83", "0.9%"],
            ["0x61ce3773…", "179,502", "10,165", "108", "1.1%"],
            ["0x6d0e09d0…", "137,414", "14,124", "488", "3.5%"],
            ["0xc5300759…", "136,153", "8,402", "360", "4.3%"],
            ["0xd4bbf7f6…", "134,322", "11,449", "530", "4.6%"],
            ["0x3488f31e…", "130,914", "20,653", "972", "4.7%"],
            ["0x9352c559…", "181,210", "9,612", "549", "5.7%"],
            ["0x306d10d4…", "156,746", "16,567", "948", "5.7%"],
            ["0x43ec7852…", "174,073", "22,361", "1,534", "6.9%"],
            ["0x924a2942…", "137,913", "11,249", "778", "6.9%"],
            ["0x8ee2f164…", "147,434", "18,012", "1,480", "8.2%"],
            ["0xabb86b08…", "128,316", "17,234", "1,432", "8.3%"],
            ["0xa5ac4cdc…", "164,019", "21,116", "2,445", "11.6%"],
        ],
        col_widths=[4.3 * cm, 2.7 * cm, 2.8 * cm, 2.7 * cm, 2.5 * cm],
    ),
    Spacer(1, 6),
    P("Table 2b: Fraction of each market’s own valid states flagged at the 2-cent threshold, 15 highest-trade-count markets.", "Caption"),
]

story += [
    H2("4.3 Duration distribution"),
    P(
        "As explained in Section 3.5, duration_s is only directly measured when an episode spans more than one "
        "flagged state; a single-state episode has no second timestamp to measure against, so I fall back to that "
        "market's own median gap between unrelated state changes. This fallback is the majority case, not an edge "
        "case: 48,429 of 69,637 episodes (69.5%) are single-state — a larger imputed share than the 64.9% I found "
        "on the smaller sample, which fits with the full dataset's markets trading at much higher frequency "
        "overall (Section 4.6)."
    ),
    make_table(
        ["Percentile", "All episodes (blended)", "Observed only (multi-state, 30.5%)"],
        [
            ["Minimum", "1", "1"],
            ["25%", "13", "8"],
            ["50% (median)", "28", "38"],
            ["75%", "70", "174"],
            ["90%", "192", "588"],
            ["95%", "328", "1,143"],
            ["99%", "1,547", "2,619"],
            ["Maximum", "36,864 (~10.2 h)", "36,864 (~10.2 h)"],
        ],
        col_widths=[4.5 * cm, 5.5 * cm, 6 * cm],
    ),
    Spacer(1, 6),
    P("Table 3: Duration percentiles, all episodes vs. the 30.5% with a genuinely observed (not imputed) duration.", "Caption"),
]
story += make_figure(
    "duration_distribution.png",
    "Figure 1: Distribution of episode durations (log scale, all episodes including imputed durations).",
)
story += [
    P(
        "Most percentiles shift substantially upward once I restrict to genuinely observed durations — nearly "
        "triple at the 90th percentile — because a market's typical trading cadence is necessarily shorter than the "
        "lifetime of the specific mispricings I actually care about. This isn't uniform at every percentile, "
        "though: the 25th percentile is actually lower for observed-only episodes (8s) than for the blended figure "
        "(13s), since a lot of very short but genuinely multi-state episodes exist in this higher-frequency "
        "dataset too. So the honest headline is two numbers, not one: median duration is 38 seconds for episodes "
        "where I actually measured duration, and 28 seconds once over two-thirds of the sample is silently "
        "backfilled with each market's general trading frequency instead — both considerably shorter in absolute "
        "terms than the 72s / 62s I found on the smaller sample, which I think reflects a genuinely faster-moving "
        "market rather than anything about my method changing. The single longest episode in my dataset (10.2 "
        "hours) is a genuinely observed, multi-state episode, not an imputed one — more consistent with a stale "
        "trade price lagging true fair value over a long, thinly-traded stretch than with a real arbitrage "
        "sitting unexploited for hours."
    ),
]

story += [
    H2("4.4 Profitability distribution"),
    make_table(
        ["Percentile", "Capped profit ($100 budget)", "Uncapped profit"],
        [
            ["25%", "0.75", "0.75"],
            ["50% (median)", "1.50", "1.50"],
            ["75%", "2.04", "3.39"],
            ["90%", "3.20", "7.84"],
            ["95%", "4.90", "13.72"],
            ["99%", "10.57", "41.48"],
            ["Maximum", "270.37", "4,521.62"],
        ],
        col_widths=[5.2 * cm, 5.7 * cm, 5.1 * cm],
    ),
    Spacer(1, 6),
    P("Table 4: Percentiles of per-episode profit (USD), capped and uncapped, after fixing the mint-cost bug (Section 3.5).", "Caption"),
]
story += make_figure(
    "profit_by_market.png",
    "Figure 2: Total capped profit (USD) by market, top 15 markets by aggregate capped profit.",
)
story += [
    P(
        "The typical episode is worth $1.50 — genuinely retail scale, and if anything smaller than the $2.00 I "
        "found on the smaller sample, which I think just reflects the 2-cent threshold now being crossed by many "
        "more, typically smaller, faster-moving mispricings (Sections 4.2–4.3), not a change in what counts as "
        "mispriced. The distribution is still heavily right-skewed, but the single largest episode is far smaller "
        "in absolute terms than I found before ($270.37 vs. $907.99 previously), and traces back to a different "
        "mechanism. I traced this episode — a 14-second episode, maximum spread 73 cents — directly back to its "
        "raw trades, and found a market in the middle of an extremely fast, extremely volatile repricing: both "
        "complementary tokens traded dozens of times within the same one- and two-second windows, with prices "
        "swinging across most of the $0–$1 range within under a minute. At the specific flagged instant, one "
        "token's price had just moved sharply (roughly $0.90 down to $0.18–$0.22 within a handful of seconds) while "
        "its complementary token's most recent trade was a few seconds old, briefly producing a large "
        "forward-filled spread before the complement caught up. That's a genuinely different mechanism than the "
        "one I found the first time around, where my largest outlier came from one side going fully stale for "
        "roughly 14 minutes; here both sides are trading continuously, and the artifact instead comes from "
        "one-second timestamp resolution being too coarse for how fast this particular market was repricing. Both "
        "cases point at the same underlying limitation from different angles: forward-fill state reconstruction "
        "can manufacture a large apparent mispricing whenever price discovery on one side outruns the timestamp "
        "resolution available to line it up against the other, whether that gap is minutes or single seconds. The "
        "uncapped column separating from the capped column above the 75th percentile reflects the $100 budget "
        "constraint starting to bind — the same liquidity-ceiling pattern the reference papers describe."
    ),
]

story += [
    H2("4.5 Long versus short asymmetry"),
    make_table(
        ["Direction", "Episodes (share)", "Median profit ($)", "Median duration (s)"],
        [
            ["Long (price_sum < 1)", "49,348 (70.9%)", "1.52", "28"],
            ["Short (price_sum > 1)", "20,289 (29.1%)", "1.39", "28"],
        ],
        col_widths=[5.5 * cm, 5 * cm, 4.5 * cm, 4 * cm],
    ),
    Spacer(1, 6),
    P("Table 5: Episode count, profit, and duration by direction.", "Caption"),
    P(
        "'Long' states, where both tokens appear underpriced, outnumber 'short' states by a wider margin than I "
        "found before (roughly 2.4-to-1 here versus 2-to-1 previously), and the two directions now show identical "
        "median durations (28 seconds each) where they used to differ. My best guess for a mechanical explanation "
        "is still that under forward-filling, a long signal shows up whenever either token's price has recently "
        "drifted down (or its complement up) while the other side's last trade hasn't caught up yet — a statement "
        "about staleness direction, not necessarily about which side of a real mispricing is more common. I'm "
        "reporting this as an interesting pattern worth flagging, not a firm economic claim: the exact split moved "
        "quite a bit between my smaller sample and the full dataset, so I don't think it should be treated as a "
        "stable, precisely-estimated number."
    ),
]

story += [
    H2("4.6 Market concentration and the trading-activity relationship"),
    make_table(
        ["Top N markets (of 250)", "Share of total capped profit"],
        [["1", "2.1%"], ["5", "9.2%"], ["10", "16.6%"], ["20", "28.4%"], ["50 (20% of markets)", "55.1%"]],
        col_widths=[8 * cm, 8 * cm],
    ),
    Spacer(1, 6),
    P("Table 6: Cumulative share of total capped profit captured by the top N most profitable markets.", "Caption"),
]
story += make_figure(
    "episodes_over_time.png",
    "Figure 3: Distribution of detected episodes over absolute calendar time. Episodes are concentrated in the "
    "final year of the sample window.",
)
story += make_figure(
    "spread_distribution.png",
    "Figure 4: Distribution of maximum mispricing magnitude per episode, in cents.",
)
story += [
    P(
        "239 of 250 markets (95.6%) register at least one episode, and profit concentration is similar to what I "
        "found before: the top 20% of markets by profit still account for 55% of the total. What changed a lot is "
        "which markets dominate, and what actually drives episode counts across them. My analyzed universe now "
        "runs from September 2023 to July 2026, and the busiest markets by both trade count and dollar volume are "
        "overwhelmingly recent — the 15 highest-trade-count markets sustain 600 to over 6,400 trades per day, "
        "several over spans of only a few weeks, and my single highest-volume market trades $190.9 million over "
        "just 29 days (2026-05-05 to 2026-06-04). Episode timing tells the same story: only 15.3% of all 69,637 "
        "episodes fall in the third and fourth quarters of 2024 — the window I originally found dominant and "
        "speculated was election-related — while most episodes now fall in 2025–2026 (11,737 in 2024, 26,367 in "
        "2025, 31,522 in the first seven months of 2026 alone). Since my dataset gives me no market-question or "
        "category metadata (Section 2.3), unlike my earlier election-timing guess, I genuinely can't say what these "
        "newer high-volume markets are about, so I'm not going to speculate this time."
    ),
    P(
        "The relationship between trading activity and episode count is real but more modest than I first "
        "reported, under every measure I tried: Pearson r = 0.40 on raw trade counts (I previously found 0.70), "
        "Spearman ρ = 0.42 (previously 0.51), and Pearson r = 0.36 on log-transformed counts (previously 0.46). My "
        "lifespan finding reverses entirely. I originally reported, after an earlier correction, that a market's "
        "calendar lifespan is negatively associated with episode count, with a highly significant coefficient in a "
        "multivariate regression. On the full dataset, the simple correlation actually flips positive (Pearson r = "
        "0.12, not significant at the 5% level; Spearman ρ = 0.24, significant), and in a multivariate log-log "
        "regression of episode count on trade count, dollar volume, and lifespan jointly (R² = 0.21), lifespan's "
        "coefficient isn't significant either (−0.066, t = −0.38, versus a previously highly significant t = "
        "−7.76) — while dollar volume's coefficient is now significant (55.1, t = 2.10), the opposite of what I "
        "found before, where volume's effect disappeared once trade count was included. I think this is a genuine "
        "change in what I found, not just an update to the same conclusion: on the full dataset, both how much a "
        "market trades and how much dollar volume it does are independently associated with more detected "
        "episodes, while a market's age or lifespan doesn't carry any real independent effect either way. This "
        "doesn't overturn the broader concentration story — a small number of very active, very high-volume "
        "markets still generate a disproportionate share of episodes — but my earlier claim that shorter-lived "
        "markets specifically generate more episodes does not hold up on the corrected, full dataset, and I "
        "shouldn't repeat it."
    ),
]

story += [
    H2("4.7 Episode independence: a clustering caveat"),
    P(
        "Every statistic I report above (medians, percentiles, the concentration and correlation figures) pools "
        "all 69,637 episodes as if they were independent observations, which I don't think is quite right. "
        "Checking this directly: computing a Fano factor (the variance-to-mean ratio of episodes-per-day, equal to "
        "1.0 for a memoryless/Poisson arrival process) per market with sufficient history (span at least 7 days and "
        "at least 2 episodes; 179 of 250 markets qualify) gives a median of 21.3 and a mean of 37.6, with 84% of "
        "markets showing a Fano factor above 5 and 71% above 10 — even stronger evidence of bursty arrival than the "
        "median of 11.5 I found before. Separately, 11.6% of all episodes (8,082 of 69,637) begin within 30 seconds "
        "of the previous same-direction episode ending in the same market (up from 7.2% previously), consistent "
        "with a meaningful chunk of what I'm counting as separate episodes actually being one continuous "
        "mispricing that got mechanically split in two by a brief dip below the threshold — and consistent with "
        "the full dataset's markets simply cycling through flagged states faster overall (Section 4.3)."
    ),
    P(
        "This doesn't overturn my findings above, but it does mean the effective sample size behind every pooled "
        "statistic in this report is materially smaller than N = 69,637 suggests, more so than I already cautioned "
        "on the smaller sample. Combined with Sections 4.2–4.6, I think the fair overall reading of this chapter is: "
        "mispricing signals of this kind are real and common in the typical case, but every headline number carries "
        "substantially more uncertainty than a single point estimate suggests, and several specific numbers and "
        "conclusions I reported earlier needed direct correction — including one outright reversal in sign — once "
        "I actually reran everything against the complete, corrected dataset."
    ),
    PageBreak(),
]

# ---- 5. Discussion / limitations ----
story += [
    H1("5. Discussion and Limitations"),
    H2("5.1 On using Claude, and on two rounds of finding my own mistakes"),
    P(
        "I want to be upfront about the process behind this section, because it went through two separate rounds "
        "of scrutiny, not one. I used Claude to help me write the DuckDB-based data loader once plain pandas proved "
        "too slow and too memory-hungry to handle the full ~1-billion-row file on my laptop (Section 2.1). "
        "Afterwards, I asked it to run an independent, adversarial review of my methodology and code — checking for "
        "logical errors, statistical soundness, and whether my analysis actually answers the question I set out to "
        "answer. That review found one genuine calculation bug (Section 3.5) and several statistical caveats "
        "(Sections 4.2, 4.3, 4.6, 4.7) that weren't part of my original analysis. Then, while rebuilding the "
        "pipeline a second time to actually make the full trade ledger usable, I found on my own that the full file "
        "contains a newer exchange contract, CTF_EXCHANGE_V2, that I had missed entirely the first time around, and "
        "which my original filtering logic was silently excluding — dropping 27% of all trade rows and nearly all "
        "of the dataset's most recent activity (Section 2.2). Rerunning the corrected pipeline against the full, "
        "complete dataset changed which markets I was even analyzing, not just how precisely I measured them, and "
        "several of my Section 4 findings shifted as a result, including one outright reversal in sign (Section "
        "4.6). I've tried to report all of this directly in the numbers and discussion above, including the places "
        "where something I claimed earlier turned out not to hold up, rather than quietly replacing old numbers "
        "with new ones. I think a thesis that's this explicit about its own mistakes and corrections, across more "
        "than one round of scrutiny, is stronger for it, not weaker — it shows the analysis was actually "
        "pressure-tested rather than taken on faith at any point."
    ),
    H2("5.2 The central methodological caveat"),
    P(
        "The strongest and most important caveat on my Section 4 results is the trading-activity relationship I "
        "found in Section 4.6: because my detection is driven by trade prints rather than live quotes, episode "
        "frequency conflates 'trades a lot' with 'is systematically mispriced.' A market that updates its price "
        "thousands of times will mechanically pass through many transient states where its two "
        "asynchronously-updating tokens' last prices sum away from $1.00, even if the true, unobserved fair prices "
        "were consistent the whole time. This is a direct and unavoidable consequence of substituting last-trade "
        "price for a live bid/ask quote, and I think it's the single most important qualifier to attach to my "
        "headline episode count — made worse, per Section 4.7, by the fact that episodes aren't independent draws "
        "even within one market."
    ),
    H2("5.3 Sample concentration and generalizability"),
    P(
        "A second limitation, similar in spirit to Yang's own 'Sample Period and Generalizability' limitation, "
        "follows from Section 4.6: my results characterize price efficiency in a handful of very high-volume, very "
        "recent, extremely high-frequency markets, rather than a general, season-long sample of recurring markets "
        "comparable to the reference papers' NBA focus. Unlike my earlier version of this analysis, I'm not "
        "attributing that concentration to any specific real-world event this time: my dataset gives me no "
        "market-question or category metadata, so while the concentration itself is clearly there in the numbers — "
        "the busiest markets sustain thousands of trades per day over spans of only weeks, and most episodes now "
        "fall in 2025–2026 rather than 2024 — I genuinely can't identify what these markets are about, so I'm not "
        "going to guess. The regression in Section 4.6 shows this concentration is driven by trade count and dollar "
        "volume rather than by short lifespan specifically, which is the opposite of what I found before, but the "
        "underlying generalizability concern is unchanged: whether the same pattern holds for lower-volume, "
        "longer-running markets, or for a genuinely sport-specific subset if one could be identified, is a question "
        "I can't answer with what I have here."
    ),
    H2("5.4 Measurement-resolution limitations and unmodeled costs"),
    P(
        "Duration and liquidity are both measured from trade-fill proxies rather than true order-book depth, and "
        "two specific consequences are worth restating from Section 4: over two-thirds of my reported episode "
        "durations are imputed from a market's general trading cadence rather than directly measured (Section 4.3), "
        "and the fill sizes I use to size profit belong to trades already consumed by other counterparties, not "
        "resting liquidity available to a third party (Section 3.5). Separately, my dataset's timestamps are "
        "block-level, not per-trade: 56.9% of all trade rows in my analyzed universe share an exact timestamp with "
        "another same-side trade and only one can be kept per instant, discarding real (not dust-sized) trading "
        "activity in the process — a far larger share than the 25.4% I found on the smaller sample, because the "
        "full dataset's busiest markets trade at very high frequency (Section 4.6). Timestamps also carry "
        "second-level resolution generally, versus the millisecond-level synchronization the reference papers get "
        "from live order-book snapshots, so I'd treat duration measurements below a few seconds as approximate — "
        "and, per Section 4.4, my single largest profit outlier is itself best explained as a symptom of that "
        "resolution gap during a genuinely fast-moving repricing event. Finally, as I explain in Section 3.7, "
        "neither profit figure subtracts trading fees, on-chain gas costs, or execution slippage beyond the "
        "modeled bottleneck size; I have no fee schedule or gas-price data from which to estimate that gap, so both "
        "figures should be read as gross, not net, of whatever it would actually cost to capture a mispricing "
        "on-chain."
    ),
    H2("5.5 Scope exclusions"),
    P(
        "As I explain in Section 3.6, combinatorial (cross-market) arbitrage and insider-trading detection are both "
        "out of scope here, not because I find them uninteresting, but because my dataset lacks the market-type "
        "metadata the first would need, and because the second is a materially separate methodology I didn't set "
        "out to reproduce for this thesis. I want to state plainly that the single-market restriction isn't a "
        "compromise forced on me — it's the scope my actual research question asks for — while the combinatorial "
        "exclusion specifically is the genuine, data-driven scoping decision."
    ),
    H2("5.6 Future work"),
    P(
        "Three extensions follow naturally from the limitations above. First, if market-type or question-text "
        "metadata could be joined in (for example via Polymarket's Gamma API), the same episode-detection framework "
        "could be extended to combinatorial arbitrage across related markets, following Chapter 4 of the reference "
        "papers. Second, for markets that remain open today, I could collect live CLOB order-book snapshots "
        "alongside continued trade data to directly check how well my trade-price proxy actually approximates true "
        "executable arbitrage. Third, since my dataset records maker and taker wallet addresses for every trade, "
        "the same data could support an insider-trading-style behavioral analysis in the spirit of Yang's Chapter "
        "5, applied to the broader, non-sport-specific market set I analyze here."
    ),
]

# ---- 6. Conclusion ----
story += [
    H1("6. Conclusion"),
    P(
        "For this thesis I adapted the order-book-based arbitrage detection methodology of Cheng et al. (2026) and "
        "Yang (2026) to a large, historical, trade-fill dataset that gives me no live bid/ask quotes and no "
        "market-type metadata, reusing their state-reconstruction and One-Shot execution conventions wherever my "
        "data supported them and being explicit about where I had to depart from their method. Across 250 liquid "
        "binary markets drawn from the complete ~1-billion-row trade ledger, my trade-price sum-to-1 proxy detects "
        "69,637 episodes that are retail-scale in the typical case (median $1.50, gross of any trading fees, gas "
        "costs, or execution slippage), directionally consistent with the reference papers' picture of an "
        "efficient-but-not-frictionless market. Two rounds of scrutiny shaped my final numbers here: I used Claude "
        "to help me build a working data pipeline once pandas proved too slow and too memory-hungry for the full "
        "dataset on my laptop, and then asked it to independently audit the resulting analysis, which found and "
        "helped me fix a calculation bug and surfaced several statistical caveats. Separately, and on my own, "
        "rebuilding that pipeline for the full trade ledger led me to discover that a newer exchange contract had "
        "been silently excluded, dropping a quarter of all trade rows and nearly all recent activity. Correcting "
        "this changed rather than merely refined several of my findings: over two-thirds of reported durations are "
        "imputed rather than observed; my largest profit outlier is a single-second-resolution repricing artifact "
        "rather than the multi-minute stale-quote pattern I found earlier; episodes cluster in bursts within a "
        "market even more strongly than I first found; the threshold-sensitivity table shows an actual cliff rather "
        "than a smooth decay; and both a market's trade count and its dollar volume, but not its lifespan, drive "
        "detected episode counts — the reverse of what I originally reported. My dataset's highest-volume markets "
        "are now concentrated in the final year of the sample window for reasons I can't identify without "
        "market-category metadata, rather than in a single, nameable event as I speculated the first time around. "
        "Taken together, I think my results should be read as a noisy, twice-audited, gross-of-costs upper bound on "
        "price-efficiency noise in a specific, non-representative slice of Polymarket activity — one whose "
        "particular numbers changed for a data-completeness reason, not only because I used a bigger sample — and "
        "not as a certified count of executable arbitrage comparable in precision to order-book-based studies."
    ),
]

# ---- References ----
story += [
    H1("References"),
    Paragraph(
        esc(
            "Cheng, G., Yang, J., & Zou, H. (2026). Arbitrage Analysis in Polymarket NBA Markets. "
            "arXiv:2605.00864 [q-fin.TR]."
        ),
        styles["Ref"],
    ),
    Paragraph(
        esc(
            "Yang, J. (2026). An Empirical Analysis of Arbitrage and Insider Trading on Polymarket NBA Markets "
            "(Master’s thesis, University of California, Los Angeles)."
        ),
        styles["Ref"],
    ),
    Paragraph(
        esc(
            "Saguillo, O., Ghafouri, V., Kiffer, L., & Suarez-Tangil, G. (2025). Unravelling the Probabilistic Forest: "
            "Arbitrage in Prediction Markets. arXiv:2508.03474."
        ),
        styles["Ref"],
    ),
    Paragraph(
        esc("SII-WANGZJ. Polymarket_data [Data set]. Hugging Face. https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data"),
        styles["Ref"],
    ),
]

# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

doc = SimpleDocTemplate(
    str(REPORT_PATH),
    pagesize=A4,
    topMargin=2.2 * cm,
    bottomMargin=2.2 * cm,
    leftMargin=2.2 * cm,
    rightMargin=2.2 * cm,
    title="Arbitrage in Polymarket Prediction Markets: A Trade-Price Proxy Approach",
    author="Selina Waber",
)
doc.build(story)
print(f"Wrote {REPORT_PATH} ({REPORT_PATH.stat().st_size:,} bytes)")
