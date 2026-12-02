"""Fusionne les 49 fichiers mensuels de sessions ChargePlace Scotland (raw/) en un seul Parquet.

Étape 1 uniquement : AUCUN prétraitement.
- Les valeurs sont gardées telles qu'elles sont stockées dans les fichiers, converties en texte.
- Seules opérations : renommage des colonnes vers un schéma commun, omission des lignes
  sans aucune donnée (vides, ou seulement une durée 00:00:00 recopiée par Excel), abandon des colonnes sans données ou de contrôle (voir README).

Usage :  python scripts/build_cps_all.py   (depuis la racine du repo)
Entrée  : data/cps/raw/AAAA-MM.xlsx|csv (voir scripts/download_cps.py)
Sorties : data/cps/cps_sessions_all.parquet, data/cps/sources.csv
"""
import csv
import datetime as dt
import hashlib
import re
import sys
from pathlib import Path

import openpyxl
import pyarrow as pa
import pyarrow.parquet as pq

CPS_DIR = Path(__file__).resolve().parents[1] / "data" / "cps"
RAW = CPS_DIR / "raw"
OUT = CPS_DIR / "cps_sessions_all.parquet"
SOURCES = CPS_DIR / "sources.csv"

BASE_URL = "https://chargeplacescotland.org/wp-content/uploads/"
URLS = {
    "2026-10": "2026/11/October-Network-Performance-Sessions_Oct-26a.xlsx",
    "2026-09": "2026/10/September-2026-Sessions.xlsx",
    "2026-08": "2026/10/Aug-26-SESSIONS-NEW-CLEAN.xlsx",
    "2026-07": "2026/08/July-26-SESSIONS-NEW-CLEAN.xlsx",
    "2026-06": "2026/07/June-26-SESSIONS-NEW-CLEAN.xlsx",
    "2026-05": "2026/06/MAY-26-SESSIONS-NEW-CLEAN.xlsx",
    "2026-04": "2026/05/APR-26-SESSIONS-NEW-CLEAN.xlsx",
    "2026-03": "2026/05/MAR-26-SESSIONS-NEW-CLEAN.xlsx",
    "2026-02": "2026/03/FEB-26-SESSIONS-NEW-CLEAN.xlsx",
    "2026-01": "2026/02/JAN-26-SESSIONS-NEW-CLEAN.xlsx",
    "2025-12": "2026/02/DEC-SESSIONS-NEW-CLEAN.xlsx",
    "2025-11": "2026/02/NOV-SESSIONS-NEW-CLEAN.xlsx",
    "2025-10": "2025/12/OCT-SESSIONS-NEW-CLEAN.xlsx",
    "2025-09": "2025/12/SEP-SESSIONS-NEW-CLEAN.xlsx",
    "2025-08": "2025/09/Sessions-AUG-25.csv",
    "2025-07": "2025/08/Sessions-July-25.csv",
    "2025-06": "2025/07/JUNE-SESSIONS-CPS.csv",
    "2025-05": "2025/07/MAY-SESSIONS-CPS.csv",
    "2025-04": "2025/05/SESSIONS-CPS-APR-25.csv",
    "2025-03": "2025/08/SESSIONS-March-25.csv",
    "2025-02": "2025/03/Sessions-FEB-25-Clean.csv",
    "2025-01": "2025/02/sessions-report-JAN-2025.csv",
    "2024-12": "2025/01/sessions-CPS-DEC-2024-CLEAN.csv",
    "2024-11": "2024/12/sessions-report-NOV-CLEAN.csv",
    "2024-10": "2024/11/Session-OCT-24.csv",
    "2024-09": "2024/11/Sessions-Sept-24-CLEAN-2-1.xlsx",
    "2024-08": "2024/09/Session-Data-CLEAN-AUG-24-1.csv",
    "2024-07": "2024/08/CPS-JULY-Sessions.xlsx",
    "2024-06": "2024/08/JUNE-24-SESSIONS.xlsx",
    "2024-05": "2024/06/MAY-24-SESSIONS-CLEAN.xlsx",
    "2024-04": "2024/05/APR-24-SESSIONS-CLEAN.xlsx",
    "2024-03": "2024/04/MARCH-24-sessions-CLEAN.xlsx",
    "2024-02": "2024/04/Sessions-FEB-24-CLEAN.xlsx",
    "2024-01": "2024/03/Sessions-JAN-24-CLEAN-1.xlsx",
    "2023-12": "2024/01/Sessions-DEC-23.xlsx",
    "2023-11": "2024/05/NOV-23-sessions-CLEAN-1.csv",
    "2023-10": "2023/12/Sessions-OCT-24.xlsx",
    "2023-09": "2023/10/Public-Sessions-SEP-23.xlsx",
    "2023-08": "2023/09/Public-Sessions-Website-AUG-23.xlsx",
    "2023-07": "2023/08/SESSIONS-JULY-23.xlsx",
    "2023-06": "2023/07/Sessions-JUNE-23.xlsx",
    "2023-05": "2023/07/Sessions-PUBLIC.xlsx",
    "2023-04": "2023/07/April-Sessions-PUBLIC.xlsx",
    "2023-03": "2023/07/March-Public-Sessions.xlsx",
    "2023-02": "2023/07/Public-Sessions-FEB-2023.xlsx",
    "2023-01": "2023/07/JAN-23-Public-Sessions.xlsx",
    "2022-12": "2023/11/Sessions-CSV-vlookup-DEC-22-1.xlsx",
    "2022-11": "2023/07/November-Sessions.xlsx",
    "2022-10": "2023/12/October-Sessions.xlsx",
}

# Schéma commun. Clé = nom de colonne d'origine normalisé (minuscules, lettres/chiffres seulement).
COLMAP = {
    "site": "site_name", "sitename": "site_name",
    "cpid": "charging_point_id", "displayid": "charging_point_id", "chargingpointid": "charging_point_id",
    "connectortype": "charging_type", "chargingtype": "charging_type",
    "connector": "connector_id", "connectorid": "connector_id", "connectoid": "connector_id",
    "currency": "currency", "curr": "currency",
    "amount": "amount", "amt": "amount",
    "consumkwh": "consum", "consum": "consum", "consumed": "consum",
    "duration": "duration", "durationtime": "duration",
    "start": "start_time", "starttime": "start_time",
    "end": "end_time",
    "sdrid": "sdr_id",
    "localauthorityarea": "local_authority_area",
}
# Colonnes volontairement abandonnées (normalisées).
DROP = {"match"}  # déc-2022 : colonne de contrôle =VLOOKUP(...) ajoutée par CPS
# Colonnes sans en-tête qui contiennent des données : (mois, position 0-based) -> nom.
UNNAMED_OVERRIDE = {("2025-09", 7): "duration"}  # en-tête manquant, valeurs = durées hh:mm:ss

SCHEMA_COLS = ["site_name", "charging_point_id", "charging_type", "connector_id", "currency", "amount",
               "consum", "duration", "start_time", "end_time", "sdr_id", "local_authority_area"]
TRACE_COLS = ["source_month", "source_file", "source_row"]
SCHEMA = pa.schema([(c, pa.string()) for c in SCHEMA_COLS + TRACE_COLS])


def norm(h):
    return re.sub(r"[^a-z0-9]", "", str(h).lower())


def to_text(v):
    """Rendu texte fidèle de la valeur stockée (aucune interprétation)."""
    if v is None:
        return None
    if isinstance(v, str):
        return v if v.strip() != "" else None
    if isinstance(v, dt.datetime):
        return v.isoformat(sep=" ")
    if isinstance(v, (dt.time, dt.date)):
        return v.isoformat()
    if isinstance(v, dt.timedelta):
        return str(v)  # ex. '6:27:00' ou '1 day, 0:00:41'
    if isinstance(v, float) and v.is_integer():
        return repr(v)  # garde '12.0' : on ne réécrit pas les nombres
    return str(v)


def csv_encoding(path):
    """UTF-8 si le fichier entier se décode, sinon Windows-1252 (cas de 2024-08)."""
    data = path.read_bytes()
    try:
        data.decode("utf-8-sig")
        return "utf-8-sig"
    except UnicodeDecodeError:
        data.decode("cp1252")
        return "cp1252"


def iter_rows(path):
    if path.suffix == ".csv":
        with open(path, encoding=csv_encoding(path), newline="") as fh:
            yield from csv.reader(fh)
    else:
        wb = openpyxl.load_workbook(path, read_only=True)  # 1er onglet uniquement
        yield from wb.worksheets[0].iter_rows(values_only=True)
        wb.close()


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_mapping(month, header):
    mapping, dropped = {}, []
    for i, h in enumerate(header):
        if (month, i) in UNNAMED_OVERRIDE:
            mapping[i] = UNNAMED_OVERRIDE[(month, i)]
        elif h is None or str(h).strip() == "":
            dropped.append(i)  # vérifié vide plus bas
        elif norm(h) in DROP:
            dropped.append(i)
        elif norm(h) in COLMAP:
            mapping[i] = COLMAP[norm(h)]
        else:
            sys.exit(f"[{month}] colonne inconnue '{h}' : ajouter au COLMAP")
    if len(set(mapping.values())) != len(mapping):
        sys.exit(f"[{month}] deux colonnes vers le même nom : {mapping}")
    return mapping, dropped


def main():
    # fichiers de données = AAAA-MM.xlsx|csv (exclut sources.csv produit par ce script)
    files = sorted(p for p in RAW.iterdir()
                   if p.suffix in (".xlsx", ".csv") and re.fullmatch(r"\d{4}-\d{2}", p.stem))
    assert len(files) == len(URLS), f"{len(files)} fichiers vs {len(URLS)} URLs"
    writer = pq.ParquetWriter(OUT, SCHEMA, compression="zstd")
    sources, total = [], 0
    for path in files:
        month = path.stem
        rows = iter_rows(path)
        header = list(next(rows))
        mapping, dropped = build_mapping(month, header)
        unnamed = [i for i in dropped if header[i] is None or str(header[i]).strip() == ""]
        cols = {c: [] for c in SCHEMA.names}
        n = empty = padding = unnamed_nonempty = 0
        for r_idx, row in enumerate(rows, start=2):
            vals = [to_text(v) for v in row]
            unnamed_nonempty += sum(1 for i in unnamed if i < len(vals) and vals[i] is not None)
            kept = {name: (vals[i] if i < len(vals) else None) for i, name in mapping.items()}
            filled = {k: v for k, v in kept.items() if v is not None}
            if not filled:
                # ligne vide, ou ne contenant qu'une colonne abandonnée (ex. formule MATCH? de déc-2022)
                empty += 1
                continue
            if filled == {"duration": "00:00:00"}:
                # artefact Excel (sept/oct-2025) : durée 00:00:00 recopiée jusqu'en bas de la feuille
                padding += 1
                continue
            for i, name in mapping.items():
                cols[name].append(vals[i] if i < len(vals) else None)
            for name in set(SCHEMA_COLS) - set(mapping.values()):
                cols[name].append(None)
            cols["source_month"].append(month)
            cols["source_file"].append(path.name)
            cols["source_row"].append(str(r_idx))
            n += 1
        if unnamed_nonempty:
            sys.exit(f"[{month}] {unnamed_nonempty} valeurs dans des colonnes sans en-tête : à examiner")
        writer.write_table(pa.table(cols, schema=SCHEMA))
        total += n
        sources.append({
            "source_month": month, "file": path.name, "url": BASE_URL + URLS[month],
            "size_bytes": path.stat().st_size, "md5": md5(path),
            "encoding": csv_encoding(path) if path.suffix == ".csv" else "xlsx", "rows_read": n, "empty_rows_skipped": empty,
            "zero_duration_padding_skipped": padding,
            "original_columns": " | ".join("" if h is None else str(h) for h in header),
            "mapped_to": " | ".join(f"{header[i] if header[i] is not None else f'[col {i}]'}->{c}" for i, c in mapping.items()),
            "dropped_columns": " | ".join("[vide]" if header[i] is None else str(header[i]) for i in dropped),
        })
        print(f"{month}  {n:>8,} lignes  ({empty:,} vides, {padding:,} artefacts 00:00:00 ignorés)  {path.name}",
              flush=True)
    writer.close()
    with open(SOURCES, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(sources[0]))
        w.writeheader()
        w.writerows(sources)
    print(f"TOTAL {total:,} lignes -> {OUT.name}")


if __name__ == "__main__":
    main()
