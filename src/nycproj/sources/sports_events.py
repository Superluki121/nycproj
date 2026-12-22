"""Backfill of sports events at our venues. No API key needed.

Sources:
    MLB Stats API              baseball (Yankees, Mets, Brooklyn Cyclones)
    sportsdataverse-data       published season schedules on GitHub (data from ESPN and
                               the NHL): NBA, WNBA, NHL, college basketball and football

The ESPN API itself is not used: it answers our server with 403 Forbidden.

Step 1 (fetch): raw data, unchanged
    raw/mlb/<league>/YYYY-MM.json.gz         one file per month
    raw/sportsdataverse/<file>_<season>.csv  one file per league and season
    Existing files are skipped, so an aborted run can simply be restarted.

Step 2 (build): one CSV per source with identical columns
    interim/events/mlb.csv
    interim/events/sportsdataverse.csv

Games are selected by venue, not by team, so neutral-site games at our venues
(e.g. Big East Tournament at MSG) are included and away games are not.
Timestamps are New York local time without a time zone, like the MTA data.

Not covered, has to go into the manual table: soccer (NYCFC, friendlies), UFC,
boxing, WWE, Columbia football, NBA and NHL preseason.

Usage (inside the repo):
    uv run python -m nycproj.sources.sports_events
    uv run python -m nycproj.sources.sports_events --start 2024-10-20 --end 2024-10-31
    uv run python -m nycproj.sources.sports_events --build-only    # no requests, CSVs only

The CSVs always cover exactly --start to --end. A test run with a short period
is therefore overwritten by the next full run.
"""
import argparse
import gzip
import json
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

from nycproj.config import INTERIM, RAW

REPO = Path(__file__).resolve().parents[3]
VENUES_CSV = REPO / "config" / "venues_nyc.csv"
TARGET_DIR = INTERIM / "events"

DEFAULT_START = "2024-01-01"
DEFAULT_END = "2025-12-31"
NEW_YORK = "America/New_York"
PAUSE = 0.3          # seconds between requests
ATTEMPTS = 5

COLUMNS = ["event_id", "event_name", "venue_id", "start_ts", "end_ts", "end_estimated",
           "category", "capacity", "attendance", "source"]

# Part of the venue name in the sources (lower case) -> venue_id in config/venues_nyc.csv
VENUE_NAMES = {
    "yankee stadium": "yankee_stadium",
    "citi field": "citi_field",
    "madison square garden": "msg",
    "barclays center": "barclays",
    "maimonides park": "maimonides_park",
}

MLB_API = "https://statsapi.mlb.com/api/v1/schedule"
MLB_LEAGUES = {"mlb": 1, "high_a": 13}     # sportId; High-A: Brooklyn Cyclones
MLB_NOT_PLAYED = {"D", "C"}                # codedGameState: postponed, cancelled
MLB_DEFAULT_MINUTES = 160                  # only if the API has no game duration

SCHEDULES_URL = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"

# Column names differ between the files: our name -> name in the file
ESPN_COLUMNS = {"id": "id", "start": "date", "home": "home_display_name", "away": "away_display_name",
                "venue": "venue_full_name", "status": "status_type_name", "attendance": "attendance",
                "time_valid": "time_valid"}
CFB_COLUMNS = {"id": "game_id", "start": "game_date", "home": "home_team", "away": "away_team",
               "venue": "venue", "status": "status", "attendance": "attendance"}
NHL_COLUMNS = {"id": "game_id", "start": "game_time", "home": "home_team_name", "away": "away_team_name",
               "venue": "venue", "status": "game_state"}
PLAYED = {"STATUS_FINAL", "OFF", "FINAL"}    # OFF: NHL term for an official final result

# minutes: ASSUMED typical duration from start to final whistle, the files have no end time.
# season_end_month: a season is named after its last year ("2025" = 2024/25), except for
# leagues that play within one calendar year (None).
LEAGUES = {
    "nba": {"release": "espn_nba_schedules", "file": "nba_schedule", "columns": ESPN_COLUMNS,
            "category": "basketball", "minutes": 140, "season_end_month": 6},
    "wnba": {"release": "espn_wnba_schedules", "file": "wnba_schedule", "columns": ESPN_COLUMNS,
             "category": "basketball", "minutes": 130, "season_end_month": None},
    "ncaam": {"release": "espn_mens_college_basketball_schedules", "file": "mbb_schedule",
              "columns": ESPN_COLUMNS, "category": "basketball", "minutes": 125, "season_end_month": 4},
    "ncaaw": {"release": "espn_womens_college_basketball_schedules", "file": "wbb_schedule",
              "columns": ESPN_COLUMNS, "category": "basketball", "minutes": 120, "season_end_month": 4},
    "nhl": {"release": "nhl_schedules", "file": "nhl_schedule", "columns": NHL_COLUMNS,
            "category": "hockey", "minutes": 155, "season_end_month": 6},
    # FBS only, bowl games in January belong to the previous season
    "cfb": {"release": "espn_cfb_schedules", "file": "cfb_schedule", "columns": CFB_COLUMNS,
            "category": "football", "minutes": 205, "season_end_month": None},
}


def log(text):
    print(text, file=sys.stderr, flush=True)


# --- fetch -----------------------------------------------------------------

def download(url, params):
    """GET with backoff on 429, server errors and connection problems. Returns bytes."""
    for attempt in range(ATTEMPTS):
        last = attempt == ATTEMPTS - 1
        try:
            r = requests.get(url, params=params, timeout=120)
        except (requests.ConnectionError, requests.Timeout, requests.exceptions.ChunkedEncodingError):
            if last:
                raise
            time.sleep(2 ** attempt)
            continue
        if (r.status_code == 429 or r.status_code >= 500) and not last:
            time.sleep(2 ** attempt)
            continue
        r.raise_for_status()
        return r.content


def save_raw(content, path):
    """Write .tmp in the target directory first, then rename (default ACL, no partial state)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    if path.suffix == ".gz":
        content = gzip.compress(content)
    tmp.write_bytes(content)
    tmp.rename(path)


def load_raw(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def mlb_jobs(start, end):
    """One request per league and full calendar month: (path, url, params)."""
    for league, sport_id in MLB_LEAGUES.items():
        for month in pd.period_range(start, end, freq="M"):
            params = {"sportId": sport_id, "hydrate": "gameInfo,venue",
                      "startDate": f"{month.start_time:%Y-%m-%d}",
                      "endDate": f"{month.end_time:%Y-%m-%d}"}
            yield RAW / "mlb" / league / f"{month}.json.gz", MLB_API, params


def schedule_jobs(start, end):
    """One file per league and season: (path, url, params)."""
    for cfg in LEAGUES.values():
        first, last = start.year, end.year
        if cfg["season_end_month"] is not None:
            first += start.month > cfg["season_end_month"]
            last += end.month > cfg["season_end_month"]
        for season in range(first, last + 1):
            name = f"{cfg['file']}_{season}.csv"
            yield RAW / "sportsdataverse" / name, f"{SCHEDULES_URL}/{cfg['release']}/{name}", None


def fetch(jobs, label):
    """Fetch all missing raw files. Returns the number of failed requests."""
    jobs = list(jobs)
    missing = [job for job in jobs if not job[0].exists()]
    log(f"{label}: {len(jobs)} raw files needed, {len(missing)} to fetch")
    failed = 0
    for i, (path, url, params) in enumerate(missing, start=1):
        try:
            save_raw(download(url, params), path)
        except requests.RequestException as e:
            failed += 1
            log(f"  FAILED {path.parent.name}/{path.name}: {e}")
        if i % 10 == 0:
            log(f"  {i}/{len(missing)}")
        time.sleep(PAUSE)
    return failed


def available(jobs, label):
    """Return the existing raw files, report missing ones."""
    paths = [path for path, _, _ in jobs]
    missing = [path.name for path in paths if not path.exists()]
    if missing:
        log(f"WARNING {label}: {len(missing)} raw files missing, the CSV is INCOMPLETE: "
            f"{', '.join(missing)}")
    return [path for path in paths if path.exists()]


# --- build -----------------------------------------------------------------

def to_new_york(utc):
    """UTC string of the API -> New York local time without a time zone."""
    return pd.Timestamp(utc).tz_convert(NEW_YORK).tz_localize(None)


def minutes(n):
    return pd.Timedelta(minutes=n)


def find_venue(name):
    name = (name or "").lower()
    for part, venue_id in VENUE_NAMES.items():
        if part in name:
            return venue_id
    return None


def mlb_times(game):
    """Start, end and end_estimated of one baseball game.

    - The scheduled start is unusable for makeup games and second games of a
      doubleheader; there the actual first pitch is used.
    - gameDurationMinutes excludes rain delays. A delay before the first pitch
      is already contained in firstPitch, a later one has to be added.
    """
    scheduled = to_new_york(game["gameDate"])
    info = game.get("gameInfo", {})
    if not info.get("firstPitch"):
        return scheduled, scheduled + minutes(MLB_DEFAULT_MINUTES), True

    first_pitch = to_new_york(info["firstPitch"])
    delay = info.get("delayDurationMinutes") or 0
    late = (first_pitch - scheduled).total_seconds() / 60
    delay_before_start = delay > 0 and late >= delay / 2

    unexplained = late - (delay if delay_before_start else 0)
    tbd = game["status"].get("startTimeTBD", False)
    start = first_pitch if tbd or abs(unexplained) > 30 else scheduled

    duration = info.get("gameDurationMinutes")
    end = first_pitch + minutes(duration or MLB_DEFAULT_MINUTES)
    if not delay_before_start:
        end += minutes(delay)
    return start, end, not duration


def build_mlb(jobs):
    rows = []
    for path in available(jobs, "mlb"):
        league = path.parent.name
        for day in load_raw(path).get("dates", []):
            for game in day["games"]:
                venue_id = find_venue(game["venue"].get("name"))
                status = game["status"]
                # A postponed game is listed twice with the same gamePk, on the old
                # date as "Postponed" (abstractGameState is still "Final"!)
                if (venue_id is None or status["codedGameState"] in MLB_NOT_PLAYED
                        or status["abstractGameState"] != "Final"):
                    continue
                start, end, estimated = mlb_times(game)
                teams = game["teams"]
                rows.append({
                    "event_id": f"{league}_{game['gamePk']}",
                    "event_name": f"{teams['away']['team']['name']} at {teams['home']['team']['name']}",
                    "venue_id": venue_id,
                    "start_ts": start,
                    "end_ts": end,
                    "end_estimated": estimated,
                    "category": "baseball",
                    "attendance": game.get("gameInfo", {}).get("attendance"),
                    "source": "mlb",
                })
    return rows


def build_schedules(jobs):
    rows = []
    leagues = {cfg["file"]: league for league, cfg in LEAGUES.items()}
    for path in available(jobs, "sportsdataverse"):
        league = leagues[path.stem.rsplit("_", 1)[0]]
        cfg = LEAGUES[league]
        names = {theirs: ours for ours, theirs in cfg["columns"].items()}
        df = pd.read_csv(path, usecols=list(names), dtype="string").rename(columns=names)
        df["venue_id"] = df["venue"].map(find_venue, na_action="ignore")
        for game in df[df["venue_id"].notna()].to_dict("records"):
            name = f"{game['away']} at {game['home']}"
            if game["status"] not in PLAYED:
                log(f"  skipped, status {game['status']}: {game['start']} {name}")
                continue
            if str(game.get("time_valid", "true")).lower() != "true":
                log(f"  WARNING start time not confirmed: {game['start']} {name}")
            start = to_new_york(game["start"])
            rows.append({
                "event_id": f"{league}_{game['id']}",
                "event_name": name,
                "venue_id": game["venue_id"],
                "start_ts": start,
                "end_ts": start + minutes(cfg["minutes"]),
                "end_estimated": True,
                "category": cfg["category"],
                "attendance": game.get("attendance"),
                "source": "sportsdataverse",
            })
    return rows


def finalize(rows, start, end):
    """Add capacity, remove duplicates, restrict to the period, fix column order."""
    if not rows:
        return pd.DataFrame(columns=COLUMNS)
    df = pd.DataFrame(rows).drop_duplicates("event_id", keep="last")
    df = df[(df["start_ts"] >= start) & (df["start_ts"] < end + pd.Timedelta(days=1))]
    capacity = pd.read_csv(VENUES_CSV).set_index("venue_id")["capacity"].astype("Int64")
    df["capacity"] = df["venue_id"].map(capacity).astype("Int64")
    # 0 means "not reported", e.g. game 1 of a doubleheader on one ticket
    df["attendance"] = pd.to_numeric(df["attendance"]).replace(0, pd.NA).astype("Int64")
    return df[COLUMNS].sort_values(["start_ts", "event_id"]).reset_index(drop=True)


def save_events(df, name):
    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    target = TARGET_DIR / f"{name}.csv"
    tmp = TARGET_DIR / f"{name}.csv.tmp"
    df.to_csv(tmp, index=False, date_format="%Y-%m-%d %H:%M")
    tmp.rename(target)
    log(f"\n{len(df)} events -> {target}")
    if not df.empty:
        league = df["event_id"].str.rsplit("_", n=1).str[0].rename("league")
        year = df["start_ts"].dt.year.rename("year")
        log(df.groupby(["venue_id", league, year]).size().unstack(fill_value=0).to_string())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", type=date.fromisoformat, default=DEFAULT_START, help="first day, YYYY-MM-DD")
    ap.add_argument("--end", type=date.fromisoformat, default=DEFAULT_END, help="last day, YYYY-MM-DD")
    ap.add_argument("--build-only", action="store_true", help="only rebuild the CSVs from existing raw files")
    args = ap.parse_args()
    start, end = pd.Timestamp(args.start), pd.Timestamp(args.end)
    if end < start:
        ap.error("--end is before --start")

    failed = 0
    for name, make_jobs, build in (("mlb", mlb_jobs, build_mlb),
                                   ("sportsdataverse", schedule_jobs, build_schedules)):
        jobs = list(make_jobs(start, end))
        if not args.build_only:
            failed += fetch(jobs, name)
        save_events(finalize(build(jobs), start, end), name)

    if failed:
        sys.exit(f"\n{failed} requests failed. Run the script again, finished files are skipped.")


if __name__ == "__main__":
    main()
