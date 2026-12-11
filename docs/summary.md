# Earnings-reaction speed — QQQ top 10, 2016-2026

**Question (Vadim Shvedov, 2026-12-10):** how fast does the market react to an
earnings release / earnings call? Is 80% of the move done in the first second,
90% in 10 minutes, 95% in 20 minutes — or 99% in the first second, so there
is nothing to catch?

**Short answer: not 99% in the first second — at least not in regular-session
prices you can trade. The median event has 86% of its first-session move
already in the open, and ~97% by 60 minutes after the open. But the median
hides a wide spread: in 43% of events the open is under 80% of the close
move, and in 9% the open is in the opposite direction to the close. The
reaction is fast, but the first 1–2 hours of regular trading still
contain about a third of the move on a typical event — and much more on
NVDA / TSLA / AMD, much less on GOOGL / META / AMZN.**

**CORRECTION 2026-12-10 (same day, after Den spotted a mistake): the first
version said "97% by +30 min". That was wrong — a bar-timing bug labelled
the +60m price as +30m (see "Bug found and fixed", second entry). The
corrected number is 97% by +60 min. There is no +30m measurement in this
backtest at all: 1h bars cannot produce one.**

This is a measurement, not a strategy. No trade is booked, costs are 0 bps
(flagged), and nothing here changes any analyst position.

## Universe and method

- **Universe:** QQQ top 10 as of 2026-12-08 (Invesco holdings that day):
  AAPL, MSFT, NVDA, AMZN, MU, META, TSLA, AMD, GOOGL, WMT — 44.6% of the
  fund. GOOGL is Alphabet class A; GOOG (class C) is the same company, not
  double-counted. AVGO was top-10 in 2025 but had fallen out by 2026-12-08,
  so it is not in the universe.
- **Events:** 439 reported earnings, 2016-01-01 → 2026-12-10 (392 AMC,
  47 BMO), from yfinance `get_earnings_dates` (3 retries; it fails
  intermittently with a connection reset — see script). Median absolute
  first-session move: **4.8%**.
- **Total move (denominator):** close of the first full regular session
  after the release minus the pre-release close. AMC: pre = release-day
  close, first session = next trading day. BMO: pre = prior close, first
  session = release day.
- **Fraction realised at a bucket:** (price at bucket − pre) / (close − pre).
  Only events with |total| ≥ 1% are used for fractions (392 of 439);
  below that the denominator is noise.
- **Script:** `~/workspace/custom-skills/hedgefund-backtest/scripts/earnings_reaction.py`
  — run it with `--out <dir>`; it caches every input it fetched into
  `<dir>/cache/` (earnings dates, daily / 1h / 1m bars), so a second run
  with the same `--out` reproduces the numbers without touching the network.
  `--refresh` refetches. `result.json`, `legA/B/C_*.csv`, `events.csv`
  are in this folder.

## Results

### Leg A — 10 years, daily: how much is already in the open?
n = 392 material events. Fraction of the first-session (close) move
already realised at the open:

| | median | mean | p25 | p75 | share >80% | share >90% |
|---|---|---|---|---|---|---|
| Pooled | **0.86** | 0.84 | 0.54 | 1.18 | 57% | 44% |

- 9% of events: the open is in the **opposite direction** to the close
  (fraction < 0). Example: NVDA 2026-11-17, gapped +2.4% at the open,
  closed −2.9%.
- AMC median 0.87, BMO median 0.76 — no big difference; the release +
  call happen outside regular hours for both groups (AMC call is
  ~17:00 ET, BMO call is pre-open), so the open is the first regular
  print either way.
- The move does not stop at the first close: the 5-trading-day move is
  a median 1.08× the 1-day move — i.e. on a typical event the price
  keeps drifting the same way for days, it does not fully reverse.

Per ticker (median fraction at open, material events):

| Ticker | n | median | mean | median \|total\| |
|---|---|---|---|---|
| GOOGL | 40 | 0.99 | 1.19 | 3.8% |
| META | 43 | 0.97 | 1.00 | 6.0% |
| AMZN | 38 | 0.97 | 1.14 | 5.3% |
| MSFT | 36 | 0.90 | 1.05 | 3.2% |
| MU | 38 | 0.86 | 0.72 | 5.3% |
| AAPL | 36 | 0.84 | 0.89 | 3.4% |
| WMT | 39 | 0.80 | 0.72 | 3.0% |
| TSLA | 41 | 0.72 | 0.61 | 6.0% |
| AMD | 42 | 0.70 | 0.57 | 7.0% |
| NVDA | 39 | 0.62 | 0.50 | 5.2% |

Reading: GOOGL / META / AMZN are priced almost fully by the open;
NVDA / AMD / TSLA still have ~30–40% of the first-session move left
to happen during regular trading.

### Leg B — 2025–2026, hourly: the first four hours after the open
79 events, 69 material. Fraction of the close move realised by:

| Bucket | median | mean | share >90% |
|---|---|---|---|
| +60 min (10:30 ET) | **0.97** | 0.88 | 62% |
| +120 min (11:30 ET) | **1.03** | 0.94 | 65% |
| +180 min (12:30 ET) | **1.01** | 0.93 | 71% |
| +240 min (13:30 ET) | **1.03** | 0.99 | 75% |

So by 60 minutes after the open the median event is done — but again
the spread is wide (p25 at +60m is 0.77, p75 is 1.23). The remaining
~30% of events still move materially after 10:30. There is no +30m
bucket here: 1h bars are labelled by bar start and close at bar end,
so the earliest intraday price 1h data can give is the 09:30 bar's
close at 10:30 (+60m).

### Leg C — last 30 days, minute bars: n = 2, no conclusion
Only two earnings fell in yfinance's 1-minute window (max ~30 days back,
8 days per request): NVDA 2026-11-17 (total −2.9%; frac +1m −0.77,
+5m −0.60, +10m −0.24, +30m +0.14, +60m +0.37 — a full intraday
reversal) and WMT 2026-11-19 (total −1.0%, just above the 1% cut;
frac +1m 2.35, +5m 2.21 — a small denominator blowing the ratio up).
With n = 2 this leg says nothing on its own. Minute data expires after
~30 days, so this leg is only reproducible if the script is run
promptly after each earnings season — it cannot be backfilled later
from yfinance.

### Seconds — not measured, not faked
No free source gives second / tick data for 10 tickers × 10 years.
That leg needs a paid Polygon / Alpaca / TAQ feed. The script has a
`--provider` stub for it and exits rather than inventing numbers when
no key is wired in. What the legs above do establish is an upper bound
on what a seconds-level edge could be in regular session: the open
already contains a median 86% of the day's move, and the move that
remains is spread over the first 60–180 minutes, not concentrated in
the first seconds of regular trading. The after-hours move (release +
call, 16:00–18:00 ET) is where most of the reaction lives — and that
is exactly the part free regular-session data cannot see.

## Hand-check (independent recomputation from the raw cached bars)

- NVDA 2026-11-17: pre adj close 155.21, first session 2026-11-18
  open (adj) 158.94, close 150.72 → total −2.89%, open +2.40%,
  fraction −0.83. Matches the script row exactly.
- AAPL 2026-07-30: pre 332.89, open (adj) 304.32, close 308.41 →
  total −7.35%, open −8.58%, fraction 1.17. Matches exactly.
- MSFT 2026-07-29: pre 389.05, open (adj) 436.23, close 449.38 →
  total +15.51%, open +12.13%, fraction 0.78. Matches exactly.

## Bugs found and fixed during this run

### 1. Raw Open vs Adj Close
First run mixed raw `Open` with dividend-adjusted `Adj Close` for the
pre-release price. That invented a ~10–20% gap on old events (cumulative
dividends) — MSFT's median fraction at open came out 1.51. Fixed by
adjusting the open (and every intraday close) by the day's
Adj Close / Close factor. MSFT median is now 0.90, and the three
hand-checks above reproduce exactly. The fix is in the script; the
first (wrong) result.json was overwritten, not kept.

### 2. Hourly-bar timing — the +30m label was wrong (Den's review, 2026-12-10)
The first version's `price_at(30)` took the last 1h bar starting at or
before 10:00 — the 09:30 bar — and used its close. That close is the
price at 10:30, not 10:00. So "frac_30m" was really frac at +60m,
"frac_60m" was +120m, "frac_120m" was +180m. The values were right, the
labels were shifted +60 min, and the headline "97% by +30 min" was
false. Fixed by indexing bars directly: bar 0 (09:30) close = +60m,
bar 1 = +120m, bar 2 = +180m, bar 3 = +240m. Leg A (daily) was
recomputed independently from raw bars and is unchanged — medians
identical to 3 decimals. The 1-minute leg had the same class of error
at 1-minute scale (price at +k min used the bar starting at +k, whose
close is +k+1); fixed the same way. The Russian draft sent to Vadim
before this fix carried the wrong "+30 min" claim — do not use it.

## Limitations

- **Earnings time is Yahoo's stamp** (16:00 ET for AMC, ~06:00–09:00 for
  BMO), not the exact press-release / call minute. The release-to-call
  gap (~1 hour) is not resolved in any leg.
- **After-hours / pre-market prices are not in the data.** The open is
  the first observable regular-session price; the reaction between
  16:00 and 09:30 is one number (the gap), not a path.
- **"Total move" = first-session close** is a convention, not a fact.
  The 5-day median (1.08×) shows the move often continues; using a
  5-day denominator would lower every fraction above.
- **Survivorship / universe:** the universe is the top 10 *today*,
  applied back 10 years. Names that were top-10 in 2016 and later fell
  out (e.g. AVGO's predecessors, Intel) are not in it.
- **yfinance is flaky:** `get_earnings_dates` fails intermittently
  (connection reset); the script retries 3× and caches, but a fresh
  `--refresh` run on a bad day may fail on one ticker.
- **Minute leg is perishable** (see Leg C): 1m bars go back ~30 days.
- **No costs, no spread, no after-hours access** — even where a
  post-open drift exists, this says nothing about whether it is
  tradable after spread and slippage.
