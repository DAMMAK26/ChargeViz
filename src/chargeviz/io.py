"""Chemins du projet et chargement des données."""
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
CV_DIR = DATA / "chargeviz"
CPS_DIR = DATA / "cps"
FIG_DIR = ROOT / "outputs" / "figures"
TAB_DIR = ROOT / "outputs" / "tables"

CV_ZIP = CV_DIR / "q2_sessions.csv.zip"
CV_CLEAN = CV_DIR / "chargeviz_sessions_clean.parquet"
CPS_ALL = CPS_DIR / "cps_sessions_all.parquet"
CPS_CLEAN = CPS_DIR / "cps_sessions_clean.parquet"
CPS_SOURCES = CPS_DIR / "sources.csv"
CPS_SUMMARY_OCT26 = CPS_DIR / "reports_oct-2026" / "October-Network-Performance-Summary_Oct-26_.xlsx"

PERIOD_START = "2024-10"  # période CPS retenue : oct-2024 -> oct-2026

for d in (FIG_DIR, TAB_DIR):
    d.mkdir(parents=True, exist_ok=True)


def load_chargeviz_raw() -> pd.DataFrame:
    """Échantillon ChargeViz tel que reçu (CSV dans le zip)."""
    with zipfile.ZipFile(CV_ZIP) as z:
        with z.open("q2_sessions.csv") as fh:
            return pd.read_csv(fh)


def load_cps_merged(columns=None, start=PERIOD_START) -> pd.DataFrame:
    """Fusion brute CPS (valeurs texte), filtrée sur les mois >= start."""
    filters = [("source_month", ">=", start)] if start else None
    return pd.read_parquet(CPS_ALL, columns=columns, filters=filters)


def load_cps_clean() -> pd.DataFrame:
    return pd.read_parquet(CPS_CLEAN)


def load_chargeviz_clean() -> pd.DataFrame:
    return pd.read_parquet(CV_CLEAN)


def load_cps_sources() -> pd.DataFrame:
    return pd.read_csv(CPS_SOURCES)


def check_summary_oct26() -> dict:
    """Contrôle d'exhaustivité : kWh d'oct-2026 dans la fusion brute vs fichier Summary officiel CPS."""
    if not CPS_ALL.exists():
        return {"note": "fusion brute absente (non versionnée) : lancer scripts/download_cps.py puis build_cps_all.py"}
    raw = pd.read_parquet(CPS_ALL, columns=["consum"], filters=[("source_month", "==", "2026-10")])
    fusion = pd.to_numeric(raw.consum, errors="coerce").sum()
    summary = pd.read_excel(CPS_SUMMARY_OCT26)["Power Drawn (kWh)"].sum()
    return {"kWh fusion (oct-2026)": round(fusion, 1), "kWh Summary officiel": round(summary, 1),
            "écart (kWh)": round(fusion - summary, 1)}
