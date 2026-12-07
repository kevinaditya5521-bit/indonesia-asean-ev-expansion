"""Effect of one-off monthly spikes (e.g. Thailand, January 2026) on the forecast and the score.

Smooths the forecast peak month of each country and re-computes the scores.

Run from the project root:
    .venv\\Scripts\\python reports\\review\\rv_spike.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import review_checks as rc
A5 = rc.A5
fm = pd.read_csv(rc.PROC / "forecast_monthly.csv", parse_dates=["month"])
act = fm[fm.series == "actual"]; fut = fm[fm.series == "forecast"]
print("Actual monthly around spikes (k):")
for a in ["Thailand", "Indonesia", "Viet Nam"]:
    s = act[(act.area == a) & (act.month.between("2025-09-01", "2026-04-01"))].set_index("month").actual / 1000
    print(" ", a, s.round(1).to_dict().__repr__().replace("Timestamp(", "").replace(" 00:00:00')", "'"))
# share of last-12m total coming from the single biggest month
for a in A5:
    w = act[act.area == a].sort_values("month").tail(12)
    print(f"  {a:10s} max month = {w.actual.max()/1000:.1f}k ({w.loc[w.actual.idxmax(),'month']:%Y-%m}), share of 12m total = {w.actual.max()/w.actual.sum():.1%}, median month = {w.actual.median()/1000:.1f}k")
# forecast months that repeat the spike: replace by mean of neighbours
f12 = fut[fut.h <= 12].copy()
adj = {}
for a in A5:
    g = f12[f12.area == a].sort_values("h").reset_index(drop=True)
    i = g.p50.idxmax(); nb = g.p50.drop(i)
    neigh = g.p50.iloc[[max(i - 1, 0), min(i + 1, len(g) - 1)]].mean()
    adj[a] = g.p50.sum() - g.p50[i] + neigh
    print(f"  forecast {a:10s} peak {g.p50[i]/1000:.1f}k in {g.month[i]:%Y-%m} vs neighbours {neigh/1000:.1f}k -> f12 {g.p50.sum()/1000:.0f}k -> {adj[a]/1000:.0f}k")
d = rc.raw_crit.copy(); d["size"] = pd.Series(adj); d["growth"] = d["size"] / rc.mk.ev12.astype(float) - 1
s = pd.Series(rc.scores(d), index=A5).sort_values(ascending=False); print("Scores with forecast peak month smoothed:", s.round(3).to_dict())
# also: actual 12m excluding the spike month (TH) affects growth base
