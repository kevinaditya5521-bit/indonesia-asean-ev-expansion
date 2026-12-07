"""Stress-tests the conclusions on the current pipeline outputs.

Bias correction (in-sample and out-of-sample), naive forecasts, fragile stage labels,
weight priors and forecast uncertainty propagated into the score.

Run from the project root:
    .venv\\Scripts\\python reports\\review\\rv_claims.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import review_checks as rc
A5, P = rc.A5, rc.PROC
pd.set_option("display.width", 200)
def rank_table(df, w=rc.W_BASE):
    s = pd.Series(rc.scores(df, w), index=A5).sort_values(ascending=False)
    return f"{s.index[0]} {s.iloc[0]:.3f} > {s.index[1]} {s.iloc[1]:.3f} (ID rank {int(s.rank(ascending=False)['Indonesia'])})"
base = rc.raw_crit
print("BASE:", rank_table(base))
# --- (b) bias over time & out-of-sample correction
tot = rc.tot.copy(); tot["origin"] = pd.to_datetime(tot["origin"]); tot["bias"] = (tot.x - tot.a) / tot.a
early = tot[tot.origin <= "2024-09-01"]; late = tot[tot.origin > "2024-09-01"]
print("\nBias by origin half (12m totals):")
bh = pd.DataFrame({"bias_early(<=2024-09)": early.groupby("area").bias.mean(), "bias_late": late.groupby("area").bias.mean()}).loc[A5]
print(bh.round(3).to_string())
b_early = early.groupby("area").bias.mean()
late = late.assign(xc=late.x / (1 + late.area.map(b_early)))
oos = late.groupby("area").apply(lambda g: pd.Series({"mape_uncorrected": rc.mape(g.a, g.x), "mape_corrected_oos": rc.mape(g.a, g.xc)}), include_groups=False).loc[A5]
print("\nOut-of-sample bias correction (bias from early origins applied to late origins):"); print(oos.round(3).to_string())
# --- bias corrected scenarios (full, half)
bias = rc.err["bias12_model"]
for frac in (1.0, 0.5):
    d = base.copy(); d["size"] = base["size"] / (1 + frac * bias); d["growth"] = d["size"] / rc.mk.ev12.astype(float) - 1
    print(f"Bias-corrected x{frac}:", rank_table(d))
d = base.copy(); d["size"] = base["size"] / (1 + bh["bias_late"]); d["growth"] = d["size"] / rc.mk.ev12.astype(float) - 1
print("Bias-corrected with LATE-origin bias:", rank_table(d))
# --- (c) naive forecast instead of model
fm = pd.read_csv(P / "forecast_monthly.csv"); act = fm[fm.series == "actual"].dropna(subset=["actual"])
last_m = act.sort_values("month").groupby("area").actual.last().loc[A5]
d = base.copy(); d["size"] = 12 * last_m; d["growth"] = d["size"] / rc.mk.ev12.astype(float) - 1
print("\nNaive (12 x last month) for ALL:", rank_table(d)); print("  naive 12m totals:", (12 * last_m).round(-2).to_dict())
d = base.copy(); d.loc["Thailand", "size"] = 12 * last_m["Thailand"]; d.loc["Thailand", "growth"] = d.loc["Thailand", "size"] / rc.mk.loc["Thailand", "ev12"] - 1
print("Naive for THAILAND only:", rank_table(d))
# --- (d) expected stage score from bootstrap distribution
exp_stage = {"Indonesia": .51*1 + .40*.5, "Thailand": .37*1 + .06*.5, "Viet Nam": .75 + .18*.5, "Malaysia": .02 + .92*.5, "Singapore": .95 + .03*.5}
d = base.copy(); d["stage"] = pd.Series(exp_stage)
print("\nExpected stage score (bootstrap-weighted):", {k: round(v, 3) for k, v in exp_stage.items()}, "->", rank_table(d))
d2 = base.copy(); d2.loc["Indonesia", "stage"] = 0.5
print("Worst case ID labelled 'Masih awal':", rank_table(d2))
d3 = base.copy(); d3.loc["Thailand", "stage"] = 0.0
print("TH labelled 'Matang':", rank_table(d3))
# --- (e) plausible weights prior concentrated around base
for k in (5, 20, 50):
    r1, t2, _ = rc.mc(base, rc.W_BASE * k)
    print(f"\nDirichlet(base*{k}) rank1:", r1.round(3).to_dict(), "| top2 ID:", round(t2["Indonesia"], 3))
# --- (f) propagate forecast uncertainty (split-lognormal from P10/P50/P90)
f12 = rc.f12; rng = np.random.default_rng(0); N = 20000; z = 1.2816
def sample(corr):
    zc = rng.standard_normal(N)
    out = {}
    for a in A5:
        zi = zc if corr else rng.standard_normal(N)
        su = np.log(f12.loc[a, "p90"] / f12.loc[a, "p50"]) / z; sd = np.log(f12.loc[a, "p50"] / f12.loc[a, "p10"]) / z
        out[a] = f12.loc[a, "p50"] * np.exp(np.where(zi > 0, su, sd) * zi)
    return pd.DataFrame(out)
for corr in (False, True):
    sz = sample(corr); wins = pd.Series(0, index=A5, dtype=float); id_gt_th = 0
    for i in range(0, N, 10):   # 2000 draws
        d = base.copy(); d["size"] = sz.iloc[i]; d["growth"] = d["size"] / rc.mk.ev12.astype(float) - 1
        s = pd.Series(rc.scores(d), index=A5); wins[s.idxmax()] += 1; id_gt_th += s["Indonesia"] > s["Thailand"]
    print(f"\nForecast uncertainty ({'common shock' if corr else 'independent'}), base weights: rank1 share", (wins / wins.sum()).round(3).to_dict(), f"| P(ID>TH)={id_gt_th / (N/10):.2f}")
# --- (g) min-max sensitivity: ID growth is the max; tiny shifts
print("\nGrowth criterion raw:", base.growth.round(4).to_dict())
