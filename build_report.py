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
    Paragraph(esc("Semester Thesis — Blockchain Course"), styles["Subtitle"]),
    Spacer(1, 2.5 * cm),
    Paragraph(esc("Selina Waber"), styles["Meta"]),
    Paragraph(esc("July 2026"), styles["Meta"]),
    Spacer(1, 1.2 * cm),
    Paragraph(
        esc(
            "Code and full output accompanying this report: polymarket_arbitrage/ (Python package), "
            "run_analysis.py (CLI), METHODOLOGY.md and INTERPRETATION.md (extended write-ups), output/ (tables and figures)."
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
            "This thesis investigates whether arbitrage-style mispricing can be detected in Polymarket "
            "prediction markets using a large historical dataset of executed trades, adapting the order-book-based "
            "methodology of Cheng et al. (2026) and Yang (2026) to data that provides trade prints rather than live "
            "bid/ask quotes. Because the available dataset lacks order-book depth and market-type metadata, the "
            "reference papers’ exact arbitrage condition (Ask+Ask below $1.00 or Bid+Bid above $1.00 from Level-1 "
            "quotes) cannot be replicated directly; instead, this thesis reconstructs a synchronized price-sum series "
            "from the two complementary outcome tokens’ own trade prints, using forward-fill state reconstruction "
            "and a staleness cap adapted directly from the reference papers’ Unified State Machine and Trust Ceiling "
            "techniques. Across the 250 most liquid binary Yes/No markets in the sample (November 2022 – December "
            "2024), this method detects 40,666 episodes where the two tokens’ executed prices summed away from "
            "$1.00 by more than two cents, with a median profit of about $2 per episode assuming a $100 execution "
            "budget. Results are directionally consistent with the reference literature’s picture of a market that "
            "is efficient in the typical case but not frictionless. An independent adversarial audit of the code and "
            "methodology, conducted after an initial version of this analysis, found and corrected one calculation "
            "bug (an incorrect capital-cost basis for mint-and-sell episodes, affecting 1.35% of aggregate profit) "
            "and surfaced several further caveats that materially qualify the headline numbers: roughly two-thirds "
            "of reported episode durations are imputed from a market’s typical trading cadence rather than directly "
            "observed, and the genuinely observed durations are close to twice as long (median 72 seconds, not 62); "
            "episodes cluster in bursts within a market rather than arriving independently; and a market’s raw trade "
            "count — more so than its dollar volume or how long it has existed, contrary to an earlier, less rigorous "
            "reading of the same data — is the dominant driver of detected episode counts, independent of whether a "
            "market is more genuinely prone to mispricing. Combined with the concentration of the highest-volume "
            "markets in a narrow window in late 2024, plausibly reflecting the U.S. presidential election, these "
            "findings mean the reported counts should be read as a noisy upper bound on genuine mispricing "
            "frequency rather than a precise, directly comparable measurement."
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
        "it does not, a risk-free arbitrage opportunity exists."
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
        "than order books — a methodological distinction that turns out to be central to this thesis as well."
    ),
    H2("1.3 Scope and contribution of this thesis"),
    P(
        "This thesis works with a different, publicly available dataset (SII-WANGZJ/Polymarket_data on Hugging Face) "
        "consisting of executed trade fills across a broad, non-sport-specific set of Polymarket binary markets over "
        "roughly two years, rather than order-book snapshots for a single sport over a single month. Because this "
        "dataset provides no live bid/ask quotes and no market-type metadata, this thesis’s contribution is a careful "
        "methodological adaptation — explained in full in Section 3 — that reuses the reference papers’ state-"
        "reconstruction and episode-detection techniques wherever the underlying data supports them, is explicit about "
        "where it must depart from them, and reports results with the appropriate caveats rather than overstating what "
        "trade-fill data can support. Combinatorial (cross-market) arbitrage, which requires knowing which markets "
        "share a real-world event and outcome relationship, is explicitly out of scope for this reason."
    ),
]

# ---- 2. Data ----
story += [
    H1("2. Data"),
    H2("2.1 Source and schema"),
    P(
        "The analysis uses trades0.parquet, a sample of 23,950,398 individual trade fills drawn from "
        "SII-WANGZJ/Polymarket_data, spanning 17,187 distinct markets between November 2022 and December 2024. Each "
        "row records one executed match between a maker and a taker, with fields including timestamp, contract "
        "(exchange type), market_id, condition_id, event_id, maker and taker addresses, price, usd_amount, "
        "token_amount, maker/taker direction, nonusdc_side, and asset_id. Two exchange contracts are present: "
        "CTF_EXCHANGE (5,133,060 rows), the standard two-outcome binary exchange, and NEGRISK_CTF_EXCHANGE "
        "(18,817,338 rows), used for N-way categorical markets bundled via Polymarket’s “negative risk” adapter."
    ),
    H2("2.2 Binary market structure"),
    P(
        "This thesis restricts attention to CTF_EXCHANGE markets, where the sum-to-$1 condition spans exactly two "
        "outcomes. An empirical check across the full dataset confirms this restriction is safe: within CTF_EXCHANGE, "
        "every condition_id maps its two asset_id values 1:1 onto nonusdc_side values of ‘token1’ and ‘token2’, "
        "with no crossover between markets or over time. After keeping only markets with trades recorded on both "
        "complementary tokens, 8,682 two-sided binary markets remain as the candidate universe."
    ),
    H2("2.3 What this dataset does not provide"),
    P(
        "Relative to the reference papers, two things are absent. First, there is no order-book bid/ask column of any "
        "kind — only the price at which a trade actually executed. Second, there is no market question, category, or "
        "market-type field (no sport, no political/crypto/macro label, no Moneyline-vs-Spread distinction), and no "
        "structured way to identify which distinct condition_ids belong to the same real-world event beyond an opaque "
        "event_id. Both absences directly shape the methodology in Section 3."
    ),
]

# ---- 3. Methodology ----
story += [
    H1("3. Methodology"),
    H2("3.1 Why the reference papers’ method cannot be applied directly"),
    P(
        "Cheng et al. (2026) and Yang (2026) detect arbitrage from Level-1 order-book snapshots, polled every 3.6–"
        "5.5 seconds via Polymarket’s CLOB API. Their condition is Ask_A + Ask_B below $1.00 (buy both outcomes for "
        "less than the guaranteed payout) or Bid_A + Bid_B above $1.00 (mint one share of each and sell both for more "
        "than the $1.00 cost). Both conditions require live, resting, two-sided quotes at every point in time, which "
        "is precisely what an order book provides and a trade-fill ledger does not. This thesis therefore treats each "
        "outcome token’s most recently traded price as a proxy for its current price, following Saguillo et al. "
        "(2025) — whom the reference papers explicitly contrast their own order-book approach against for this exact "
        "reason — rather than attempting to imitate live quotes from fills."
    ),
    H2("3.2 Market universe selection"),
    P(
        "Among the 8,682 two-sided binary markets, markets are ranked by total USD trading volume and the top 250 "
        "markets that also clear a minimum of 50 trades are retained as the analyzed universe. In the absence of "
        "sport- or category-specific metadata, this liquidity-based ranking is the closest available analogue to the "
        "reference papers’ domain-driven scope (NBA game markets specifically): it selects markets active enough to "
        "support meaningful statistical analysis."
    ),
    H2("3.3 State reconstruction: the trade-price sum-to-1 proxy"),
    P(
        "For each binary market, the two complementary tokens’ trade timestamps are merged into a unified timeline "
        "T_U, the union of both tokens’ individual trade timestamps. Each token’s last traded price is then "
        "forward-filled onto T_U, so that at every timestamp in T_U both tokens have a defined “current” price "
        "without ever looking ahead. This directly adapts two techniques from the reference papers: Yang’s Unified "
        "State Machine (Chapter 4), there used to synchronize two different, related markets (Moneyline and Spread), "
        "applied here instead to synchronize the two complementary outcome tokens of one binary market; and the "
        "“Trust Ceiling” used in both reference papers (Cheng et al., Sections 3.1.4 and A.4) to prevent a stale "
        "quote from being credited indefinitely. Here, once more than a fixed staleness window (3,600 seconds by "
        "default) has elapsed since a token’s own last trade, its forward-filled price is discarded rather than "
        "projected further, preventing a single old fill from manufacturing an artificially long episode."
    ),
    P(
        "At every state in the unified timeline, price_sum is defined as the sum of both tokens’ forward-filled "
        "prices, and spread as price_sum minus 1.00."
    ),
    H2("3.4 Detection and filtering"),
    P(
        "A state is flagged as mispriced when the absolute value of spread exceeds a threshold (2 cents by default) "
        "and the smaller of the two legs’ traded value (fill size multiplied by price) clears a minimum liquidity "
        "floor of $10. The threshold departs from the reference papers’ strict zero threshold because trade prints, "
        "unlike live quotes, carry inherent noise from bid-ask bounce and the time elapsed since each side’s last "
        "fill; a strict zero threshold would flag this noise as “arbitrage.” The $10 minimum-liquidity floor mirrors "
        "the reference papers’ own minimum-liquidity constraint, substituting the size of the two most recent fills "
        "for resting order-book depth, which is not observable in this dataset."
    ),
    H2("3.5 Episodes and profit sizing"),
    P(
        "Consecutive flagged states in the same direction (‘long’ when price_sum is below 1.00, i.e. both outcomes "
        "look underpriced; ‘short’ when price_sum is above 1.00) are grouped into a single episode; a sign flip "
        "starts a new episode even without a time gap, since it represents a different, non-additive opportunity. "
        "Within an episode, profit is taken at the single most-mispriced state rather than summed across the episode "
        "— the reference papers’ “One-Shot” execution paradigm — since summing profit across multiple states "
        "would falsely assume the same pool of liquidity regenerates between them. Two profit figures are reported "
        "for every episode: capped profit, assuming a $100 execution budget, and uncapped profit, using the full "
        "size of the smaller-quantity leg’s trade as a liquidity ceiling instead of a fixed budget. The capital cost "
        "per pair differs by direction: buying both outcomes (long) costs price_sum dollars per pair, while minting "
        "a pair (short) always costs a fixed $1.00 of USDC collateral regardless of price_sum, per the reference "
        "papers’ own mint-and-sell mechanics. An earlier version of this analysis applied the long-side cost basis "
        "to both directions, understating capped profit for short episodes where the $100 budget was the binding "
        "constraint; an independent audit identified this, and it has been corrected throughout this report."
    ),
    P(
        "Two further conceptual limits apply to both profit figures. First, the fill size used as a liquidity "
        "ceiling belongs to a specific historical trade already consumed by two other counterparties; treating it as "
        "available to a third, hypothetical arbitrageur at a later state is a stronger assumption than simply "
        "lacking full order-book depth, since it implicitly assumes that quantity could change hands a second time. "
        "Second, selecting the single most-mispriced state within an episode reports the best entry point available "
        "anywhere in the episode in hindsight, which a real-time trader observing only the first flagged state could "
        "not have known to wait for. Both profit figures should therefore be read as an optimistic upper bound on "
        "plausibly executable value, not a realized or realizable trading result."
    ),
    H2("3.6 Sensitivity analysis"),
    P(
        "To check that the reported results are not a knife-edge artefact of the specific 2-cent threshold, "
        "detection is rerun at eight thresholds between 0.5 and 10 cents, in the spirit of the reference papers’ own "
        "cutoff-sensitivity analysis. A smooth, cliff-free decay across this range (reported in Section 4.2) shows "
        "results are not fragile to the exact cutoff chosen, but it does not by itself establish that 2 cents "
        "specifically separates real mispricing from noise: a heterogeneous cross-section of markets with different "
        "noise floors would produce an equally smooth curve even if the entire signal were noise with no true "
        "signal population at all. A market-relative threshold or a permutation-based placebo test would be needed "
        "to establish that more rigorously; neither is implemented here, and Section 4.2 reports this as an open "
        "limitation rather than a resolved question."
    ),
    H2("3.7 Explicit scope exclusions"),
    P(
        "Combinatorial (cross-market) arbitrage, analyzed in Chapter 4 of both reference papers, requires knowing "
        "which markets share the same real-world event and a known subset relationship between their outcomes (e.g. "
        "Moneyline implies, but is not implied by, covering a point spread). This dataset provides no question text "
        "or market-type field from which that relationship could be reconstructed, so combinatorial arbitrage is out "
        "of scope for this thesis. Similarly, the unsupervised insider-trading detection pipeline developed in Yang "
        "(2026, Chapter 5) is a separate methodology this dataset could in principle support (it records maker and "
        "taker wallet addresses) but was not undertaken here."
    ),
    PageBreak(),
]

# ---- 4. Results ----
story += [H1("4. Results")]

story += [
    H2("4.1 Headline numbers and scale relative to the reference literature"),
    P(
        "Across the 250 analyzed markets, 40,666 episodes were detected at the default 2-cent threshold, versus the "
        "7 single-market episodes Cheng et al. report across 3,042 NBA markets over roughly one month using exact, "
        "live order-book quotes. Table 1 summarizes the comparison."
    ),
    make_table(
        ["", "This analysis (proxy)", "Cheng et al. (order book)"],
        [
            ["Episodes", "40,666", "7"],
            ["Markets", "250 (binary, all categories)", "3,042 (NBA only)"],
            ["Sample window", "~2 years (Nov 2022 – Dec 2024)", "~1 month"],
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
        "This three-order-of-magnitude gap follows directly from the methodological adaptation in Section 3 rather "
        "than indicating that Polymarket is thousands of times less efficient than the reference papers’ NBA sample. "
        "Three factors combine to produce it: a trade print is not a live quote, so two historical fills can easily "
        "sum away from $1.00 by a couple of cents from ordinary bid-ask bounce with no executable mispricing ever "
        "actually resting on the book; the 2-cent threshold used here is deliberately looser than the reference "
        "papers’ exact zero threshold, precisely to accommodate that noise; and the sample spans roughly two years "
        "across all market categories rather than one month of NBA games specifically. The appropriate reading is "
        "that this analysis and Cheng et al.’s answer two different questions with two different instruments: this "
        "thesis measures price-efficiency noise as seen in trade prints, not certified executable arbitrage."
    ),
    H2("4.2 Threshold sensitivity"),
    make_table(
        ["Threshold (¢)", "Episodes", "Markets with ≥1", "Median duration (s)", "Total capped profit ($)"],
        [
            ["0.5", "99,856", "248", "64", "146,784"],
            ["1.0", "94,514", "246", "64", "144,106"],
            ["1.5", "42,744", "241", "62", "110,867"],
            ["2.0 (default)", "40,666", "241", "62", "108,206"],
            ["3.0", "20,135", "232", "64", "81,237"],
            ["5.0", "7,123", "222", "74", "51,680"],
            ["7.5", "3,059", "204", "84", "35,313"],
            ["10.0", "1,836", "194", "90", "27,524"],
        ],
        col_widths=[3 * cm, 3 * cm, 3.4 * cm, 3.7 * cm, 3.6 * cm],
    ),
    Spacer(1, 6),
    P("Table 2: Detection results at eight threshold values, holding all other parameters fixed.", "Caption"),
    P(
        "Episode count and profit decline smoothly and monotonically as the threshold tightens, with no cliff or "
        "discontinuity, and even at a strict 10-cent cutoff, 194 of 250 markets (78%) still register at least one "
        "episode. This shows results are not fragile to the exact cutoff chosen, but — per Section 3.6 — it should "
        "not be read as proof that 2 cents specifically separates real mispricing from noise, since a smooth decay "
        "is equally consistent with a pure noise tail across a heterogeneous market set. A flat, absolute-cents "
        "threshold also does not behave uniformly across markets: measured directly on the 15 highest-trade-count "
        "markets in the sample, restricted to each market’s own valid states (spread observed and usd_bottleneck "
        "at least $10, the same population detect_episodes itself flags from), the share flagged at 2 cents ranges "
        "from 0.3% to 58.0% (Table 2b) — a roughly 190-fold spread, and not a smooth gradient: one market is a "
        "clear outlier at 58%, not a gentle extension of the rest. A market-relative threshold would very plausibly "
        "re-rank which markets appear most mispriced; this is reported here as an open limitation of the "
        "fixed-threshold design."
    ),
    make_table(
        ["Market (condition_id, truncated)", "n_trades", "Valid states", "Flagged @ 2¢", "Rate"],
        [
            ["0xbd3ed58e…", "66,419", "1,154", "4", "0.3%"],
            ["0x1f1d2d92…", "31,428", "545", "3", "0.6%"],
            ["0xbe14bea1…", "41,897", "640", "19", "3.0%"],
            ["0x87d67272…", "34,016", "6,252", "734", "11.7%"],
            ["0x7fd6b916…", "44,289", "8,236", "1,098", "13.3%"],
            ["0xb803598e…", "102,341", "21,203", "2,875", "13.6%"],
            ["0xd1e760f5…", "48,366", "7,989", "1,129", "14.1%"],
            ["0x5401278f…", "50,619", "7,032", "1,031", "14.7%"],
            ["0x54a1d0da…", "47,206", "5,247", "778", "14.8%"],
            ["0x9c66114d…", "70,733", "9,988", "1,570", "15.7%"],
            ["0x70de1b06…", "29,315", "7,258", "1,158", "16.0%"],
            ["0x7d72074a…", "37,778", "8,269", "1,513", "18.3%"],
            ["0xa5ac4cdc…", "47,372", "4,940", "1,046", "21.2%"],
            ["0x393f8148…", "30,676", "7,012", "1,788", "25.5%"],
            ["0x2c2dc19e…", "29,231", "679", "394", "58.0%"],
        ],
        col_widths=[4.3 * cm, 2.7 * cm, 2.8 * cm, 2.7 * cm, 2.5 * cm],
    ),
    Spacer(1, 6),
    P("Table 2b: Fraction of each market’s own valid states flagged at the 2-cent threshold, 15 highest-trade-count markets.", "Caption"),
]

story += [
    H2("4.3 Duration distribution"),
    P(
        "duration_s is only directly measured (the gap between an episode’s first and last flagged state) when an "
        "episode spans more than one state; a single-state episode has no second timestamp to measure against, so "
        "it falls back to that market’s own median gap between unrelated state changes (Section 3.3). This fallback "
        "is the majority case, not an edge case: 26,374 of 40,666 episodes (64.9%) are single-state, meaning nearly "
        "two-thirds of reported durations are imputed from a market’s general trading cadence rather than measured "
        "for that specific episode."
    ),
    make_table(
        ["Percentile", "All episodes (blended)", "Observed only (multi-state, 35.1%)"],
        [
            ["Minimum", "2", "2"],
            ["25%", "20", "17.5"],
            ["50% (median)", "62", "72"],
            ["75%", "156", "286"],
            ["90%", "472", "900"],
            ["95%", "876", "1,538"],
            ["99%", "2,340", "2,935"],
            ["Maximum", "31,259 (~8.7 h)", "15,943 (~4.4 h)"],
        ],
        col_widths=[4.5 * cm, 5.5 * cm, 6 * cm],
    ),
    Spacer(1, 6),
    P("Table 3: Duration percentiles, all episodes vs. the 35.1% with a genuinely observed (not imputed) duration.", "Caption"),
]
story += make_figure(
    "duration_distribution.png",
    "Figure 1: Distribution of episode durations (log scale, all episodes including imputed durations).",
)
story += [
    P(
        "Every percentile shifts substantially upward when restricted to genuinely observed durations — nearly "
        "double at the 90th and 95th percentiles — because a market’s typical trading cadence is necessarily "
        "shorter than the lifetime of the specific, filter-surviving mispricings this analysis targets. The honest "
        "headline is therefore two numbers, not one: median duration is 72 seconds for episodes where duration was "
        "actually measured, and 62 seconds once two-thirds of the sample is silently backfilled with each market’s "
        "general trading frequency instead. Both are still broadly consistent with the reference papers’ finding "
        "that genuine mispricings correct quickly, but the imputed component should not be read as an empirical "
        "measurement. Only 0.12% of episodes ever approach the one-hour staleness cap and none exceed it in a "
        "single step (the cap would have terminated them), so the long tail in observed durations reflects markets "
        "where both tokens kept trading, each within the staleness window, while the price sum stayed persistently "
        "off $1.00 for an extended stretch — a pattern more consistent with a stale trade price lagging true fair "
        "value than with a real arbitrage sitting unexploited for hours."
    ),
]

story += [
    H2("4.4 Profitability distribution"),
    make_table(
        ["Percentile", "Capped profit ($100 budget)", "Uncapped profit"],
        [
            ["25%", "0.97", "0.97"],
            ["50% (median)", "2.00", "2.00"],
            ["75%", "3.00", "4.71"],
            ["90%", "5.00", "11.76"],
            ["95%", "7.18", "20.82"],
            ["99%", "17.22", "69.00"],
            ["Maximum", "907.99", "6,700.00"],
        ],
        col_widths=[5.2 * cm, 5.7 * cm, 5.1 * cm],
    ),
    Spacer(1, 6),
    P("Table 4: Percentiles of per-episode profit (USD), capped and uncapped, after correcting the mint-cost basis (Section 3.5).", "Caption"),
]
story += make_figure(
    "profit_by_market.png",
    "Figure 2: Total capped profit (USD) by market, top 15 markets by aggregate capped profit.",
)
story += [
    P(
        "The typical episode is worth about $2, genuinely retail scale, consistent with the reference papers’ "
        "repeated finding that even real arbitrage on Polymarket is bounded to small size. The mean sits well above "
        "the median in both columns, and the maximum is two to three orders of magnitude above the median. However, "
        "tracing the single largest episode in the dataset (the $907.99 one) back to its raw trades shows it is not "
        "a genuine two-sided mispricing: one token’s price collapsed across several rapid trades over roughly 14 "
        "minutes while its complementary token had zero trades in that window (its price was simply forward-filled "
        "from a much earlier trade), and the price reverted toward $1.00 within minutes once the stale side traded "
        "again. This same one-side-whipsaws-while-the-other-is-stale pattern was confirmed in every top-tail episode "
        "independently inspected, so the profit tail is better described as a small number of single-sided "
        "price-whiplash artifacts against a stale complementary quote than as “large, liquid mispricings” — a more "
        "specific correction than Cheng et al.’s own observation that their aggregate profit was right-skewed by a "
        "single outlier game, which this finding echoes but sharpens. The uncapped column separating from the capped "
        "column above the 75th percentile reflects the $100 budget constraint beginning to bind — the same "
        "liquidity-ceiling pattern the reference papers describe."
    ),
]

story += [
    H2("4.5 Long versus short asymmetry"),
    make_table(
        ["Direction", "Episodes (share)", "Median profit ($)", "Median duration (s)"],
        [
            ["Long (price_sum < 1)", "26,287 (65%)", "2.00", "66"],
            ["Short (price_sum > 1)", "14,379 (35%)", "1.83", "56"],
        ],
        col_widths=[5.5 * cm, 5 * cm, 4.5 * cm, 4 * cm],
    ),
    Spacer(1, 6),
    P("Table 5: Episode count, profit, and duration by direction.", "Caption"),
    P(
        "‘Long’ states, where both tokens appear underpriced, outnumber ‘short’ states roughly two to one, and "
        "last slightly longer. A plausible mechanical explanation is that under forward-filling, a long signal "
        "appears whenever either token’s price has recently drifted down (or its complement up) while the other "
        "side’s last trade has not yet caught up — a statement about staleness direction rather than necessarily "
        "about which side of a genuine mispricing is more common. This asymmetry is reported as an interesting "
        "pattern worth flagging rather than a firm economic claim, since it cannot be ruled out as an artefact of how "
        "forward-filling interacts with each market’s specific update cadence."
    ),
]

story += [
    H2("4.6 Market concentration and the trading-activity confound"),
    make_table(
        ["Top N markets (of 250)", "Share of total capped profit"],
        [["1", "2.6%"], ["5", "11.0%"], ["10", "19.0%"], ["20", "31.2%"], ["50 (20% of markets)", "56.9%"]],
        col_widths=[8 * cm, 8 * cm],
    ),
    Spacer(1, 6),
    P("Table 6: Cumulative share of total capped profit captured by the top N most profitable markets.", "Caption"),
]
story += make_figure(
    "episodes_over_time.png",
    "Figure 3: Distribution of detected episodes over absolute calendar time. Episodes are overwhelmingly "
    "concentrated in the second half of 2024.",
)
story += make_figure(
    "spread_distribution.png",
    "Figure 4: Distribution of maximum mispricing magnitude per episode, in cents.",
)
story += [
    P(
        "241 of 250 markets (96%) register at least one episode, but profit is unevenly distributed across them: "
        "the top 20% of markets by profit account for 57% of the total. Investigating why changes the picture "
        "substantially. A market’s total trade count correlates with its episode count under every measure tried, "
        "though the strength of that relationship depends on the measure: Pearson r = 0.70 on raw counts, Spearman "
        "ρ = 0.51, and Pearson r = 0.46 on log-transformed counts. Raw Pearson overstates the relationship because a "
        "handful of extreme-leverage markets — the same 2024 election-adjacent markets discussed below — do "
        "disproportionate work in it."
    ),
    P(
        "An earlier version of this analysis reported that a market’s calendar lifespan is “essentially "
        "uncorrelated” with episode count (Pearson r = −0.14). That statement does not survive better-suited tests "
        "and has been corrected: Spearman ρ = −0.31 (a moderate, not negligible, monotonic relationship), and in a "
        "multivariate log-log regression of episode count on trade count, dollar volume, and lifespan jointly, "
        "lifespan carries a highly significant negative coefficient (−0.0058, t = −7.76) even after controlling for "
        "trading intensity — while dollar volume’s own coefficient becomes statistically insignificant (t = 0.35) "
        "once trade count is included. Two conclusions follow, and both strengthen rather than weaken the "
        "concentration argument below: trade count, not dollar volume, is the real driver of detected episodes "
        "(volume’s apparent effect is confounded through trade count), and shorter-lived markets generate "
        "significantly more episodes even controlling for how much they trade — the opposite of “essentially "
        "uncorrelated.” Trading intensity, not market size or age, is the dominant driver of episode count: a "
        "market that simply trades more often mechanically generates more forward-fill state changes, and "
        "therefore more chances to be flagged, independent of whether it is truly more prone to mispricing."
    ),
    P(
        "The five highest-volume markets in the sample trade almost entirely within a single, narrow window in "
        "2024. The single highest-profit market’s entire $12.5 million of trading volume falls within November "
        "2024 — the month of the 2024 U.S. presidential election. Episode timing tells the same story: 91.85% of all "
        "40,666 detected episodes occur in the third and fourth quarters of 2024 alone, versus a small handful in "
        "2022–2023 (visible in Figure 3). Ranking markets by total historical USD volume over a two-year window does "
        "not, therefore, produce a broad, representative cross-section of “active Polymarket markets” the way the "
        "reference papers’ NBA-game-market universe is representative of NBA markets specifically; it instead "
        "surfaces a small number of very large, short-lived event markets, plausibly dominated by 2024 election-"
        "related contracts, whose enormous volume in a narrow window mechanically produces most of the detected "
        "episodes — a conclusion the corrected regression above supports more rigorously than the original raw "
        "correlation did."
    ),
]

story += [
    H2("4.7 Episode independence: a clustering caveat"),
    P(
        "Every statistic reported above (medians, percentiles, the concentration and correlation figures) pools all "
        "40,666 episodes as if they were independent observations. Checking this directly: computing a Fano factor "
        "(the variance-to-mean ratio of episodes-per-day, equal to 1.0 for a memoryless/Poisson arrival process) per "
        "market with sufficient history gives a median of 11.5 and a mean of 27.5 across 207 markets, with 72% of "
        "markets showing a Fano factor above 5 — decisive evidence that episodes arrive in bursts concentrated on "
        "specific days within a market rather than at a steady rate. Separately, 7.2% of all episodes (2,928 of "
        "40,666) begin within 30 seconds of the previous same-direction episode ending in the same market, "
        "consistent with a meaningful minority being one continuous mispricing mechanically split in two by a "
        "single momentary dip below the threshold rather than two independent events."
    ),
    P(
        "This does not overturn the qualitative findings above, but it means the effective sample size behind every "
        "pooled statistic in this report is materially smaller than N = 40,666 suggests, and the precision implied "
        "by exact percentiles and correlation coefficients should be read with that in mind. Combined with Sections "
        "4.2–4.6, the appropriate overall reading of this chapter’s results is: mispricing signals of this kind are "
        "real and common in the typical case, but every headline number carries substantially more uncertainty than "
        "a single point estimate suggests, and several specific numbers reported in an earlier version of this "
        "analysis required direct correction rather than only additional caveats."
    ),
    PageBreak(),
]

# ---- 5. Discussion / limitations ----
story += [
    H1("5. Discussion and Limitations"),
    H2("5.1 On corrections from an independent audit"),
    P(
        "Before discussing the limitations of the method itself, it is worth being explicit about the process "
        "behind this section. After an initial version of this analysis was written, an independent adversarial "
        "audit was commissioned against the code and the write-up, checking for logical errors, statistical "
        "soundness, and whether the analysis actually answers its own research question. That audit found one "
        "genuine calculation bug (Section 3.5) and several statistical caveats (Sections 4.2, 4.3, 4.6, 4.7) that "
        "were not part of the original analysis; all have been corrected or incorporated directly into the numbers "
        "and discussion above, rather than appended as an afterthought. A thesis that documents its own corrections "
        "this explicitly is stronger, not weaker, for it: it demonstrates the analysis was pressure-tested against "
        "independent scrutiny rather than taken on faith."
    ),
    H2("5.2 The central methodological caveat"),
    P(
        "The strongest and most important caveat on the results in Section 4 is the trading-activity confound "
        "identified in Section 4.6: because detection is driven by trade prints rather than live quotes, episode "
        "frequency conflates “trades a lot” with “is systematically mispriced.” A market that updates its price "
        "thousands of times will mechanically pass through many transient states where its two asynchronously-"
        "updating tokens’ last prices sum away from $1.00, even if the true, unobserved fair prices were consistent "
        "throughout. This is a direct and unavoidable consequence of substituting last-trade price for a live "
        "bid/ask quote, and it is the single most important qualifier to attach to the headline episode count — "
        "compounded, per Section 4.7, by the fact that episodes are not independent draws even within one market."
    ),
    H2("5.3 Sample concentration and generalizability"),
    P(
        "A second limitation, directly analogous to Yang’s own “Sample Period and Generalizability” limitation "
        "(Section 6.1.1), follows from Section 4.6: these results characterize price efficiency in a handful of very "
        "high-volume 2024 event markets, plausibly election-related, rather than a general, season-long sample of "
        "recurring markets comparable to the reference papers’ NBA focus. The corrected regression in Section 4.6 "
        "makes this a stronger, not weaker, concern than originally stated: shorter-lived markets generate "
        "significantly more episodes even controlling for trading intensity, meaning the sample’s composition, not "
        "just its size, likely shapes the results. Whether the same pattern holds for lower-volume, longer-running "
        "markets, or for a genuinely sport-specific subset if one could be identified, is an open question this "
        "analysis cannot answer on its own."
    ),
    H2("5.4 Measurement-resolution limitations"),
    P(
        "Duration and liquidity are both measured from trade-fill proxies rather than true order-book depth, and "
        "two specific consequences of this are worth restating from Section 4: nearly two-thirds of reported "
        "episode durations are imputed from a market’s general trading cadence rather than directly measured "
        "(Section 4.3), and the fill sizes used to size profit belong to trades already consumed by other "
        "counterparties, not resting liquidity available to a third party (Section 3.5). Separately, this "
        "dataset’s timestamps are block-level, not per-trade: 25.4% of all trade rows in the analyzed universe "
        "share an exact timestamp with another same-side trade and only one can be retained per instant, discarding "
        "real (not dust-sized) trading activity in the process. Timestamps also carry second-level resolution "
        "generally, versus the millisecond-level synchronization achievable from live order-book snapshots in the "
        "reference papers, so duration measurements below a few seconds should be treated as approximate."
    ),
    H2("5.5 Scope exclusions"),
    P(
        "As stated in Section 3.7, combinatorial (cross-market) arbitrage and insider-trading detection are both "
        "out of scope for this thesis, not because they are uninteresting, but because this dataset lacks the "
        "market-type metadata the first requires and because the second is a materially separate methodology this "
        "thesis did not set out to reproduce. It is worth stating plainly that the single-market restriction is not "
        "a compromise forced by this limitation — it is the scope the underlying research question itself asks "
        "for — while the combinatorial exclusion specifically is the genuine, data-driven scope decision."
    ),
    H2("5.6 Future work"),
    P(
        "Three extensions follow naturally from the limitations above. First, if market-type or question-text "
        "metadata could be joined in (for example via Polymarket’s Gamma API), the same episode-detection framework "
        "could be extended to combinatorial arbitrage across related markets, following Chapter 4 of the reference "
        "papers. Second, for markets that remain open today, live CLOB order-book snapshots could be collected "
        "alongside continued trade data to directly validate how well the trade-price proxy used here approximates "
        "true executable arbitrage. Third, since this dataset records maker and taker wallet addresses for every "
        "trade, the same data could support an insider-trading-style behavioral analysis in the spirit of Yang’s "
        "Chapter 5, applied to the broader, non-sport-specific market set analyzed here."
    ),
]

# ---- 6. Conclusion ----
story += [
    H1("6. Conclusion"),
    P(
        "This thesis adapted the order-book-based arbitrage detection methodology of Cheng et al. (2026) and Yang "
        "(2026) to a large, historical, trade-fill dataset that provides no live bid/ask quotes and no market-type "
        "metadata, reusing their state-reconstruction and One-Shot execution conventions wherever the data supported "
        "them and being explicit about where the adaptation departs from their method. Across 250 liquid binary "
        "markets, the resulting trade-price sum-to-1 proxy detected 40,666 episodes that are retail-scale in the "
        "typical case (median $2), directionally consistent with the reference papers’ picture of an "
        "efficient-but-not-frictionless market. An independent audit of this analysis found and corrected one "
        "calculation bug and surfaced several statistical caveats beyond the two originally identified: roughly "
        "two-thirds of reported durations are imputed rather than observed (and observed durations run close to "
        "twice as long); the largest profit outliers are single-sided price-whiplash artifacts rather than genuine "
        "two-sided mispricing; episodes cluster in bursts within a market rather than arriving independently; and a "
        "market’s raw trade count, more than its dollar volume or lifespan, drives detected episode counts — a "
        "relationship a more careful statistical treatment shows to be both weaker in raw correlation terms and, "
        "via the corrected lifespan finding, a stronger argument for the sample’s limited generalizability than "
        "originally stated. Together with the concentration of the highest-volume markets in a narrow window in "
        "late 2024, plausibly the U.S. election, these findings mean the results should be read as a noisy, "
        "audited upper bound on price-efficiency noise in a specific, non-representative slice of Polymarket "
        "activity, not as a certified count of executable arbitrage comparable in precision to order-book-based "
        "studies."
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
