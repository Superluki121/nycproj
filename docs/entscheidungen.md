# Entscheidungslog nycproj

Neueste Einträge oben. Jeder Eintrag: Datum, Entscheidung, Begründung, was dadurch wegfällt.
Ersetzte Entscheidungen bleiben stehen und werden mit "ersetzt durch <Datum>" markiert.
Einträge mit **(zu bestätigen)** sind übernommene Annahmen, die das Team noch einmal prüfen sollte.

---

## Dezember 2026

### 2026-12: Nur noch U-Bahn, keine Taxi-Zonen mehr
- **Entscheidung:** Betrachtet wird ausschließlich die U-Bahn (Einstiege je Station bzw. Stationskomplex und Stunde). Bus und Ride-Hailing (Uber/Lyft) fallen weg, ebenso die TLC-Taxi-Zonen als Analyseeinheit.
- **Begründung:** Aufwand begrenzen. Die Zonen waren nur nötig, um mehrere Verkehrsmittel vergleichbar zu machen. Mit nur einem Modus kann die U-Bahn auf ihrer genaueren Stationsebene bleiben.
- **Fällt weg:** Bus-Aufbereitung (Linien auf Zonen umlegen), TLC-`fhvhv_tripdata`-Download, Taxi-Zone-Shapefile, Modal-Split-Fragen (alte TF1-Teil "Modal Split", alte TF3-Teil "welcher Modus profitiert am meisten").
- **Offen / Folgefragen:** Analyseeinheit genau festlegen (`station_complex_id` × Stunde?) **(zu bestätigen)**. Teilfrage TF4 (Clustering) auf Stationsprofile statt Zonenprofile umstellen oder streichen **(zu bestätigen)**. Bereits geladene Busdaten bleiben unverändert in `raw/` liegen, werden aber nicht weiterverarbeitet.
- **Ersetzt:** "Drei Modi: U-Bahn, Bus, Ride-Hailing" und "Zonenebene statt Stationsebene" (beide Oktober 2026).

### 2026-12: Event-Umfang
- **Entscheidung:** Events sind Basketball, Football, Konzerte und andere Auftritte (z. B. Shows) in großen Venues, bis hinunter zu Venues mit **ca. 14.000 Plätzen**.
- **Begründung:** Nur große Veranstaltungen erzeugen messbare Nachfragespitzen an einzelnen Stationen.
- **Offen:** Sind Baseball (Yankee Stadium, Citi Field) und Eishockey (Rangers, Islanders) weiterhin drin? Bisher waren sie geplant, in der Dezember-Entscheidung aber nicht genannt **(zu bestätigen)**. Konkrete Venue-Liste mit Kapazitätsgrenze festlegen.

### 2026-12: Nächster Schritt
- Datenvorbereitung und Zuordnung der U-Bahn-Stationen zu den Event-Locations (Venue-Tabelle, Stationen im Radius).

---

## Oktober / November 2026 (weiterhin gültig, soweit oben nicht ersetzt)

### Daten und Umfang
- **Zeitraum einheitlich ab 01.01.2024.** 2020 bis 2022 pandemiebedingt verzerrt.
- **Datenstand eingefroren** (fester Schnitt um Oktober 2026) für Reproduzierbarkeit. Kein MTA-Nachlauf mehr. Stichtag U-Bahn: **31.08.2026**.
- **Ticketmaster läuft weiter** (täglicher Snapshot seit 14.09.2026), weil dort Vergangenes nicht rückwirkend abrufbar ist.
- **Historische Events per Backfill:** setlist.fm für Konzerte (keine Uhrzeiten, Koordinaten unbrauchbar, Limit 1.440 Requests/Tag), Sport über Liga-Quellen (z. B. NBA/WNBA über Basketball-Reference, NFL-Spielpläne, MLB Stats API falls Baseball drin bleibt).
- **MetLife Stadium und UBS Arena** gehören dazu, obwohl außerhalb der Stadt, weil sie Ströme durch Penn Station erzeugen. (Bei reiner U-Bahn-Betrachtung prüfen, an welchen Stationen sich das zeigt **(zu bestätigen)**.)
- **Kleine Veranstaltungen ausgeschlossen** (NYC Permitted Events, Straßenfeste).
- **Leihrad und Taxi** waren schon vorher ausgeschlossen.
- **Strukturbrüche als 0/1-Indikatoren:** Congestion Pricing (05.01.2025), Fahrpreiserhöhung (Januar 2026).

### Zielgröße und Methodik
- **Zielgröße:** `log1p(Einstiege)` je Station und Stunde. Rechtsschief, `log1p` wegen Nullen. Vorhersagen werden zurücktransformiert.
- **Eventeffekt zweifach messen:** (a) Abweichung von der historischen Baseline, (b) Modellgüte mit vs. ohne Event-Merkmale (MAE/RMSE-Differenz). (b) ist der Kern.
- **Modelle:** kNN, Random Forest, MLP. Jedes einzeln gegen die Baseline, **nicht gemittelt**, das beste wird gewählt.
- **Baselines:** historischer Mittelwert je Station × Wochentag × Stunde (Hauptreferenz), dazu Persistenz und gleiche Stunde Vorwoche.
- **Zeitbasierte Cross-Validation** (rolling origin). Auswahl nur über Validierungsfolds, Bericht nur auf festem Testzeitraum.
- **Pseudo-Forecast:** bis Monat X trainieren, Monat X vorhersagen. Zusätzlich Beispiel-Forecast mit Ticketmaster-Events.
- **Features (geplant):** Stunde als sin/cos, Wochentag/Wochenende/Feiertag/Schulferien, Event-Merkmale (Anzahl, Kapazität, Stunden bis Beginn / seit Ende als wichtigstes Merkmal, Eventart), Wetter, Strukturbruch-Indikatoren. Standardisierung für kNN/MLP.
- **Endzeit wichtiger als Beginn** (Rückreise-Peak). U-Bahn-Daten kennen nur Einstiege, daher ist die Abreise nach dem Event gut messbar, die Anreise nur indirekt.
- **Nicht verwenden:** Transformer, generative KI.
- **Optional ("Kür"):** Autoencoder-Anomalieerkennung, Attention-Modelle, Isolation Forest.

### Technik
- Zentraler Server, VS Code Remote-SSH, ein Account pro Person, kein JupyterHub, kein Docker.
- **CSV + pandas statt Parquet/DuckDB** (Parquet/DuckDB abgelehnt, 27.10.2026).
- uv für die Python-Umgebung, `nbstripout` für Notebooks.
- Systemnutzer `nycbot` + systemd-Timer für Abrufe, Keys nur in `/srv/nycproj/.env`.
- Streamlit-Dashboard erst am Ende.

---

## Offene Fragen an die Betreuer
- Methodenwahl kNN, RF, MLP mitteilen.
- LSTM als viertes Modell gewünscht?
- Cross-Entropy: Klassifikation in Nachfragestufen statt oder zusätzlich zur Regression? (Team-Tendenz: Regression behalten, Klassifikation als Ergänzung)
- Begriff "Nachfrage" statt "Auslastung" abstimmen.
- Neu: Reduktion auf U-Bahn mitteilen und Leitfrage/Teilfragen anpassen.
