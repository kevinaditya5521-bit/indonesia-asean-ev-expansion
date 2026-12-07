"""Re-computes the key numbers in executive_summary.md with separate code.

Validation cross-check of the pipeline. Deliberately does NOT use src/ modules, the
SQL views or the notebooks: market numbers come straight from the raw Ember
CSV with plain pandas; scores, Monte Carlo and break-even are re-implemented.
Model outputs (forecast_monthly.csv, backtest_predictions.csv, clusters.csv)
are taken as given, because re-fitting the model is a separate check.

Run from the project root:
    .venv\\Scripts\\python reports\\review\\review_checks.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "monthly_ev_sales.csv"
PROC = ROOT / "data" / "processed"
A5 = ["Indonesia", "Thailand", "Viet Nam", "Malaysia", "Singapore"]
W_BASE = np.array([0.30, 0.20, 0.20, 0.15, 0.15])   # size, growth, headroom, stage, risk
CRIT = ["size", "growth", "headroom", "stage", "risk"]

# ---------------------------------------------------------------- 1. market
raw = pd.read_csv(RAW, parse_dates=["Date"])
det = raw[(raw["Data frequency"] == "Monthly") & (~raw["Is aggregate drivetrain"]) & raw["Area"].isin(A5)]
det = det.assign(is_ev=det["Drivetrain"].isin(["Battery electric", "Plug-in hybrid"]))
m = (det.groupby(["Area", "Date"])
        .apply(lambda g: pd.Series({"ev": g.loc[g.is_ev, "Registrations"].sum(),
                                    "all": g["Registrations"].sum()}), include_groups=False)
        .reset_index())
mk = {}
for a, g in m.groupby("Area"):
    g = g.set_index("Date").asfreq("MS")
    assert g["all"].notna().all(), f"gap in {a}"
    last = g.index.max()
    w = g.loc[last - pd.DateOffset(months=11):last]
    wp = g.loc[last - pd.DateOffset(months=23):last - pd.DateOffset(months=12)]
    assert len(w) == 12 and len(wp) == 12
    mk[a] = {"last": last.date(), "ev12": w.ev.sum(), "all12": w["all"].sum(),
             "share12": w.ev.sum() / w["all"].sum(), "headroom": w["all"].sum() - w.ev.sum(),
             "growth12": w.ev.sum() / wp.ev.sum() - 1}
mk = pd.DataFrame(mk).T.loc[A5]

# Ember's own aggregate rows, as an external cross-check
agg = raw[(raw.Drivetrain == "Electric vehicle (BEV+PHEV)") & raw.Area.isin(A5)]
ember_share = {a: agg[(agg.Area == a) & (agg.Date == pd.Timestamp(mk.loc[a, "last"]))]
               ["Rolling 12-month share of registrations (%)"].iloc[0] / 100 for a in A5}

# ---------------------------------------------------------------- 2. forecast inputs
fm = pd.read_csv(PROC / "forecast_monthly.csv")
fut = fm[fm.series == "forecast"]
f12 = fut[fut.h <= 12].groupby("area")[["p10", "p50", "p90"]].sum().loc[A5]
stage = pd.read_csv(PROC / "clusters.csv").set_index("area").loc[A5, "stage_score"]

raw_crit = pd.DataFrame({
    "size": f12.p50,
    "growth": f12.p50 / mk.ev12.astype(float) - 1,
    "headroom": mk.headroom.astype(float),
    "stage": stage,
    "risk": (f12.p90 - f12.p10) / f12.p50,
})


def norm(df):
    out = pd.DataFrame(index=df.index)
    for c in CRIT:
        x = df[c].astype(float)
        if c == "stage":
            out[c] = x
        else:
            s = (x - x.min()) / (x.max() - x.min())
            out[c] = 1 - s if c == "risk" else s
    return out


def scores(df, w=W_BASE):
    return norm(df)[CRIT].to_numpy() @ (np.asarray(w) / np.sum(w))


base = pd.Series(scores(raw_crit), index=A5)
equal = pd.Series(scores(raw_crit, np.full(5, 0.2)), index=A5)


def mc(df, alpha, n=10_000, seed=0):
    rng = np.random.default_rng(seed)
    g = rng.gamma(np.asarray(alpha, float), size=(n, 5))       # Dirichlet via gammas
    W = g / g.sum(axis=1, keepdims=True)
    S = norm(df)[CRIT].to_numpy() @ W.T
    order = np.argsort(-S, axis=0)
    rank1 = pd.Series([np.mean(order[0] == i) for i in range(5)], index=A5)
    top2 = pd.Series([np.mean((order[0] == i) | (order[1] == i)) for i in range(5)], index=A5)
    return rank1, top2, S


r1, t2, S = mc(raw_crit, np.ones(5))
seeds = [mc(raw_crit, np.ones(5), seed=s)[0]["Indonesia"] for s in range(5)]

# ---------------------------------------------------------------- 3. break-even
# Score bonus Indonesia would need to reach rank 1 (<= 0 means it is already first)
be = base.drop("Indonesia").max() - base["Indonesia"]
# Margin in EVs: how far can Indonesia's 12-month forecast fall before it loses rank 1?
# Brute force, because growth moves with the forecast (a fixed-size shift is not linear).
def id_rank_with_extra(extra):
    d = raw_crit.copy()
    d.loc["Indonesia", "size"] += extra
    d.loc["Indonesia", "growth"] = d.loc["Indonesia", "size"] / float(mk.loc["Indonesia", "ev12"]) - 1
    s = pd.Series(scores(d), index=A5)
    return s.rank(ascending=False)["Indonesia"]
lo, hi = 0.0, 200_000.0
for _ in range(40):
    mid = (lo + hi) / 2
    lo, hi = (mid, hi) if id_rank_with_extra(-mid) == 1 else (lo, mid)
ev_margin = lo if be <= 0 else 0.0
ev_margin_pipeline = float(pd.read_csv(PROC / "priority_scores.csv").set_index("area")
                           .loc["Indonesia", "indonesia_ev_margin_before_losing_rank1"])

# ---------------------------------------------------------------- 4. model error
bt = pd.read_csv(PROC / "backtest_predictions.csv").dropna(subset=["seasonal_naive"])
b12 = bt[bt.h <= 12]
mape = lambda a, f: float(np.mean(np.abs(f - a) / a))
tot = b12.groupby(["area", "origin"]).agg(a=("actual", "sum"), x=("p50", "sum"), s=("seasonal_naive", "sum"),
                                           n=("naive_last", "sum"), k=("h", "count")).reset_index()
tot = tot[tot.k == 12]
err = tot.groupby("area").apply(lambda g: pd.Series({
    "mape12_model": mape(g.a, g.x), "mape12_snaive": mape(g.a, g.s), "mape12_naive": mape(g.a, g.n),
    "bias12_model": float(np.mean((g.x - g.a) / g.a)),
    "origins_model_beats_snaive": int(np.sum(np.abs(g.x - g.a) < np.abs(g.s - g.a))),
    "origins_model_beats_naive": int(np.sum(np.abs(g.x - g.a) < np.abs(g.n - g.a))),
    "origins_underforecast": int(np.sum(g.x < g.a)), "n_origins": len(g)}), include_groups=False).loc[A5]

if __name__ == "__main__":
    pd.set_option("display.width", 200)
    print("== 1. Market (raw CSV, plain pandas)")
    out = mk.copy()
    out["ember_share12"] = pd.Series(ember_share)
    print(out.to_string())
    print("\n== 2. Scores (own implementation)")
    print(pd.DataFrame({"base": base, "rank": base.rank(ascending=False), "equal": equal,
                        "mc_rank1": r1, "mc_top2": t2}).round(4).to_string())
    print("MC rank1 Indonesia over 5 seeds:", np.round(seeds, 3))
    print(f"\n== 3. Break-even bonus for Indonesia: {be:.4f} ({'already first' if be <= 0 else 'needs a bonus'})")
    print(f"   Indonesia stays first unless its 12m forecast falls by more than {ev_margin:,.0f} EVs "
          f"({ev_margin / raw_crit.loc['Indonesia', 'size']:.1%}); pipeline: {ev_margin_pipeline:,.0f} EVs"
          f" -> {'match' if abs(ev_margin - ev_margin_pipeline) < 1 else 'MISMATCH'}")
    print("\n== 4. Backtest error (12-month totals)")
    print(err.round(3).to_string())
