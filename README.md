# nycproj

Major events and subway demand in New York City: how crowds after concerts, games and other
events spread across subway stations, and how well this can be predicted.

## About the project

Concerts and major sports events cause short, sharp peaks in subway demand. This project
investigates at which stations and at what times demand rises around such events, and how well
hourly demand per station can be predicted from time of day, day of week and scheduled events.

The analysis works at station level (hourly entries per station complex). Events are mapped to the
affected stations via a radius around each venue. The project measures ridership (people who
actually entered), not available capacity.

Research questions:

- **RQ1:** At what times and at which stations is demand high on average?
- **RQ2:** How much additional demand does an event cause, and how can this be measured?
- **RQ3:** Which model comes closest to the observed values?

### Scope

- **Mode:** subway only
- **Period:** January 2024 to December 2025 (2020 to 2022 excluded due to the pandemic). Data is
  frozen at a fixed cut-off for reproducibility.
- **Events:** concerts, sports, festivals, other shows and large trade fairs at 15 venues: Yankee Stadium, Citi Field,
  Madison Square Garden, Barclays Center, USTA Billie Jean King National Tennis Center (Arthur Ashe
  and Louis Armstrong Stadium, US Open), Forest Hills Stadium, Columbia Lawrence A. Wien Stadium,
  Governors Ball, Global Citizen Festival, Radio City Music Hall, Kings Theatre, Maimonides Park,
  Coney Island Amphitheater and Javits Center
- **Venue table:** `config/venues_nyc.csv` lists all 15 venues with capacity and coordinates; all are
  in scope (`in_scope = yes`), there is no minimum capacity
- **Stations:** 25 station complexes in `config/venue_stations.csv` (22 near venues, 3 control
  stations), see `docs/stationen_mapping.md`
- **Excluded:** street fairs and small events, construction work, weather events

### Approach

1. Data preparation and feature engineering: cyclic hour encoding, weekday, weekend, holidays and
   event features (number and size of events near the station, hours until start / since end)
2. Models: naive baselines (station x weekday x hour average, persistence, same hour last week),
   linear regression as an interpretable reference, k-nearest neighbors, random forest and a
   multi-layer perceptron, each with and without event features. In addition, K-Means and DBSCAN
   for station profiles
3. Evaluation: time-based cross-validation (forward chaining), MAE and RMSE in passengers per hour,
   final prediction for a period not seen during training

### Data sources

| Source | Content | Status |
|---|---|---|
| data.ny.gov (Socrata) | MTA Subway Hourly Ridership (`wujg-7c2s`, `5wq4-mkjj`) | downloaded |
| Ticketmaster Discovery API | Daily snapshots of current and upcoming events | working (daily since 2026-09-14) |
| Setlist.fm API | Historical concerts | script ready, backfill pending |
| MLB Stats API | Baseball games (Yankees, Mets, Brooklyn Cyclones) | downloaded (473 games) |
| sportsdataverse-data (GitHub) | Basketball, hockey, college basketball and football | downloaded (410 games) |
| Manual table | Everything else (US Open, festivals, soccer, UFC, boxing, trade fairs) | planned |
| OpenStreetMap / Wikidata | Venue coordinates | done (`config/venues_nyc.csv`) |

### Status

Early stage: subway raw data downloaded, one working event source (Ticketmaster), venue table
(`config/venues_nyc.csv`) with capacities and coordinates in place, subway station complexes mapped
to venues (`config/venue_stations.csv`, 500 m radius plus manual assignments). Next: script that
filters the raw subway data to these stations and aggregates it per station and hour. No tests yet.

## Setup

### First-time setup (team members on the server)

1. **Connect via VS Code:** install the *Remote - SSH* extension locally, then
   `F1` → *Remote-SSH: Connect to Host* → `nycproj`.
2. **Check group membership:** run `groups` in the terminal. `nycproj` must be listed;
   if it is not, log out and back in (in VS Code: *Remote-SSH: Kill VS Code Server on Host*).
3. **Install uv** (once per user, ends up in `~/.local/bin`):
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```
   Open a new terminal afterwards so `uv` is on the `PATH`.
4. **Clone the repository** (default branch is `master`):
   ```bash
   git clone <repo-url> ~/nycproj
   cd ~/nycproj
   ```
5. **Create the environment:**
   ```bash
   uv sync
   ```
   This installs Python and all packages exactly as pinned in `uv.lock`.
6. **Enable notebook output stripping** (local git setting, not shared via the repo):
   ```bash
   uv run nbstripout --install
   ```
7. **VS Code extensions:** install *Python* and *Jupyter* **on the server**
   ("Install in SSH: nycproj"). In a notebook, choose *Select Kernel* → `.venv` in `~/nycproj`.
8. **Check that everything works:**
   ```bash
   uv run python -c "from nycproj.config import RAW; print(RAW)"
   ```
   Expected output: `/srv/nycproj/data/raw`

On the server, the data (`/srv/nycproj/data`) and API keys (`/srv/nycproj/.env`) already exist.
Do **not** create your own `.env` there.

### After pulling changes

```bash
git pull
uv sync    # needed whenever pyproject.toml or uv.lock changed
```

### Adding a package

```bash
uv add <package>          # runtime dependency
uv add --dev <package>    # dev tools (linters, notebook kernel, ...)
```

Commit `pyproject.toml` and `uv.lock` together.

### Local setup (outside the server, optional)

```bash
uv sync
cp .env.example .env   # fill in API keys, then move it to DATA_DIR.parent/.env
export NYCPROJ_DATA=/path/to/your/data
```

Configuration (`src/nycproj/config.py`):

- `NYCPROJ_DATA`: data directory root (default `/srv/nycproj/data`), containing `raw/`, `interim/` and `processed/`
- `.env` is loaded from the parent directory of `NYCPROJ_DATA`, not from the repo root
- Required keys: `SETLISTFM_API_KEY`, `SOCRATA_APP_TOKEN` (app token for data.ny.gov), `TICKETMASTER_API_KEY`

Data and API keys are never committed to the repository.

## Usage

```bash
uv run python src/nycproj/sources/ticketmaster_snapshot.py
```

Fetches a daily snapshot of events within a 20-mile radius of Greenpoint (covers all five
boroughs) and writes the pages as gzipped JSON (`.json.gz`) to `raw/ticketmaster/date=YYYY-MM-DD/`. Filtering by venue
happens downstream via `config/venues_nyc.csv`, not at fetch time.

```bash
uv run python -m nycproj.sources.sports_events
```

Fetches all games at our venues from January 2024 to December 2025 (MLB Stats API and
sportsdataverse-data, no key needed). Raw data goes to `raw/mlb/` and `raw/sportsdataverse/`, the
event tables to `interim/events/mlb.csv` and `interim/events/sportsdataverse.csv`. An aborted run can simply be restarted.

```bash
uv run python -m nycproj.sources.setlistfm_concerts --find-venues   # once, then check the column "use"
uv run python -m nycproj.sources.setlistfm_concerts
```

Fetches concerts from setlist.fm to `interim/events/setlistfm.csv`, one row per venue and evening.
setlist.fm has no times: start and end are assumptions, see the docstring of the script.

## Development

```bash
uv run ruff check .
```

Notebooks live in `notebooks/` and are run in VS Code (Jupyter extension, kernel `.venv`).
They are stripped of output via `nbstripout`; reusable code goes into `src/nycproj/`.

## Team

Lukian, Jonas, Lennox, Eric