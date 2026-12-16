"""Mapping Subway-Stationen <-> Event-Locations (Prototyp).

Für jede Location aus claude-prototyp/venues_nyc.csv werden alle Stationen im Umkreis
(Standard 1.000 m Luftlinie) gesucht. Die in der Venue-Tabelle eingetragenen
Hauptstationen bekommen die Rolle "haupt", alle übrigen im Radius "nachbar".
Ob eine Nachbarstation später ins Modell eingeht, entscheidet der
Signal-Rausch-Test auf den Ridership-Daten, nicht dieses Skript.

Aufruf:
    uv run --with folium --with matplotlib python claude-prototyp/build_map.py
    uv run --with folium --with matplotlib python claude-prototyp/build_map.py --gtfs pfad/gtfs_subway.zip

Ausgaben:
    claude-prototyp/station_venue_map.csv              versioniert, Grundlage fürs Modell
    INTERIM/mapping/subway_stations.parquet   Stationsreferenz aus GTFS + MTA-complex_id
    INTERIM/mapping/subway_shapes.parquet     Linienverläufe (nur für die Karten)
    INTERIM/mapping/pruefung.txt              Ergebnis der automatischen Prüfungen
"""

import argparse
import os
from pathlib import Path

import numpy as np
import pandas as pd
from stations import load_gtfs

HIER = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("NYCPROJ_DATA", Path(__file__).resolve().parent / "data"))
ERDRADIUS_M = 6_371_000


def haversine_m(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * ERDRADIUS_M * np.arcsin(np.sqrt(a))


def neuester_gtfs() -> Path:
    kandidaten = sorted((DATA_DIR / "raw" / "mta_gtfs").glob("date=*/gtfs_subway.zip"))
    if not kandidaten:
        raise SystemExit("Kein GTFS-Snapshot gefunden. Erst mta_gtfs_snapshot.py laufen lassen "
                         "oder --gtfs angeben.")
    return kandidaten[-1]


def neueste_stammdaten() -> Path | None:
    kandidaten = sorted((DATA_DIR / "raw" / "mta_stations").glob("date=*/stations.json"))
    return kandidaten[-1] if kandidaten else None


def ergaenze_complex_id(stations: pd.DataFrame, pfad: Path | None) -> tuple[pd.DataFrame, list[str]]:
    """Hängt die offizielle MTA-`complex_id` (= `station_complex_id` der Ridership-Daten) an."""
    if pfad is None:
        stations["station_complex_id"] = pd.NA
        return stations, [("HINWEIS keine MTA-Stammdaten gefunden (mta_stations_snapshot.py) "
                           "-> station_complex_id fehlt")]
    md = pd.read_json(pfad, dtype=str)[["gtfs_stop_id", "complex_id"]]
    md = md.rename(columns={"complex_id": "station_complex_id"})
    st = stations.merge(md, on="gtfs_stop_id", how="left")
    meldungen = [f"FEHLER GTFS-Station {r.gtfs_stop_id} ({r.name}) fehlt in den MTA-Stammdaten"
                 for r in st[st["station_complex_id"].isna()].itertuples()]
    # Gegenprobe: bildet der GTFS-Complex-Schlüssel dieselben Gruppen wie die MTA-complex_id?
    abw = st.groupby("station_complex_id")["complex_key"].nunique()
    for cid in abw[abw > 1].index:
        namen = ", ".join(st.loc[st["station_complex_id"] == cid, "name"].unique())
        meldungen.append(f"HINWEIS MTA-Complex {cid} ({namen}) umfasst mehrere GTFS-Complexes")
    return st, meldungen


def lade_venues(pfad: Path) -> pd.DataFrame:
    v = pd.read_csv(pfad, dtype=str, keep_default_na=False)
    v[["lat", "lon"]] = v[["lat", "lon"]].astype(float)
    v["capacity"] = v["capacity"].astype(int)
    return v


def baue_mapping(venues: pd.DataFrame, stations: pd.DataFrame, radius_m: float) -> pd.DataFrame:
    paare = venues.merge(stations, how="cross", suffixes=("_venue", "_station"))
    paare["distanz_m"] = haversine_m(paare["lat_venue"], paare["lon_venue"],
                                     paare["lat_station"], paare["lon_station"]).round(0)

    haupt = {(r.venue_id, s) for r in venues.itertuples()
             for s in r.hauptstation_gtfs.split(";") if s}
    paare["rolle"] = [("haupt" if (v, s) in haupt else "nachbar")
                      for v, s in zip(paare["venue_id"], paare["gtfs_stop_id"])]

    m = paare[(paare["distanz_m"] <= radius_m) | (paare["rolle"] == "haupt")].copy()
    m["rang"] = m.groupby("venue_id")["distanz_m"].rank(method="first").astype(int)
    m = m.rename(columns={"name_venue": "venue_name", "name_station": "station_name"})
    spalten = ["venue_id", "venue_name", "rolle", "rang", "distanz_m", "gtfs_stop_id",
               "station_complex_id", "station_name", "routes", "complex_key"]
    return m[spalten].sort_values(["venue_id", "rang"]).reset_index(drop=True)


def pruefe(mapping: pd.DataFrame, venues: pd.DataFrame, stations: pd.DataFrame,
           radius_m: float) -> list[str]:
    """Automatische Plausibilitätsprüfungen. Gibt eine Liste von Meldungen zurück."""
    meldungen = []
    bekannte = set(stations["gtfs_stop_id"])
    for r in venues.itertuples():
        ids = [s for s in r.hauptstation_gtfs.split(";") if s]
        if not ids:
            meldungen.append(f"FEHLER {r.venue_id}: keine Hauptstation eingetragen")
        for s in ids:
            if s not in bekannte:
                meldungen.append(f"FEHLER {r.venue_id}: Hauptstation {s} nicht im GTFS-Feed")

        teil = mapping[mapping["venue_id"] == r.venue_id]
        h = teil[teil["rolle"] == "haupt"]
        for x in h.itertuples():
            if x.distanz_m > radius_m:
                meldungen.append(f"WARNUNG {r.venue_id}: Hauptstation {x.station_name} ({x.gtfs_stop_id}) "
                                 f"liegt {x.distanz_m:.0f} m entfernt, außerhalb des Radius")
        naechste = teil.iloc[0] if len(teil) else None
        if naechste is not None and naechste["rolle"] != "haupt":
            meldungen.append(f"PRUEFEN {r.venue_id}: nächste Station ist {naechste['station_name']} "
                             f"({naechste['gtfs_stop_id']}, {naechste['distanz_m']:.0f} m), "
                             f"nicht die Hauptstation")
        if r.koord_status != "geprueft":
            meldungen.append(f"HINWEIS {r.venue_id}: Koordinaten noch nicht geprüft")

    # Stationen, die mehreren Locations zugeordnet sind (z. B. Willets Point)
    mehrfach = mapping[mapping["rolle"] == "haupt"].groupby("gtfs_stop_id")["venue_id"].nunique()
    for s, n in mehrfach[mehrfach > 1].items():
        name = stations.set_index("gtfs_stop_id").at[s, "name"]
        meldungen.append(f"HINWEIS {name} ({s}) ist Hauptstation für {n} Locations "
                         f"-> Spalte aktive_location nötig")
    return meldungen


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--gtfs", type=Path, help="Pfad zu gtfs_subway.zip (Standard: neuester Snapshot)")
    p.add_argument("--stammdaten", type=Path, help="MTA stations.json (Standard: neuester Snapshot)")
    p.add_argument("--venues", type=Path, default=HIER / "venues_nyc.csv")
    p.add_argument("--radius", type=float, default=1000.0, help="Suchradius in Metern")
    p.add_argument("--out", type=Path, default=DATA_DIR / "interim" / "mapping")
    p.add_argument("--map-out", type=Path, default=HIER / "station_venue_map.csv")
    args = p.parse_args(argv)

    gtfs = args.gtfs or neuester_gtfs()
    stations, routes, shapes = load_gtfs(gtfs)
    stations, meldungen_md = ergaenze_complex_id(stations, args.stammdaten or neueste_stammdaten())
    venues = lade_venues(args.venues)
    mapping = baue_mapping(venues, stations, args.radius)
    meldungen = pruefe(mapping, venues, stations, args.radius) + meldungen_md

    args.out.mkdir(parents=True, exist_ok=True)
    stations.to_parquet(args.out / "subway_stations.parquet", index=False)
    shapes.merge(routes, on="route_id").to_parquet(args.out / "subway_shapes.parquet", index=False)
    mapping.to_csv(args.map_out, index=False)
    (args.out / "pruefung.txt").write_text("\n".join(meldungen) + "\n")

    print(f"GTFS: {gtfs}")
    print(f"{len(stations)} Stationen, {stations['complex_key'].nunique()} Complexes")
    print(f"{len(mapping)} Zuordnungen für {mapping['venue_id'].nunique()} Locations "
          f"(Radius {args.radius:.0f} m) -> {args.map_out}")
    print(mapping.groupby(["venue_id", "rolle"]).size().unstack(fill_value=0).to_string())
    print("\n".join(meldungen))


if __name__ == "__main__":
    main()
