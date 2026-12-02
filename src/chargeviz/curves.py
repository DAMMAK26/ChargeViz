"""Méthode 2 : courbe empirique énergie = f(durée) par type de borne, calculée sur CPS.

Construction : tranches de durée (5 min jusqu'à 2 h, puis 15 min jusqu'à 24 h) ; dans chaque tranche, médiane,
moyenne, MAD (médiane des |kWh - médiane|), P10, P25, P75, P90, placées au centre de la tranche ; tranches de
moins de 100 sessions écartées ; point (0 min, 0 kWh) ajouté.
Lecture : interpolation linéaire entre deux points ; au-delà du dernier point, dernière valeur (palier).
"""
import numpy as np
import pandas as pd

EDGES = np.r_[np.arange(0, 120, 5), np.arange(120, 1440 + 15, 15)]
STATS = ["median", "mean", "mad", "p10", "p25", "p75", "p90"]


def fit_curves(df: pd.DataFrame, min_n: int = 100) -> dict:
    curves = {}
    for t, g in df.groupby("type"):
        grp = g.groupby(pd.cut(g.dur_min, EDGES), observed=True).kwh
        med = grp.median()
        s = pd.DataFrame({
            "n": grp.size(), "median": med, "mean": grp.mean(),
            "mad": grp.apply(lambda x: (x - x.median()).abs().median()),
            "p10": grp.quantile(.10), "p25": grp.quantile(.25), "p75": grp.quantile(.75), "p90": grp.quantile(.90)})
        s = s[s.n >= min_n]
        s.insert(0, "dur_min", [iv.mid for iv in s.index])
        zero = pd.DataFrame([{"dur_min": 0.0, "n": 0, **{k: 0.0 for k in STATS}}])
        curves[t] = pd.concat([zero, s.reset_index(drop=True)], ignore_index=True)
    return curves


def apply_curves(curves: dict, types: pd.Series, dur_min: pd.Series) -> pd.DataFrame:
    """Projette chaque durée sur la courbe de son type (interpolation linéaire)."""
    out = pd.DataFrame(index=types.index, columns=STATS, dtype=float)
    for t, c in curves.items():
        m = (types == t).values
        for k in STATS:
            out.loc[m, k] = np.interp(dur_min[m], c.dur_min, c[k])
    return out


def curves_table(curves: dict) -> pd.DataFrame:
    return pd.concat(curves, names=["type"]).reset_index(level=0).reset_index(drop=True)
