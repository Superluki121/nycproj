"""Lädt den statischen GTFS-Feed der NYC Subway (Fahrplan, Haltestellen, Linienverläufe).

Der Feed liefert Stationskoordinaten, die von jeder Station bedienten Linien,
die Umsteigeverbindungen (für Station Complexes) und die Linienverläufe für die Karte.
Ablage als Rohdatei unter RAW/mta_gtfs/date=YYYY-MM-DD/, atomar über .tmp + rename,
dazu ein Manifest mit Abrufzeit, Größe und SHA-256 (siehe docs/datenprobleme.md, C1).

Kein API-Key nötig. Lizenz: MTA Developer Data Terms (https://www.mta.info/developers).
"""

import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path

import requests

GTFS_URL = "https://rrgtfsfeeds.s3.amazonaws.com/gtfs_subway.zip"
DATA_DIR = Path(os.environ.get("NYCPROJ_DATA", Path(__file__).resolve().parent / "data"))
OUT_ROOT = DATA_DIR / "raw" / "mta_gtfs"


def main() -> Path:
    heute = datetime.now(UTC).date().isoformat()
    out_dir = OUT_ROOT / f"date={heute}"
    out_dir.mkdir(parents=True, exist_ok=True)
    ziel = out_dir / "gtfs_subway.zip"

    r = requests.get(GTFS_URL, timeout=120)
    r.raise_for_status()
    inhalt = r.content

    # Temporäre Datei im Zielverzeichnis, damit die Default-ACL greift (D3).
    tmp = ziel.with_suffix(".zip.tmp")
    tmp.write_bytes(inhalt)
    tmp.rename(ziel)

    manifest = {
        "quelle": GTFS_URL,
        "abgerufen_utc": datetime.now(UTC).isoformat(),
        "bytes": len(inhalt),
        "sha256": hashlib.sha256(inhalt).hexdigest(),
        "last_modified": r.headers.get("Last-Modified"),
    }
    tmp = out_dir / "manifest.json.tmp"
    tmp.write_text(json.dumps(manifest, indent=2))
    tmp.rename(out_dir / "manifest.json")

    print(f"{ziel} ({len(inhalt) / 1e6:.1f} MB)")
    return ziel


if __name__ == "__main__":
    main()
