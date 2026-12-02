"""Génère la présentation finale autonome : docs/presentation.html (un seul fichier, images intégrées, hors ligne).

Usage : python scripts/build_presentation.py   (depuis la racine du repo, ~3 min)
Public visé : personnes qui découvrent le projet. Tous les chiffres sont recalculés à partir des données nettoyées.
Navigation : flèches ← → (ou clic), touche F = plein écran, impression PDF depuis le navigateur (1 slide par page).
"""
import base64
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from chargeviz import curves as C, io, methods as M, plots as P, transfer as T  # noqa: E402

SLIDE_FIG = ROOT / "outputs" / "figures" / "slides"
OUT = ROOT / "docs" / "presentation.html"


# ---------------------------------------------------------------- outils
def fr(x, d=1):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",").replace(" ", " ").replace("-", "−")


def pct(x, d=0, sign=False):
    return ("+" if sign and x > 0 else "") + fr(100 * x, d) + " %"


def img(name, h=None):
    data = base64.b64encode((SLIDE_FIG / f"{name}.png").read_bytes()).decode()
    style = f' style="max-height:{h}px"' if h else ""
    return f'<img src="data:image/png;base64,{data}" alt="{name}"{style}>'


def kpis(items):
    return '<div class="kpis">' + "".join(
        f'<div class="kpi {cls}"><div class="v">{v}</div><div class="l">{l}</div></div>' for v, l, cls in items) + "</div>"


def ul(items, cls=""):
    return f'<ul class="{cls}">' + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


def table(header, rows, total_last=False, cls=""):
    th = "".join(f"<th>{h}</th>" for h in header)
    body = ""
    for k, r in enumerate(rows):
        tr = ' class="tot"' if total_last and k == len(rows) - 1 else ""
        body += f"<tr{tr}>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>"
    return f'<table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


def flow(steps):
    return '<div class="flow">' + '<div class="farrow">➜</div>'.join(
        f'<div class="fstep"><div class="fnum">{i}</div><div class="ftit">{t}</div><div class="ftxt">{d}</div></div>'
        for i, (t, d) in enumerate(steps, 1)) + "</div>"


def badge(v):
    return {"ok": '<span class="b ok">proches</span>', "warn": '<span class="b warn">forme proche</span>',
            "ko": '<span class="b ko">différentes</span>'}[v]


# ---------------------------------------------------------------- calculs
print("Chargement et calculs…")
cps, cv = io.load_cps_clean(), io.load_chargeviz_clean()
curves = C.fit_curves(cps)
cv["m1"] = M.method1(cv)
cv = pd.concat([cv, M.method2(cv, curves)], axis=1)
m1 = M.summary_m1(cv)
bt, test = M.backtest(cps)
quant, res = T.transfer_test(cps, cv)
impact = pd.read_csv(io.TAB_DIR / "prepro_impact_cps.csv")
sources = io.load_cps_sources()
R = res[res.comparaison == "ChargeViz"].set_index("type")
E1 = cv.groupby("type").m1.sum() / 1e3
E2 = cv.groupby("type").m2_mean.sum() / 1e3
TOT1, TOT2 = cv.m1.sum() / 1e6, cv.m2_mean.sum() / 1e6
n_raw, n_clean = int(impact["sessions restantes"].iloc[0]), int(impact["sessions restantes"].iloc[-1])
pw = impact.set_index("étape").loc["Puissance moyenne impossible"]
mwh_raw = impact["MWh restants"].iloc[0]
b = bt["TOUS"]
med = {t: (cps.loc[cps.type == t, "dur_min"].median(), cv.loc[cv.type == t, "duration_min"].median()) for t in R.index}

# ---------------------------------------------------------------- figures version slide (grandes polices)
print("Figures…")
P.set_output(SLIDE_FIG, titles=False)
with plt.rc_context({"font.size": 15, "axes.titlesize": 15, "axes.labelsize": 15, "legend.fontsize": 13,
                     "xtick.labelsize": 13, "ytick.labelsize": 13}):
    P.simple_classes(cv); P.cv_anomalies(cv); P.cps_volume(sources, cps); P.charge_profile_demo()
    P.ac_zones(curves); P.power_peaks_ac(cps); P.transfer_quantile_bars(cps, cv); P.energy_by_verdict(cv)
    P.m1_capped(cv); P.projection_demo(curves); P.calibration(bt); P.result_by_type(cv)

# ---------------------------------------------------------------- slides
S = []


def slide(section, title, body, cls=""):
    S.append((section, title, body, cls))


# 1 — Titre
slide("", "Combien d'énergie consomment les sessions de recharge ChargeViz ?",
      f"""<p class="sub">Estimer l'énergie de 197&#8239;043 recharges de voitures électriques (juillet → septembre 2026)
      à partir de données publiques</p>
      {kpis([(fr(TOT2, 2) + " GWh", "énergie estimée de l'échantillon", "main"),
             (pct(TOT2 / TOT1 - 1), "par rapport à un calcul théorique", ""),
             (pct(b['écart total – courbe moyenne'], 1, True), "d'erreur sur le total, testé sur des données réelles", ""),
             (fr(cv.m2_median.median()) + " kWh", "par recharge typique", "")])}
      <p class="note">≈ la consommation annuelle de {fr(TOT2 * 1e6 / 2700 / 1e3, 1)} milliers de foyers britanniques (≈ 2 700 kWh par foyer et par an)</p>""",
      "title")

# 2 — Contexte : une session de recharge
slide("Contexte", "Une recharge de voiture électrique : on sait combien de temps elle dure, pas combien d'énergie elle consomme",
      f"""<div class="scene">
        <div class="obj"><div class="ico">🚗</div><div>la voiture<br><small>batterie de 40 à 100 kWh</small></div></div>
        <div class="cable">câble branché pendant la <b>durée</b> de la session</div>
        <div class="obj"><div class="ico">🔌</div><div>la borne<br><small>puissance max : 3 à 400 kW</small></div></div>
      </div>
      {table(["Ce que ChargeViz connaît", "Ce que ChargeViz ne connaît pas"],
             [["début, fin, <b>durée</b> de chaque recharge", "<b>l'énergie (kWh)</b> réellement consommée"],
              ["la borne : AC ou DC, puissance maximale", "le modèle de voiture, sa batterie"],
              ["le site, l'opérateur", "le niveau de charge à l'arrivée"]], cls="big")}
      <p class="msg">→ Objectif : <b>estimer l'énergie</b> de chaque recharge à partir de ce qu'on connaît.</p>""")

# 3 — AC vs DC
slide("Contexte", "Deux familles de bornes : la recharge lente (AC) et la recharge rapide (DC)",
      f"""<div class="two">
        <div class="card ac"><h3>🔌 AC – recharge lente</h3>{ul([
            "3 à 22 kW", "parking, domicile, travail, nuit", "la voiture reste branchée longtemps",
            f"<b>{pct((~cv.evse_is_dc).mean())}</b> des sessions ChargeViz"])}</div>
        <div class="card dc"><h3>⚡ DC – recharge rapide</h3>{ul([
            "50 à 400 kW", "stations, autoroutes, hubs", "la voiture repart vite (≈ 30 min)",
            f"<b>{pct(cv.evse_is_dc.mean())}</b> des sessions ChargeViz"])}</div>
      </div>
      <p class="msg">Répartition des sessions ChargeViz par puissance de borne : <b>{pct((cv.classe == 'DC 286–400 kW').mean())}</b> sur des bornes ultra-rapides de 286–400 kW.</p>
      {img("p_classes", 250)}""")

# 4 — L'idée
slide("L'approche", "L'idée : apprendre la relation durée → énergie sur des données publiques qui mesurent les deux",
      f"""{table(["", "ChargeViz (à estimer)", "ChargePlace Scotland – CPS (pour apprendre)"],
             [["Origine", "échantillon fourni par ChargeViz", "open data du réseau public écossais"],
              ["Période", "juillet → septembre 2026", "49 mois (oct-2022 → oct-2026)"],
              ["Volume", "197&#8239;043 sessions", "6,5 millions de sessions"],
              ["Durée, type de borne", "✔", "✔"],
              ["<b>Énergie (kWh)</b>", "<b>✘ inconnue</b>", "<b>✔ mesurée au compteur</b>"]], cls="big")}
      <p class="msg">→ On apprend sur CPS « une recharge de X minutes sur tel type de borne consomme Y kWh », puis on l'applique
      à ChargeViz. <b>Condition</b> : que les recharges ChargeViz ressemblent à celles de CPS.</p>""")

# 5 — La démarche
slide("L'approche", "La démarche en 5 étapes",
      flow([("Collecter", "49 fichiers CPS téléchargés et fusionnés"),
            ("Nettoyer", "erreurs de mesure retirées des deux jeux"),
            ("Comprendre", "comment l'énergie évolue avec la durée"),
            ("Vérifier", "ChargeViz ressemble-t-il à CPS ?"),
            ("Estimer", "2 méthodes comparées, puis validées")])
      + kpis([("Méthode 1", "calcul théorique : puissance de la borne × durée, plafonné", ""),
              ("Méthode 2", "courbe apprise sur les mesures réelles CPS (retenue)", "main")]))

# 6 — ChargeViz : anomalies
slide("Les données", "ChargeViz : deux anomalies repérées et traitées",
      img("01_chargeviz_anomalies", 320) + table(["Anomalie", "Nombre", "Traitement"],
          [["Sessions <b>comptées deux fois</b> (une 2ᵉ session démarre la nuit dans la 1ʳᵉ et finit à la même seconde)",
            str(int(cv.incluse_dans_autre.sum())), "énergie mise à 0"],
           ["Pic de sessions lentes de <b>5 minutes</b> chez un opérateur (OP_E885)", fr(cv.pic_5min_op_e885.sum(), 0),
            "conservées, signalées"]], cls="big"))

# 7 — CPS
slide("Les données", "CPS : 49 mois de données publiques ; on garde les 25 mois les plus récents",
      img("01_cps_volume", 320) + ul([
          "Le réseau écossais rétrécit : ~200 000 recharges par mois en 2022, ~55 000 en 2026.",
          "On garde <b>oct-2024 → oct-2026</b> : format homogène, période proche de ChargeViz.",
          "Contrôle : le total d'octobre 2026 correspond <b>au kWh près</b> au rapport officiel CPS."]))

# 8 — Nettoyage
rows = [[r["étape"], fr(r["sessions retirées"], 0), fr(r["MWh retirés"], 0)] for _, r in impact.iloc[1:].iterrows()]
rows.append(["<b>Sessions conservées</b>", f"<b>{fr(n_clean, 0)}</b> sur {fr(n_raw, 0)}", f"<b>{fr(impact['MWh restants'].iloc[-1], 0)}</b> MWh"])
slide("Les données", f"Nettoyage : {pct(pw['sessions retirées'] / n_raw, 1)} des sessions avaient une énergie impossible… et pesaient {pct(pw['MWh retirés'] / mwh_raw, 1)} de l'énergie",
      table(["Étape de nettoyage (CPS)", "Sessions retirées", "MWh retirés"], rows, total_last=True, cls="big")
      + '<p class="msg">→ Quelques sessions à puissance physiquement impossible (ex. plus de 22 kW sur une borne lente) '
        "faussaient fortement les totaux : ce filtre est indispensable.</p>")

# 9 — Pourquoi énergie ≠ puissance × durée
slide("Comprendre", "Pourquoi on ne peut pas simplement multiplier la puissance par la durée",
      img("p_profil", 340) + ul([
          "Une voiture charge jusqu'à ce que sa batterie soit pleine, <b>puis reste branchée sans consommer</b>.",
          "La durée mesure le <b>temps de stationnement</b>, pas le temps de charge : « puissance × durée » surestime l'énergie."]))

# 10 — La courbe AC
slide("Comprendre", "Sur 1,3 million de recharges lentes : l'énergie monte, plafonne, puis redescend",
      img("p_zones_ac", 370) + kpis([
          ("≈ 7 kWh / h", "pendant la charge", "ok"), ("33–40 kWh", "palier : la batterie est pleine", "warn"),
          ("après 14 h", "voitures garées longtemps, déjà chargées", "ko")]))

# 11 — La voiture limite
slide("Comprendre", "C'est la voiture, pas la borne, qui fixe la vitesse de charge",
      img("p_pics_ac", 330) + ul([
          "La puissance réelle se concentre sur 3 valeurs : celles des <b>chargeurs embarqués</b> des voitures.",
          "En rapide, même constat : les bornes ultra-rapides CPS délivrent <b>45–65 kW réels</b>, loin des 300–400 kW affichés."]))

# 12 — Transfert 1/2
trows = []
for t, lab in [("rapid", "DC ≤ 50 kW (rapide)"), ("ultra_rapid", "DC ≥ 100 kW (ultra-rapide)"), ("ac", "AC (lente)")]:
    st = {"rapid": "ok", "ultra_rapid": "warn", "ac": "ko"}[t]
    trows.append([lab, f"{fr(med[t][0], 0)} min", f"{fr(med[t][1], 0)} min", pct(R.loc[t, "Recouvrement"]),
                  pct(R.loc[t, "Couverture"], 1), badge(st)])
slide("Vérifier", "Les recharges ChargeViz ressemblent-elles à celles de CPS ? Oui pour les bornes rapides, moins pour les lentes",
      img("p_transfert_boites", 290)
      + table(["Type de borne", "Durée médiane CPS", "Durée médiane ChargeViz", "Part commune", "Couverture*", "Verdict"], trows)
      + '<p class="foot-note">* part des sessions ChargeViz dont la durée est bien représentée dans CPS (au moins 100 sessions)</p>')

# 13 — Transfert 2/2
slide("Vérifier", f"Ce qui compte : {pct(E2['ultra_rapid'] / E2.sum())} de l'énergie estimée vient des bornes ultra-rapides",
      img("02_transfert_energie", 210) + ul([
          "<b>Ultra-rapide</b> : même forme de durées, ~15 % plus courtes ; mais CPS n'a que ~10 000 sessions de ce type.",
          "<b>Lente (AC)</b> : les recharges ChargeViz sont ~2 fois plus courtes que dans CPS (même hors opérateur OP_E885) → estimation à prendre avec réserve.",
          "<b>Rapide</b> : les deux jeux se superposent → estimation fiable."]))

# 14 — Méthode 1
slide("Estimer", f"Méthode 1 (théorique) : {pct(m1.loc['TOTAL', 'part plafonnée à E_max'])} des recharges bloquées au plafond de 44 kWh",
      f"""<div class="formula">énergie = min( puissance de la borne × durée ; 44 kWh )</div>
      <div class="two"><div>{img("p_m1_plafond", 290)}<p class="foot-note">part des recharges qui atteignent le plafond, par puissance de borne</p></div><div>{ul([
          "44 kWh = batterie moyenne (≈ 73 kWh) × recharge typique de 20 % à 80 %.",
          "Sur une borne de 300 kW, le plafond est atteint en <b>moins de 10 minutes</b> : l'estimation ne dépend plus de la durée.",
          f"Total : <b>{fr(TOT1, 2)} GWh</b>, sans aucune donnée réelle."])}</div></div>""")

# 15 — Méthode 2
slide("Estimer", "Méthode 2 : on lit l'énergie sur la courbe mesurée, à la durée de chaque recharge",
      img("03_projection", 370) + ul([
          "Une courbe par type de borne, apprise sur 2,4 millions de recharges réelles.",
          "Chaque estimation est donnée avec sa <b>fourchette</b> (± MAD : la moitié des recharges réelles tombent dedans)."]))

# 16 — Validation
vrows = [[lab, fr(bt.loc["erreur abs. médiane (kWh)", t]) + " kWh", pct(bt.loc["écart total – courbe moyenne", t], 1, True),
          pct(bt.loc["dans médiane ± MAD (≈50 % attendu)", t]), pct(bt.loc["dans P10–P90 (≈80 % attendu)", t])]
         for t, lab in [("ac", "AC (lente)"), ("rapid", "DC ≤ 50 kW (rapide)"), ("TOUS", "<b>Tous</b>")]]
slide("Valider", f"Testée sur des recharges réelles non vues : le total est retrouvé à {pct(b['écart total – courbe moyenne'], 1, True)}",
      f"""<p class="msg">Test : courbe apprise jusqu'à juin 2026, puis appliquée aux recharges CPS de juillet à octobre 2026, dont on connaît l'énergie.</p>
      {table(["", "Erreur typique par recharge", "Erreur sur le total", "Dans la fourchette ± MAD (50 % attendu)", "Dans P10–P90 (80 % attendu)"], vrows, total_last=True, cls="big")}
      {img("03_calibration", 220)}""")

# 17 — Résultat
rrows = [[lab, fr(E1[t], 0), fr(E2[t], 0), pct(E2[t] / E1[t] - 1, 0, True)]
         for t, lab in [("ac", "AC (lente)"), ("rapid", "DC ≤ 50 kW"), ("ultra_rapid", "DC ≥ 100 kW")]]
rrows.append(["<b>Total</b>", f"<b>{fr(TOT1 * 1e3, 0)}</b>", f"<b>{fr(TOT2 * 1e3, 0)}</b>", f"<b>{pct(TOT2 / TOT1 - 1, 0, True)}</b>"])
slide("Résultat", f"Résultat : {fr(TOT2, 2)} GWh, soit {pct(TOT2 / TOT1 - 1)} par rapport au calcul théorique",
      f"""<div class="two"><div>{img("p_resultat_types", 340)}</div>
      <div>{table(["Type de borne", "Méthode 1 (MWh)", "Méthode 2 (MWh)", "Correction"], rrows, total_last=True, cls="big")}
      {kpis([(fr(cv.m2_median.median()) + " ± " + fr(cv.m2_mad.median()) + " kWh", "par recharge (médiane ± MAD)", "main")])}</div></div>
      <p class="msg">→ La correction vient surtout des bornes ultra-rapides : la voiture n'accepte pas les 300–400 kW affichés.</p>""")

# 18 — Conclusion
slide("Conclusion", "À retenir",
      f"""<div class="two">
        <div class="card ok"><h3>✔ Ce qu'on sait</h3>{ul([
            f"L'échantillon a consommé <b>≈ {fr(TOT2, 1)} GWh</b>, {pct(TOT2 / TOT1 - 1)} sous le calcul théorique.",
            f"Méthode simple et <b>validée</b> : total retrouvé à {pct(b['écart total – courbe moyenne'], 1, True)}, fourchettes fiables.",
            "Batterie pleine et puissance limitée par la voiture expliquent l'écart avec la théorie."])}</div>
        <div class="card ko"><h3>⚠ Les limites</h3>{ul([
            f"{pct(E2['ultra_rapid'] / E2.sum())} de l'énergie repose sur les bornes ultra-rapides, peu présentes dans CPS.",
            "Recharges lentes ChargeViz plus courtes que dans CPS.",
            "Le modèle de voiture et sa charge à l'arrivée restent inconnus."])}</div>
      </div>
      <div class="next"><b>Prochaine étape :</b> obtenir quelques recharges ChargeViz <b>avec leur énergie réelle</b>
      pour valider l'estimation et l'affiner par type de borne et par opérateur.</div>""")

# ---------------------------------------------------------------- HTML
CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{height:100%;background:#2b2b2b;font-family:"Segoe UI",Arial,Helvetica,sans-serif;color:#191919}
#deck{position:absolute;top:50%;left:50%;width:1280px;height:720px}
.slide{position:absolute;inset:0;background:#fff;padding:30px 50px 44px;display:none;flex-direction:column;overflow:hidden}
.slide.active{display:flex}
.sec{font-size:15px;letter-spacing:.08em;text-transform:uppercase;color:#257de0;font-weight:700;margin-bottom:6px}
h1{font-size:32px;line-height:1.2;margin-bottom:16px;font-weight:700}
h3{font-size:22px;margin-bottom:10px}
.body{flex:1;display:flex;flex-direction:column;gap:12px;min-height:0;justify-content:center}
.body img{max-width:100%;max-height:400px;object-fit:contain;align-self:center}
ul{padding-left:26px}li{font-size:20px;line-height:1.45;margin:4px 0}
.msg{font-size:20px;line-height:1.45;background:#f4f7fb;border-left:5px solid #257de0;padding:10px 16px;border-radius:4px}
.foot-note{font-size:14px;color:#777;text-align:center}
.kpis{display:flex;gap:16px;justify-content:center;flex-wrap:wrap}
.kpi{flex:1;min-width:200px;max-width:320px;border-left:6px solid #257de0;background:#f4f7fb;padding:10px 16px;border-radius:4px}
.kpi .v{font-size:30px;font-weight:700}.kpi .l{font-size:16px;color:#555;margin-top:3px}
.kpi.ok{border-color:#2e9e44}.kpi.warn{border-color:#f2a600}.kpi.ko{border-color:#ec4647}
.kpi.main{border-color:#191919;background:#191919;color:#fff}.kpi.main .l{color:#ddd}
.two{display:flex;gap:28px;align-items:center}.two>div{flex:1;display:flex;flex-direction:column;gap:12px}
.card{border-radius:8px;padding:16px 20px;align-self:stretch}.card.ac{background:#eaf2fc}.card.dc{background:#e6f7f2}
.card.ok{background:#eaf6ec}.card.ko{background:#fdeeee}
table{border-collapse:collapse;font-size:17px;width:100%}th,td{padding:7px 12px;text-align:left;border-bottom:1px solid #e3e3e3}
th{background:#f4f7fb;font-weight:600}table.big{font-size:19px}tr.tot td{border-top:2px solid #191919;background:#fafafa}
.b{padding:3px 10px;border-radius:12px;color:#fff;font-weight:600;font-size:15px}.b.ok{background:#2e9e44}.b.warn{background:#f2a600}.b.ko{background:#ec4647}
.formula{font-size:24px;font-weight:700;text-align:center;background:#f3f0fd;border:2px solid #6a4ce2;border-radius:8px;padding:12px}
.flow{display:flex;align-items:stretch;gap:8px;margin:10px 0 18px}.farrow{align-self:center;font-size:30px;color:#257de0}
.fstep{flex:1;background:#f4f7fb;border-radius:10px;padding:16px 12px;text-align:center}
.fnum{width:42px;height:42px;border-radius:50%;background:#257de0;color:#fff;font-size:22px;font-weight:700;line-height:42px;margin:0 auto 8px}
.ftit{font-size:22px;font-weight:700;margin-bottom:6px}.ftxt{font-size:17px;color:#444}
.scene{display:flex;align-items:center;justify-content:center;gap:24px;margin:4px 0 10px}
.obj{display:flex;align-items:center;gap:12px;font-size:21px;font-weight:600}.obj small{font-weight:400;color:#666;font-size:16px}
.ico{font-size:58px}.cable{flex:0 1 380px;text-align:center;font-size:18px;color:#257de0;border-top:5px dashed #257de0;padding-top:8px}
.next{background:#191919;color:#fff;border-radius:8px;padding:16px 20px;font-size:20px;line-height:1.45}
.title{justify-content:center;background:linear-gradient(135deg,#fff 55%,#eaf2fc)}
.title h1{font-size:46px;max-width:1050px}.title .sub{font-size:23px;color:#555;margin-bottom:30px;max-width:1000px}
.title .kpi .v{font-size:34px}.note{font-size:18px;color:#666;margin-top:24px}
.foot{position:absolute;bottom:12px;left:50px;right:50px;display:flex;justify-content:space-between;font-size:13px;color:#999}
#bar{position:fixed;left:0;bottom:0;height:5px;background:#257de0;transition:width .2s}
#help{position:fixed;right:12px;top:8px;color:#888;font:13px Arial}
@media print{html,body{background:#fff}#bar,#help{display:none}#deck{position:static;transform:none!important}
.slide{position:relative;display:flex!important;width:1280px;height:720px;page-break-after:always}@page{size:1280px 720px;margin:0}}
"""
JS = """
const slides=[...document.querySelectorAll('.slide')];let i=0;
function fit(){const s=Math.min(innerWidth/1280,innerHeight/720)*0.98;document.getElementById('deck').style.transform=`translate(-50%,-50%) scale(${s})`}
function show(n){i=Math.max(0,Math.min(slides.length-1,n));slides.forEach((s,k)=>s.classList.toggle('active',k===i));
document.getElementById('bar').style.width=(100*(i+1)/slides.length)+'%';history.replaceState(null,'','#'+(i+1))}
addEventListener('keydown',e=>{if(['ArrowRight','PageDown',' '].includes(e.key))show(i+1);if(['ArrowLeft','PageUp'].includes(e.key))show(i-1);
if(e.key==='Home')show(0);if(e.key==='End')show(slides.length-1);if(e.key==='f')document.documentElement.requestFullscreen?.()});
document.getElementById('deck').addEventListener('click',e=>show(e.clientX>innerWidth/2?i+1:i-1));
addEventListener('resize',fit);fit();show((parseInt(location.hash.slice(1))||1)-1);
"""
parts = []
for k, (sec, title, body, cls) in enumerate(S, 1):
    foot = f'<div class="foot"><span>Estimation de l\'énergie des recharges ChargeViz</span><span>{k} / {len(S)}</span></div>' if k > 1 else ""
    parts.append(f'<section class="slide {cls}"><div class="sec">{sec}</div><h1>{title}</h1><div class="body">{body}</div>{foot}</section>')
html = f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Estimation de l'énergie des recharges ChargeViz</title><style>{CSS}</style></head>
<body><div id="deck">{''.join(parts)}</div><div id="bar"></div><div id="help">← → naviguer · F plein écran</div><script>{JS}</script></body></html>"""
OUT.write_text(html, encoding="utf-8")
print(f"-> {OUT} ({len(S)} slides, {OUT.stat().st_size / 1e6:.1f} Mo)")
