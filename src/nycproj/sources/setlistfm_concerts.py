"""Backfill of concerts at our venues from the setlist.fm API.

Needs SETLISTFM_API_KEY. The limit is 1440 requests per day and key, a full run
needs roughly 100 to 200.

Step 1 (--find-venues): search the setlist.fm IDs of our venues and write the
    candidates to config/setlistfm_venues.csv. One venue can have several IDs
    (renamed venues). CHECK THE COLUMN "use" BY HAND before step 2.

Step 2 (default): fetch and build
    raw/setlistfm/setlists/<setlistfm_id>/<year>_p001.json.gz   raw answers, unchanged
    interim/events/setlistfm.csv                                one row per venue and evening
    interim/events/_concert_start_times.csv                     learned start times, for checking

setlist.fm only has the date, no times. Therefore ALL times are assumptions:
    start  typical start at this venue (weekday or weekend) from our Ticketmaster
           snapshots, otherwise the default from VENUES
    end    start plus a fixed duration per venue (VENUES)

Usage (inside the repo):
    uv run python -m nycproj.sources.setlistfm_concerts --find-venues
    uv run python -m nycproj.sources.setlistfm_concerts
    uv run python -m nycproj.sources.setlistfm_concerts --build-only    # no requests
"""
import argparse
import json
import re
import sys
import time
from datetime import date

import pandas as pd
import requests

from nycproj.config import RAW, SETLISTFM_API_KEY
from nycproj.sources.sports_events import (
    DEFAULT_END,
    DEFAULT_START,
    REPO,
    TARGET_DIR,
    finalize,
    load_raw,
    log,
    minutes,
    save_events,
    save_raw,
)

API = "https://api.setlist.fm/rest/1.0"
IDS_CSV = REPO / "config" / "setlistfm_venues.csv"
RAW_DIR = RAW / "setlistfm" / "setlists"
TIMES_CSV = TARGET_DIR / "_concert_start_times.csv"
PAUSE = 0.6              # at most 2 requests per second are allowed
ATTEMPTS = 5

# search:  names to search for on setlist.fm (current and former names)
# match:   regular expression for the exact venue name, preselects use = yes
# start:   ASSUMED start if Ticketmaster has too few concerts at this venue
# minutes: ASSUMED time from the ticketed start to the end, including support acts
# Not included: Governors Ball, Global Citizen (manual table), Columbia, Javits (no concerts)
VENUES = {
    "msg": {"search": ["Madison Square Garden"], "match": r"madison square garden",
            "start": "20:00", "minutes": 180},
    "barclays": {"search": ["Barclays Center"], "match": r"barclays center",
                 "start": "20:00", "minutes": 180},
    "yankee_stadium": {"search": ["Yankee Stadium"], "match": r"yankee stadium",
                       "start": "19:00", "minutes": 240},
    "citi_field": {"search": ["Citi Field"], "match": r"citi field",
                   "start": "19:00", "minutes": 240},
    "arthur_ashe": {"search": ["Arthur Ashe Stadium"], "match": r"arthur ashe stadium",
                    "start": "19:30", "minutes": 180},
    "louis_armstrong": {"search": ["Louis Armstrong Stadium"], "match": r"louis armstrong stadium",
                        "start": "19:30", "minutes": 180},
    "forest_hills": {"search": ["Forest Hills Stadium", "Forest Hills Tennis Stadium"],
                     "match": r"forest hills (tennis )?stadium", "start": "19:00", "minutes": 180},
    "radio_city": {"search": ["Radio City Music Hall"], "match": r"radio city music hall",
                   "start": "20:00", "minutes": 150},
    "kings_theatre": {"search": ["Kings Theatre"], "match": r"kings theat(re|er)",
                      "start": "20:00", "minutes": 150},
    "coney_island_amph": {"search": ["Coney Island", "Ford Amphitheater"],
                          "match": r".*(coney island.*amphitheat(er|re)|amphitheat(er|re).*coney island).*",
                          "start": "19:30", "minutes": 180},
    "maimonides_park": {"search": ["Maimonides Park", "MCU Park"], "match": r"(maimonides|mcu) park",
                        "start": "19:00", "minutes": 180},
}
NYC_CITIES = {"new york", "new york city", "manhattan", "brooklyn", "queens", "bronx", "the bronx",
              "flushing", "forest hills", "corona", "coney island"}

SNAPSHOT_STEP = 14       # read every 14th Ticketmaster snapshot, each one looks 400 days ahead
MIN_CONCERTS = 5         # needed for a learned start time


# --- fetch -----------------------------------------------------------------

def api_get(path, params):
    """GET with backoff. Returns the raw bytes, None if there is no result (404)."""
    headers = {"x-api-key": SETLISTFM_API_KEY, "Accept": "application/json"}
    for attempt in range(ATTEMPTS):
        last = attempt == ATTEMPTS - 1
        time.sleep(PAUSE)
        try:
            r = requests.get(f"{API}/{path}", params=params, headers=headers, timeout=60)
        except (requests.ConnectionError, requests.Timeout):
            if last:
                raise
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 404:
            return None
        if (r.status_code == 429 or r.status_code >= 500) and not last:
            time.sleep(2 ** (attempt + 1))
            continue
        if r.status_code == 429:
            sys.exit("setlist.fm still answers 429: daily limit reached? Run the script again "
                     "tomorrow, finished files are skipped.")
        if r.status_code in (401, 403):
            sys.exit(f"setlist.fm answers {r.status_code}: check SETLISTFM_API_KEY.")
        r.raise_for_status()
        return r.content


def find_venues():
    """Write all candidates in New York City to config/setlistfm_venues.csv."""
    if IDS_CSV.exists():
        sys.exit(f"{IDS_CSV} already exists. Delete it first if you want to search again.")
    rows = []
    for venue_id, cfg in VENUES.items():
        for name in cfg["search"]:
            page, pages = 1, 1
            while page <= pages:
                content = api_get("search/venues", {"name": name, "stateCode": "NY", "p": page})
                if content is None:
                    break
                data = json.loads(content)
                pages = page_count(data)
                for venue in data.get("venue", []):
                    city = venue.get("city", {}).get("name", "")
                    if city.lower() not in NYC_CITIES:
                        continue
                    exact = re.fullmatch(cfg["match"], venue["name"].strip(), flags=re.IGNORECASE)
                    rows.append({"venue_id": venue_id, "setlistfm_id": venue["id"],
                                 "setlistfm_name": venue["name"], "city": city,
                                 "use": "yes" if exact else "no", "url": venue.get("url", "")})
                page += 1

    df = pd.DataFrame(rows, columns=["venue_id", "setlistfm_id", "setlistfm_name", "city", "use", "url"])
    df = (df.drop_duplicates(["venue_id", "setlistfm_id"])
            .sort_values(["venue_id", "use", "setlistfm_name"], ascending=[True, False, True]))
    df.to_csv(IDS_CSV, index=False)
    log(f"{df.drop(columns='url').to_string(index=False)}\n\n{len(df)} candidates -> {IDS_CSV}")
    for venue_id in VENUES:
        if not ((df["venue_id"] == venue_id) & (df["use"] == "yes")).any():
            log(f"WARNING {venue_id}: no exact match, please choose by hand")
    log('Now check the column "use" (yes/no), then run the script without --find-venues.')


def load_ids():
    """{setlistfm_id: venue_id} for all rows with use = yes."""
    if not IDS_CSV.exists():
        sys.exit(f"{IDS_CSV} is missing. Run the script with --find-venues first.")
    df = pd.read_csv(IDS_CSV, dtype="string")
    df = df[df["use"].str.strip().str.lower() == "yes"]
    if df["setlistfm_id"].duplicated().any():
        sys.exit(f"The same setlistfm_id is used twice in {IDS_CSV}")
    unknown = set(df["venue_id"]) - set(VENUES)
    if unknown:
        sys.exit(f"Unknown venue_id in {IDS_CSV}: {sorted(unknown)}")
    return dict(zip(df["setlistfm_id"], df["venue_id"], strict=True))


def page_path(setlistfm_id, year, page):
    return RAW_DIR / setlistfm_id / f"{year}_p{page:03d}.json.gz"


def page_count(data):
    return -(-int(data["total"]) // int(data["itemsPerPage"]))


def fetch(ids, years):
    """Fetch all missing pages per venue and year."""
    requests_made = 0
    for setlistfm_id, venue_id in ids.items():
        for year in years:
            page, pages = 1, 1
            while page <= pages:
                path = page_path(setlistfm_id, year, page)
                if not path.exists():
                    content = api_get("search/setlists", {"venueId": setlistfm_id, "year": year, "p": page})
                    requests_made += 1
                    if content is None:      # no setlists in this year
                        content = b'{"setlist": [], "total": 0, "page": 1, "itemsPerPage": 20}'
                    save_raw(content, path)
                data = load_raw(path)
                if page == 1:
                    pages = page_count(data)
                    log(f"  {venue_id:18} {setlistfm_id:9} {year}: {data['total']} setlists")
                page += 1
    log(f"{requests_made} requests")


# --- start times -----------------------------------------------------------

def ticketmaster_concerts():
    """Local start of all concerts at our venues in the Ticketmaster snapshots."""
    folders = sorted((RAW / "ticketmaster").glob("date=*"))
    folders = sorted(set(folders[::SNAPSHOT_STEP] + folders[-1:]))
    log(f"Reading {len(folders)} Ticketmaster snapshots for start times, this takes a few minutes")
    found = {}
    for folder in folders:
        for path in folder.glob("*.json.gz"):
            for event in load_raw(path).get("_embedded", {}).get("events", []):
                segment = (event.get("classifications") or [{}])[0].get("segment", {}).get("name")
                start = event.get("dates", {}).get("start", {})
                if segment != "Music" or not start.get("localDate") or not start.get("localTime"):
                    continue
                name = (event.get("_embedded", {}).get("venues") or [{}])[0].get("name") or ""
                for venue_id, cfg in VENUES.items():
                    if re.fullmatch(cfg["match"], name.strip(), flags=re.IGNORECASE):
                        # VIP packages and parking are separate entries: one row per venue and start
                        key = (venue_id, start["localDate"], start["localTime"][:5])
                        found[key] = True
    return pd.DataFrame(list(found), columns=["venue_id", "date", "time"])


def learn_start_times():
    """Median start per venue, separately for weekdays and weekends (Sat, Sun)."""
    df = ticketmaster_concerts()
    df["weekend"] = pd.to_datetime(df["date"], format="%Y-%m-%d").dt.dayofweek >= 5
    time_of_day = pd.to_datetime(df["time"], format="%H:%M")
    df["minute"] = time_of_day.dt.hour * 60 + time_of_day.dt.minute
    rows = []
    for venue_id, cfg in VENUES.items():
        at_venue = df[df["venue_id"] == venue_id]
        for weekend in (False, True):
            same_days = at_venue[at_venue["weekend"] == weekend]
            basis, used = "same_day_type", same_days
            if len(used) < MIN_CONCERTS:
                basis, used = "all_days", at_venue
            if len(used) < MIN_CONCERTS:
                start, basis = cfg["start"], "assumption"
            else:
                m = int(round(used["minute"].median() / 15) * 15)
                start = f"{m // 60:02d}:{m % 60:02d}"
            rows.append({"venue_id": venue_id, "weekend": weekend, "start": start,
                         "basis": basis, "concerts": len(used)})
    times = pd.DataFrame(rows)
    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    times.to_csv(TIMES_CSV, index=False)
    log(f"{times.to_string(index=False)}\n-> {TIMES_CSV}")
    return times


# --- build -----------------------------------------------------------------

def count_songs(setlist):
    sets = setlist.get("sets", setlist)        # the API nests "set" in "sets", the docs do not
    return sum(len(s.get("song", [])) for s in sets.get("set", []))


def read_setlists(ids, years):
    rows, missing = [], []
    for setlistfm_id, venue_id in ids.items():
        for year in years:
            first = page_path(setlistfm_id, year, 1)
            if not first.exists():
                missing.append(first.name)
                continue
            total, seen = int(load_raw(first)["total"]), 0
            for path in sorted(first.parent.glob(f"{year}_p*.json.gz")):
                for s in load_raw(path).get("setlist", []):
                    seen += 1
                    rows.append({"id": s["id"], "venue_id": venue_id,
                                 "date": pd.to_datetime(s["eventDate"], format="%d-%m-%Y"),
                                 "artist": s["artist"]["name"], "songs": count_songs(s),
                                 "info": s.get("info") or ""})
            if seen != total:
                log(f"WARNING {venue_id} {year}: {seen} of {total} setlists read, delete "
                    f"{first.parent}/{year}_* and run the script again")
    if missing:
        log(f"WARNING: {len(missing)} raw files missing, the CSV is INCOMPLETE")
    return pd.DataFrame(rows, columns=["id", "venue_id", "date", "artist", "songs", "info"]).drop_duplicates("id")


def sports_days():
    """(venue_id, date) of all games, to recognize anthem singers and halftime shows."""
    days = set()
    for name in ("mlb", "sportsdataverse"):
        path = TARGET_DIR / f"{name}.csv"
        if not path.exists():
            log(f"WARNING {path.name} is missing, performances at games are not recognized")
            continue
        df = pd.read_csv(path, parse_dates=["start_ts"])
        days |= set(zip(df["venue_id"], df["start_ts"].dt.normalize(), strict=True))
    return days


def build(setlists, times):
    """One event per venue and evening, support acts are merged into the headliner's event."""
    start_of = {(t.venue_id, t.weekend): t.start for t in times.itertuples()}
    games = sports_days()
    rows = []
    for (venue_id, day), acts in setlists.groupby(["venue_id", "date"]):
        acts = acts.sort_values(["songs", "artist"], ascending=[False, True])
        names = list(dict.fromkeys(acts["artist"]))
        if (venue_id, day) in games:
            if acts["songs"].max() <= 3:
                log(f"  skipped, performance at a game: {day:%Y-%m-%d} {venue_id} {', '.join(names)}")
                continue
            log(f"  CHECK, game and concert on the same day: {day:%Y-%m-%d} {venue_id} {', '.join(names)}")
        for info in acts["info"]:
            if re.search(r"cancel|postpone|resched", info, flags=re.IGNORECASE):
                log(f"  CHECK, possibly did not take place: {day:%Y-%m-%d} {venue_id} {names[0]}: {info[:100]}")

        start = pd.Timestamp(f"{day:%Y-%m-%d} {start_of[(venue_id, day.dayofweek >= 5)]}")
        rows.append({
            "event_id": f"setlistfm_{venue_id}-{day:%Y%m%d}",
            "event_name": ", ".join(names),
            "venue_id": venue_id,
            "start_ts": start,
            "end_ts": start + minutes(VENUES[venue_id]["minutes"]),
            "end_estimated": True,
            "category": "concert",
            "attendance": None,
            "source": "setlistfm",
        })
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--find-venues", action="store_true", help="search venue IDs, write config/setlistfm_venues.csv")
    ap.add_argument("--start", type=date.fromisoformat, default=DEFAULT_START, help="first day, YYYY-MM-DD")
    ap.add_argument("--end", type=date.fromisoformat, default=DEFAULT_END, help="last day, YYYY-MM-DD")
    ap.add_argument("--build-only", action="store_true", help="only rebuild the CSV from existing raw files")
    ap.add_argument("--relearn-times", action="store_true", help="read the Ticketmaster snapshots again")
    args = ap.parse_args()

    if args.find_venues:
        find_venues()
        return

    start, end = pd.Timestamp(args.start), pd.Timestamp(args.end)
    years = range(start.year, end.year + 1)
    ids = load_ids()
    if not args.build_only:
        fetch(ids, years)

    if TIMES_CSV.exists() and not args.relearn_times:
        times = pd.read_csv(TIMES_CSV)
    else:
        times = learn_start_times()

    df = finalize(build(read_setlists(ids, years), times), start, end)
    save_events(df, "setlistfm")


if __name__ == "__main__":
    main()
