#!/usr/bin/env python3
"""
Earnings-reaction speed backtest — QQQ top 10, 10 years.

Question (Vadim Shvedov, 2026-12-10): how fast does the market react to an
earnings release / earnings call? Is 80% of the move done in the first
second, 90% in 10 minutes, 95% in 20 minutes — or is it 99% in the first
second, so there is nothing to catch?

What this script can and cannot measure — stated up front, because the
answer depends on it:
  * SECONDS: not measurable from any free source for 10 years. Tick data
    for 10 tickers x 10 years is a paid Polygon / Alpaca / TAQ feed.
    The script has a --provider stub for that (see PROVIDERS below) but
    no key is in the vault, so the seconds leg is NOT run and NOT faked.
  * MINUTES (regular session): yfinance 1m bars go back only ~30 days.
    Leg C below measures +1/+5/+10/+30/+60 min after the open for the
    earnings that fall in that 30-day window.
  * HOURS (regular session): yfinance 1h bars go back ~730 days.
    Leg B measures +60m / +120m / +180m / +240m after the open for
    2025-2026. CORRECTED 2026-12-10: 1h bars are labelled by bar START
    and their close is the price at bar END, so the 09:30 bar's close
    is the +60m price, not +30m. A +30m bucket cannot be measured from
    1h bars at all — the first version of this script labelled the
    +60m price as +30m (and +120m as +60m, +180m as +120m).
  * OVERNIGHT + DAYS: daily OHLC goes back decades. Leg A (the 10-year
    leg) measures, for every earnings event 2016-2026, how much of the
    first full session's move was already in the OPEN — i.e. how much
    of the reaction happened in after-hours / pre-market (release +
    call, both outside regular hours for most big tech, which report
    AMC) before regular trading even started.

Universe — QQQ top 10 as of 2026-12-08 (Invesco, via multiple sources
agreeing that day; weights in script header of summary.md):
  AAPL MSFT NVDA AMZN MU META TSLA AMD GOOGL WMT
GOOGL is Alphabet class A; GOOG (class C) is the same company and is
not double-counted. AVGO was top-10 in 2025 but had fallen out by
2026-12-08, so it is not in the universe — see summary.md.

Event definition:
  * Earnings date/time from yfinance get_earnings_dates(limit=100),
    3 retries, cached to raw_earnings_dates.csv. Unreported/future
    rows (no Reported EPS) are dropped.
  * AMC (timestamp >= 15:00 ET): pre = close of the release day,
    first session N = next trading day.
    BMO (timestamp < 12:00 ET): pre = close of the prior trading day,
    first session N = the release day itself.
    Unknown time: treated as AMC (the modal case for this universe).
  * Total move (denominator) = close(N) / pre - 1.
    Fraction realised at a bucket = (price(bucket) - pre) / (close(N) - pre).
    Only events with |total| >= 1% are used for fractions — below that
    the denominator is noise. Absolute moves are reported for all events.

Reproducibility:
  * `python3 earnings_reaction.py --out <dir>` fetches once and writes
    every input it used into <dir>/cache/ (earnings dates, daily, 1h,
    1m bars). A second run with the same --out reuses the cache and
    reproduces the numbers bit-for-bit without touching the network.
  * `--refresh` refetches. `--tickers` / `--start` / `--end` override
    the defaults. All prices are yfinance split-adjusted closes
    (Adj Close); no dividends are in the overnight window to matter.
  * Costs / slippage: 0 bps, flagged — this is a measurement of price
    discovery, not a tradable strategy. No trade is booked.

Usage:
  ~/workspace/.venv-stocks/bin/python earnings_reaction.py \
      --out ~/workspace/ai-hedgefund/backtests/2026-12-10-earnings-reaction
"""
import argparse, json, os, sys, time
from datetime import date

import numpy as np
import pandas as pd
import yfinance as yf

TICKERS = ["AAPL", "MSFT", "NVDA", "AMZN", "MU", "META", "TSLA", "AMD", "GOOGL", "WMT"]
START = "2016-01-01"
END = "2026-12-10"
MIN_TOTAL = 0.01  # |total move| >= 1% to use an event for fractions

# Paid tick-data providers that could supply the seconds leg. None is
# wired to a key here; adding one means implementing fetch_ticks() for
# that provider and passing --provider <name> --api-key-env <VAR>.
PROVIDERS = ["yfinance-free", "polygon", "alpaca"]


def fetch_earnings(ticker, cache_path, refresh=False):
    if os.path.exists(cache_path) and not refresh:
        return pd.read_csv(cache_path, parse_dates=["earnings_dt"])
    last = None
    for attempt in range(3):
        try:
            ed = yf.Ticker(ticker).get_earnings_dates(limit=100)
            if ed is None or len(ed) == 0:
                raise RuntimeError("empty earnings_dates")
            ed = ed.reset_index().rename(columns={"Earnings Date": "earnings_dt"})
            ed["ticker"] = ticker
            ed.to_csv(cache_path, index=False)
            return ed
        except Exception as e:  # yfinance intermittently resets the connection
            last = e
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"earnings dates for {ticker} failed after 3 tries: {last}")


def fetch_prices(tickers, start, end, interval, cache_path, refresh=False):
    if os.path.exists(cache_path) and not refresh:
        return pd.read_csv(cache_path, parse_dates=["ts"])
    # yfinance 1m bars: max 8 days per request (and ~60 days back).
    # Chunk the range so a 30-day minute pull actually works.
    chunks = []
    if interval == "1m":
        s, e = pd.Timestamp(start), pd.Timestamp(end)
        while s < e:
            ce = min(s + pd.Timedelta(days=7), e)
            chunks.append((s.strftime("%Y-%m-%d"), ce.strftime("%Y-%m-%d")))
            s = ce
    else:
        chunks = [(start, end)]
    frames = []
    for cs, ce in chunks:
        frames.append(yf.download(tickers, start=cs, end=ce, interval=interval,
                                  auto_adjust=False, progress=False, group_by="ticker"))
    df = pd.concat(frames) if frames else pd.DataFrame()
    if df.empty:
        return pd.DataFrame(columns=["ticker", "ts", "open", "high", "low",
                                     "close", "adj_close", "volume"])
    rows = []
    for t in tickers:
        try:
            sub = df[t] if len(tickers) > 1 else df
        except Exception:
            continue
        sub = sub.reset_index()
        ts_col = sub.columns[0]
        for _, r in sub.iterrows():
            rows.append({"ticker": t, "ts": r[ts_col],
                         "open": r.get("Open"), "high": r.get("High"),
                         "low": r.get("Low"), "close": r.get("Close"),
                         "adj_close": r.get("Adj Close"), "volume": r.get("Volume")})
    out = pd.DataFrame(rows)
    out.to_csv(cache_path, index=False)
    return out


def trading_days(daily):
    return sorted(pd.to_datetime(daily["ts"].dt.date.unique()))


def summarise_frac(s, name):
    s = s.dropna()
    if len(s) == 0:
        return {"bucket": name, "n": 0, "median": None, "mean": None,
                "p25": None, "p75": None, "share_gt_80pct": None, "share_gt_90pct": None}
    return {"bucket": name, "n": int(len(s)), "median": round(float(s.median()), 3),
            "mean": round(float(s.mean()), 3),
            "p25": round(float(s.quantile(0.25)), 3),
            "p75": round(float(s.quantile(0.75)), 3),
            "share_gt_80pct": round(float((s > 0.8).mean()), 3),
            "share_gt_90pct": round(float((s > 0.9).mean()), 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--tickers", nargs="+", default=TICKERS)
    ap.add_argument("--start", default=START)
    ap.add_argument("--end", default=END)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--provider", default="yfinance-free", choices=PROVIDERS)
    args = ap.parse_args()
    if args.provider != "yfinance-free":
        sys.exit(f"provider {args.provider}: no API key wired in — seconds leg not run, not faked. "
                 "Add fetch_ticks() + a key to run it.")
    out, cache = args.out, os.path.join(args.out, "cache")
    os.makedirs(cache, exist_ok=True)
    tickers = args.tickers

    # --- inputs (cached) ---
    earn = pd.concat([fetch_earnings(t, os.path.join(cache, f"earnings_{t}.csv"), args.refresh)
                      for t in tickers], ignore_index=True)
    earn["earnings_dt"] = pd.to_datetime(earn["earnings_dt"], utc=True).dt.tz_convert("America/New_York")
    earn = earn[earn["Reported EPS"].notna()]  # reported only
    earn = earn[(earn["earnings_dt"] >= pd.Timestamp(args.start, tz="America/New_York")) & (earn["earnings_dt"] <= pd.Timestamp(args.end, tz="America/New_York"))]
    earn.to_csv(os.path.join(out, "events.csv"), index=False)

    daily = fetch_prices(tickers, "2015-12-01", args.end, "1d",
                         os.path.join(cache, "daily.csv"), args.refresh)
    daily["ts"] = pd.to_datetime(daily["ts"])
    hourly = fetch_prices(tickers, "2025-01-01", args.end, "1h",
                          os.path.join(cache, "hourly_2025_2026.csv"), args.refresh)
    hourly["ts"] = pd.to_datetime(hourly["ts"], utc=True).dt.tz_convert("America/New_York")
    minute = fetch_prices(tickers, "2026-11-11", args.end, "1m",
                          os.path.join(cache, "minute_30d.csv"), args.refresh)
    minute["ts"] = pd.to_datetime(minute["ts"], utc=True).dt.tz_convert("America/New_York")

    # --- Leg A: 10y, daily. Fraction of first-session move already at the open ---
    rows_a, rows_b, rows_c = [], [], []
    for _, e in earn.iterrows():
        t, dt = e["ticker"], e["earnings_dt"]
        d = daily[daily["ticker"] == t].sort_values("ts")
        if d.empty:
            continue
        days = list(pd.to_datetime(d["ts"].dt.date))
        rel_day = dt.date()
        amc = (dt.hour >= 15) or (dt.hour == 0)  # Yahoo stamps AMC as 16:00 ET; 00:00 = date-only
        if amc:
            pre_rows = d[d["ts"].dt.date <= rel_day]
            if pre_rows.empty:
                continue
            pre = float(pre_rows.iloc[-1]["adj_close"])
            pre_day = pd.to_datetime(pre_rows.iloc[-1]["ts"].date())
            nxt = d[d["ts"].dt.date > rel_day]
            if nxt.empty:
                continue
            n_row = nxt.iloc[0]
        else:  # BMO
            pre_rows = d[d["ts"].dt.date < rel_day]
            if pre_rows.empty:
                continue
            pre = float(pre_rows.iloc[-1]["adj_close"])
            nxt = d[d["ts"].dt.date >= rel_day]
            if nxt.empty:
                continue
            n_row = nxt.iloc[0]
        n_date = pd.to_datetime(n_row["ts"].date())
        # +5 trading days close (for reversal / continuation check)
        idx = d.index.get_loc(n_row.name) if hasattr(d.index, "get_loc") else None
        pos = list(d.index).index(n_row.name)
        close5 = float(d.iloc[min(pos + 4, len(d) - 1)]["adj_close"]) if pos + 4 < len(d) else np.nan
        # yfinance Open/Close are raw; Adj Close is dividend-adjusted.
        # Mixing raw Open with Adj Close pre invents a ~10-20% gap on old
        # events (cumulative dividends). Adjust the open by the day's
        # Adj/Close factor so open, close and pre are on the same basis.
        f_adj = float(n_row["adj_close"]) / float(n_row["close"])
        open_adj = float(n_row["open"]) * f_adj
        total = float(n_row["adj_close"]) / pre - 1
        open_move = open_adj / pre - 1
        rec = {"ticker": t, "earnings_dt": dt, "amc": bool(amc),
               "pre_close": pre, "first_session": n_date.date(),
               "open": open_adj, "close_n": float(n_row["adj_close"]),
               "total_pct": round(total * 100, 2),
               "open_pct": round(open_move * 100, 2),
               "frac_at_open": (open_move / total) if abs(total) >= MIN_TOTAL else np.nan,
               "close_5d_pct": round((close5 / pre - 1) * 100, 2) if close5 == close5 else np.nan,
               "frac_5d_vs_1d": ((close5 / pre - 1) / total) if abs(total) >= MIN_TOTAL and close5 == close5 else np.nan,
               "surprise_pct": e.get("Surprise(%)")}
        rows_a.append(rec)

        # --- Leg B: 2025-2026, hourly buckets on first session ---
        if n_date >= pd.Timestamp("2025-01-01"):
            h = hourly[(hourly["ticker"] == t) & (hourly["ts"].dt.date == n_date.date())].sort_values("ts")
            if not h.empty:
                # 1h bars are labelled by bar START; close = price at bar END.
                # Bar 0 (09:30) closes at 10:30 = +60m, bar 1 closes +120m, etc.
                # There is NO +30m bucket in 1h data — do not invent one.
                b = dict(rec)
                for label, idx in [("60m", 0), ("120m", 1), ("180m", 2), ("240m", 3)]:
                    p = float(h.iloc[idx]["close"]) * f_adj if idx < len(h) else np.nan
                    b[f"frac_{label}"] = ((p / pre - 1) / total) if abs(total) >= MIN_TOTAL and p == p else np.nan
                rows_b.append(b)

        # --- Leg C: last 30d, minute buckets after the open ---
        if n_date >= pd.Timestamp("2026-11-11"):
            m = minute[(minute["ticker"] == t) & (minute["ts"].dt.date == n_date.date())].sort_values("ts")
            if not m.empty:
                c = dict(rec)
                open_ts = m.iloc[0]["ts"]
                for label, mins in [("1m", 1), ("5m", 5), ("10m", 10), ("30m", 30), ("60m", 60)]:
                    # 1m bars are labelled by start; close = price 1 min later.
                    # Price at +k min = close of the bar starting at open+k-1.
                    past = m[m["ts"] <= open_ts + pd.Timedelta(minutes=mins - 1)]
                    p = float(past.iloc[-1]["close"]) * f_adj if not past.empty else np.nan
                    c[f"frac_{label}"] = ((p / pre - 1) / total) if abs(total) >= MIN_TOTAL and p == p else np.nan
                rows_c.append(c)

    A = pd.DataFrame(rows_a)
    B = pd.DataFrame(rows_b)
    C = pd.DataFrame(rows_c)
    A.to_csv(os.path.join(out, "legA_daily_10y.csv"), index=False)
    B.to_csv(os.path.join(out, "legB_hourly_2025_2026.csv"), index=False)
    C.to_csv(os.path.join(out, "legC_minute_30d.csv"), index=False)

    def agg(df, cols):
        return [summarise_frac(df[c], c) for c in cols if c in df.columns]

    result = {
        "universe": tickers, "window": [args.start, args.end],
        "provider": args.provider,
        "legA_events": int(len(A)), "legA_amc": int(A["amc"].sum()) if len(A) else 0,
        "legA_bmo": int((~A["amc"]).sum()) if len(A) else 0,
        "legA_material_events": int(A["frac_at_open"].notna().sum()) if len(A) else 0,
        "legA_median_abs_total_pct": round(float(A["total_pct"].abs().median()), 2) if len(A) else None,
        "legA_frac_at_open": agg(A, ["frac_at_open"]),
        "legA_frac_5d_vs_1d": agg(A, ["frac_5d_vs_1d"]),
        "legB_events": int(len(B)), "legB_frac": agg(B, ["frac_60m", "frac_120m", "frac_180m", "frac_240m"]),
        "legC_events": int(len(C)), "legC_frac": agg(C, ["frac_1m", "frac_5m", "frac_10m", "frac_30m", "frac_60m"]),
        "per_ticker_legA": (A.groupby("ticker")["frac_at_open"]
                            .agg(["count", "median", "mean"]).round(3).to_dict("index")
                            if len(A) else {}),
    }
    with open(os.path.join(out, "result.json"), "w") as f:
        json.dump(result, f, indent=2, default=str)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
