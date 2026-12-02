"""Toutes les figures du projet (style commun ; sauvegarde dans outputs/figures/)."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .curves import EDGES
from .io import FIG_DIR
from .prep import CV_CLASSES, TYPES

# Palette catégorielle validée (3 premiers slots : distinguables par les daltoniens, toutes paires)
COL = {"ac": "#257de0", "rapid": "#f47230", "ultra_rapid": "#00b894"}
NEUTRE, GRIS = "#191919", "#999999"
M_COL = {"Méthode 1": "#6a4ce2", "Méthode 2": "#191919"}
XLIM = {"ac": 24, "rapid": 3, "ultra_rapid": 2}
LOG_TICKS = ([5, 15, 60, 240, 1440], ["5 min", "15 min", "1 h", "4 h", "24 h"])

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 130, "savefig.bbox": "tight", "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#e6e6e6",
    "grid.linewidth": 0.8, "axes.edgecolor": GRIS, "xtick.color": "#666666", "ytick.color": "#666666",
    "lines.linewidth": 2, "legend.frameon": False, "axes.axisbelow": True, "axes.titleweight": "bold", "axes.titlelocation": "left"})


OUT_DIR = FIG_DIR  # modifiable (ex. figures en version slide)
SHOW_TITLES = True


def set_output(path, titles=True):
    """Change le dossier de sauvegarde ; titles=False retire les titres de figure (le titre de slide porte le message)."""
    global OUT_DIR, SHOW_TITLES
    OUT_DIR, SHOW_TITLES = path, titles
    OUT_DIR.mkdir(parents=True, exist_ok=True)


def _done(fig, name, title=None):
    if title and SHOW_TITLES:
        fig.suptitle(title, x=0.01, ha="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(OUT_DIR / f"{name}.png")
    if "agg" not in plt.get_backend().lower():
        plt.show()
    plt.close(fig)


def _logx(ax):
    ax.set_xscale("log")
    ax.set_xticks(LOG_TICKS[0])
    ax.set_xticklabels(LOG_TICKS[1])
    ax.minorticks_off()


# ======================= 01 – données =======================
def cv_overview(cv):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
    ax = axes[0]
    n = cv.classe.value_counts().reindex(CV_CLASSES)
    colors = [COL["ac"]] * 3 + [COL["rapid"]] + [COL["ultra_rapid"]] * 2
    ax.barh(n.index, n.values, color=colors)
    for i, v in enumerate(n.values):
        ax.text(v, i, f" {v:,} ({v / len(cv):.0%})", va="center", fontsize=8)
    ax.invert_yaxis(); ax.set_xlabel("sessions"); ax.set_title("Sessions par classe de puissance")
    ax.set_xlim(0, n.max() * 1.35)
    ax = axes[1]
    bins = np.logspace(np.log10(2), np.log10(2200), 45)
    for lab, m, c in [("AC", ~cv.evse_is_dc, COL["ac"]), ("DC", cv.evse_is_dc, COL["ultra_rapid"])]:
        x = cv.loc[m, "duration_min"]
        ax.hist(x, bins=bins, histtype="step", lw=2, color=c, density=True, label=f"{lab} (médiane {x.median():.0f} min)")
    _logx(ax); ax.set_yticks([]); ax.legend(); ax.set_title("Durée des sessions")
    ax = axes[2]
    h = pd.crosstab(cv.hour, cv.evse_is_dc.map({False: "AC", True: "DC"}))
    ax.plot(h.index, h["AC"], color=COL["ac"], marker="o", ms=3, label="AC")
    ax.plot(h.index, h["DC"], color=COL["ultra_rapid"], marker="o", ms=3, label="DC")
    ax.set_xticks(range(0, 24, 3)); ax.set_xlabel("heure de début"); ax.legend(); ax.set_title("Heure de début")
    _done(fig, "01_chargeviz_apercu", "ChargeViz – 197 043 sessions (juil.–sept. 2026)")


def cv_anomalies(cv):
    fig, axes = plt.subplots(1, 2, figsize=(14, 4))
    ax = axes[0]
    ac = cv[cv.type == "ac"]
    bins = np.arange(0, 30.5, 0.5)
    ax.hist(ac.loc[ac.operator == "OP_E885", "duration_min"], bins=bins, color="#ec4647", label="OP_E885")
    ax.hist(ac.loc[ac.operator != "OP_E885", "duration_min"], bins=bins, histtype="step", color=COL["ac"], lw=2,
            label="autres opérateurs")
    ax.set_xlabel("durée (min)"); ax.set_ylabel("sessions AC"); ax.legend()
    ax.set_title(f"Pic de sessions AC de ~5 min : {cv.pic_5min_op_e885.sum():,} chez OP_E885")
    ax = axes[1]
    inc = cv[cv.incluse_dans_autre]
    ax.hist(inc.hour, bins=range(25), color=COL["ac"])
    ax.set_xlabel("heure de début"); ax.set_ylabel("sessions"); ax.set_xticks(range(0, 25, 3))
    ax.set_title(f"{len(inc)} sessions incluses dans une autre : démarrent la nuit")
    _done(fig, "01_chargeviz_anomalies")


def cps_volume(sources, cps):
    fig, axes = plt.subplots(1, 2, figsize=(15, 4), gridspec_kw={"width_ratios": [1.2, 1]})
    ax = axes[0]
    ax.bar(sources.source_month, sources.rows_read / 1e3, color=[COL["rapid"] if m >= "2024-10" else "#cccccc"
                                                                 for m in sources.source_month])
    ax.set_ylabel("milliers de sessions / mois"); ax.tick_params(axis="x", rotation=90, labelsize=7)
    ax.set_title("CPS – 49 mois disponibles (en couleur : période retenue oct-2024 → oct-2026)")
    ax = axes[1]
    m = cps.groupby(["month", "type"]).size().unstack().reindex(columns=TYPES)
    for t in TYPES:
        ax.plot(m.index, m[t], color=COL[t], marker="o", ms=3, label=t)
    ax.set_yscale("log"); ax.set_ylabel("sessions / mois (log)"); ax.legend(ncol=3)
    ax.tick_params(axis="x", rotation=90, labelsize=7); ax.set_title("Période retenue, par type (après prétraitement)")
    _done(fig, "01_cps_volume")


def prepro_impact(impact):
    d = impact.iloc[1:]
    fig, axes = plt.subplots(1, 2, figsize=(14, 3.6), sharey=True)
    for ax, col, lab in [(axes[0], "sessions retirées", "sessions retirées"), (axes[1], "MWh retirés", "MWh retirés")]:
        ax.barh(d["étape"], d[col], color=[GRIS] * 4 + ["#ec4647", GRIS])
        for i, v in enumerate(d[col]):
            ax.text(v, i, f" {v:,.0f}", va="center", fontsize=8)
        ax.set_xlabel(lab); ax.set_xlim(0, d[col].max() * 1.25)
    axes[0].xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v / 1e3:.0f} k"))
    axes[0].invert_yaxis()
    _done(fig, "01_pretraitement_impact", "Prétraitement CPS : ce que retire chaque étape (en rouge : le nouveau filtre)")


# ======================= 02 – courbes =======================
def curves_bands(curves, cps):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.3), sharey=True)
    for ax, t in zip(axes, TYPES):
        c = curves[t]; x = c.dur_min / 60
        ax.fill_between(x, c.p10, c.p90, color=COL[t], alpha=.12, lw=0, label="P10–P90")
        ax.fill_between(x, c.p25, c.p75, color=COL[t], alpha=.3, lw=0, label="P25–P75")
        ax.plot(x, c["median"], color=COL[t], label="médiane")
        ax.set_xlim(0, XLIM[t]); ax.set_ylim(0, 100); ax.set_xlabel("durée de session (h)")
        ax.set_title(f"{t}  (n = {(cps.type == t).sum():,})")
    axes[0].set_ylabel("énergie (kWh)"); axes[0].legend(loc="upper right")
    _done(fig, "02_courbes_kwh_duree", "Énergie par session selon la durée (CPS, oct-2024 → oct-2026)")


def curves_overlay(curves):
    fig, axes = plt.subplots(1, 2, figsize=(15, 4.3))
    for t in TYPES:
        c = curves[t][1:]
        axes[0].plot(c.dur_min, c["median"], color=COL[t], label=t)
        axes[1].plot(c.dur_min, c["median"] / (c.dur_min / 60), color=COL[t], label=t)
    for ax in axes:
        _logx(ax); ax.set_xlabel("durée (échelle log)"); ax.legend()
    axes[0].set_ylabel("énergie médiane (kWh)"); axes[0].set_title("Énergie médiane : montée puis palier")
    axes[1].set_ylabel("puissance moyenne (kW)")
    axes[1].set_title("Puissance moyenne (kWh / durée) : plate, puis en 1/t")
    _done(fig, "02_palier_puissance")


def hexbins(cps, curves):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.3))
    cmaps = {"ac": "Blues", "rapid": "Oranges", "ultra_rapid": "Greens"}
    for ax, t in zip(axes, TYPES):
        g = cps[(cps.type == t) & (cps.dur_min / 60 <= XLIM[t]) & (cps.kwh <= 100)]
        hb = ax.hexbin(g.dur_min / 60, g.kwh, gridsize=60, bins="log", mincnt=1, cmap=cmaps[t])
        ax.plot(curves[t].dur_min / 60, curves[t]["median"], color=NEUTRE, lw=1.5, label="médiane")
        if t == "ac":
            for p in [3.6, 7.2, 11, 22]:
                ax.plot([0, 100 / p], [0, 100], color="#ec4647", lw=.8, ls="--")
                ax.text(min(XLIM[t], 95 / p), min(97, p * XLIM[t]), f"{p} kW", color="#ec4647", fontsize=8, ha="right")
        ax.set_xlim(0, XLIM[t]); ax.set_ylim(0, 100); ax.set_xlabel("durée (h)"); ax.set_title(t)
        fig.colorbar(hb, ax=ax, label="sessions (log)")
    axes[0].set_ylabel("énergie (kWh)"); axes[0].legend(loc="upper right")
    _done(fig, "02_nuages", "Nuage de densité – en AC, des droites depuis l'origine = niveaux de puissance des voitures")


def power_peaks(cps):
    fig, axes = plt.subplots(1, 2, figsize=(15, 3.8))
    for ax, t, hmax, lines, xmax in [(axes[0], "ac", 3, [3.6, 7.2, 11, 22], 25), (axes[1], "rapid", 1.5, [11, 25, 38, 46], 55)]:
        g = cps[(cps.type == t) & (cps.dur_min.between(15, hmax * 60)) & (cps.kwh > 1)]
        kw = g.kwh / (g.dur_min / 60)
        ax.hist(kw, bins=np.arange(0, xmax, .5), color=COL[t]); ax.set_xlim(0, xmax)
        for p in lines:
            ax.axvline(p, color=NEUTRE, lw=1, ls=":")
            ax.text(p, ax.get_ylim()[1] * .95, f" {p}", fontsize=8)
        ax.set_xlabel("puissance moyenne (kW)"); ax.set_yticks([])
        ax.set_title(f"{t} – sessions encore en charge (15 min – {hmax} h)")
    _done(fig, "02_pics_puissance", "Les pics de puissance correspondent aux chargeurs embarqués des voitures")


def qq(cps, cv):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))
    q = np.linspace(.01, .99, 99)
    for ax, t in zip(axes, TYPES):
        qa = np.quantile(cps.loc[cps.type == t, "dur_min"], q)
        qb = np.quantile(cv.loc[cv.type == t, "duration_min"], q)
        ax.plot([2, 1440], [2, 1440], color=GRIS, lw=1, ls=":", label="diagonale = identiques")
        ax.plot(qa, qb, color=COL[t], marker="o", ms=3, lw=1.5, label="ChargeViz")
        if t == "ac":
            qc = np.quantile(cv.loc[(cv.type == t) & ~cv.pic_5min_op_e885, "duration_min"], q)
            ax.plot(qa, qc, color=NEUTRE, lw=1.5, ls="--", label="ChargeViz sans pic 5 min")
        for qq_, lab in [(.10, "P10"), (.50, "P50"), (.90, "P90")]:
            i = int(round(qq_ * 100)) - 1
            ax.annotate(lab, (qa[i], qb[i]), xytext=(6, -10), textcoords="offset points", fontsize=8, color="#666666")
        ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(2, 1440); ax.set_ylim(2, 1440)
        ax.set_xlabel("durée CPS (min)"); ax.set_title(t); ax.legend(fontsize=8, loc="upper left")
    axes[0].set_ylabel("durée ChargeViz (min)")
    _done(fig, "02_qq_durees", "Quantile-quantile des durées : CPS (total) vs ChargeViz")


# ======================= 03 – estimation =======================
def backtest_plot(test):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
    for ax, t in zip(axes, TYPES):
        g = test[test.type == t]
        ax.set_title(t)
        if len(g) < 500:
            ax.text(.5, .5, f"{len(g)} sessions test\n(trop peu pour tracer)", ha="center", va="center",
                    transform=ax.transAxes, color="#666666"); ax.axis("off"); continue
        r = g.groupby(pd.cut(g.dur_min, EDGES), observed=True).agg(
            n=("kwh", "size"), reel=("kwh", "mean"), est=("e_mean", "mean"), reel_med=("kwh", "median"),
            est_med=("e_median", "median"))
        r = r[r.n >= 50]; x = [iv.mid / 60 for iv in r.index]
        ax.plot(x, r.reel, color=COL[t], label="réel – moyenne")
        ax.plot(x, r.est, color=NEUTRE, ls="--", lw=1.5, label="estimé – courbe moyenne")
        ax.plot(x, r.reel_med, color=COL[t], alpha=.45, label="réel – médiane")
        ax.plot(x, r.est_med, color="#666666", ls=":", lw=1.5, label="estimé – courbe médiane")
        ax.set_xlim(0, XLIM[t]); ax.set_ylim(0, None); ax.set_xlabel("durée (h)"); ax.legend(fontsize=8)
    axes[0].set_ylabel("énergie (kWh)")
    _done(fig, "03_backtest", "Backtest CPS (juil.–oct. 2026) : réel vs estimé, par tranche de durée")


def m2_curves_cv(curves, cv):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.3), sharey=True)
    for ax, t in zip(axes, TYPES):
        c = curves[t]; x = c.dur_min / 60
        ax.fill_between(x, c.p10, c.p90, color=COL[t], alpha=.12, lw=0, label="P10–P90")
        ax.fill_between(x, (c["median"] - c.mad).clip(lower=0), c["median"] + c.mad, color=COL[t], alpha=.3, lw=0,
                        label="médiane ± MAD")
        ax.plot(x, c["median"], color=COL[t], label="médiane (par session)")
        ax.plot(x, c["mean"], color=NEUTRE, lw=1.2, ls="--", label="moyenne (pour les totaux)")
        for v, lab in zip(cv.loc[cv.type == t, "duration_min"].quantile([.1, .5, .9]) / 60, ["P10", "P50", "P90"]):
            ax.axvline(v, color=GRIS, lw=1, ls=":")
            ax.text(v, 97, f" ChargeViz {lab}", fontsize=7, color="#666666", rotation=90, va="top")
        ax.set_xlim(0, XLIM[t]); ax.set_ylim(0, 100); ax.set_xlabel("durée (h)"); ax.set_title(t)
    axes[0].set_ylabel("énergie (kWh)"); axes[0].legend(fontsize=8, loc="center right")
    _done(fig, "03_methode2_courbes", "Méthode 2 – courbes CPS appliquées aux durées ChargeViz")


def m1_vs_m2(corr, cv):
    fig, axes = plt.subplots(1, 2, figsize=(15, 4.4), gridspec_kw={"width_ratios": [1.15, 1]})
    d = corr.drop(index="TOTAL")
    x = np.arange(len(d)); w = .38
    ax = axes[0]
    ax.bar(x - w / 2, d["M1 (MWh)"], w, color=M_COL["Méthode 1"], label="Méthode 1 (théorique)")
    ax.bar(x + w / 2, d["M2 (MWh)"], w, color=M_COL["Méthode 2"], label="Méthode 2 (courbe CPS)")
    for i, p in enumerate(d["correction (%)"]):
        ax.text(i, max(d["M1 (MWh)"].iloc[i], d["M2 (MWh)"].iloc[i]), f"{p:+.0%}", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels(d.index, rotation=20, ha="right"); ax.set_ylabel("énergie totale (MWh)")
    ax.legend(); ax.set_title("Total par classe de borne (étiquette : correction M2 vs M1)")
    ax = axes[1]
    bins = np.arange(0, 101, 2)
    ax.hist(cv.m1, bins=bins, histtype="step", color=M_COL["Méthode 1"], lw=2, ls="--", label="Méthode 1")
    ax.hist(cv.m2_median, bins=bins, histtype="step", color=M_COL["Méthode 2"], lw=2, label="Méthode 2 (médiane)")
    ax.set_xlabel("énergie estimée par session (kWh)"); ax.set_ylabel("sessions"); ax.legend()
    ax.set_title("Distribution des estimations : M1 s'entasse sur E_max = 44 kWh")
    _done(fig, "03_m1_vs_m2")


def totals_bar(tot):
    fig, ax = plt.subplots(figsize=(9, 3))
    ax.barh(tot.index, tot.values, color=[M_COL["Méthode 1"], M_COL["Méthode 2"]])
    for i, v in enumerate(tot.values):
        ax.text(v, i, f" {v:,.2f} GWh", va="center")
    ax.invert_yaxis(); ax.set_xlabel("GWh"); ax.set_xlim(0, tot.max() * 1.25)
    ax.set_title("Énergie totale estimée de l'échantillon ChargeViz")
    _done(fig, "03_totaux")


def table(df, pct=(), dec=1, ints=()):
    """Mise en forme d'un tableau pour les notebooks (pourcentages, séparateurs de milliers)."""
    fmt = {}
    for c in df.columns:
        if c in pct:
            fmt[c] = "{:.1%}"
        elif c in ints:
            fmt[c] = "{:,.0f}"
        elif pd.api.types.is_numeric_dtype(df[c]):
            fmt[c] = "{:,.%df}" % dec
    return df.style.format(fmt, na_rep="–")


# ======================= 02 §6 – test de transfert : visualisations détaillées =======================
from .transfer import LB, SEUILS  # noqa: E402

STATUS = {"ok": "#2e9e44", "warn": "#f2a600", "ko": "#ec4647"}
_lg = lambda x: np.log10(np.clip(np.asarray(x, float), 2, 1440))
_LB_MID = 10 ** ((LB[:-1] + LB[1:]) / 2)


def _dens(x):
    h, _ = np.histogram(_lg(x), LB)
    return h / h.sum()


def transfer_densities(cps, cv):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
    for ax, t in zip(axes, TYPES):
        a, b = _dens(cps.loc[cps.type == t, "dur_min"]), _dens(cv.loc[cv.type == t, "duration_min"])
        ax.fill_between(_LB_MID, np.minimum(a, b), step="mid", color="#cccccc", label=f"zone commune = {np.minimum(a, b).sum():.0%}")
        ax.step(_LB_MID, a, where="mid", color=COL[t], lw=2, label="CPS")
        ax.step(_LB_MID, b, where="mid", color=NEUTRE, lw=1.5, ls="--", label="ChargeViz")
        top = max(a.max(), b.max())
        mc, mv = cps.loc[cps.type == t, "dur_min"].median(), cv.loc[cv.type == t, "duration_min"].median()
        for x, c, lab, yy in [(mc, COL[t], "médiane CPS", 1.08), (mv, NEUTRE, "médiane ChargeViz", 1.18)]:
            ax.axvline(x, color=c, lw=1, ls=":")
            ax.text(x, top * yy, f"{lab} {x:.0f} min", color=c, fontsize=8, va="bottom", ha="center", fontweight="bold")
        ax.set_ylim(0, top * 1.32)
        _logx(ax); ax.set_yticks([]); ax.set_title(t); ax.legend(fontsize=8, loc="upper left")
    axes[0].set_ylabel("part des sessions")
    _done(fig, "02_transfert_densites", "Recouvrement : la zone grise est la part commune des deux distributions de durée")


def transfer_ecdf_ks(cps, cv):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2), sharey=True)
    grid = np.logspace(np.log10(2), np.log10(1440), 400)
    for ax, t in zip(axes, TYPES):
        a = np.sort(cps.loc[cps.type == t, "dur_min"].clip(2, 1440).values)
        b = np.sort(cv.loc[cv.type == t, "duration_min"].clip(2, 1440).values)
        fa, fb = np.searchsorted(a, grid, "right") / len(a), np.searchsorted(b, grid, "right") / len(b)
        i = np.argmax(np.abs(fa - fb))
        ax.plot(grid, fa, color=COL[t], label="CPS")
        ax.plot(grid, fb, color=NEUTRE, lw=1.5, ls="--", label="ChargeViz")
        ax.annotate("", xy=(grid[i], fa[i]), xytext=(grid[i], fb[i]),
                    arrowprops=dict(arrowstyle="<->", color="#ec4647", lw=2))
        ax.text(grid[i] * 1.15, (fa[i] + fb[i]) / 2, f"KS D = {abs(fa[i] - fb[i]):.2f}\nà {grid[i]:.0f} min",
                color="#ec4647", fontsize=9, va="center", fontweight="bold")
        _logx(ax); ax.set_ylim(0, 1); ax.set_title(t); ax.legend(fontsize=8, loc="upper left")
    axes[0].set_ylabel("part cumulée des sessions")
    _done(fig, "02_transfert_ks", "KS D = le plus grand écart vertical entre les deux courbes cumulées")


def transfer_ratio(cps, cv):
    fig, ax = plt.subplots(figsize=(12, 4.3))
    q = np.arange(1, 100)
    ax.axhspan(.8, 1.25, color="#2e9e44", alpha=.08, lw=0, label="±20 %")
    ax.axhline(1, color=GRIS, lw=1, ls=":")
    for t in TYPES:
        r = np.percentile(cv.loc[cv.type == t, "duration_min"], q) / np.percentile(cps.loc[cps.type == t, "dur_min"], q)
        ax.plot(q, r, color=COL[t], label=t)
        ax.text(99.5, r[-1], f" {t}", color=NEUTRE, va="center", fontsize=9)
    ac = cv[(cv.type == "ac") & ~cv.pic_5min_op_e885]
    r = np.percentile(ac.duration_min, q) / np.percentile(cps.loc[cps.type == "ac", "dur_min"], q)
    ax.plot(q, r, color=COL["ac"], lw=1.5, ls="--", label="ac sans pic 5 min")
    ax.set_yscale("log"); ax.set_yticks([.125, .25, .5, 1, 2]); ax.set_yticklabels(["÷8", "÷4", "÷2", "=", "×2"])
    ax.minorticks_off(); ax.set_xlim(0, 106); ax.set_ylim(.09, 3.2)
    ax.set_xlabel("percentile de la durée"); ax.set_ylabel("durée ChargeViz / durée CPS")
    ax.legend(ncol=5, fontsize=9, loc="lower right")
    _done(fig, "02_transfert_ratio", "Ratio des quantiles : rapid ≈ 1, ultra_rapid ≈ −15 % régulier, ac 2 à 8 fois plus court")


def transfer_coverage(cps, cv, min_n=100):
    fig, axes = plt.subplots(2, 3, figsize=(15, 5.6), sharex=True, gridspec_kw={"height_ratios": [1, 1]})
    for j, t in enumerate(TYPES):
        h, _ = np.histogram(_lg(cps.loc[cps.type == t, "dur_min"]), LB)
        ok = h >= min_n
        b = _dens(cv.loc[cv.type == t, "duration_min"])
        ax = axes[0, j]
        ax.bar(_LB_MID, np.maximum(h, .8), width=np.diff(10 ** LB), color=np.where(ok, COL[t], "#ec4647"), align="center")
        ax.axhline(min_n, color=NEUTRE, lw=1, ls="--"); ax.text(2.2, min_n * 1.3, f"seuil {min_n} sessions", fontsize=8)
        ax.set_yscale("log"); ax.set_title(f"{t} – sessions CPS par tranche")
        ax = axes[1, j]
        ax.bar(_LB_MID, b, width=np.diff(10 ** LB), color=np.where(ok, "#bbbbbb", "#ec4647"), align="center")
        ax.set_title(f"ChargeViz – hors couverture : {b[~ok].sum():.1%}")
        _logx(ax); ax.set_yticks([])
    axes[0, 0].set_ylabel("sessions CPS (log)"); axes[1, 0].set_ylabel("part ChargeViz")
    _done(fig, "02_transfert_couverture", "Couverture : une session ChargeViz est couverte si sa tranche de durée compte ≥ 100 sessions CPS")


def transfer_scorecard(res):
    r = res[res.comparaison == "ChargeViz"].set_index("type").loc[TYPES]
    fig, axes = plt.subplots(1, 3, figsize=(15, 3.4))
    specs = [("KS D", (0, .4), False), ("Recouvrement", (.5, 1), True), ("Couverture", (.85, 1), True)]
    for ax, (m, lim, higher) in zip(axes, specs):
        g, o = SEUILS[m]
        zones = [(lim[0], o, "ko"), (o, g, "warn"), (g, lim[1], "ok")] if higher else [(lim[0], g, "ok"), (g, o, "warn"), (o, lim[1], "ko")]
        for lo, hi, st in zones:
            ax.axvspan(lo, hi, color=STATUS[st], alpha=.15, lw=0)
        ax.barh(TYPES, r[m], color=[COL[t] for t in TYPES], height=.5)
        for i, v in enumerate(r[m]):
            ax.text(v, i, f" {v:.2f}" if m != "Couverture" else f" {v:.1%}", va="center", fontsize=9, fontweight="bold")
        ax.set_xlim(*lim); ax.invert_yaxis(); ax.grid(False)
        ax.set_title(f"{m}  ({'plus haut = mieux' if higher else 'plus bas = mieux'})")
    _done(fig, "02_transfert_scorecard", "Verdict par mesure – zone verte = proches, orange = modérément proches, rouge = différentes")


def ac_operator_zoom(cps, cv):
    fig, ax = plt.subplots(figsize=(12, 4.2))
    grid = np.logspace(np.log10(2), np.log10(1440), 400)
    ac = cv[cv.type == "ac"]
    series = [("CPS ac", cps.loc[cps.type == "ac", "dur_min"], COL["ac"], "-"),
              (f"ChargeViz OP_E885 (n={(ac.operator == 'OP_E885').sum():,})", ac.loc[ac.operator == "OP_E885", "duration_min"], "#ec4647", "-"),
              (f"ChargeViz autres opérateurs (n={(ac.operator != 'OP_E885').sum():,})", ac.loc[ac.operator != "OP_E885", "duration_min"], NEUTRE, "--")]
    for lab, x, c, ls in series:
        x = np.sort(x.clip(2, 1440).values)
        ax.plot(grid, np.searchsorted(x, grid, "right") / len(x), color=c, ls=ls, label=f"{lab} – médiane {np.median(x):.0f} min")
    _logx(ax); ax.set_ylim(0, 1); ax.set_ylabel("part cumulée"); ax.legend(fontsize=9, loc="upper left")
    _done(fig, "02_transfert_ac_operateurs", "AC : OP_E885 explique le pic de 5 min, mais les autres opérateurs restent plus courts que CPS")


def energy_by_verdict(cv):
    tot = cv.groupby("type").m2_mean.sum().reindex(TYPES) / 1e6
    verd = {"ac": ("durées différentes", STATUS["ko"]), "rapid": ("durées proches", STATUS["ok"]),
            "ultra_rapid": ("forme proche, couverture 92,5 %", STATUS["warn"])}
    fig, ax = plt.subplots(figsize=(11, 2.6))
    left = 0
    for t in ["ultra_rapid", "ac", "rapid"]:
        ax.barh(0, tot[t], left=left, color=COL[t], edgecolor="white", lw=2)
        small = tot[t] / tot.sum() < .08
        xt = left + tot[t] + .05 if small else left + tot[t] / 2
        ax.text(xt, 0, f"{t}\n{tot[t]:.2f} GWh ({tot[t] / tot.sum():.0%})", ha="left" if small else "center",
                va="center", color=NEUTRE if small else "white", fontweight="bold")
        ax.text(xt, -.48, verd[t][0], ha="left" if small else "center", va="top", color=verd[t][1],
                fontweight="bold")
        left += tot[t]
    ax.set_xlim(0, left * 1.22); ax.set_ylim(-.9, .5); ax.axis("off")
    _done(fig, "02_transfert_energie", "Ce qui compte : 72 % de l'énergie estimée repose sur ultra_rapid, dont la couverture est partielle")


# ======================= figures pédagogiques pour la présentation =======================
def projection_demo(curves):
    c = curves["ac"]; x = c.dur_min / 60
    fig, ax = plt.subplots(figsize=(12, 4.4))
    ax.fill_between(x, (c["median"] - c.mad).clip(lower=0), c["median"] + c.mad, color=COL["ac"], alpha=.25, lw=0, label="médiane ± MAD")
    ax.plot(x, c["median"], color=COL["ac"], label="courbe médiane CPS (ac)")
    for h in [1, 4, 10, 20]:
        e = np.interp(h * 60, c.dur_min, c["median"]); m = np.interp(h * 60, c.dur_min, c.mad)
        ax.plot([h, h], [0, e], color=NEUTRE, lw=1, ls=":"); ax.plot([0, h], [e, e], color=NEUTRE, lw=1, ls=":")
        ax.scatter([h], [e], color=NEUTRE, zorder=5, s=40)
        ax.annotate(f"{h} h → {e:.0f} ± {m:.0f} kWh", (h, e), xytext=(8, 10), textcoords="offset points", fontsize=10, fontweight="bold")
    ax.set_xlim(0, 24); ax.set_ylim(0, 70); ax.set_xlabel("durée de la session ChargeViz (h)"); ax.set_ylabel("énergie estimée (kWh)")
    ax.legend(loc="upper right")
    _done(fig, "03_projection", "Méthode 2 : on lit l'énergie sur la courbe CPS à la durée de la session")


def calibration(bt):
    d = bt.loc[["dans médiane ± MAD (≈50 % attendu)", "dans P10–P90 (≈80 % attendu)"], ["ac", "rapid", "TOUS"]]
    fig, ax = plt.subplots(figsize=(10, 3.4))
    x = np.arange(2); w = .25
    for i, t in enumerate(d.columns):
        ax.bar(x + (i - 1) * w, d[t], w, color=COL.get(t, NEUTRE), label=t)
        for j, v in enumerate(d[t]):
            ax.text(j + (i - 1) * w, v - .03, f"{v:.0%}", ha="center", va="top", color="white",
                    fontweight="bold")
    for j, exp in enumerate([.5, .8]):
        ax.plot([j - .45, j + .45], [exp, exp], color="#ec4647", lw=2, ls="--")
        ax.text(j + .46, exp, f"attendu {exp:.0%}", color="#ec4647", va="center")
    ax.set_xticks(x); ax.set_xticklabels(["médiane ± MAD", "P10–P90"]); ax.set_ylim(0, 1); ax.set_ylabel("part des sessions réelles")
    ax.legend(loc="upper left")
    _done(fig, "03_calibration", "L'incertitude annoncée est fiable : on retrouve 50 % et 80 % au backtest")


# ======================= figures simples pour la présentation (public non initié) =======================
def simple_classes(cv):
    n = cv.classe.value_counts().reindex(CV_CLASSES)
    fig, ax = plt.subplots(figsize=(11, 3.4))
    colors = [COL["ac"]] * 3 + [COL["rapid"]] + [COL["ultra_rapid"]] * 2
    ax.barh(n.index, n.values, color=colors)
    for i, v in enumerate(n.values):
        ax.text(v, i, f"  {v / len(cv):.0%}", va="center", fontweight="bold")
    ax.invert_yaxis(); ax.set_xlim(0, n.max() * 1.15); ax.set_xticks([]); ax.grid(False)
    ax.spines["bottom"].set_visible(False)
    _done(fig, "p_classes")


def charge_profile_demo():
    """Illustration synthétique d'une session : la voiture charge, puis reste branchée sans consommer."""
    t = np.linspace(0, 10, 500)
    p = np.where(t < 4, 7.2, np.where(t < 5, 7.2 * (5 - t), 0.0))
    e = np.cumsum(p) * (t[1] - t[0])
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.2))
    ax = axes[0]
    ax.fill_between(t, p, color=COL["ac"], alpha=.3, lw=0); ax.plot(t, p, color=COL["ac"])
    ax.axvspan(5, 10, color="#999999", alpha=.12, lw=0)
    ax.text(2, 8, "la voiture charge\n≈ 7 kW", ha="center", fontweight="bold")
    ax.text(7.5, 4, "batterie pleine :\nbranchée,\nne consomme plus", ha="center", color="#555555")
    ax.set_ylim(0, 10); ax.set_xlabel("temps (h)"); ax.set_ylabel("puissance (kW)"); ax.set_title("Puissance pendant la session")
    ax = axes[1]
    ax.plot(t, e, color=COL["ac"]); ax.plot(t, 7.2 * t, color="#ec4647", ls="--", lw=1.5, label="puissance × durée (faux)")
    ax.axhline(e[-1], color=NEUTRE, lw=1, ls=":"); ax.text(9.9, e[-1] + 1.5, f"{e[-1]:.0f} kWh = énergie réelle", ha="right", fontweight="bold")
    ax.set_ylim(0, 75); ax.set_xlabel("temps (h)"); ax.set_ylabel("énergie cumulée (kWh)"); ax.legend(loc="upper left")
    ax.set_title("Énergie : elle monte puis plafonne")
    _done(fig, "p_profil")


def ac_zones(curves):
    c = curves["ac"]; x = c.dur_min / 60
    fig, ax = plt.subplots(figsize=(13, 4.6))
    ax.fill_between(x, c.p25, c.p75, color=COL["ac"], alpha=.25, lw=0, label="50 % des sessions")
    ax.plot(x, c["median"], color=COL["ac"], lw=3, label="session typique (médiane)")
    for (a, b, lab, col) in [(0, 5, "① la voiture charge\n≈ 7 kWh par heure", "#2e9e44"),
                             (5, 14, "② palier : batterie pleine\n≈ 33–40 kWh", "#f2a600"),
                             (14, 24, "③ descente : voitures garées,\ndéjà chargées", "#ec4647")]:
        ax.axvspan(a, b, color=col, alpha=.07, lw=0)
        ax.text((a + b) / 2, 62, lab, ha="center", va="top", fontweight="bold", color=col)
    ax.set_xlim(0, 24); ax.set_ylim(0, 65); ax.set_xlabel("durée de la session (h)"); ax.set_ylabel("énergie (kWh)")
    ax.legend(loc="lower right")
    _done(fig, "p_zones_ac")


def power_peaks_ac(cps):
    g = cps[(cps.type == "ac") & cps.dur_min.between(15, 180) & (cps.kwh > 1)]
    kw = g.kwh / (g.dur_min / 60)
    fig, ax = plt.subplots(figsize=(13, 4.2))
    ax.hist(kw, bins=np.arange(0, 24, .5), color=COL["ac"])
    top = ax.get_ylim()[1]
    for p, lab in [(3.6, "3,6 kW\nhybrides"), (7.2, "7,2 kW\nla majorité"), (11, "11 kW\ntriphasé"), (22, "22 kW\nrare")]:
        ax.axvline(p, color=NEUTRE, lw=1, ls=":"); ax.text(p + .2, top * .92, lab, va="top", fontweight="bold")
    ax.set_xlabel("puissance moyenne réelle d'une session AC en charge (kW)"); ax.set_yticks([]); ax.set_xlim(0, 24)
    _done(fig, "p_pics_ac")


def transfer_quantile_bars(cps, cv):
    """Pour chaque type : boîte P25–P75 + médiane, CPS vs ChargeViz (échelle log des durées)."""
    fig, ax = plt.subplots(figsize=(13, 4.6))
    rows = []
    for t in TYPES:
        rows += [(f"{t}\nCPS", cps.loc[cps.type == t, "dur_min"], COL[t]), (f"{t}\nChargeViz", cv.loc[cv.type == t, "duration_min"], NEUTRE)]
    for i, (lab, x, c) in enumerate(rows):
        q10, q25, q50, q75, q90 = np.percentile(x, [10, 25, 50, 75, 90])
        ax.plot([q10, q90], [i, i], color=c, lw=2)
        ax.add_patch(plt.Rectangle((q25, i - .3), q75 - q25, .6, color=c, alpha=.85 if "CPS" in lab else .55))
        ax.plot([q50, q50], [i - .34, i + .34], color="white", lw=3)
        ax.text(q90 * 1.12, i, f"médiane {q50:.0f} min", va="center", fontsize=plt.rcParams["font.size"] * .85)
    ax.set_yticks(range(len(rows))); ax.set_yticklabels([r[0].replace("\n", " – ") for r in rows])
    for y in [1.5, 3.5]:
        ax.axhline(y, color="#cccccc", lw=1)
    _logx(ax); ax.set_xlim(2, 3000); ax.invert_yaxis(); ax.grid(axis="y", visible=False)
    ax.set_xlabel("durée de session (boîte = 50 % central des sessions, trait = 80 %, barre blanche = médiane)")
    _done(fig, "p_transfert_boites")


def m1_capped(cv):
    plaf = (cv.evse_max_kw * cv.duration_min / 60 >= 44).groupby(cv.classe).mean().reindex(CV_CLASSES)
    fig, ax = plt.subplots(figsize=(7, 4.2))
    colors = [COL["ac"]] * 3 + [COL["rapid"]] + [COL["ultra_rapid"]] * 2
    ax.barh(plaf.index, plaf.values, color=colors)
    for i, v in enumerate(plaf.values):
        ax.text(v, i, f"  {v:.0%}", va="center", fontweight="bold")
    ax.invert_yaxis(); ax.set_xlim(0, 1.12); ax.set_xticks([]); ax.grid(False); ax.spines["bottom"].set_visible(False)
    _done(fig, "p_m1_plafond")


def result_by_type(cv):
    t1 = cv.groupby("type").m1.sum().reindex(TYPES) / 1e3
    t2 = cv.groupby("type").m2_mean.sum().reindex(TYPES) / 1e3
    fig, ax = plt.subplots(figsize=(8, 5.2))
    x = np.arange(3); w = .38
    ax.bar(x - w / 2, t1, w, color=M_COL["Méthode 1"], label="Méthode 1 – théorique")
    ax.bar(x + w / 2, t2, w, color=M_COL["Méthode 2"], label="Méthode 2 – données réelles CPS")
    for i in range(3):
        ax.text(i - w / 2, t1.iloc[i], f"{t1.iloc[i]:,.0f}".replace(",", " "), ha="center", va="bottom")
        ax.text(i + w / 2, t2.iloc[i], f"{t2.iloc[i]:,.0f}".replace(",", " ") + f"\n({t2.iloc[i] / t1.iloc[i] - 1:+.0%})",
                ha="center", va="bottom", fontweight="bold")
    ax.set_xticks(x); ax.set_xticklabels(["AC\n(lente)", "DC ≤ 50 kW\n(rapide)", "DC ≥ 100 kW\n(ultra-rapide)"])
    ax.set_ylabel("énergie totale (MWh)"); ax.set_ylim(0, t1.max() * 1.25); ax.legend(loc="upper left")
    _done(fig, "p_resultat_types")
