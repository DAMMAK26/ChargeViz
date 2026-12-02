"""Test de proximité des distributions de durée CPS (total) vs ChargeViz, par type de borne.

On mesure la taille de l'écart (la p-value KS vaut ~0 à ces volumes, quel que soit l'écart) :
KS D, Wasserstein sur log10(durée), recouvrement des densités, couverture (part ChargeViz dans des tranches CPS >= 100 sessions).
Verdict = plus mauvaise des trois mesures KS / recouvrement / couverture (seuils conventionnels).
"""
import numpy as np
import pandas as pd
from scipy.stats import ks_2samp, wasserstein_distance

from .prep import TYPES

LB = np.linspace(np.log10(2), np.log10(1440), 61)
SEUILS = {"KS D": (.10, .20), "Recouvrement": (.85, .70), "Couverture": (.99, .95)}
_log = lambda x: np.log10(np.clip(np.asarray(x, float), 2, 1440))


def mesures(cps_dur, cv_dur) -> dict:
    la, lb = _log(cps_dur), _log(cv_dur)
    ha, _ = np.histogram(la, LB)
    hb, _ = np.histogram(lb, LB)
    b = np.clip(np.digitize(lb, LB) - 1, 0, len(ha) - 1)
    return {"KS D": ks_2samp(la, lb).statistic, "Wasserstein log10": wasserstein_distance(la, lb),
            "Recouvrement": np.minimum(ha / ha.sum(), hb / hb.sum()).sum(), "Couverture": (ha >= 100)[b].mean()}


def verdict(m: dict) -> str:
    ks = 0 if m["KS D"] < .10 else 1 if m["KS D"] <= .20 else 2
    rc = 0 if m["Recouvrement"] > .85 else 1 if m["Recouvrement"] >= .70 else 2
    co = 0 if m["Couverture"] > .99 else 1 if m["Couverture"] >= .95 else 2
    return ["✅ proches", "🟡 modérément proches", "❌ différentes"][max(ks, rc, co)]


def transfer_test(cps: pd.DataFrame, cv: pd.DataFrame):
    cas = [(t, "ChargeViz", cv.type == t) for t in TYPES]
    cas.append(("ac", "ChargeViz sans pic 5 min", (cv.type == "ac") & ~cv.pic_5min_op_e885))
    Q = [.10, .25, .50, .75, .90]
    quant, res = [], []
    for t, nom, m in cas:
        a, b = cps.loc[cps.type == t, "dur_min"], cv.loc[m, "duration_min"]
        qa, qb = a.quantile(Q).values, b.quantile(Q).values
        if nom == "ChargeViz":
            quant.append([t, "CPS", *qa])
        quant += [[t, nom, *qb], [t, "  ratio / CPS", *(qb / qa)]]
        r = {"type": t, "comparaison": nom, "n CPS": len(a), "n ChargeViz": len(b), **mesures(a, b)}
        r["verdict"] = verdict(r)
        res.append(r)
    quant = pd.DataFrame(quant, columns=["type", "source", "P10", "P25", "P50", "P75", "P90"])
    return quant, pd.DataFrame(res)
