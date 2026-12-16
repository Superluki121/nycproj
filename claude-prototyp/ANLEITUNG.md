# Claude-Prototyp: Mapping U-Bahn-Stationen ↔ Event-Locations

Eigenständiger Prototyp, bewusst getrennt vom Paket `src/nycproj`. Er ordnet jeder
Event-Location die U-Bahn-Stationen in ihrem Umfeld zu und zeichnet das Ergebnis als
interaktive Karte und als Posterkarte, damit man die Zuordnung mit dem Auge prüfen kann.
Erst wenn die Gruppe den Ansatz abnimmt, wird er ins Paket übernommen.

## Inhalt

| Datei | Zweck |
| --- | --- |
| `venues_nyc.csv` | Locations: Koordinaten, Kapazität, Hauptstation(en) als GTFS-Stop-ID |
| `mta_gtfs_snapshot.py` | lädt den MTA-Subway-Fahrplan (GTFS): Stationen, Linien, Linienverläufe |
| `mta_stations_snapshot.py` | lädt die MTA-Stationsstammdaten (data.ny.gov `39hk-dx4f`) mit `complex_id` |
| `stations.py` | baut aus dem GTFS die Stationsreferenz (Linien je Station, Complexes) |
| `build_map.py` | Mapping: alle Stationen im Radius je Location, Rollen, Prüfungen |
| `plot_map.py` | interaktive HTML-Karte und Posterkarte (PNG/PDF) |
| `station_venue_map.csv` | Ergebnis des Mappings (versioniert, Grundlage fürs Modell) |

Rohdaten und Karten landen in `claude-prototyp/data/` (per `.gitignore` nicht im Repo).

## Voraussetzungen

- [uv](https://docs.astral.sh/uv/). Unter Windows in PowerShell:
  `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`,
  danach PowerShell neu öffnen.
- Internetzugang zu `rrgtfsfeeds.s3.amazonaws.com` und `data.ny.gov`. Kein API-Key nötig.

`folium` und `matplotlib` werden über `uv run --with …` geholt, die `pyproject.toml`
des Projekts bleibt unverändert.

## Ausführen

Aus dem Repo-Hauptordner:

```bash
uv sync
uv run --with folium --with matplotlib python claude-prototyp/mta_gtfs_snapshot.py
uv run --with folium --with matplotlib python claude-prototyp/mta_stations_snapshot.py
uv run --with folium --with matplotlib python claude-prototyp/build_map.py
uv run --with folium --with matplotlib python claude-prototyp/plot_map.py
```

Die beiden Snapshot-Skripte braucht es nur einmal (oder wenn neue Stammdaten gewünscht
sind). Nach Änderungen an `venues_nyc.csv` reichen `build_map.py` und `plot_map.py`.

Optionen: `build_map.py --radius 800` ändert den Suchradius (Standard 1.000 m Luftlinie).
Mit `NYCPROJ_DATA=/srv/nycproj/data` (PowerShell: `$env:NYCPROJ_DATA = "..."`) laufen
Ablage und Ausgaben stattdessen im gemeinsamen Datenverzeichnis auf dem Server.

## Ergebnisse

- `data/interim/mapping/karte_station_venue.html`: per Doppelklick im Browser öffnen.
  Links eine Legende mit Sprungliste zu jeder Location, oben rechts Ebenen
  (heller Hintergrund oder Satellit, einzelne Locations ein-/ausblenden).
  Tooltips zeigen Station, Linien, Distanz und MTA-Complex-ID.
- `data/interim/mapping/poster_station_venue.png` / `.pdf`: Übersicht über NYC plus
  ein Ausschnitt je Location, für Poster oder Bericht.
- `station_venue_map.csv`: eine Zeile je Paar Location × Station mit
  `rolle` (haupt / nachbar), `rang`, `distanz_m`, `gtfs_stop_id`, `station_complex_id`.
  `station_complex_id` ist derselbe Schlüssel wie in den stündlichen Ridership-Daten
  (`wujg-7c2s`, `5wq4-mkjj`).
- `data/interim/mapping/pruefung.txt`: automatische Prüfmeldungen (siehe unten).

## Wie das Mapping entsteht

1. Stationen = GTFS-Elternstationen (496). Die bedienten Linien kommen aus den Fahrten
   (`stop_times` → `trips`). Stationen, zwischen denen umgestiegen werden kann
   (`transfers.txt`), bilden einen Complex.
2. Die offizielle `complex_id` der MTA wird über die GTFS-Stop-ID angehängt.
3. Für jede Location werden alle Stationen im Radius gesucht (Haversine-Distanz
   zum Bahnsteigmittelpunkt). Stationen aus `hauptstation_gtfs` bekommen die Rolle
   `haupt`, alle übrigen im Radius `nachbar`.
4. Ob eine Nachbarstation später ins Modell eingeht, entscheidet der
   Signal-Rausch-Test auf den Ridership-Daten (wie beim Radio-City-Test), nicht dieses Skript.

## Prüfmeldungen

| Meldung | Bedeutung | Was tun |
| --- | --- | --- |
| `HINWEIS … Koordinaten noch nicht geprüft` | `koord_status` ist nicht `geprueft` | Koordinate in der Satellitenansicht prüfen, ggf. korrigieren, Status auf `geprueft` setzen |
| `PRUEFEN … nächste Station ist …` | eine Nachbarstation liegt näher als die Hauptstation | Koordinate (Eingang statt Gebäudemitte?) oder Hauptstation prüfen |
| `HINWEIS … Hauptstation für N Locations` | mehrere Locations teilen sich eine Station | im Modell Spalte `aktive_location` je Tag vorsehen |
| `HINWEIS MTA-Complex … umfasst mehrere GTFS-Complexes` | MTA fasst Stationen zusammen, die im GTFS getrennt sind | nur Info |
| `FEHLER …` | Hauptstation fehlt oder ist unbekannt | `hauptstation_gtfs` korrigieren |

## Location hinzufügen

Eine Zeile in `venues_nyc.csv` ergänzen, z. B.:

```
beacon_theatre,Beacon Theatre,Manhattan,40.7805,-73.9812,2900,concert,124,ungeprueft,,,
```

Die GTFS-Stop-ID der Hauptstation steht in der interaktiven Karte im Tooltip jeder
Station. Mehrere IDs mit `;` trennen. Danach `build_map.py` und `plot_map.py` neu laufen lassen.

## Datenquellen und Lizenzen

- MTA Subway GTFS (static), `rrgtfsfeeds.s3.amazonaws.com/gtfs_subway.zip`:
  MTA Developer Data Terms, https://www.mta.info/developers
- MTA Subway Stations, data.ny.gov `39hk-dx4f`: Terms of Use von data.ny.gov
- Kartenhintergrund der HTML-Karte: Esri (World Light Gray Base, World Imagery),
  Attribution steht in der Karte. OpenStreetMap-Kacheln werden nicht genutzt, weil
  deren Server lokal geöffnete HTML-Dateien blockieren.

## Bekannte Grenzen und nächste Schritte

- Alle Location-Koordinaten sind noch ungeprüft (aus dem Gedächtnis eingetragen).
  Am unsichersten: Governors Ball (Festivalgelände wechselt).
- Distanz = Luftlinie zum Bahnsteigmittelpunkt. Genauer wären die Stationseingänge
  (data.ny.gov „MTA Subway Entrances and Exits“).
- Quell-IDs für Events (Ticketmaster `venue.id`, setlist.fm `venue.id`) sind noch leer,
  Retrosheet-Park-IDs nur für Yankee Stadium (NYC21) und Citi Field (NYC20).
- Noch offen: Abgleich mit den Ridership-Daten auf dem Server und die Gegenprobe
  über Event-Spitzen je Station.
