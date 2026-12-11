# How fast does the market react to earnings?

**Question:** after a big-tech earnings release / call, is 80% of the move done
in the first second, 90% in 10 minutes — or 99% in the first second, so there
is nothing to catch?

**Answer: not 99% in the first second.** Median event: **86% of the
first-session move is already in the open, 97% by 60 minutes after the open.**

> **Correction 2026-12-10:** the first version said 97% by +30 min — wrong.
> A bar-timing bug labelled the +60m price as +30m. Corrected to +60 min;
> there is no +30m measurement in this backtest (1h bars cannot give one).
But the median hides a wide spread — in 43% of events the open is under 80%
of the close move, and in 9% the open is in the opposite direction to the
close. The reaction is fast, but the first 1–2 hours of regular trading
still hold real movement. It is not all done at the open.

![Reaction curve](charts/chart1_reaction_curve.png)

## By company — slowest to fastest

![Per ticker](charts/chart2_per_ticker.png)

| Ticker | Median fraction at open | n |
|---|---:|---:|
| GOOGL | 0.99 | 40 |
| META | 0.97 | 43 |
| AMZN | 0.97 | 38 |
| MSFT | 0.90 | 36 |
| MU | 0.86 | 38 |
| AAPL | 0.84 | 36 |
| WMT | 0.80 | 39 |
| TSLA | 0.72 | 41 |
| AMD | 0.70 | 42 |
| NVDA | 0.62 | 39 |

NVDA / AMD / TSLA still have ~30–40% of the day's move left after the open.
GOOGL / META / AMZN are priced by the open.

![Distribution](charts/chart3_distribution.png)

## What was measured

- **Universe:** QQQ top 10 as of 2026-12-08 — AAPL, MSFT, NVDA, AMZN, MU,
  META, TSLA, AMD, GOOGL, WMT. 439 reported earnings, 2016–2026
  (392 after-market, 47 before-market). Median absolute first-session move: 4.8%.
- **"Total move"** = close of the first full session after the release minus
  the pre-release close. **Fraction at a bucket** = (price at bucket − pre) /
  (close − pre). Only events with |move| ≥ 1% are used for fractions (392).
- **Three legs:** daily for 10 years (open vs close), hourly for 2025–26
  (open / +30m / +60m / +120m), 1-minute for the last 30 days (n = 2 — no
  conclusion, minute bars expire after ~30 days).
- **Seconds were not measured.** No free source has tick data for 10 tickers
  × 10 years; that needs a paid Polygon / Alpaca / TAQ feed. The script has a
  `--provider` stub for it and exits rather than inventing numbers.

## Reproduce it

```bash
pip install -r requirements.txt
python earnings_reaction.py --out out/
python -m pytest tests/ -q        # 5 tests, no network, ~4s
python earnings_reaction_charts.py out/ charts/
```

The run caches every input it fetched into `out/cache/` (earnings dates,
daily / 1h / 1m bars). A second run with the same `--out` reproduces the
numbers without touching the network — verified: identical md5 on rerun.
`--refresh` refetches. Data for the 2026-12-10 run is committed in `data/`.

## Limits (read before quoting this)

- Earnings time is Yahoo's stamp (16:00 ET after-market), not the exact
  release / call minute. After-hours prices are not in the data — the open
  is the first regular-session print, the 16:00–09:30 reaction is one gap.
- "Total" = first-session close is a convention; the 5-day move is a median
  1.08× the 1-day move, so the move often continues for days.
- Universe is the top 10 *today*, applied back 10 years (survivorship).
- No costs, no spread, no after-hours access — a post-open drift existing
  says nothing about whether it is tradable.

Full method, hand-checks, and the bug found during the run are in
[docs/summary.md](docs/summary.md). Not investment advice.
