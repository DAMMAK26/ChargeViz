# Estimer l'énergie des sessions de recharge ChargeViz à partir de l'open data

**Objectif :** estimer l'énergie (kWh) de 197 043 sessions de recharge ChargeViz (juil.–sept. 2026). L'échantillon ne contient pas
l'énergie. On s'appuie donc sur l'open data **ChargePlace Scotland (CPS)**, qui donne l'énergie mesurée de millions de sessions.

> 📊 **Présentation complète et autonome** (18 slides pour un public qui découvre le projet, à ouvrir dans un navigateur, fonctionne hors ligne) : [`docs/presentation.html`](docs/presentation.html)

## Résultats clés

| | Méthode 1 – théorique | **Méthode 2 – courbe CPS (retenue)** |
|---|---|---|
| Principe | `min(puissance borne × durée, 44 kWh)`, ChargeViz seul | énergie = f(durée), apprise sur 2,42 M sessions CPS |
| **Énergie totale de l'échantillon** | 6,53 GWh | **4,42 GWh** |
| Par session (médiane) | 44 kWh (64 % des sessions au plafond) | **22,6 kWh ± 7,7 (MAD)** |
| Validation | aucune | **backtest CPS : total à −1,4 %**, erreur médiane 5,2 kWh/session |

- **La méthode 2 corrige la référence théorique de −32 % (−2,1 GWh).** L'essentiel de la correction porte sur les bornes DC de 286–400 kW (−1,66 GWh) :
  la puissance affichée par la borne n'est pas celle qu'accepte la voiture (≈ 40–65 kW réels).
- **L'incertitude est calibrée :** au backtest, 48,9 % des sessions tombent dans médiane ± MAD (50 % attendu) et 81,4 % dans P10–P90 (80 % attendu).
- **La plus grande incertitude porte sur les bornes ultra-rapides.** Elles représentent 72 % de l'énergie estimée, mais CPS n'en compte que ~10 k sessions,
  sur des bornes moins puissantes que celles de ChargeViz.

![Totaux](outputs/figures/03_totaux.png)

## Ce que montrent les données

**L'énergie monte avec la durée, puis plafonne : la batterie est pleine.**
En AC, la charge se fait à ≈ 7 kWh par heure jusqu'à ~4 h, avec un palier vers 33–40 kWh. En `rapid`, elle se fait à ≈ 37 kW jusqu'à ~45 min, avec un palier vers 40 kWh.
Au-delà de 14 h en AC, l'énergie **redescend**. C'est un effet de sélection : les véhicules qui restent garés le plus longtemps sont souvent déjà chargés.

![Courbes](outputs/figures/02_courbes_kwh_duree.png)

**C'est la voiture qui fixe la puissance, pas la borne.** En AC, la puissance moyenne présente des pics nets à 3,6, 7,2 et 11 kW :
ce sont les chargeurs embarqués des voitures.

![Pics de puissance](outputs/figures/02_pics_puissance.png)

**Peut-on appliquer la courbe CPS à ChargeViz ? Test sur les durées.**

| Type | KS D | Recouvrement | Couverture | Verdict |
|---|---|---|---|---|
| rapid | 0,07 | 0,87 | 100 % | ✅ proches : transfert justifié |
| ultra_rapid | 0,13 | 0,83 | 92,5 % | forme proche, couverture incomplète (peu de données CPS) |
| ac | 0,30 | 0,67 | 100 % | ❌ ChargeViz 2 à 8 fois plus court : transfert avec réserve |

![Recouvrement des durées](outputs/figures/02_transfert_densites.png)
![Énergie par verdict](outputs/figures/02_transfert_energie.png)

![Correction M2 vs M1](outputs/figures/03_m1_vs_m2.png)

## Démarche

1. **Données** ([notebook 01](notebooks/01_donnees.ipynb)) :
   - exploration de ChargeViz et repérage de ses anomalies (84 sessions comptées deux fois, pic de sessions AC de 5 min chez un opérateur) ;
   - collecte et fusion des **49 mois** de CPS (formats hétérogènes, exhaustivité contrôlée au kWh près sur le rapport officiel d'octobre 2026) ;
   - **prétraitement** : 2,62 M → 2,42 M sessions. Le filtre de puissance impossible retire 0,2 % des sessions, mais 4,6 % de l'énergie.
2. **Courbes CPS** ([notebook 02](notebooks/02_courbes_cps.ipynb)) :
   - énergie selon la durée, puissance moyenne, nuages de densité ;
   - explication du palier et de la descente ; lecture d'E_max ;
   - test de proximité des durées CPS / ChargeViz : recouvrement, KS, quantiles, couverture, zoom par opérateur, part de l'énergie concernée.
3. **Estimation** ([notebook 03](notebooks/03_estimation.ipynb)) :
   - méthode 1 ;
   - backtest de la méthode 2 sur CPS, puis application à ChargeViz avec médiane ± MAD ;
   - correction de la méthode 2 par rapport à la méthode 1 ; conclusions et limites.

Les versions **HTML sans code** des notebooks se lisent directement : [`notebooks/html/`](notebooks/html/).
Les choix de méthode et les pistes écartées (dont le ML) sont détaillés dans [`docs/methodes.md`](docs/methodes.md).

## Limites
- **Durées seulement :** le transfert CPS → ChargeViz est vérifié sur les durées, pas sur l'énergie à durée égale. ChargeViz n'a pas de kWh pour le vérifier.
- **AC :** les sessions ChargeViz sont beaucoup plus courtes que celles de CPS (dont 10 609 sessions de ~5 min chez l'opérateur OP_E885).
- **Bornes AC ≤ 3,7 kW :** la courbe CPS (≈ 7 kW) charge plus vite que la borne (+40 % par rapport à la méthode 1). Un facteur de dilatation k < 1 serait justifié.
- **ML écarté :** les deux jeux n'ont en commun que la durée, le type et l'heure. L'essentiel de l'erreur vient de la voiture et de sa charge à l'arrivée, qui sont inconnues.
- **Ce qui ferait le plus progresser :** quelques sessions ChargeViz avec leur énergie réelle.

## Structure du repo
```
data/
  chargeviz/q2_sessions.csv.zip               échantillon ChargeViz initial
  chargeviz/chargeviz_sessions_clean.parquet  après prétraitement (types, classes, indicateurs d'anomalie)
  cps/cps_sessions_clean.parquet              CPS oct-2024 → oct-2026 après prétraitement
  cps/sources.csv, cps/README.md              collecte et fusion des 49 mois (URL, md5, remarques)
  cps/reports_oct-2026/                       rapports CPS d'octobre 2026 (contrôle d'exhaustivité)
src/chargeviz/   io · prep (prétraitement) · curves (méthode 2) · methods (M1, backtest, correction) · transfer (test des durées) · plots
scripts/         download_cps.py · build_cps_all.py · preprocess.py · build_presentation.py
notebooks/       01_donnees · 02_courbes_cps · 03_estimation (+ html/ : versions sans code)
outputs/         figures/ (PNG) · tables/ (estimations par session, courbes, backtest, correction, impact du prétraitement)
docs/            presentation.html (présentation finale autonome) · methodes.md
```

## Reproduire
```bash
pip install -r requirements.txt
jupyter nbconvert --execute --to notebook --inplace notebooks/0*.ipynb   # utilise les données nettoyées versionnées
python scripts/build_presentation.py                                        # regénère docs/presentation.html
```
Pour tout reconstruire depuis la source, environ 30 min : `python scripts/download_cps.py`, puis `python scripts/build_cps_all.py`, puis `python scripts/preprocess.py`.
Les données CPS brutes (472 Mo) et leur fusion (98 Mo) ne sont pas versionnées.

*Données : open data [ChargePlace Scotland](https://chargeplacescotland.org/monthly-charge-point-performance/) ;
échantillon de sessions fourni par ChargeViz.*
