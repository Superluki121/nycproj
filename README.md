# nycproj

Major events and subway demand in New York City: how crowds after concerts, games and other
events spread across subway stations, and how well this can be predicted.

## About the project

Concerts and major sports events cause short, sharp peaks in subway demand. This project
investigates at which stations and at what times demand rises around such events, and how well
hourly demand per station can be predicted from time of day, day of week and scheduled events.

The analysis works at station level (hourly entries per station). Events are mapped to the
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
- **Events:** concerts, sports and large festivals at venues with subway access, e.g. Madison Square
  Garden, Barclays Center, Yankee Stadium, Citi Field, USTA Billie Jean King National Tennis Center
  (US Open), Forest Hills Stadium, Maimonides Park, Radio City Music Hall, Coney Island Amphitheater,
  Kings Theatre, Avant Gardner, Governors Ball and Global Citizen Festival
- **Excluded:** street fairs and small events, construction work, weather events

### Approach

1. Data preparation and feature engineering: cyclic hour encoding, weekday, weekend, holidays and
   event features (number and size of events near the station, hours until start / since end)
2. Models: naive baselines (station x weekday x hour average, persistence, same hour last week),
   k-nearest neighbors and a multi-layer perceptron, each with and without event features
3. Evaluation: time-based cross-validation (forward chaining), MAE and RMSE, final prediction for
   a period not seen during training

### Data sources

| Source | Content | Status |
|---|---|---|
| data.ny.gov (Socrata) | MTA Subway Hourly Ridership (`wujg-7c2s`, `5wq4-mkjj`) | downloaded |
| Ticketmaster Discovery API | Daily snapshots of current and upcoming events | working (daily since 2026-09-14) |
| Setlist.fm API | Historical concerts | access validated, backfill planned |
| MLB Stats API | Baseball games | planned |
| ESPN API | Basketball, hockey, soccer and college sports | planned |
| Manual table | Events without an API (US Open, festivals) | planned |

### Status

Early stage: subway raw data downloaded, one working event source (Ticketmaster), no tests yet,
venue table (`config/venues_nyc.csv`) still empty.

## Setup

```bash
uv sync
cp .env.example .env   # fill in API keys, then move it to DATA_DIR.parent/.env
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
boroughs) and writes the JSON pages to `raw/ticketmaster/date=YYYY-MM-DD/`. Filtering by venue
happens downstream via `config/venues_nyc.csv`, not at fetch time.

## Development

```bash
uv run ruff check .
uv run jupyter lab
```

Notebooks are stripped of output via `nbstripout`; reusable code goes into `src/nycproj/`.

## Team

Lukian, Jonas, Lennox, Eric
