# Entscheidungslog nycproj

Neueste Einträge oben. Jeder Eintrag: Datum, Entscheidung, Begründung, was dadurch wegfällt.
Ersetzte Entscheidungen bleiben stehen und werden mit "ersetzt durch <Datum>" markiert.
Einträge mit **(zu bestätigen)** sind übernommene Annahmen, die das Team noch einmal prüfen sollte.

---

## Dezember 2026

### 2026-12-22: Konzerte über setlist.fm, Zeiten angenommen
- **Entscheidung:** Konzerte 2024 und 2025 kommen aus setlist.fm, eine Zeile je Venue und Abend (Vorgruppen werden mit dem Hauptact zusammengefasst). Skript: `sources/setlistfm_concerts.py`, Ergebnis: `interim/events/setlistfm.csv`.
- **Venue-IDs:** in `config/setlistfm_venues.csv`, Spalte `use` von Hand geprüft. Eigene Datei, weil eine Venue bei setlist.fm mehrere IDs haben kann (Umbenennungen).
- **Beginn:** setlist.fm liefert nur das Datum. Angenommen wird der typische Beginn je Venue (Median, getrennt nach Werktag und Wochenende) aus unseren Ticketmaster-Snapshots ab 09/2026. Bei weniger als 5 Konzerten gilt ein fester Wert aus dem Skript.
- **Ende:** Beginn plus **angenommene** Dauer inklusive Vorgruppen: Arenen 180 Minuten, Stadien 240, Radio City und Kings Theatre 150, übrige Venues 180. Am Peak in den U-Bahn-Daten zu prüfen.
- **Auftritte bei Spielen:** Liegt am selben Tag ein Spiel in der Venue und wurden höchstens 3 Songs gespielt (z. B. Hymne), zählt der Auftritt nicht als Konzert.

### 2026-12-22: Baseball und Eishockey im Scope, Sportdaten über MLB und sportsdataverse
- **Entscheidung:** Baseball (Yankees, Mets, Brooklyn Cyclones) und Eishockey (Rangers) gehören zu den Events. Sportdaten kommen aus der MLB Stats API (Baseball) und den veröffentlichten Spielplänen von sportsdataverse-data auf GitHub (NBA, WNBA, NHL, College-Basketball, College-Football; Ursprung ESPN bzw. NHL). Beide brauchen keinen Key.
- **Begründung:** Beides sind große Events. Ohne Baseball verlieren Yankee Stadium und Citi Field die meisten Termine, und Rangers-Spiele würden an den MSG-Stationen als normale Tage zählen.
- **Warum nicht die ESPN API:** Sie antwortet unserem Server mit 403 (siehe `docs/datenprobleme.md`, B8). Die Sperre wird nicht umgangen.
- **Von Hand nachzutragen:** NYCFC und andere Fußballspiele, UFC, Boxen, WWE, Columbia Football, Vorbereitungsspiele von NBA und NHL.
- **Ablage:** Rohdaten in `raw/mlb/` und `raw/sportsdataverse/`, daraus `interim/events/mlb.csv` und `interim/events/sportsdataverse.csv`. Weitere Quellen folgen als eigene CSV mit denselben Spalten, zusammengeführt wird in `processed/events.csv`.
- **Event-Schema ergänzt:** `event_id, event_name, venue_id, start_ts, end_ts, end_estimated, category, capacity, attendance, source`. Neu sind `event_name` (zum Prüfen) und `attendance` (nur zur Kontrolle, **nie als Merkmal**, weil vorher nicht bekannt).
- **Auswahl nach Venue, nicht nach Team:** So sind auch Spiele auf neutralem Platz dabei (z. B. Big East Tournament im MSG), Auswärtsspiele nicht.
- **Endzeiten:** Baseball aus der echten Spieldauer. sportsdataverse liefert keine, daher **angenommene** Dauer in Minuten ab Beginn: NBA 140, WNBA 130, College-Basketball 125 (Männer) und 120 (Frauen), NHL 155, College-Football 205. Am Peak in den U-Bahn-Daten zu prüfen.
- **Klärt:** die offene Frage zu Baseball und Eishockey in "Event-Umfang". Islanders fallen weg (UBS Arena nicht im Scope).

### 2026-12-22: Code durchgehend auf Englisch
- **Entscheidung:** Code ist ab jetzt englisch: Variablen, Funktionen, Klassen, Konstanten, Kommentare, Docstrings, CLI-Optionen, Log- und print-Ausgaben sowie Spaltennamen und feste Werte in von uns erzeugten Dateien. `docs/*.md` bleiben deutsch, Markdown-Zellen in Notebooks dürfen deutsch bleiben.
- **Begründung:** Einheitliche Sprache im Code. Gemischte Bezeichner erschweren das Lesen und führen zu Tippfehlern bei Spaltennamen.
- **Was sich ändert:** Bestehender Code wurde ohne Änderung des Verhaltens umgestellt. Auch die Notiztexte in `venues_nyc.csv` sind jetzt englisch. In `venue_stations.csv` stehen die Kontrollstationen wegen der Sortierung nach `venue_id` an anderer Stelle, die Zeilen sind sonst gleich.
- **Bleibt gleich:** Ticketmaster-Dateinamen, Modulpfad `nycproj.sources.ticketmaster_snapshot`, Umgebungsvariablen und die Ausgabespalten von `subway_station_hour.py`.

| Ort | alt | neu |
|---|---|---|
| `config/venues_nyc.csv` | `kapazitaet` | `capacity` |
| `config/venues_nyc.csv` | `im_scope` (`ja` / `nein`) | `in_scope` (`yes` / `no`) |
| `config/venues_nyc.csv` | `notiz` | `note` |
| `config/venue_stations.csv` | `distanz_m` | `distance_m` |
| `config/venue_stations.csv` | `zuordnung` (`radius` / `manuell` / `kontrolle`) | `assignment` (`radius` / `manual` / `control`) |
| `config/venue_stations.csv` | `venue_id` = `kontrolle` | `venue_id` = `control` |
| Event-Schema (geplant) | `kategorie`, `quelle`, `kapazitaet`, `end_geschaetzt` | `category`, `source`, `capacity`, `end_estimated` |
| Event-Schema (geplant) | Wert `messe` | Wert `trade_fair` |
| `subway_station_hour.py` | `--von`, `--bis`, `--neu` | `--start`, `--end`, `--overwrite` |
| `subway_station_hour.py` | `_protokoll.csv` | `_log.csv` |

### 2026-12-22: Abweichungen vom Exposé
- **Entscheidung:** Grundlage bleibt das final beschlossene Exposé. Alle Abweichungen und Präzisierungen stehen in der Tabelle "Abgleich mit dem Exposé" in `docs/stationen_mapping.md`. Hier festgehalten:
  - **Modellwahl:** vier Modelle, nämlich lineare Regression (interpretierbare Referenz), kNN, Random Forest und MLP. Verglichen wird mit den Baselines (Mittelwert je Station × Wochentag × Stunde, Persistenz, gleiche Stunde Vorwoche), jeweils mit und ohne Event-Merkmale. Dazu K-Means und DBSCAN für Stationsprofile.
  - **Javits Center:** bewusste Ausnahme von der Eingrenzung auf Konzerte und Sportereignisse. Messen werden als eigene Kategorie `trade_fair` geführt.
  - **Analysezeitraum:** Januar 2024 bis Dezember 2025. Der 31.08.2026 ist nur der Stand der Rohdaten.
  - **Fehlermaße:** MAE und RMSE in Fahrgästen pro Stunde, nicht in Minuten.
- **Begründung:** Das Exposé nennt in Abschnitt 5.2 und Arbeitsschritt D unterschiedliche Modelle, das wird vereinheitlicht. Großmessen wie die New York Comic Con erzeugen ähnlich große Besucherströme wie Konzerte und Sport.
- **Fällt weg:** TF4 (es bleiben drei Teilfragen), Isolation Forest, MetLife Stadium und UBS Arena (nicht per U-Bahn erreichbar).
- **Ersetzt:** "Modelle", "MetLife Stadium und UBS Arena" sowie den Isolation Forest unter "Optional" (alle Oktober/November 2026).

### 2026-12-22: Stationen den Venues zugeordnet (Radius 500 m)
- **Entscheidung:** Einer Venue werden alle U-Bahn-Stationskomplexe im Radius von **500 m** zugeordnet. Vier Venues ohne Station im Radius (Arthur Ashe, Kings Theatre, Coney Island Amphitheater, Governors Ball) bekommen **von Hand** die nächstgelegene Station. Dazu kommen **3 Kontrollstationen** ohne Venue in der Nähe (610 Grand Central-42 St, 620 Borough Hall/Court St, 616 Jackson Hts-Roosevelt Av). Ergebnis: 25 Stationen in `config/venue_stations.csv`.
- **Begründung:** Bei 800 m kamen große Umsteigeknoten ohne direkten Bezug zur Venue dazu, in deren Grundverkehr ein Event kaum messbar ist. Kontrollstationen zeigen, ob ein Peak vom Event kommt oder stadtweit auftritt.
- **Fällt weg:** Radius bis 800 m.
- **Details:** `docs/stationen_mapping.md`.

### 2026-12-22: Alle 15 Venues im Scope
- **Entscheidung:** Alle 15 Venues in `config/venues_nyc.csv` haben `in_scope = yes` (damals `im_scope = ja`), auch die kleineren (Radio City, Kings Theatre, Maimonides Park, Coney Island Amphitheater, Javits).
- **Begründung:** Bewusste Entscheidung des Teams, auch kleinere Venues mitzunehmen.
- **Fällt weg:** Kapazitätsgrenze von ca. 14.000 Plätzen; Avant Gardner / Pacha NY (klein, 2025 geschlossen, schwer an Eventdaten zu kommen).
- **Geklärt (2026-12-22):** MetLife Stadium und UBS Arena sind nicht im Scope, da nicht per U-Bahn erreichbar.
- **Ersetzt:** die Kapazitätsgrenze in "Event-Umfang" (Dezember 2026).

### 2026-12-22: Ticketmaster-Snapshots als `.json.gz`
- **Entscheidung:** `ticketmaster_snapshot.py` schreibt direkt gzip-komprimiertes JSON, die bisherigen Snapshots wurden ebenfalls komprimiert.
- **Begründung:** Speicherplatz (27 GB auf 2,5 GB). Der Inhalt bleibt unverändert.
- **Fällt weg:** unkomprimierte `.json`-Dateien. Hinweise zum Lesen in `docs/stationen_mapping.md`.

### 2026-12: Nur noch U-Bahn, keine Taxi-Zonen mehr
- **Entscheidung:** Betrachtet wird ausschließlich die U-Bahn (Einstiege je Station bzw. Stationskomplex und Stunde). Bus und Ride-Hailing (Uber/Lyft) fallen weg, ebenso die TLC-Taxi-Zonen als Analyseeinheit.
- **Begründung:** Aufwand begrenzen. Die Zonen waren nur nötig, um mehrere Verkehrsmittel vergleichbar zu machen. Mit nur einem Modus kann die U-Bahn auf ihrer genaueren Stationsebene bleiben.
- **Fällt weg:** Bus-Aufbereitung (Linien auf Zonen umlegen), TLC-`fhvhv_tripdata`-Download, Taxi-Zone-Shapefile, Modal-Split-Fragen (alte TF1-Teil "Modal Split", alte TF3-Teil "welcher Modus profitiert am meisten").
- **Offen / Folgefragen:** Analyseeinheit genau festlegen (`station_complex_id` × Stunde?) **(zu bestätigen)**. Teilfrage TF4 (Clustering) auf Stationsprofile statt Zonenprofile umstellen oder streichen (geklärt 2026-12-22: TF4 gestrichen, Clustering mit K-Means und DBSCAN bleibt für Stationsprofile). Bereits geladene Busdaten bleiben unverändert in `raw/` liegen, werden aber nicht weiterverarbeitet.
- **Ersetzt:** "Drei Modi: U-Bahn, Bus, Ride-Hailing" und "Zonenebene statt Stationsebene" (beide Oktober 2026).

### 2026-12: Event-Umfang (Kapazitätsgrenze ersetzt durch 2026-12-22)
- **Entscheidung:** Events sind Basketball, Football, Konzerte und andere Auftritte (z. B. Shows) in großen Venues, bis hinunter zu Venues mit **ca. 14.000 Plätzen**.
- **Begründung:** Nur große Veranstaltungen erzeugen messbare Nachfragespitzen an einzelnen Stationen.
- **Offen (geklärt 2026-12-22, beide im Scope):** Sind Baseball (Yankee Stadium, Citi Field) und Eishockey (Rangers, Islanders) weiterhin drin? Bisher waren sie geplant, in der Dezember-Entscheidung aber nicht genannt **(zu bestätigen)**. Konkrete Venue-Liste mit Kapazitätsgrenze festlegen.

### 2026-12: Nächster Schritt (erledigt am 2026-12-22)
- Datenvorbereitung und Zuordnung der U-Bahn-Stationen zu den Event-Locations (Venue-Tabelle, Stationen im Radius).

---

## Oktober / November 2026 (weiterhin gültig, soweit oben nicht ersetzt)

### Daten und Umfang
- **Zeitraum einheitlich ab 01.01.2024.** 2020 bis 2022 pandemiebedingt verzerrt.
- **Datenstand eingefroren** (fester Schnitt um Oktober 2026) für Reproduzierbarkeit. Kein MTA-Nachlauf mehr. Stichtag der U-Bahn-Rohdaten: **31.08.2026** (nicht der Analysezeitraum, dieser endet im Dezember 2025).
- **Ticketmaster läuft weiter** (täglicher Snapshot seit 14.09.2026), weil dort Vergangenes nicht rückwirkend abrufbar ist.
- **Historische Events per Backfill:** setlist.fm für Konzerte (keine Uhrzeiten, Koordinaten unbrauchbar, Limit 1.440 Requests/Tag), Sport über Liga-Quellen (z. B. NBA/WNBA über Basketball-Reference, NFL-Spielpläne, MLB Stats API falls Baseball drin bleibt).
- **MetLife Stadium und UBS Arena** (verworfen, ersetzt durch 2026-12-22) gehören dazu, obwohl außerhalb der Stadt, weil sie Ströme durch Penn Station erzeugen. (Bei reiner U-Bahn-Betrachtung prüfen, an welchen Stationen sich das zeigt **(zu bestätigen)**.)
- **Kleine Veranstaltungen ausgeschlossen** (NYC Permitted Events, Straßenfeste).
- **Leihrad und Taxi** waren schon vorher ausgeschlossen.
- **Strukturbrüche als 0/1-Indikatoren:** Congestion Pricing (05.01.2025), Fahrpreiserhöhung (Januar 2026, liegt außerhalb des Analysezeitraums und entfällt damit).

### Zielgröße und Methodik
- **Zielgröße:** `log1p(Einstiege)` je Station und Stunde. Rechtsschief, `log1p` wegen Nullen. Vorhersagen werden zurücktransformiert.
- **Eventeffekt zweifach messen:** (a) Abweichung von der historischen Baseline, (b) Modellgüte mit vs. ohne Event-Merkmale (MAE/RMSE-Differenz in Fahrgästen pro Stunde). (b) ist der Kern.
- **Modelle** (Auswahl ersetzt durch 2026-12-22, lineare Regression als Referenz ergänzt)**:** kNN, Random Forest, MLP. Jedes einzeln gegen die Baseline, **nicht gemittelt**, das beste wird gewählt.
- **Baselines:** historischer Mittelwert je Station × Wochentag × Stunde (Hauptreferenz), dazu Persistenz und gleiche Stunde Vorwoche.
- **Zeitbasierte Cross-Validation** (rolling origin). Auswahl nur über Validierungsfolds, Bericht nur auf festem Testzeitraum.
- **Pseudo-Forecast:** bis Monat X trainieren, Monat X vorhersagen. Zusätzlich Beispiel-Forecast mit Ticketmaster-Events.
- **Features (geplant):** Stunde als sin/cos, Wochentag/Wochenende/Feiertag/Schulferien, Event-Merkmale (Anzahl, Kapazität, Stunden bis Beginn / seit Ende als wichtigstes Merkmal, Eventart), Wetter, Strukturbruch-Indikatoren. Standardisierung für kNN/MLP.
- **Endzeit wichtiger als Beginn** (Rückreise-Peak). U-Bahn-Daten kennen nur Einstiege, daher ist die Abreise nach dem Event gut messbar, die Anreise nur indirekt.
- **Nicht verwenden:** Transformer, generative KI.
- **Optional ("Kür"):** Autoencoder-Anomalieerkennung, Attention-Modelle, Isolation Forest (Isolation Forest verworfen, ersetzt durch 2026-12-22).

### Technik
- Zentraler Server, VS Code Remote-SSH, ein Account pro Person, kein JupyterHub, kein Docker.
- **CSV + pandas statt Parquet/DuckDB** (Parquet/DuckDB abgelehnt, 27.10.2026).
- uv für die Python-Umgebung, `nbstripout` für Notebooks.
- Systemnutzer `nycbot` + systemd-Timer für Abrufe, Keys nur in `/srv/nycproj/.env`.
- Streamlit-Dashboard erst am Ende.

---

## Offene Fragen an die Betreuer
- Methodenwahl mitteilen: lineare Regression, kNN, Random Forest, MLP, dazu K-Means und DBSCAN.
- LSTM als zusätzliches Modell gewünscht?
- Cross-Entropy: Klassifikation in Nachfragestufen statt oder zusätzlich zur Regression? (Team-Tendenz: Regression behalten, Klassifikation als Ergänzung)
- Begriff "Nachfrage" statt "Auslastung" abstimmen.
- Neu: Reduktion auf U-Bahn mitteilen und Leitfrage/Teilfragen anpassen.
