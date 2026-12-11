#!/usr/bin/env python3
"""Charts for the earnings-reaction backtest. Reads the run's CSVs, writes PNGs.
Usage: python3 earnings_reaction_charts.py <backtest-dir> <out-dir>
System python3 (matplotlib 3.6) — the .venv-stocks env has no matplotlib.
"""
import json, sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SRC, OUT = sys.argv[1], sys.argv[2]
import os
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.size": 12, "axes.titlesize": 14, "axes.labelsize": 12,
                     "figure.dpi": 150, "savefig.bbox": "tight"})
A = pd.read_csv(f"{SRC}/legA_daily_10y.csv")
B = pd.read_csv(f"{SRC}/legB_hourly_2025_2026.csv")
res = json.load(open(f"{SRC}/result.json"))

# 1 — reaction curve: median fraction realised vs time after the open
# open from Leg A (10y, n=392), +30/+60/+120m from Leg B (2025-26, n=69), close = 1.0 by definition
pts = [("Open", 0, 0.859, 0.543, 1.178),
       ("+60 min", 60, 0.966, 0.766, 1.233),
       ("+120 min", 120, 1.030, 0.769, 1.165),
       ("+180 min", 180, 1.012, 0.869, 1.129),
       ("Close", 390, 1.0, 1.0, 1.0)]
x = list(range(len(pts))); med = [p[2] for p in pts]
lo = [p[3] for p in pts]; hi = [p[4] for p in pts]
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.fill_between(x, lo, hi, alpha=0.2, label="Middle 50% of events (p25–p75)")
ax.plot(x, med, marker="o", linewidth=2, label="Median event")
ax.axhline(1.0, color="grey", linestyle="--", linewidth=1)
ax.axhline(0.86, color="grey", linestyle=":", linewidth=1)
for xi, m in zip(x, med):
    ax.annotate(f"{m:.2f}", (xi, m), textcoords="offset points", xytext=(0, 10), ha="center", fontsize=11)
ax.set_xticks(x); ax.set_xticklabels([p[0] for p in pts])
ax.set_ylabel("Fraction of the day's move realised")
ax.set_title("How fast is the earnings move done?\nQQQ top 10, 439 earnings 2016–2026")
ax.set_ylim(0.3, 1.35); ax.legend(loc="lower right"); ax.grid(alpha=0.3)
fig.savefig(f"{OUT}/chart1_reaction_curve.png"); plt.close(fig)

# 2 — per-ticker median fraction at the open
t = A.groupby("ticker")["frac_at_open"].agg(["median", "count"]).sort_values("median")
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.barh(t.index, t["median"], color="#2a6fdb")
ax.axvline(1.0, color="red", linestyle="--", linewidth=1)
ax.text(1.0, 9.7, "1.0 = fully priced at the open", color="red", ha="right", va="bottom", fontsize=11)
for i, (tk, r) in enumerate(t.iterrows()):
    ax.text(r["median"] + 0.02, i, f"{r['median']:.2f}  (n={int(r['count'])})", va="center", fontsize=11)
ax.set_xlim(0, 1.25); ax.set_xlabel("Median fraction of the day's move already in the open")
ax.set_title("Slowest to price in: NVDA / AMD / TSLA\nFastest: GOOGL / META / AMZN")
ax.grid(axis="x", alpha=0.3)
fig.savefig(f"{OUT}/chart2_per_ticker.png"); plt.close(fig)

# 3 — distribution of fraction at open (pooled)
f = A["frac_at_open"].dropna()
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.hist(f, bins=np.arange(-1.5, 3.01, 0.2), color="#2a6fdb", edgecolor="white")
ax.axvline(1.0, color="red", linestyle="--", linewidth=1.5, label="Open = close move (1.0)")
ax.axvline(0.86, color="orange", linestyle="--", linewidth=1.5, label="Median (0.86)")
ax.axvline(0, color="grey", linestyle=":", linewidth=1, label="Open opposite to close (0)")
ax.set_xlabel("Fraction of the day's move realised at the open")
ax.set_ylabel("Earnings events")
ax.set_title(f"Distribution: wide, not 99% at the open\nn={len(f)} material events (|move| ≥ 1%)")
ax.legend(); ax.grid(axis="y", alpha=0.3)
fig.savefig(f"{OUT}/chart3_distribution.png"); plt.close(fig)
print("wrote", sorted(os.listdir(OUT)))
