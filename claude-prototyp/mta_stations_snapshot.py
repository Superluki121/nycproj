"""Lädt die MTA-Stationsstammdaten "MTA Subway Stations" (data.ny.gov, 39hk-dx4f).

Der Datensatz verbindet die GTFS-Stop-ID mit der `complex_id`, die in den
Ridership-Daten als `station_complex_id` vorkommt. Damit lässt sich das
Mapping aus build_map.py direkt mit den Fahrgastzahlen verknüpfen.

Ablage unter RAW/mta_stations/date=YYYY-MM-DD/stations.json, atomar über .tmp + rename,
Zeilenzahl gegen `count(*)` geprüft (docs/datenprobleme.md, B4) und im Manifest festgehalten.
App Token optional über SOCRATA_APP_TOKEN (nur Ratenlimit).
"""

import json
import os
from datetime import UTC, datetime
from pathlib import Path

import requests

DATASET = "39hk-dx4f"
URL = f"https://data.ny.gov/resource/{DATASET}.json"
DATA_DIR = Path(os.environ.get("NYCPROJ_DATA", Path(__file__).resolve().parent / "data"))
OUT_ROOT = DATA_DIR / "raw" / "mta_stations"


def main() -> Path:
    headers = {}
    if token := os.environ.get("SOCRATA_APP_TOKEN"):
        headers["X-App-Token"] = token

    soll = int(requests.get(URL, params={"$select": "count(*)"}, headers=headers,
                            timeout=60).json()[0]["count"])
    r = requests.get(URL, params={"$limit": soll + 1000, "$order": "station_id"},
                     headers=headers, timeout=120)
    r.raise_for_status()
    zeilen = r.json()
    if len(zeilen) != soll:
        raise SystemExit(f"Zeilenzahl {len(zeilen)} weicht von count(*) = {soll} ab")

    heute = datetime.now(UTC).date().isoformat()
    out_dir = OUT_ROOT / f"date={heute}"
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, inhalt in [
        ("stations.json", zeilen),
        ("manifest.json", {"dataset": DATASET, "abgerufen_utc": datetime.now(UTC).isoformat(),
                           "zeilen": soll, "spalten": sorted(zeilen[0])}),
    ]:
        tmp = out_dir / f"{name}.tmp"
        tmp.write_text(json.dumps(inhalt, indent=1))
        tmp.rename(out_dir / name)

    print(f"{out_dir / 'stations.json'} ({soll} Stationen)")
    return out_dir / "stations.json"


if __name__ == "__main__":
    main()
