# Arbeitsstand nycproj

**Stand:** 22.12.2026
Diese Datei wird bei Änderungen überschrieben. Die Begründungen stehen in `docs/entscheidungen.md`.

## Aktueller Zuschnitt
- Nur U-Bahn, stündliche Einstiege je Station(-skomplex), Analysezeitraum Januar 2024 bis Dezember 2025 (Rohdaten liegen bis 31.08.2026 vor).
- Events: Baseball, Basketball, Eishockey, Football, Fußball, UFC, Konzerte, andere Auftritte und Großmessen (Javits Center) in den 15 Venues aus `config/venues_nyc.csv` (alle im Scope, keine Kapazitätsgrenze mehr).
- Stationen: 25 Stationskomplexe aus `config/venue_stations.csv` (22 an Venues, 3 Kontrollstationen).
- Modelle: Baselines, lineare Regression als Referenz, kNN, Random Forest, MLP, jeweils mit und ohne Event-Merkmale. Dazu K-Means und DBSCAN für Stationsprofile. MAE und RMSE in Fahrgästen pro Stunde.

## Fertig
- Exposé abgegeben (18.09.2026).
- Server-Setup komplett (Accounts, Gruppe `nycproj`, ACLs, fail2ban, `nycbot`, `.env`, uv, Repo-Struktur).
- MTA Subway Hourly 2020 bis 2024 (`wujg-7c2s`, 120.855.567 Zeilen, verifiziert) und ab 2025 (`5wq4-mkjj`, bis 31.08.2026) in `raw/mta_subway_hourly/monthly/` (2020 bis 2023 als `.csv.gz`).
- Ticketmaster-Snapshot läuft täglich seit 14.09.2026 in `raw/ticketmaster/`, seit 22.12.2026 komprimiert als `.json.gz` (ältere Tage nachträglich gepackt).
- Venue-Tabelle `config/venues_nyc.csv` (15 Venues mit Kapazität, Borough, Koordinaten).
- Stationszuordnung `config/venue_stations.csv` (Radius 500 m, 4 manuelle Zuordnungen, 3 Kontrollstationen), siehe `docs/stationen_mapping.md`.
- setlist.fm-Zugang validiert.
- Methodik-Dokument, Modellplan, `docs/datenprobleme.md` (Inhalt vorhanden, ins Repo pushen falls noch nicht geschehen).
- Nicht mehr benötigt, aber vorhanden: Busdaten und Bus-Haltestellen in `raw/` (nicht löschen, nicht weiterverarbeiten).

## Jetzt dran (Reihenfolge)
1. **Filter-Skript U-Bahn** (`raw` nach `interim`): chunkweise, Januar 2024 bis Dezember 2025, nur die 25 Stationen aus `config/venue_stations.csv`, `transit_mode == "subway"`, `ridership` pro `station_complex_id` und Stunde summieren. ID als Text lesen.
2. **Plausibilitätscheck** an bekannten Event-Abenden (Peak nach Spielende sichtbar?).
3. Governors-Ball-Koordinate prüfen (liegt in der Parkmitte, nächste Station 1212 m).
4. **Event-Backfill** 01/2024 bis 12/2025: setlist.fm (Konzerte), Basketball, Football, weitere Auftritte, Großmessen im Javits Center (eigene Kategorie `trade_fair`); einheitliches Event-Schema (`event_id, event_name, venue_id, start_ts, end_ts, end_estimated, category, capacity, attendance, source`) als CSV, Zeitzone America/New_York, deduplizieren. Sport ist fertig (883 Spiele, geprüft). Konzerte: Skript `sources/setlistfm_concerts.py` ist fertig, muss auf dem Server laufen. Offen: Handtabelle und Zusammenführung zu `processed/events.csv`.
5. Wetter und Kalender (Feiertage, Schulferien) beschaffen.

## Danach
- EDA: Tages-/Wochenprofile, Peaks an bekannten Event-Abenden sichtbar? (Kein Peak heißt meist: Zeitzone oder Endzeit falsch.)
- Feature Engineering und Baselines (Meilenstein M4, geplant bis 18.12.2026, im Verzug).
- Modelle mit zeitbasierter CV, Testzeitraum, Pseudo-Forecast (M5 bis 23.01.2027).
- Rohfassung (M6 bis 13.02.2027), Abgabe und Präsentation (M7). Streamlit-Dashboard am Ende.

## Aufräumen
- `docs/datenprobleme.md` fortschreiben (z. B. Zeitzonen, Reduktion auf U-Bahn).
- Stichtage je Quelle festhalten, optional Prüfsummen-Manifest über `raw/`.

## Offene Klärungen
Siehe Abschnitt "Offene Fragen" und alle Einträge mit "(zu bestätigen)" in `docs/entscheidungen.md`.
