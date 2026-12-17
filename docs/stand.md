# Arbeitsstand nycproj

**Stand:** 17.12.2026
Diese Datei wird bei Änderungen überschrieben. Die Begründungen stehen in `docs/entscheidungen.md`.

## Aktueller Zuschnitt
- Nur U-Bahn, stündliche Einstiege je Station(-skomplex), ab 01.01.2024, Stichtag 31.08.2026.
- Events: Basketball, Football, Konzerte, andere Auftritte in Venues ab ca. 14.000 Plätzen.
- Modelle kNN, Random Forest, MLP gegen Baselines, mit und ohne Event-Merkmale.

## Fertig
- Exposé abgegeben (18.09.2026).
- Server-Setup komplett (Accounts, Gruppe `nycproj`, ACLs, fail2ban, `nycbot`, `.env`, uv, Repo-Struktur).
- MTA Subway Hourly 2020 bis 2024 (`wujg-7c2s`, 120.855.567 Zeilen, verifiziert) und ab 2025 (`5wq4-mkjj`, bis 31.08.2026) in `raw/mta_subway_hourly/`.
- Ticketmaster-Snapshot läuft täglich seit 14.09.2026 in `raw/ticketmaster/`.
- setlist.fm-Zugang validiert.
- Methodik-Dokument, Modellplan, `docs/datenprobleme.md` (Inhalt vorhanden, ins Repo pushen falls noch nicht geschehen).
- Nicht mehr benötigt, aber vorhanden: Busdaten und Bus-Haltestellen in `raw/` (nicht löschen, nicht weiterverarbeiten).

## Jetzt dran (Reihenfolge)
1. **Venue-Tabelle `config/venues_nyc.csv`**: Venues ab ca. 14.000 Plätzen festlegen; je Venue Koordinaten, Kapazität, Borough, setlist.fm-venueId, Team-Codes.
2. **Stationen zuordnen**: U-Bahn-Stationskomplexe im Radius ca. 500 bis 800 m je Venue berechnen (Haversine, Koordinaten aus den MTA-Daten), dazu einige Kontrollstationen ohne Venue. Ergebnis als CSV in `config/` oder `processed/`.
3. **U-Bahn filtern** (`raw` nach `interim`): chunkweise, ab 2024, nur ausgewählte Stationen, nur Spalten Zeitstempel, `station_complex_id`, Einstiege (über Zahlungsart summiert). Lieber eine Station zu viel als zu wenig.
4. **Event-Backfill** 01/2024 bis 08/2026: setlist.fm (Konzerte), Basketball, Football, weitere Auftritte; einheitliches Event-Schema (`event_id, venue_id, start_ts, end_ts, kategorie, quelle, kapazitaet, end_geschaetzt`) als CSV, Zeitzone America/New_York, deduplizieren.
5. Wetter und Kalender (Feiertage, Schulferien) beschaffen.

## Danach
- EDA: Tages-/Wochenprofile, Peaks an bekannten Event-Abenden sichtbar? (Kein Peak heißt meist: Zeitzone oder Endzeit falsch.)
- Feature Engineering und Baselines (Meilenstein M4, geplant bis 18.12.2026, im Verzug).
- Modelle mit zeitbasierter CV, Testzeitraum, Pseudo-Forecast (M5 bis 23.01.2027).
- Rohfassung (M6 bis 13.02.2027), Abgabe und Präsentation (M7). Streamlit-Dashboard am Ende.

## Aufräumen
- README aktualisieren: nur U-Bahn, CSV/pandas statt Parquet/DuckDB, keine Zonen, kein Taxi/Bus/Ride-Hailing.
- `docs/datenprobleme.md` fortschreiben (z. B. Zeitzonen, Reduktion auf U-Bahn).
- Stichtage je Quelle festhalten, optional Prüfsummen-Manifest über `raw/`.

## Offene Klärungen
Siehe Abschnitt "Offene Fragen" und alle Einträge mit "(zu bestätigen)" in `docs/entscheidungen.md`.
