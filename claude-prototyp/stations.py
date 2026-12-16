"""Stationsreferenz und Linienverläufe aus dem GTFS-Feed der Subway.

Ergebnis ist eine Tabelle mit einer Zeile pro Station (GTFS parent station) inkl.
bedienter Linien und einem Complex-Schlüssel. Der Complex-Schlüssel wird aus den
Umsteigeverbindungen in transfers.txt gebildet (Zusammenhangskomponenten). Er
entspricht damit näherungsweise den Station Complexes der MTA-Ridership-Daten;
die offizielle `station_complex_id` wird später über data.ny.gov per GTFS-Stop-ID
zugespielt (siehe build_map.py, --complex-csv).
"""

import zipfile
from pathlib import Path

import pandas as pd


def _read(zf: zipfile.ZipFile, name: str, **kw) -> pd.DataFrame:
    with zf.open(name) as f:
        return pd.read_csv(f, dtype=str, keep_default_na=False, **kw)


def _complex_keys(station_ids: list[str], transfers: pd.DataFrame) -> dict[str, str]:
    """Union-Find über alle Umsteigeverbindungen zwischen verschiedenen Stationen."""
    eltern = {s: s for s in station_ids}

    def finde(s: str) -> str:
        while eltern[s] != s:
            eltern[s] = eltern[eltern[s]]
            s = eltern[s]
        return s

    for a, b in transfers[["from_stop_id", "to_stop_id"]].itertuples(index=False):
        if a != b and a in eltern and b in eltern:
            ra, rb = finde(a), finde(b)
            if ra != rb:
                eltern[max(ra, rb)] = min(ra, rb)

    # Schlüssel = sortierte Stop-IDs des Complex, z. B. "235+D24+R31"
    gruppen: dict[str, list[str]] = {}
    for s in station_ids:
        gruppen.setdefault(finde(s), []).append(s)
    return {s: "+".join(sorted(g)) for g in gruppen.values() for s in g}


def load_gtfs(gtfs_zip: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Gibt (stations, routes, shapes) zurück.

    stations: gtfs_stop_id, name, lat, lon, routes, complex_key
    routes:   route_id, route_short_name, color
    shapes:   route_id, shape_id, seq, lat, lon
    """
    with zipfile.ZipFile(gtfs_zip) as zf:
        stops = _read(zf, "stops.txt")
        routes = _read(zf, "routes.txt")
        trips = _read(zf, "trips.txt", usecols=["route_id", "trip_id", "shape_id"])
        stop_times = _read(zf, "stop_times.txt", usecols=["trip_id", "stop_id"])
        transfers = _read(zf, "transfers.txt")
        shapes = _read(zf, "shapes.txt")

    # Nur Elternstationen; Bahnsteige (101N/101S) hängen über parent_station dran.
    st = stops[stops["location_type"] == "1"].copy()
    st = st.rename(columns={"stop_id": "gtfs_stop_id", "stop_name": "name",
                            "stop_lat": "lat", "stop_lon": "lon"})
    st[["lat", "lon"]] = st[["lat", "lon"]].astype(float)

    # Bediente Linien je Station: stop_times -> Bahnsteig -> Elternstation
    eltern = stops.set_index("stop_id")["parent_station"]
    halte = stop_times.drop_duplicates().merge(trips[["trip_id", "route_id"]], on="trip_id")
    halte["gtfs_stop_id"] = halte["stop_id"].map(eltern).where(lambda x: x != "", halte["stop_id"])
    linien = (halte[["gtfs_stop_id", "route_id"]].drop_duplicates()
              .groupby("gtfs_stop_id")["route_id"]
              .agg(lambda r: " ".join(sorted(r))))
    st["routes"] = st["gtfs_stop_id"].map(linien).fillna("")

    keys = _complex_keys(st["gtfs_stop_id"].tolist(), transfers)
    st["complex_key"] = st["gtfs_stop_id"].map(keys)
    stations = st[["gtfs_stop_id", "name", "lat", "lon", "routes", "complex_key"]].reset_index(drop=True)

    rt = routes[["route_id", "route_short_name", "route_color"]].copy()
    rt["color"] = "#" + rt["route_color"].replace("", "808183")
    rt = rt.drop(columns="route_color")

    # Pro Linie die Shapes, die tatsächlich von Fahrten genutzt werden.
    genutzt = trips[trips["shape_id"] != ""][["route_id", "shape_id"]].drop_duplicates("shape_id")
    sh = shapes.merge(genutzt, on="shape_id")
    sh = sh.rename(columns={"shape_pt_sequence": "seq", "shape_pt_lat": "lat", "shape_pt_lon": "lon"})
    sh[["lat", "lon"]] = sh[["lat", "lon"]].astype(float)
    sh["seq"] = sh["seq"].astype(int)
    sh = sh.sort_values(["shape_id", "seq"])[["route_id", "shape_id", "seq", "lat", "lon"]]

    return stations, rt, sh.reset_index(drop=True)
