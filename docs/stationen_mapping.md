# Zuordnung U-Bahn-Stationen zu Venues

**Stand:** 22.12.2026
**Notebook:** `notebooks/01_stationen_check.ipynb`
**Ergebnisdateien:** `config/venues_nyc.csv`, `config/venue_stations.csv`

## Zweck

Die Analyse arbeitet auf Ebene einzelner U-Bahn-Stationskomplexe. Damit ein Event einer Station zugeordnet werden kann, braucht jede Venue eine Liste der Stationen, an denen ihre Besucher ein- und aussteigen. Diese Zuordnung legt außerdem fest, auf welche Stationen die großen MTA-Rohdaten später zugeschnitten werden.

## Vorgehen

1. **Venue-Tabelle** (`config/venues_nyc.csv`): 15 Venues mit Kapazität, Borough und Koordinaten. Koordinaten aus OpenStreetMap bzw. Wikidata (Gebäudemitte, bei Festivals die Bühne bzw. Festivalfläche).
2. **Stationsliste aus den MTA-Daten:** je ein Monat aus beiden Datensätzen gelesen (`hourly-2024-12.csv` aus `wujg-7c2s`, `hourly-2025-01.csv` aus `5wq4-mkjj`), nur die Stationsspalten. Pro `station_complex_id` eine Zeile, Koordinaten gemittelt, Name aus dem neueren Datensatz.
3. **Abgleich der beiden Datensätze:** alle 428 Stationskomplexe kommen in beiden vor.
4. **Entfernung:** Haversine-Distanz jeder Venue zu jeder Station (Kreuzprodukt 15 x 428).
5. **Radius anwenden**, Venues ohne Station von Hand ergänzen, Kontrollstationen hinzufügen.
6. **Ergebnis** als `config/venue_stations.csv` gespeichert.

## Entscheidungen

| Entscheidung | Begründung |
|---|---|
| **Radius 500 m** | Bei 800 m kamen große Umsteigeknoten ohne direkten Bezug zur Venue dazu (bei MSG z. B. Times Sq-42 St mit 765 m). Deren Grundverkehr ist so hoch, dass ein Event dort kaum messbar ist. |
| **Manuelle Zuordnung für 4 Venues** | Ohne Station im Radius: Arthur Ashe (448, 540 m), Kings Theatre (45, 623 m), Coney Island Amphitheater (58, 758 m), Governors Ball (448, 1212 m). Jeweils die nächstgelegene Station, in der Spalte `zuordnung` als `manuell` markiert. |
| **3 Kontrollstationen** | 610 Grand Central-42 St (Manhattan), 620 Borough Hall/Court St (Brooklyn), 616 Jackson Hts-Roosevelt Av (Queens). Große Knoten ohne Venue in der Nähe. Dienen als Vergleich, um zu zeigen, dass ein Peak vom Event kommt und nicht stadtweit auftritt. |
| **Alle 15 Venues `im_scope = ja`** | Bewusste Entscheidung des Teams, auch kleinere Venues (Radio City, Kings Theatre, Maimonides Park, Coney Island Amphitheater, Javits) mitzunehmen. Avant Gardner / Pacha NY wurde gestrichen (klein, 2025 geschlossen, schwer an Eventdaten zu kommen). |
| **Javits Center bleibt im Scope** | Entscheidung des Teams vom 22.12.2026. Bewusste Ausnahme von der Eingrenzung im Exposé ("lediglich Konzerte und Sportereignisse"), weil Großmessen wie die New York Comic Con ähnlich große Besucherströme erzeugen. Im Event-Schema als eigene Kategorie `messe` führen, damit der Effekt getrennt auswertbar bleibt. |
| **MetLife Stadium und UBS Arena nicht enthalten** | Beide sind nicht per U-Bahn erreichbar (MetLife über NJ Transit ab Penn Station, UBS Arena über LIRR). Seit der Entscheidung, nur die U-Bahn zu betrachten, fallen sie aus dem Scope. |
| **`station_complex_id` als Text** | pandas liest die Spalte als `string`. Alle Vergleiche und späteren `read_csv`-Aufrufe müssen die ID ebenfalls als Text behandeln (`dtype={"station_complex_id": "string"}`), sonst passen `"164"` und `164` nicht zusammen. |
| **Eine Koordinate pro Komplex (Mittelwert)** | Die MTA liefert je nach Zeile leicht unterschiedliche Koordinaten für denselben Komplex. Für die Entfernungsrechnung reicht der Mittelwert. |

## Ergebnis

25 verschiedene Stationen: 22 an Venues, 3 Kontrollstationen.

| Venue | Stationen (ID) | Zuordnung |
|---|---|---|
| msg | 164, 318, 319, 607 | Radius |
| barclays | 339, 617, 176, 292 | Radius |
| yankee_stadium | 604 | Radius |
| citi_field | 448 | Radius |
| louis_armstrong | 448 | Radius |
| arthur_ashe | 448 | manuell |
| governors_ball | 448 | manuell |
| forest_hills | 261 | Radius |
| columbia_wien | 297 | Radius |
| global_citizen | 159 | Radius |
| javits | 471 | Radius |
| maimonides_park | 58 | Radius |
| coney_island_amph | 58 | manuell |
| kings_theatre | 45 | manuell |
| radio_city | 225, 276, 277, 10, 316, 224 | Radius |
| kontrolle | 610, 620, 616 | Kontrolle |

**Geteilte Stationen:** 448 (Mets-Willets Point) gehört zu vier Venues in Flushing Meadows, 58 (Coney Island-Stillwell Av) zu zwei. Beim Filtern der Rohdaten egal, bei den Event-Merkmalen müssen Events dieser Venues auf die gemeinsame Station zusammengelegt werden. Arthur Ashe und Louis Armstrong laufen ohnehin gleichzeitig (US Open).

## Auffälligkeiten

- **Umbenennungen zwischen 2024 und 2025:** 38 Stationskomplexe haben im neueren Datensatz einen anderen Namen, die ID bleibt gleich. Teils nur andere Reihenfolge der Linien ("(B,D,4)" zu "(4,B,D)"), teils neue Namen ("23 St" zu "23 St-Baruch College"), teils Linienwechsel (F zu M). Folge: **immer über die ID verknüpfen, nie über den Namen.** Ein erster Versuch, nach ID und Name zu gruppieren, erzeugte doppelte Stationen.
- **Mehrere Koordinaten pro Komplex:** z. B. Atlantic Av-Barclays Ctr (617) mit Punkten rund 150 m auseinander, weil der Komplex aus mehreren Teilstationen besteht.
- **Penn Station ist zweigeteilt:** 164 (A,C,E) und 318 (1,2,3). Beide gehören zu MSG.
- **Suche nach Namen ist unzuverlässig:** Eine Textsuche nach "Penn" fand auch "Pennsylvania Av (3)" in East New York. Deshalb Zuordnung über Entfernung.
- **Fehlerhafte Koordinaten:** Coney Island Amphitheater und Kings Theatre lagen anfangs rund 8.800 km von der nächsten Station entfernt (Vorzeichen/Vertauschung). In `venues_nyc.csv` korrigiert.
- **Governors Ball:** nächste Station 1212 m. Koordinate liegt in der Parkmitte; ggf. noch auf die Bühnenposition prüfen.
- **Kontrollstationen liegen an Linien zu Venues** (z. B. 7 zu Citi Field, 4 zum Yankee Stadium). Vor einem Event steigen dort einzelne Fans zusätzlich ein. Der deutlich stärkere Abreise-Peak nach dem Event fällt aber an der Venue-Station an. In New York gibt es kaum große Knoten ohne Verbindung zu einer Arena; als Einschränkung in der Methodik erwähnen.

## Rohdaten: Aufbau pro Stunde

In den MTA-Rohdaten steht jede Station pro Stunde mehrfach, aufgeteilt nach `payment_method` (MetroCard, OMNY) und `fare_class_category` (Full Fare, Seniors, Students, Fair Fare usw.). Beispiel 34 St-Penn Station (A,C,E) am 01.01.2025:

| Stunde | Zeilen | Einstiege gesamt |
|---|---|---|
| 00:00 | 10 | 1.276 |
| 01:00 | 10 | 1.900 |

Für die Zielgröße wird `ridership` pro `station_complex_id` und `transit_timestamp` summiert. `transfers` ist fast immer 0 und wird vorerst nicht verwendet.

## Weitere Arbeiten am 22.12.2026

- **Ticketmaster-Snapshots komprimiert:** alle bisherigen Tage mit gzip gepackt, 27 GB auf 2,5 GB (Faktor rund 10). Integrität mit `gzip -t` geprüft.
- **`ticketmaster_snapshot.py` schreibt jetzt direkt `.json.gz`.** Testlauf als `nycbot` erfolgreich (35.427 Events, 59 Zeitscheiben). Im Ordner `date=2026-12-22` liegen deshalb drei Snapshots: `...T030141Z` vom Timer (vollständig), `...T080348Z` von einem abgebrochenen ersten Testlauf (unvollständig) und `...T080831Z` vom zweiten Testlauf (vollständig). Für diesen Tag bei der Auswertung nur `...T030141Z` verwenden.
- **Lesen ab jetzt:** in Python mit `gzip.open(pfad, "rt")` bzw. `pd.read_json(pfad)`, auf der Kommandozeile mit `zcat datei.json.gz | jq ...`.
- **MTA-Rohdaten:** alle Monatsdateien (2020-01 bis 2026-09) liegen jetzt gemeinsam in `raw/mta_subway_hourly/monthly/`. Die Jahre 2020 bis 2023 sind mit gzip komprimiert und nicht gelöscht. `hourly-2026-09.csv` ist vermutlich unvollständig (Datenschnitt laut Doku 31.08.2026).

## Abgleich mit dem Exposé

Das im Dezember 2026 final beschlossene Exposé ist die verbindliche Grundlage. Abweichungen und Präzisierungen:

| Punkt | Exposé | Aktueller Stand |
|---|---|---|
| Analysezeitraum | Januar 2024 bis Dezember 2025 | unverändert. Der 31.08.2026 in älteren Notizen ist nur der Stand der heruntergeladenen Rohdaten, nicht der Analysezeitraum. |
| Venues | Liste ohne Mindestkapazität, inkl. Avant Gardner | ohne Avant Gardner, zusätzlich Columbia Wien Stadium und Javits Center. Keine 14.000er-Grenze. |
| Modelle | Abschnitt 5.2 und Arbeitsschritt D nennen unterschiedliche Modelle | vereinheitlicht: Baselines (Mittelwert je Station x Wochentag x Stunde, Persistenz, gleiche Stunde Vorwoche), lineare Regression als interpretierbare Referenz, kNN, Random Forest und MLP als eigentliche Modelle, jeweils mit und ohne Event-Merkmale. Dazu K-Means und DBSCAN für Stationsprofile. |
| Einheit der Fehlermaße | "MAE (in Minuten)" | falsch: vorhergesagt werden Einstiege, die Einheit von MAE und RMSE ist **Fahrgäste pro Stunde**. |
| Begriff | Leitfrage spricht von "Auslastung" | gemessen wird **Nachfrage** (tatsächliche Einstiege), nicht Auslastung im Sinne von Kapazität. In der Arbeit durchgehend "Nachfrage" verwenden. |
| Werkzeuge | DuckDB und Parquet für große Zusammenfassungen | verworfen: Verarbeitung mit pandas (chunkweise) und CSV. |
| Mapping | Stationen im Radius "und die dort verkehrenden Linien" | bisher nur Stationen. Linien bei Bedarf später ergänzen. |
| Zeitplan | nennt noch vier Verkehrsmittel, Isolation Forest und TF4 | überholt: nur U-Bahn, drei Teilfragen. |

## Offen / nächste Schritte

1. Governors-Ball-Koordinate prüfen.
2. README an die Tabelle oben angleichen (u. a. Satz "capacity of at least 14,000" streichen, Random Forest und lineare Regression ergänzen).
3. Filter-Skript: U-Bahn-Rohdaten 2024 bis 2025 chunkweise lesen, auf die 25 Stationen aus `venue_stations.csv` filtern, `transit_mode == "subway"`, pro Station und Stunde summieren, Ergebnis nach `interim/`.
4. Plausibilitätscheck an bekannten Event-Abenden (Peak nach Spielende sichtbar?).
5. Event-Backfill 2024 bis 2025.