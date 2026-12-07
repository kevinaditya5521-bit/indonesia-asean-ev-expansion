"""Look-ahead test for the forecasting features.

Corrupts every observation after a back-test origin and checks that the training
set and the P50 predictions are unchanged. Also checks that regions, aggregate
drivetrain rows and quarterly countries are excluded from the panel.
Needs the database built by src/load_data.py.

Run from the project root:
    .venv\\Scripts\\python reports\\review\\rv_leak.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
import numpy as np, pandas as pd
import forecasting as fc
from db import Database
with Database(read_only=True) as db:
    m = db.query("select area, month, ev_registrations, all_registrations from analytics.v_ev_monthly where not is_region")
    regions = db.query("select distinct area from analytics.ev_totals where is_region").area.tolist()
    agg_in = db.query("select count(*) n from analytics.ev_sales where drivetrain in ('All drivetrains','Electric vehicle (BEV+PHEV)')").n[0]
    q_in = db.query("select count(*) n from analytics.ev_totals where area in ('Canada','South Africa')").n[0]
m["month"] = pd.to_datetime(m["month"])
print("panel areas:", m.area.nunique(), "| regions in panel:", set(regions) & set(m.area), "| aggregate rows in analytics.ev_sales:", agg_in, "| quarterly areas in totals:", q_in)
A5 = ["Indonesia","Thailand","Viet Nam","Malaysia","Singapore"]
O = pd.Timestamp("2025-03-01")
def preds(panel_df):
    feat = fc.origin_features(fc.complete_panel(panel_df))
    d = fc.build_direct_rows(feat).dropna(subset=["y_target"])
    train = d[d.target_date <= O]
    test = d[(d.month == O) & d.area.isin(A5) & (d.h <= 12)]
    mdl = fc.make_model(400); mdl.fit(train[fc.FEATURES], train["target"])
    return train, fc.predict_levels(mdl, test).sort_values(["area","h"]).reset_index(drop=True)
tr1, p1 = preds(m)
bad = m.copy()
rng = np.random.default_rng(1)
fut = bad.month > O
bad.loc[fut, "ev_registrations"] *= rng.uniform(0.01, 100, fut.sum())
bad.loc[fut, "all_registrations"] *= rng.uniform(0.01, 100, fut.sum())
tr2, p2 = preds(bad)
same_train = tr1[fc.FEATURES + ["target"]].reset_index(drop=True).equals(tr2[fc.FEATURES + ["target"]].reset_index(drop=True))
print("rows after origin corrupted:", int(fut.sum()))
print("training set identical:", same_train, "| max abs diff in P50 predictions:", float((p1.p50 - p2.p50).abs().max()))
# gap handling: Bulgaria
b = m[m.area=="Bulgaria"].set_index("month").asfreq("MS")
print("Bulgaria missing months:", list(b.index[b.ev_registrations.isna()].strftime("%Y-%m")))
with Database(read_only=True) as db:
    print(db.query("select month, months_in_window, ev_roll12 from analytics.v_ev_monthly where area='Bulgaria' and months_in_window<12 and month>'2024-01-01' order by month").to_string())
