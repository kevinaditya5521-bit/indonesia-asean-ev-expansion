"""Helpers for P2: global forecasting model, baselines, backtest and metrics.

Design (see notebook 03):

* Global model: ONE XGBoost trained on the monthly panel of all valid
  countries, then used for the 5 ASEAN markets.
* Direct multi-horizon: each training row is (country, origin month t, h).
  Features only use data up to t, the target is EV registrations in t+h.
  h (1..24) is itself a feature, so one model covers every horizon and no
  forecast is fed back into the model (no error snowball).
* Scale-free target: log1p(y[t+h]) - log1p(mean of last 3 months at t).
  Countries with 3k and 300k EVs per month then look alike to the model.
* Quantile loss (10%, 50%, 90%) gives the median forecast plus an 80% range.
* No leakage: rolling/lag features use only past rows; in the backtest a row
  is used for training only if its TARGET month is <= the origin.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

QUANTILES = (0.1, 0.5, 0.9)
MAX_H = 24

# Lebaran (Eid al-Fitr) month, used only for Indonesia and Malaysia
LEBARAN_MONTH = {
    2015: 7, 2016: 7, 2017: 6, 2018: 6, 2019: 6, 2020: 5, 2021: 5, 2022: 5,
    2023: 4, 2024: 4, 2025: 3, 2026: 3, 2027: 3, 2028: 2,
}
LEBARAN_COUNTRIES = {"Indonesia", "Malaysia"}

FEATURES = [
    "h", "target_month",
    "f_lag0", "f_lag1", "f_lag2", "f_lag11", "f_rm12",
    "f_g3", "f_g12", "f_seas",
    "share3", "share3_chg12", "log_market12", "vol12", "hist_len",
    "lebaran_target", "lebaran_ref",
]


def _is_lebaran(country: str, ts: pd.Timestamp) -> int:
    return int(country in LEBARAN_COUNTRIES and LEBARAN_MONTH.get(ts.year) == ts.month)


def complete_panel(monthly: pd.DataFrame) -> pd.DataFrame:
    """Reindex every country to a full monthly calendar (gaps become NaN)."""
    out = []
    for area, g in monthly.groupby("area"):
        g = g.set_index("month").sort_index()
        idx = pd.date_range(g.index.min(), g.index.max(), freq="MS")
        g = g.reindex(idx)
        g["area"] = area
        g.index.name = "month"
        out.append(g.reset_index())
    return pd.concat(out, ignore_index=True)


def origin_features(panel: pd.DataFrame) -> pd.DataFrame:
    """Features known at each origin month t (one row per country x month)."""
    rows = []
    for area, g in panel.groupby("area"):
        g = g.sort_values("month").reset_index(drop=True)
        y = g["ev_registrations"]
        tot = g["all_registrations"]
        ly = np.log1p(y)
        rm3 = y.rolling(3).mean()
        rm12 = y.rolling(12).mean()
        lvl = np.log1p(rm3)
        share3 = y.rolling(3).sum() / tot.rolling(3).sum()
        f = pd.DataFrame({
            "area": area,
            "month": g["month"],
            "y": y,
            "lvl": lvl,
            "f_lag0": ly - lvl,
            "f_lag1": ly.shift(1) - lvl,
            "f_lag2": ly.shift(2) - lvl,
            "f_lag11": ly.shift(11) - lvl,
            "f_rm12": np.log1p(rm12) - lvl,
            "f_g3": lvl - lvl.shift(3),
            "f_g12": lvl - lvl.shift(12),
            "share3": share3,
            "share3_chg12": share3 - share3.shift(12),
            "log_market12": np.log1p(tot.rolling(12).mean()),
            "vol12": ly.diff().rolling(12).std(),
            "hist_len": np.minimum(np.arange(len(g)) + 1, 60),
            "rm3": rm3,
            # seasonal reference: month vs its trailing 12m mean (used by f_seas)
            "seas_idx": ly - np.log1p(rm12),
        })
        rows.append(f)
    return pd.concat(rows, ignore_index=True)


def build_direct_rows(feat: pd.DataFrame, max_h: int = MAX_H,
                      min_level: float = 20.0, with_target: bool = True,
                      seas_years: int = 3) -> pd.DataFrame:
    """Expand origin rows into (origin, h) rows with target-month features.

    seas_years: how many past years of the same calendar month are averaged
    for the seasonal feature f_seas (all <= origin, so no leakage).
      1 = last year only (v1, used before the review: a one-off policy spike,
          e.g. Thailand Jan 2026, is then repeated in full next year)
      3 = mean of up to 3 years (v2, default): recurring seasonality stays,
          a single-year spike is damped. Classical seasonal-index approach.
    """
    feat = feat.sort_values(["area", "month"])
    out = []
    for area, g in feat.groupby("area"):
        g = g.reset_index(drop=True)
        y = g["y"].to_numpy()
        seas = g["seas_idx"].to_numpy()
        months = g["month"]
        for h in range(1, max_h + 1):
            k = int(np.ceil(h / 12))
            d = g.copy()
            d["h"] = h
            d["target_date"] = months + pd.DateOffset(months=h)
            d["target_month"] = d["target_date"].dt.month
            # seasonal reference month j = t + h - 12k (always <= t)
            shift_ref = 12 * k - h
            seas_s = pd.Series(seas)
            past_years = pd.concat([seas_s.shift(shift_ref + 12 * yr) for yr in range(seas_years)], axis=1)
            d["f_seas"] = past_years.mean(axis=1, skipna=True).to_numpy()   # NaN only if all years missing
            d["ref_date"] = months - pd.DateOffset(months=shift_ref)
            d["y_seasonal_naive"] = pd.Series(y).shift(shift_ref).to_numpy()
            d["lebaran_target"] = [_is_lebaran(area, ts) for ts in d["target_date"]]
            d["lebaran_ref"] = [_is_lebaran(area, ts) for ts in d["ref_date"]]
            if with_target:
                d["y_target"] = pd.Series(y).shift(-h).to_numpy()
            out.append(d)
    rows = pd.concat(out, ignore_index=True)
    rows = rows[rows["rm3"] >= min_level]
    # f_lag11 / f_seas need >1 year of history; XGBoost handles them as missing,
    # so short series (Singapore, Viet Nam) still give training rows.
    optional = {"lebaran_target", "lebaran_ref", "f_lag11", "f_seas"}
    rows = rows.dropna(subset=[c for c in FEATURES if c not in optional])
    if with_target:
        rows["target"] = np.log1p(rows["y_target"]) - rows["lvl"]
    return rows


def make_model(n_estimators: int = 500, seed: int = 42):
    from xgboost import XGBRegressor

    return XGBRegressor(
        objective="reg:quantileerror",
        quantile_alpha=np.array(QUANTILES),
        n_estimators=n_estimators,
        learning_rate=0.03,
        max_depth=4,
        min_child_weight=5,
        subsample=0.8,
        colsample_bytree=0.8,
        tree_method="hist",
        random_state=seed,
        n_jobs=-1,
    )


def predict_levels(model, rows: pd.DataFrame) -> pd.DataFrame:
    """Model output (log ratio) -> EV registrations for each quantile."""
    pred = model.predict(rows[FEATURES])
    pred = np.sort(pred, axis=1)              # guard against quantile crossing
    out = rows[["area", "month", "h", "target_date"]].copy()
    for i, q in enumerate(QUANTILES):
        out[f"p{int(q * 100)}"] = np.expm1(pred[:, i] + rows["lvl"].to_numpy()).clip(min=0)
    return out


def seasonal_index_stats(feat: pd.DataFrame, min_level: float = 20.0) -> pd.Series:
    """Distribution of the monthly seasonal index (used to justify the v2 choice)."""
    f = feat[feat["rm3"] >= min_level].dropna(subset=["seas_idx"])
    return f["seas_idx"]


def rolling_origin_backtest(direct: pd.DataFrame, origins, eval_areas,
                            max_h: int = MAX_H, n_estimators: int = 500) -> pd.DataFrame:
    """Train on everything known at each origin, forecast h=1..max_h ahead."""
    results = []
    labelled = direct.dropna(subset=["y_target"])
    for origin in origins:
        origin = pd.Timestamp(origin)
        train = labelled[labelled["target_date"] <= origin]
        test = labelled[(labelled["month"] == origin)
                        & (labelled["area"].isin(eval_areas))
                        & (labelled["h"] <= max_h)]
        if test.empty:
            continue
        model = make_model(n_estimators=n_estimators)
        model.fit(train[FEATURES], train["target"])
        pred = predict_levels(model, test)
        pred["actual"] = test["y_target"].to_numpy()
        pred["seasonal_naive"] = test["y_seasonal_naive"].to_numpy()
        pred["naive_last"] = test["y"].to_numpy()
        pred["origin"] = origin
        results.append(pred)
    return pd.concat(results, ignore_index=True)


def interval_scale_factor(bt: pd.DataFrame, target_coverage: float = 0.8) -> float:
    """Find c so that the interval stretched by c (in log space) around the
    median covers `target_coverage` of the backtest actuals.

    c > 1 -> raw interval was too narrow, c < 1 -> too wide.
    Interval(c): [p50 * (p10/p50)**c, p50 * (p90/p50)**c]
    """
    lo = np.log1p(bt["p10"]) - np.log1p(bt["p50"])
    hi = np.log1p(bt["p90"]) - np.log1p(bt["p50"])
    err = np.log1p(bt["actual"]) - np.log1p(bt["p50"])
    # needed stretch for each point: err/hi if above median, err/lo if below
    need = np.where(err >= 0, err / hi.replace(0, np.nan), err / lo.replace(0, np.nan))
    need = pd.Series(need).dropna()
    return float(np.quantile(need, target_coverage))


def apply_interval_scale(df: pd.DataFrame, c: float) -> pd.DataFrame:
    out = df.copy()
    base = np.log1p(out["p50"])
    out["p10"] = np.expm1(base + c * (np.log1p(df["p10"]) - base)).clip(lower=0)
    out["p90"] = np.expm1(base + c * (np.log1p(df["p90"]) - base))
    return out


def coverage(actual, lo, hi) -> float:
    actual, lo, hi = map(np.asarray, (actual, lo, hi))
    return float(np.mean((actual >= lo) & (actual <= hi)))


def error_metrics(actual, forecast) -> dict:
    actual = np.asarray(actual, dtype=float)
    forecast = np.asarray(forecast, dtype=float)
    err = forecast - actual
    mask = actual > 0
    return {
        "MAPE": float(np.mean(np.abs(err[mask]) / actual[mask]) * 100),
        "MAE": float(np.mean(np.abs(err))),
        "RMSE": float(np.sqrt(np.mean(err ** 2))),
        "n": int(len(actual)),
    }
