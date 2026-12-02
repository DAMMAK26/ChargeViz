"""Prétraitement : produit les deux fichiers de données nettoyées utilisés par les notebooks.

Usage : python scripts/preprocess.py   (depuis la racine du repo)
Entrées : data/cps/cps_sessions_all.parquet (voir build_cps_all.py), data/chargeviz/q2_sessions.csv.zip
Sorties : data/cps/cps_sessions_clean.parquet, data/chargeviz/chargeviz_sessions_clean.parquet,
          outputs/tables/prepro_impact_cps.csv
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from chargeviz import io  # noqa: E402
from chargeviz.prep import preprocess_chargeviz, preprocess_cps  # noqa: E402

COLS = ["charging_type", "consum", "duration", "start_time", "charging_point_id", "connector_id", "source_month"]

if __name__ == "__main__":
    clean, impact = preprocess_cps(io.load_cps_merged(columns=COLS))
    clean.to_parquet(io.CPS_CLEAN, index=False, compression="zstd")
    impact.to_csv(io.TAB_DIR / "prepro_impact_cps.csv", index=False)
    print(impact.to_string(index=False))
    print(f"-> {io.CPS_CLEAN} ({len(clean):,} sessions)")

    cv = preprocess_chargeviz(io.load_chargeviz_raw())
    cv.to_parquet(io.CV_CLEAN, index=False, compression="zstd")
    print(f"-> {io.CV_CLEAN} ({len(cv):,} sessions, {cv.incluse_dans_autre.sum()} incluses dans une autre, "
          f"{cv.pic_5min_op_e885.sum():,} du pic 5 min OP_E885)")
