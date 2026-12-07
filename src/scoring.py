"""Helpers for P4: weighted priority score, sensitivity tests, break-even bonus.

Criteria and their DIRECTION (what counts as better):
    market_size  forecast EV registrations next 12m (P50)      higher = better
    growth       forecast 12m vs last actual 12m               higher = better
    headroom     non-EV cars sold in last 12m                  higher = better
    stage        adoption-stage score from clustering (rule)   higher = better
                 (Sedang melonjak 1.0 > Masih awal 0.5 > Matang / mulai jenuh 0.0)
    risk         relative width of the calibrated 80% range    WIDER = WORSE
                 of the 12m forecast: (P90 - P10) / P50

Normalisation: min-max across the 5 countries (best = 1, worst = 0; for risk
the scale is flipped). The stage score is already on an absolute 0-1 rule
scale, so it is used as-is (min-max would turn "Masih awal" 0.5 into 0).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

CRITERIA = ["market_size", "growth", "headroom", "stage", "risk"]
HIGHER_IS_BETTER = {"market_size": True, "growth": True, "headroom": True, "stage": True, "risk": False}
BASE_WEIGHTS = {"market_size": 0.30, "growth": 0.20, "headroom": 0.20, "stage": 0.15, "risk": 0.15}
EQUAL_WEIGHTS = {c: 0.20 for c in CRITERIA}
ABSOLUTE_SCALE = {"stage"}


def normalise(raw: pd.DataFrame, method: str = "minmax") -> pd.DataFrame:
    """raw: index = country, columns = CRITERIA (raw values) -> 0..1 scores."""
    out = pd.DataFrame(index=raw.index)
    for c in CRITERIA:
        x = raw[c].astype(float)
        if c in ABSOLUTE_SCALE:
            out[c] = x
            continue
        if method == "minmax":
            rng = x.max() - x.min()
            s = (x - x.min()) / rng if rng > 0 else pd.Series(1.0, index=x.index)
            out[c] = s if HIGHER_IS_BETTER[c] else 1 - s
        elif method == "max":          # share of the best value
            out[c] = x / x.max() if HIGHER_IS_BETTER[c] else x.min() / x
        else:
            raise ValueError(method)
    return out


def score(norm: pd.DataFrame, weights: dict) -> pd.DataFrame:
    w = pd.Series(weights, dtype=float).reindex(CRITERIA).fillna(0)
    w = w / w.sum()
    contrib = norm[CRITERIA].mul(w, axis=1)
    out = contrib.add_prefix("contrib_")
    out["score"] = contrib.sum(axis=1)
    out["rank"] = out["score"].rank(ascending=False, method="min").astype(int)
    return out.sort_values("score", ascending=False)


def one_at_a_time(norm: pd.DataFrame, base: dict, delta: float = 0.10) -> pd.DataFrame:
    """Move one weight by +/- delta (others rescaled to keep the sum at 1)."""
    rows = []
    for c in CRITERIA:
        for sign in (+1, -1):
            w = dict(base)
            new = min(max(w[c] + sign * delta, 0.0), 1.0)
            others = [k for k in CRITERIA if k != c]
            rest = sum(w[k] for k in others)
            for k in others:
                w[k] = w[k] / rest * (1 - new)
            w[c] = new
            s = score(norm, w)
            rows.append({"scenario": f"{c} {'+' if sign > 0 else '-'}{int(delta * 100)} pt",
                         "winner": s.index[0], "runner_up": s.index[1],
                         "margin": s["score"].iloc[0] - s["score"].iloc[1],
                         **{f"w_{k}": w[k] for k in CRITERIA}})
    return pd.DataFrame(rows)


def random_weights(n: int, seed: int = 42) -> np.ndarray:
    """Uniform random weight vectors on the simplex (Dirichlet(1,...,1))."""
    return np.random.default_rng(seed).dirichlet(np.ones(len(CRITERIA)), size=n)


def monte_carlo(norm: pd.DataFrame, W: np.ndarray) -> pd.DataFrame:
    """Scores for every random weight vector -> rank-1 frequency etc."""
    M = norm[CRITERIA].to_numpy()          # countries x criteria
    S = M @ W.T                            # countries x draws
    ranks = (-S).argsort(axis=0).argsort(axis=0) + 1
    res = pd.DataFrame({
        "share_rank1": (ranks == 1).mean(axis=1),
        "share_top2": (ranks <= 2).mean(axis=1),
        "median_rank": np.median(ranks, axis=1),
        "mean_score": S.mean(axis=1),
    }, index=norm.index)
    return res.sort_values("share_rank1", ascending=False), S


def centered_weights(n: int, base: dict, concentration: float = 20.0, seed: int = 42) -> np.ndarray:
    """Random weights concentrated around the base weights: Dirichlet(base * k).

    With k = 20 each weight varies by roughly +/-7 to +/-10 points (1 sd), the
    same order as the +/-10 point one-at-a-time test. It represents decision
    makers who broadly agree with the base weights, while Dirichlet(1,...,1)
    also includes extreme views (e.g. 70% on a single criterion).
    """
    alpha = np.array([base[c] for c in CRITERIA]) * concentration
    return np.random.default_rng(seed).dirichlet(alpha, size=n)


def forecast_uncertainty_mc(raw: pd.DataFrame, f12: pd.DataFrame, actual12: pd.Series,
                            weights: dict, n: int = 5000, seed: int = 42,
                            common_shock: bool = False) -> tuple[pd.Series, float, np.ndarray]:
    """Propagate the 12-month forecast uncertainty into the score.

    For every draw the 12m EV forecast of each country is sampled from a
    split log-normal fitted to its calibrated P10/P50/P90; growth is
    recomputed from the sampled forecast; headroom, stage and risk stay fixed.
    common_shock=True uses one shared standard-normal draw for all countries
    (forecast errors move together, e.g. a region-wide demand shock).

    Returns (share of draws in which each country ranks 1st, P(Indonesia >
    Thailand), matrix of scores [countries x draws]).
    """
    rng = np.random.default_rng(seed)
    z90 = 1.2815515655446004
    areas = list(raw.index)
    zs = rng.standard_normal((n, 1)) if common_shock else rng.standard_normal((n, len(areas)))
    zs = np.broadcast_to(zs, (n, len(areas)))
    sig_up = np.log(f12.loc[areas, "p90"] / f12.loc[areas, "p50"]).to_numpy() / z90
    sig_dn = np.log(f12.loc[areas, "p50"] / f12.loc[areas, "p10"]).to_numpy() / z90
    sizes = f12.loc[areas, "p50"].to_numpy() * np.exp(np.where(zs > 0, sig_up, sig_dn) * zs)
    w = pd.Series(weights, dtype=float).reindex(CRITERIA).fillna(0)
    w = (w / w.sum()).to_numpy()
    scores = np.empty((len(areas), n))
    for i in range(n):
        r = raw.copy()
        r["market_size"] = sizes[i]
        r["growth"] = sizes[i] / actual12.loc[areas].to_numpy() - 1
        scores[:, i] = normalise(r)[CRITERIA].to_numpy() @ w
    best = scores.argmax(axis=0)
    rank1 = pd.Series([np.mean(best == j) for j in range(len(areas))], index=areas)
    p_id_gt_th = float(np.mean(scores[areas.index("Indonesia")] > scores[areas.index("Thailand")]))
    return rank1, p_id_gt_th, scores


def breakeven_bonus(scores: pd.Series, country: str = "Indonesia") -> float:
    """Extra score `country` needs to reach rank 1 (<= 0 means already first)."""
    others = scores.drop(index=country)
    return float(others.max() - scores[country])
