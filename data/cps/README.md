# Données CPS – sessions open data ChargePlace Scotland : collecte et fusion

> **Périmètre :** télécharger, ranger et **fusionner sans transformer**.
> Le prétraitement (conversions, filtres) est fait ensuite par `scripts/preprocess.py` → `cps_sessions_clean.parquet`.

## 1. Contenu du dossier

```
data/cps/
├── raw/                         49 fichiers mensuels bruts, NON modifiés (AAAA-MM.xlsx|csv)   [non versionné, 472 Mo]
├── sources.csv                  1 ligne par fichier : URL d'origine, taille, md5, encodage,
│                                lignes lues/ignorées, colonnes d'origine et leur renommage
├── cps_sessions_all.parquet     fusion des 49 mois (valeurs brutes, toutes en texte)           [non versionné, 98 Mo]
├── cps_sessions_clean.parquet   oct-2024 → oct-2026 après prétraitement                       [versionné]
├── reports_oct-2026/            rapports CPS d'octobre 2026 (Summary = contrôle d'exhaustivité)
└── README.md                    ce fichier
```

Regénérer depuis la racine du repo :
1. `python scripts/download_cps.py` (retélécharge `raw/` et vérifie les md5)
2. `python scripts/build_cps_all.py` (~25 min, surtout la lecture des xlsx)
3. `python scripts/preprocess.py` (~2 min)

## 2. Source et téléchargement

- Page : https://chargeplacescotland.org/monthly-charge-point-performance/
- Téléchargé le **02/12/2026** avec `curl` : tous les fichiers « Sessions » mensuels listés sur la page.
- **49 mois : octobre 2022 → octobre 2026**, 472 Mo. URL exacte de chaque fichier : `sources.csv`.
- Fichiers renommés `AAAA-MM` (mois des données) car les noms d'origine sont incohérents
  (`Sessions-OCT-24.xlsx` contient en fait octobre **2023**, `DEC-SESSIONS-NEW-CLEAN.xlsx`…).
- Déplacement vers `raw/` vérifié par md5 (fichiers identiques au téléchargement).
- Mars 2026 : la page donne deux URL (`/2026/05/` et `/2026/04/`), la première a été utilisée.
- Non téléchargés : les autres rapports mensuels CPS (Summary, Charge Point Report, Ticket Breakdown).
  Ceux d'octobre 2026 sont dans `reports_oct-2026/`.

## 3. Ce que fait la fusion (`scripts/build_cps_all.py`)

1. Lit chaque fichier : xlsx → **1er onglet uniquement** (openpyxl) ; csv → module `csv`.
2. Convertit chaque cellule en **texte fidèle** à la valeur stockée, sans interprétation
   (datetime → `2026-10-01 01:01:41`, heure → `08:01:05`, timedelta → `6:27:00` / `5 days, 11:47:23`,
   nombre → tel quel). Toutes les colonnes du Parquet sont de type `string`.
3. **Renomme** les colonnes vers un schéma commun (table §4). Une colonne inconnue fait échouer le script
   (pas de perte silencieuse).
4. Ajoute la traçabilité : `source_month` (AAAA-MM), `source_file`, `source_row` (n° de ligne dans le fichier,
   en-tête = 1) → toute ligne du Parquet peut être retrouvée dans le fichier brut.
5. Ignore uniquement les lignes **sans aucune donnée** (comptées dans `sources.csv`) :
   - lignes vides ou ne contenant qu'une colonne abandonnée (déc-2022 : formule `MATCH?` recopiée jusqu'à la ligne 256 340) ;
   - sept./oct. 2025 : durée `00:00:00` recopiée jusqu'à la ligne 1 048 576 (limite Excel) sans autre valeur
     (~1,8 million de lignes fantômes).
6. Colonnes abandonnées : `MATCH?` (déc-2022, contrôle `=VLOOKUP` ajouté par CPS) et colonnes sans en-tête vides.
   Sept-2025 : la colonne **sans en-tête** n°8 contient les durées → renommée `duration`.

## 4. Correspondance des colonnes

| Colonne Parquet | Noms d'origine rencontrés | Remarque |
|---|---|---|
| `site_name` | Site, SITE, site_name | absente oct-2023 |
| `charging_point_id` | CP ID, CPID, CP_ID, Display Id, charging_point_id | |
| `charging_type` | Connector Type, Connector type, charging_type | absente oct-2023 et sept-2024 ; **sens variable** (§5) |
| `connector_id` | Connector, Connector ID, Connecto id, CONNECTOR_ID, connector, connector_id | vide sept/oct-2025 |
| `currency` | Currency, CURR, currency | absente oct→déc 2022 |
| `amount` | Amount, Amt, AMOUNT, amount | montant payé |
| `consum` | Consum(kWh), Consum, CONSUM, CONSUMED, consum | **énergie en kWh = cible** |
| `duration` | Duration, DURATION, duration, duration_time, [sans en-tête] | **format variable** (§5) |
| `start_time` | Start, START, starttime, start time, start_time | **format variable** (§5) |
| `end_time` | End, END | seulement oct→déc 2022 et oct-2023 |
| `sdr_id` | SDR_ID | seulement oct-2023 (identifiant de session) |
| `local_authority_area` | local authority area, local_authority_area, Local authority area | seulement mai→oct 2026 |
| `source_month`, `source_file`, `source_row` | — | ajoutées (traçabilité) |

## 5. Remarques importantes (à traiter à l'étape 2)

**Type de borne (`charging_type`) – valeurs différentes selon les périodes**
| Période | Valeurs |
|---|---|
| oct-2022 → mai-2024 (+ nov-2023) | `AC`, `Rapid`, `Ultra-Rapid`, `AC Controller/Receiver` |
| **juin-2024** | `Slow`, `Fast`, `Rapid`, `0`, avec espaces et casse variable (`Fast `, `FAST`, `rapid`) |
| **juil-2024** | ⚠️ **type de prise**, pas de borne : `type_2_plug`, `ccs`, `chademo` |
| **août-2024** | `Slow`, `Fast`, `Rapid`, `Ultra Rapid`, `Ultra-Rapid`, `0`… |
| **sept-2024, oct-2023** | colonne absente |
| oct-2024 → oct-2026 | `ac`, `rapid`, `ultra_rapid`, `ac_controller_receiver`, `dc_controller_receiver`, parfois vide |

→ il faudra une table de correspondance vers {ac, rapid, ultra_rapid} ; juil-2024 n'est pas convertible directement
(ccs/chademo = DC, type_2 = AC, sans distinguer rapid/ultra).

**Durée (`duration`) – 5 formats**
- heure Excel `08:01:05` (la majorité des xlsx) ; texte `00:51:45` (csv, 2024-06/07, 2025-09/10) ;
- timedelta `6:27:00` / `5 days, 11:47:23` (nov-2025 → mars-2026) ;
- **secondes entières** `1113` (sept-2024 : 1113 s = 18,5 min) ;
- durées > 24 h dans les xlsx « heure » : stockées comme date Excel `1900-01-02 00:00:41` (= 24 h + 41 s).

**Début (`start_time`) – formats**
- datetime Excel (xlsx) ; texte `jj/mm/aaaa hh:mm` **sans secondes** (csv) ; ISO `2023-10-31T23:10:55` (oct-2023).
- avr-2026 commence le 31/03 à 23:00 → probablement en **UTC** (pas en heure locale) : à vérifier mois par mois.
- août-2025 (csv) contient des sessions du 01/09/2025 → **recouvrements possibles entre mois** : dédoublonner.

**Devise** : `£` (csv) / `Â£` (xlsx 2023-24, mauvais encodage d'origine) / `gbp` ; absente fin 2022.

**Encodage** : 2024-08.csv est en **Windows-1252** (pas UTF-8) → détecté automatiquement, noté dans `sources.csv`.

**Lignes partielles** : quelques dizaines de lignes par mois sans `site_name` ou `start_time` mais avec un ID de borne
et des kWh (conservées telles quelles). Oct-2023 n'a pas de colonne site du tout.

**Volume** : ~200 k sessions/mois fin 2022 → ~55 k en 2026 (le réseau CPS se réduit). Les habitudes 2022-23
ne représentent peut-être plus l'usage actuel. ⚠️ `ultra_rapid` reste rare (quelques dizaines/mois).

## 6. Résultat

- **6 502 460 sessions**, 49 mois, `cps_sessions_all.parquet` = 98 Mo (zstd). Détail par mois : `sources.csv`.
- Lignes ignorées (sans aucune donnée) : 1 830 622 artefacts `00:00:00` (sept-2025 : 920 178 ; oct-2025 : 910 444)
  + 324 937 lignes vides (déc-2022 : 75 034 ; mai-2024 : 24 955 ; nov-2025 → juin-2026 : 224 948).
- **Contrôle d'exhaustivité** : somme des kWh d'octobre 2026 dans le Parquet = **1 218 038,9 kWh**,
  identique au total du fichier *Network Performance Summary* d'octobre 2026 → aucune session perdue.
- md5 des 49 fichiers identiques avant/après déplacement dans `raw/`.
- Sur la période retenue pour la suite (**oct-2024 → oct-2026**) : 2 619 262 sessions, dont `ac` 1 454 514,
  `rapid` 1 148 186, `ultra_rapid` 10 666. Constats supplémentaires sur cette période (voir `notebooks/01_…`) :
  1 345 durées **négatives** (`-22:-45:-20`) ; `ultra_rapid` quasi absent depuis avril 2026 (changement de classification ?).

## 7. Historique des exécutions (problèmes rencontrés)

1. 1er run : arrêt sur 2024-08.csv (`UnicodeDecodeError`) → ajout de la détection d'encodage (UTF-8 sinon Windows-1252).
2. 2e run : 8,4 M lignes dont ~1,9 M fantômes (sept/oct-2025 durée `00:00:00` recopiée jusqu'à la ligne 1 048 576 ;
   déc-2022 formule `MATCH?` recopiée) → règle « ligne sans aucune donnée conservée = ignorée ».
3. 3e run : `sources.csv` (produit par le script) pris pour un 50e fichier → filtre sur les noms `AAAA-MM`.
4. 4e run : OK (≈ 25 min).

## 8. Prétraitement (fait par `scripts/preprocess.py`)

Période oct-2024 → oct-2026, types harmonisés, durée en minutes (4 formats), retrait des kWh ≤ 0, durées ≤ 0 ou > 24 h,
puissances moyennes impossibles (> 22,5 / 60 / 400 kW) et doublons exacts : **2 619 262 → 2 419 230 sessions**.
Impact étape par étape : `outputs/tables/prepro_impact_cps.csv` et notebook `01_donnees`.
