# Méthodes : choix finaux et pistes écartées

## Cadre
- **Cible :** l'énergie (kWh) de chaque session ChargeViz. L'échantillon n'en contient pas.
- **Données avec vérité terrain :** open data CPS (oct-2024 → oct-2026, 2,42 M sessions avec les kWh mesurés au compteur).
- **Variables communes aux deux jeux :** durée de session, type de borne (AC / DC ≤ 50 kW / DC ≥ 100 kW), heure et jour de début.
- **Correspondance des types :** AC ↔ `ac` · DC ≤ 50 kW ↔ `rapid` · DC ≥ 100 kW ↔ `ultra_rapid`.

## Méthode 1 : référence théorique (ChargeViz seul)
- **Formule :** `E = min(evse_max_kw × durée, E_max)`.
- **E_max = 44 kWh :** batterie utile moyenne ≈ 73 kWh (EV Database, Recurrent) × recharge typique de 20 % à 80 %.
- **Rôle :** montrer ce qu'on obtient sans mesure réelle.
- **Limite principale :** la puissance de la borne n'est pas celle qu'accepte la voiture. 64 % des sessions finissent au plafond.

## Méthode 2 : courbe empirique CPS (méthode retenue)
**Construction (sur CPS) :**
- tranches de durée de 5 min jusqu'à 2 h, puis de 15 min jusqu'à 24 h ;
- dans chaque tranche : médiane, moyenne, MAD et P10–P90 ;
- interpolation linéaire entre les tranches ; au-delà de la dernière, palier à la dernière valeur.

**Lecture (sur ChargeViz) :**
- la durée de chaque session est projetée sur la courbe de son type ;
- k = 1 : pas d'ajustement à la puissance de la borne.

**Usage :**
- médiane → estimation par session ;
- moyenne → totaux ;
- MAD et P10–P90 → incertitude.

**Validation :**
- backtest sur CPS (apprentissage jusqu'à juin 2026, test de juillet à octobre 2026) ;
- transfert vers ChargeViz jugé par un test de distance entre les distributions de durée (KS D, recouvrement, couverture).

## Pistes discutées, non retenues
| Piste | Pourquoi elle n'est pas retenue |
|---|---|
| Formule `min(P_eff × t, E_max)` ajustée sur CPS | Utilisée seulement pour lire E_max et P_eff. Elle donne un coude net et ne reproduit pas la descente en AC |
| Dilatation de la courbe (k ≠ 1) selon la puissance de la borne | Pertinente seulement pour les bornes AC ≤ 3,7 kW (2,5 % des sessions). Pour k < 1 : `min(E(k·t), E(t))` ; pour k > 1 : `max(E(k·t), E(t))` |
| Courbes selon l'heure d'arrivée | Expliquerait mieux la descente après 14 h ; gain à prouver |
| Modèle de mélange (classes de voitures 3,6 / 7 / 11 / 22 kW) | Plus physique, mais beaucoup de paramètres et difficile à valider |
| Machine learning (gradient boosting) | Mêmes variables que la méthode 2, même hypothèse de transfert. L'essentiel de l'erreur vient de la voiture et de sa charge à l'arrivée, inconnues : le gain attendu est faible |

## Ce qui ferait progresser
Quelques sessions ChargeViz avec leur énergie réelle. Elles permettraient de :
- valider le transfert CPS → ChargeViz ;
- calibrer les bornes de 300–400 kW ;
- exploiter `evse_max_kw` et l'opérateur.
