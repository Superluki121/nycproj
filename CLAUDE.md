# CLAUDE.md: Projekt nycproj (ZDT, DHSN, WiSe 2026/27)

Diese Datei liest Claude Code bei jedem Start. Sie beschreibt Ziel, Regeln und Stand des Projekts.
Verbindlich sind die Entscheidungen in `docs/entscheidungen.md` (neueste oben). Der Arbeitsstand steht in `docs/stand.md`.
Wenn etwas in älteren Dateien (README, alte Notebooks, Übergabedokumente) dem Log widerspricht, gilt das Log.

@docs/entscheidungen.md
@docs/stand.md

## Projekt in drei Sätzen

Gruppenprojekt (Lukian, Jonas, Lennox, Eric) im Modul Zukunftswerkstatt Digitale Transformation, betreut von Prof. Tschöke und Prof. Büch.
Wir sagen die stündliche **U-Bahn-Nachfrage (Einstiege)** an Stationen rund um Großveranstaltungen in New York City vorher.
Kernfrage: Wie stark verbessern Event-Merkmale die Vorhersage gegenüber einer Baseline ohne Events?

Gemessen wird **Nachfrage**, nicht Auslastung (keine Kapazitätsdaten). Kein Produktivsystem, keine Echtzeit, keine Kausalanalyse.

## Server und Verzeichnisse

- Server: Ubuntu-VPS `superluki121.de`, 8 Kerne, ca. 15,6 GiB RAM. Jeder arbeitet mit eigenem Account über VS Code Remote-SSH.
- Repo: `~/nycproj` je Person, Branch heißt **`master`** (nicht `main`). Deploy-Checkout für Dienste: `/srv/nycproj/app`.
- Daten: `/srv/nycproj/data/{raw,interim,processed}`, Pfad über Umgebungsvariable `NYCPROJ_DATA` (siehe `src/nycproj/config.py`). `data/` ist nie im Repo.
- API-Keys: `/srv/nycproj/.env` (640, `nycbot:nycproj`). Niemals Keys ins Repo, in Logs oder in Ausgaben schreiben.
- Wiederkehrende Abrufe laufen als Systemnutzer `nycbot` per systemd-Timer (aktuell nur Ticketmaster, täglich 04:00).

## Technische Regeln

- Python-Umgebung mit **uv** (`pyproject.toml`, `uv.lock`). Pakete mit `uv add`, nicht mit pip ins System.
- **Code auf Englisch:** Variablen, Funktionen, Klassen, Konstanten, Kommentare, Docstrings, CLI-Optionen, Log- und print-Ausgaben sowie Spaltennamen und feste Werte in von uns erzeugten Dateien. Deutsch bleiben `docs/*.md`; Markdown-Zellen in Notebooks dürfen Deutsch sein.
- Datenformat **CSV + pandas**, auch für Joins. **Kein Parquet als Arbeitsformat, kein DuckDB.** (Falls etwas im README noch anders steht: veraltet.)
- Rohdaten in `raw/` werden **nie verändert**. Ergebnisse gehen nach `interim/` bzw. `processed/`.
- Große Dateien (U-Bahn ca. 120 Mio. Zeilen, ca. 18 GB) passen nicht in den RAM: **chunkweise lesen** (`chunksize`, `usecols`, `dtype`), sofort filtern und aggregieren.
- Datumsformate immer **explizit** parsen (MTA-Bulk-CSV `MM/DD/YYYY`, API ISO 8601, setlist.fm `dd-MM-yyyy`). Alle Zeiten nach `America/New_York`.
- Jeden Abruf gegen eine **unabhängige Sollgröße** prüfen (Socrata: `$select=count(*)`). HTTP 200 oder plausible Dateigröße beweisen nichts. `$limit` schneidet stillschweigend ab.
- Temporärdateien im Zielverzeichnis anlegen (wegen Default-ACLs), unvollständige Altdateien vor einem Neulauf löschen.
- Lange Läufe in **tmux** starten.
- Notebooks laufen über `nbstripout` (keine Outputs im Repo). Wiederverwendbares gehört in `src/nycproj/`.
- Alle gelernten Transformationen (Skalierung, Mittelwerte, Baselines) **nur auf Trainingsdaten** fitten. Keine Event-Infos verwenden, die zum Vorhersagezeitpunkt nicht bekannt wären (z. B. tatsächliche Zuschauerzahl).

## Arbeitsweise mit Claude

- Konzepte zuerst **ohne Code** und in einfacher Sprache erklären, damit das Team Entscheidungen selbst verteidigen kann. Code erst, wenn danach gefragt wird.
- In allen Texten **keine langen Gedankenstriche** (Em-Dashes) verwenden.
- Beispielzahlen in Erklärungen klar als illustrativ kennzeichnen.
- Vor Befehlen mit `sudo`, Löschungen oder Änderungen an systemd/SSH kurz bestätigen lassen.
- **Neue Entscheidungen sofort ins Log eintragen**: neuer Eintrag oben in `docs/entscheidungen.md` (Datum, Entscheidung, Begründung, was wegfällt). Ändert sich der Arbeitsstand, `docs/stand.md` anpassen. Danach committen mit einer Nachricht wie `docs: Entscheidung <Kurztitel>`.
- Ältere Einträge im Log nicht löschen. Wird eine Entscheidung ersetzt, beim alten Eintrag "ersetzt durch <Datum>" ergänzen.
