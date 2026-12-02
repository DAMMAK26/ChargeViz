"""Retélécharge les 49 fichiers mensuels de sessions CPS listés dans data/cps/sources.csv.

Usage : python scripts/download_cps.py   (depuis la racine du repo)
Les fichiers sont enregistrés sous data/cps/raw/AAAA-MM.xlsx|csv et leur md5 est vérifié.
Source : https://chargeplacescotland.org/monthly-charge-point-performance/
"""
import csv
import hashlib
import urllib.request
from pathlib import Path

CPS_DIR = Path(__file__).resolve().parents[1] / "data" / "cps"
RAW = CPS_DIR / "raw"

if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    with open(CPS_DIR / "sources.csv", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        dest = RAW / r["file"]
        if not dest.exists():
            req = urllib.request.Request(r["url"], headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req) as resp, open(dest, "wb") as out:
                out.write(resp.read())
        ok = hashlib.md5(dest.read_bytes()).hexdigest() == r["md5"]
        print(f"{r['source_month']}  {'OK ' if ok else 'MD5 DIFFÉRENT'}  {dest.name}")
