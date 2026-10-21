# nycproj

Analysis of public transport and ride demand in New York City around large events.

## About the project

Concerts and major sports events cause short, sharp peaks in transit demand. This project
investigates when and why transport in NYC gets crowded around such events, with the goal of
predicting these peaks. Where possible, the analysis works at station level, so it becomes visible
which stations near a venue are affected by an event.

The analysis covers four transport modes:

- Subway
- Bus
- Taxi
- Ride-hailing

Events are limited to concerts and sports events (baseball, basketball and others) at the city's
major arenas and stadiums. Smaller events such as street fairs are deliberately excluded.

The analysis window starts in 2024 for all modes. MTA data is frozen as a fixed snapshot
(cut-off October 2026); only the Ticketmaster snapshots keep running.

This is a group project and forms the basis of a thesis.

### Data sources

| Source | Content | Status |
|---|---|---|
| Ticketmaster Discovery API | Daily snapshots of current and upcoming events | working |
| Setlist.fm API | Historical concerts | planned |
| Retrosheet | Historical baseball games | planned |
| data.ny.gov (Socrata) | MTA ridership data (daily and hourly) | planned |

### Status

Early stage: one working source script (Ticketmaster), no tests yet, venue filter config
(`config/venues_nyc.csv`) still empty.

## Setup

```bash
uv sync
cp .env.example .env   # fill in API keys, then move it to DATA_DIR.parent/.env
```

Configuration (`src/nycproj/config.py`):

- `NYCPROJ_DATA`: data directory root (default `/srv/nycproj/data`), containing `raw/`, `interim/` and `processed/`
- `.env` is loaded from the parent directory of `NYCPROJ_DATA`, not from the repo root
- Required keys: `SETLISTFM_API_KEY`, `SOCRATA_APP_TOKEN`, `TICKETMASTER_API_KEY`

Data and API keys are never committed to the repository.

## Usage

```bash
uv run python src/nycproj/sources/ticketmaster_snapshot.py
```

Fetches a daily snapshot of events within a 20-mile radius of Greenpoint (covers all five boroughs
plus MetLife Stadium and part of Long Island) and writes the JSON pages to
`raw/ticketmaster/date=YYYY-MM-DD/`. Filtering by borough and venue happens downstream via
`config/venues_nyc.csv`, not at fetch time.

## Development

```bash
uv run ruff check .
uv run jupyter lab
```

## Team

Lukian, Jonas, Lennox, Eric
