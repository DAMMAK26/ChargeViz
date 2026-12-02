"""Méthode 1 (référence théorique), backtest et application de la méthode 2, correction M2 - M1."""
import numpy as np
import pandas as pd

from .curves import apply_curves, fit_curves
from .prep import CV_CLASSES, TYPES

E_MAX = 44.0  # kWh : batterie utile moyenne ~73 kWh (EV Database, Recurrent) x recharge 20 % -> 80 %
SPLIT = "2026-07"  # backtest : apprentissage < juil-2026, test juil -> oct 2026


# ---------- Méthode 1 ----------
def method1(cv: pd.DataFrame) -> pd.Series:
    e = np.minimum(cv.evse_max_kw * cv.duration_min / 60, E_MAX)
    return e.where(~cv.incluse_dans_autre, 0.0)


def summary_m1(cv: pd.DataFrame) -> pd.DataFrame:
    plaf = cv.evse_max_kw * cv.duration_min / 60 >= E_MAX
    g = cv.assign(plaf=plaf).groupby("classe")
    t = pd.DataFrame({"sessions": g.size(), "kWh moyen": g.m1.mean(), "kWh médian": g.m1.median(),
                      "total (MWh)": g.m1.sum() / 1e3, "part plafonnée à E_max": g.plaf.mean()}).reindex(CV_CLASSES)
    t.loc["TOTAL"] = [len(cv), cv.m1.mean(), cv.m1.median(), cv.m1.sum() / 1e3, plaf.mean()]
    return t


# ---------- Méthode 2 : backtest sur CPS ----------
def backtest(cps: pd.DataFrame, split: str = SPLIT):
    train, test = cps[cps.month < split], cps[cps.month >= split].copy()
    est = apply_curves(fit_curves(train), test.type, test.dur_min).add_prefix("e_")
    test = pd.concat([test, est], axis=1)
    test["err"] = test.e_median - test.kwh

    def bilan(g):
        return pd.Series({
            "sessions test": len(g),
            "erreur abs. moyenne (kWh)": g.err.abs().mean(),
            "erreur abs. médiane (kWh)": g.err.abs().median(),
            "total réel (MWh)": g.kwh.sum() / 1e3,
            "total estimé (MWh)": g.e_mean.sum() / 1e3,
            "écart total – courbe moyenne": g.e_mean.sum() / g.kwh.sum() - 1,
            "écart total – courbe médiane": g.e_median.sum() / g.kwh.sum() - 1,
            "dans médiane ± MAD (≈50 % attendu)": ((g.kwh - g.e_median).abs() <= g.e_mad).mean(),
            "dans P10–P90 (≈80 % attendu)": g.kwh.between(g.e_p10, g.e_p90).mean()})

    res = pd.DataFrame({t: bilan(test[test.type == t]) for t in TYPES})
    res["TOUS"] = bilan(test)
    return res, test


# ---------- Méthode 2 : application à ChargeViz ----------
def method2(cv: pd.DataFrame, curves: dict) -> pd.DataFrame:
    est = apply_curves(curves, cv.type, cv.duration_min)
    est[cv.incluse_dans_autre.values] = 0.0
    return est.add_prefix("m2_")


def summary_m2(cv: pd.DataFrame, curves: dict) -> pd.DataFrame:
    last = cv.type.map({t: c.dur_min.iloc[-1] for t, c in curves.items()})
    d = cv.assign(rel=cv.m2_mad / cv.m2_median.where(cv.m2_median > 0), hors=cv.duration_min > last)

    def s(g):
        return pd.Series({"sessions": len(g), "kWh médian": g.m2_median.median(), "MAD médiane (kWh)": g.m2_mad.median(),
                          "MAD relative": g.rel.median(), "total (MWh)": g.m2_mean.sum() / 1e3,
                          "au-delà de la courbe": g.hors.mean()})
    t = pd.DataFrame({k: s(d[d.type == k]) for k in TYPES}).T
    t.loc["TOTAL"] = s(d)
    return t


def correction(cv: pd.DataFrame) -> pd.DataFrame:
    diff = cv.m2_median - cv.m1

    def c(g, dg):
        return pd.Series({
            "sessions": len(g), "M1 (MWh)": g.m1.sum() / 1e3, "M2 (MWh)": g.m2_mean.sum() / 1e3,
            "correction (MWh)": (g.m2_mean.sum() - g.m1.sum()) / 1e3,
            "correction (%)": g.m2_mean.sum() / g.m1.sum() - 1,
            "écart médian / session (kWh)": dg.median(), "part |écart| > 10 kWh": (dg.abs() > 10).mean()})
    t = pd.DataFrame({k: c(cv[cv.classe == k], diff[cv.classe == k]) for k in CV_CLASSES}).T
    t.loc["TOTAL"] = c(cv, diff)
    return t


# ---------- E_max : lecture du palier et ajustement de min(P*t, E_max) ----------
def emax_reading(cps: pd.DataFrame, n: int = 100_000, seed: int = 0) -> pd.DataFrame:
    win = {"ac": (6, 14), "rapid": (1.25, 2), "ultra_rapid": (1, 1.6)}
    rows = []
    for t in TYPES:
        g = cps[cps.type == t]
        g = g.sample(min(n, len(g)), random_state=seed)
        h, k = g.dur_min.values / 60, g.kwh.values
        lo, hi = win[t]
        pal = g.kwh[(h >= lo) & (h < hi)]
        P, E = np.meshgrid(np.arange(2, 80, 0.5), np.arange(10, 80, 1.0))
        best = min(((np.abs(np.minimum(p * h, e) - k).mean(), p, e) for p, e in zip(P.ravel(), E.ravel())))
        rows.append({"type": t, "fenêtre palier (h)": f"{lo}–{hi}", "palier médian (kWh)": pal.median(),
                     "P_eff ajusté (kW)": best[1], "E_max ajusté (kWh)": best[2], "coude (h)": best[2] / best[1]})
    return pd.DataFrame(rows).set_index("type")
