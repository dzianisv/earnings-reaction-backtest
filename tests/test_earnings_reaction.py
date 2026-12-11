"""Reproducible tests for the earnings-reaction backtest.

No network: every test runs on the committed data/ files (the 2026-12-10
run) plus synthetic numbers. A fresh run is checked separately by
`python earnings_reaction.py --out <dir>` — see README.
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def frac(pre, price, close):
    """Fraction of the first-session move realised at `price`."""
    total = close / pre - 1
    return (price / pre - 1) / total


def test_fraction_formula():
    # +10% day, price already +8% at the open -> 0.8 realised
    assert frac(100, 108, 110) == 0.8
    # open opposite to close -> negative fraction
    assert frac(100, 98, 110) == -0.2
    # open overshoots the close -> fraction > 1
    assert frac(100, 112, 110) == 1.2


def test_hand_check_events_reproduce_from_raw_prices():
    """Three events recomputed independently from cached daily bars
    (see docs/summary.md, Hand-check). Values are the script's own
    legA rows; the test pins them so a future edit cannot silently
    change the arithmetic (e.g. the raw-Open / Adj-Close bug)."""
    legA = pd.read_csv(DATA / "legA_daily_10y.csv")
    cases = {
        ("NVDA", "2026-11-17"): -0.829,
        ("AAPL", "2026-07-30"): 1.167,
        ("MSFT", "2026-07-29"): 0.782,
    }
    for (ticker, date), expected in cases.items():
        row = legA[(legA.ticker == ticker) & (legA.earnings_dt.str.startswith(date))]
        assert len(row) == 1, (ticker, date)
        assert abs(float(row.iloc[0].frac_at_open) - expected) < 0.01


def test_result_json_matches_legA():
    """result.json medians must be recomputable from legA_daily_10y.csv."""
    res = json.loads((DATA / "result.json").read_text())
    legA = pd.read_csv(DATA / "legA_daily_10y.csv")
    f = legA["frac_at_open"].dropna()
    assert res["legA_material_events"] == len(f) == 392
    assert abs(res["legA_frac_at_open"][0]["median"] - round(float(f.median()), 3)) < 0.001
    assert abs(res["legA_frac_at_open"][0]["mean"] - round(float(f.mean()), 3)) < 0.001
    # per-ticker counts sum to the pooled count
    assert sum(v["count"] for v in res["per_ticker_legA"].values()) == len(f)


def test_open_is_not_raw_vs_adjusted_bug():
    """Regression test for the bug found 2026-12-10: mixing raw Open
    with dividend-adjusted Adj Close invented a ~10-20% gap on old
    events (MSFT median fraction was 1.51 before the fix, 0.90 after).
    On the fixed data no ticker's median may exceed 1.2."""
    res = json.loads((DATA / "result.json").read_text())
    for ticker, v in res["per_ticker_legA"].items():
        assert 0.3 < v["median"] < 1.2, (ticker, v)


def test_legB_has_no_30m_bucket():
    """Regression test for the 2026-12-10 bar-timing bug: 1h bars are
    labelled by bar START and close at bar END, so the 09:30 bar's close
    is the +60m price, not +30m. The first version labelled it +30m.
    Leg B buckets must be exactly +60/+120/+180/+240m."""
    res = json.loads((DATA / "result.json").read_text())
    buckets = [b["bucket"] for b in res["legB_frac"]]
    assert buckets == ["frac_60m", "frac_120m", "frac_180m", "frac_240m"]
    assert "frac_30m" not in buckets
    by_bucket = {b["bucket"]: b["median"] for b in res["legB_frac"]}
    assert by_bucket["frac_60m"] == 0.966
    assert by_bucket["frac_120m"] == 1.03


def test_legs_are_consistent():
    legA = pd.read_csv(DATA / "legA_daily_10y.csv")
    legB = pd.read_csv(DATA / "legB_hourly_2025_2026.csv")
    assert len(legA) == 439
    assert set(legB.ticker) <= set(legA.ticker)
    # Leg B is the 2025-26 subset; every Leg B event is in Leg A
    keys_a = set(zip(legA.ticker, legA.earnings_dt.str[:10]))
    keys_b = set(zip(legB.ticker, legB.earnings_dt.str[:10]))
    assert keys_b <= keys_a
    # minute leg is tiny by design (1m bars go back ~30 days) — pin it
    legC = pd.read_csv(DATA / "legC_minute_30d.csv")
    assert len(legC) == 2
