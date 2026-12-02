"""Prétraitement des données CPS et ChargeViz."""
import numpy as np
import pandas as pd

TYPES = ["ac", "rapid", "ultra_rapid"]
# Puissance moyenne maximale physiquement plausible (kWh / h) par type de borne CPS
POWER_LIMITS = {"ac": 22.5, "rapid": 60.0, "ultra_rapid": 400.0}
CV_CLASSES = ["AC ≤3,7 kW", "AC 4,8–7,4 kW", "AC 11–22 kW", "DC 41–50 kW", "DC 100–175 kW", "DC 286–400 kW"]


def duration_min(s: pd.Series) -> pd.Series:
    """Durée CPS en minutes. Formats : 'H:MM:SS', 'N days, H:MM:SS', heure Excel,
    et '1900-01-xx hh:mm:ss' (durée > 24 h stockée comme date Excel, durée = date - 31/12/1899)."""
    s = s.astype("string").str.strip()
    out = pd.Series(np.nan, index=s.index)
    excel = s.str.match(r"^1900-\d{2}-\d{2}").fillna(False)
    out[excel] = (pd.to_datetime(s[excel], errors="coerce") - pd.Timestamp("1899-12-31")).dt.total_seconds() / 60
    rest = ~excel & s.notna()
    p = s[rest].str.extract(r"^(?:(\d+) days?, )?(\d+):(\d{2}):(\d{2})(?:\.\d+)?$").astype(float)
    out[rest] = p[0].fillna(0) * 1440 + p[1] * 60 + p[2] + p[3] / 60
    return out


def preprocess_cps(raw: pd.DataFrame):
    """CPS brut (fusion texte) -> (sessions nettoyées, table d'impact étape par étape)."""
    df = pd.DataFrame({
        "month": raw.source_month,
        "type": raw.charging_type.str.strip().str.lower(),
        "kwh": pd.to_numeric(raw.consum, errors="coerce"),
        "dur_min": duration_min(raw.duration),
        "start": pd.to_datetime(raw.start_time, errors="coerce", dayfirst=True, format="mixed"),
        "charging_point_id": raw.charging_point_id.astype("string"),
        "connector_id": raw.connector_id.astype("string"),
    })
    kw = df.kwh / (df.dur_min / 60)
    dup = df.duplicated(["charging_point_id", "connector_id", "start", "kwh"], keep="first") & df.start.notna()
    steps = [
        ("Type hors ac / rapid / ultra_rapid", ~df.type.isin(TYPES)),
        ("Énergie manquante ou ≤ 0", ~(df.kwh > 0)),
        ("Durée manquante, nulle ou négative", ~(df.dur_min > 0)),
        ("Durée > 24 h", df.dur_min > 1440),
        ("Puissance moyenne impossible", kw > df.type.map(POWER_LIMITS)),
        ("Doublon exact (borne, connecteur, début, kWh)", dup),
    ]
    keep = pd.Series(True, index=df.index)
    rows = [{"étape": "Sessions brutes (oct-2024 → oct-2026)", "sessions retirées": 0,
             "MWh retirés": 0.0, "sessions restantes": len(df), "MWh restants": df.kwh.clip(lower=0).sum() / 1e3}]
    for name, mask in steps:
        drop = keep & mask.fillna(False)
        keep &= ~drop
        rows.append({"étape": name, "sessions retirées": int(drop.sum()),
                     "MWh retirés": df.kwh[drop].clip(lower=0).sum() / 1e3,
                     "sessions restantes": int(keep.sum()), "MWh restants": df.kwh[keep].clip(lower=0).sum() / 1e3})
    clean = df[keep].drop(columns="connector_id").reset_index(drop=True)
    clean["hour"] = clean.start.dt.hour
    return clean, pd.DataFrame(rows)


def preprocess_chargeviz(raw: pd.DataFrame) -> pd.DataFrame:
    """ChargeViz : toutes les sessions gardées + type CPS correspondant, classe de puissance et indicateurs d'anomalie."""
    cv = raw.copy()
    cv["start_local"] = pd.to_datetime(cv.start_local)
    cv["end_local"] = pd.to_datetime(cv.end_local)
    for c in ["site_has_dc", "evse_is_dc"]:
        cv[c] = cv[c].eq("t")
    cv["type"] = np.select([~cv.evse_is_dc, cv.evse_max_kw <= 50], ["ac", "rapid"], "ultra_rapid")
    cv["classe"] = pd.cut(cv.evse_max_kw, [0, 3.7, 7.4, 22.17, 50, 175, 400], labels=CV_CLASSES).astype(str)
    cv["hour"] = cv.start_local.dt.hour
    # session entièrement incluse dans la précédente sur le même point de charge (même fin à la seconde)
    cv = cv.sort_values(["evse_key", "start_local"])
    prev_end = cv.groupby("evse_key").end_local.shift(1)
    cv["incluse_dans_autre"] = cv.start_local < prev_end
    # pic de sessions AC de ~5 min chez un opérateur (artefact probable, conservé)
    cv["pic_5min_op_e885"] = (cv.type == "ac") & (cv.operator == "OP_E885") & cv.duration_min.between(4, 5.5)
    return cv.sort_index().reset_index(drop=True)
