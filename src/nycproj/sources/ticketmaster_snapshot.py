#!/usr/bin/env python3
"""Daily snapshot of the Ticketmaster Discovery API for the greater NYC area.

The API cannot be paged arbitrarily deep (hard limit at around 1000 hits per
query). The period is therefore split into weekly slices; slices that are too
full split themselves in half.
"""
import gzip
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

API = "https://app.ticketmaster.com/discovery/v2/events.json"
KEY = os.environ["TICKETMASTER_API_KEY"]
OUT = Path(os.environ.get("NYCPROJ_DATA", "/srv/nycproj/data")) / "raw" / "ticketmaster"

SIZE = 200                    # hits per page, API maximum
MAX_PAGES = 1000 // SIZE      # hard paging limit
DAYS_BACK = 7                 # include recent past events
DAYS_AHEAD = 400
SLICE_DAYS = 7
MAX_SPLIT = 3                 # maximum halving depth per slice
PAUSE = 0.3                   # seconds between requests

# Centered on Greenpoint, 20 miles cover all five boroughs as well as
# MetLife (NJ) and part of Long Island. Filtering happens later via
# config/venues_nyc.csv, not at fetch time.
LATLONG = "40.7328,-73.9510"
RADIUS = "20"
UNIT = "miles"


def tm_time(dt):
    """Ticketmaster expects UTC without milliseconds."""
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch(page, start, end):
    """Fetch one page, with backoff on 429."""
    for attempt in range(5):
        r = requests.get(
            API,
            params={
                "apikey": KEY,
                "latlong": LATLONG,
                "radius": RADIUS,
                "unit": UNIT,
                "startDateTime": tm_time(start),
                "endDateTime": tm_time(end),
                "size": SIZE,
                "page": page,
                "sort": "date,asc",
            },
            timeout=60,
        )
        if r.status_code == 429:
            time.sleep(2 ** attempt)
            continue
        r.raise_for_status()
        time.sleep(PAUSE)
        return r.json()
    r.raise_for_status()


def fetch_slice(start, end, target, stamp, depth=0):
    """Fetch one time slice. Splits itself in half if it is too full."""
    first = fetch(0, start, end)
    total = first["page"]["totalElements"]

    if total > 1000 and depth < MAX_SPLIT:
        middle = start + (end - start) / 2
        return (fetch_slice(start, middle, target, stamp, depth + 1)
                + fetch_slice(middle, end, target, stamp, depth + 1))

    if total > 1000:
        print(f"WARNING: {start:%Y-%m-%d} to {end:%Y-%m-%d} reports {total} "
              f"events and cannot be split further", file=sys.stderr)

    label = f"{start:%Y%m%dT%H%M}-{end:%Y%m%dT%H%M}"
    pages = min(first["page"]["totalPages"], MAX_PAGES)
    fetched = 0

    for p in range(pages):
        data = first if p == 0 else fetch(p, start, end)
        # write .tmp first, then rename: an aborted run leaves no partial
        # file, and the rename stays within the same directory so that the
        # default ACL applies
        name = f"slice-{label}_page-{p:03d}-{stamp}.json.gz"
        tmp = target / f"{name}.tmp"
        with gzip.open(tmp, "wt", encoding="utf-8") as f:
            json.dump(data, f)
        tmp.rename(target / name)
        fetched += len(data.get("_embedded", {}).get("events", []))

    return fetched


def main():
    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    target = OUT / f"date={now:%Y-%m-%d}"
    target.mkdir(parents=True, exist_ok=True)

    start = (now - timedelta(days=DAYS_BACK)).replace(
        hour=0, minute=0, second=0, microsecond=0)
    end = now + timedelta(days=DAYS_AHEAD)

    total, slices = 0, 0
    while start < end:
        slice_end = min(start + timedelta(days=SLICE_DAYS), end) - timedelta(seconds=1)
        total += fetch_slice(start, slice_end, target, stamp)
        slices += 1
        start += timedelta(days=SLICE_DAYS)

    print(f"{total} events from {slices} time slices -> {target}", file=sys.stderr)


if __name__ == "__main__":
    main()
