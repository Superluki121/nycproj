"""Reduce the raw subway data to the event and control stations.

Reads the monthly MTA files (raw/mta_subway_hourly/monthly/hourly-YYYY-MM.csv
or .csv.gz) in chunks, keeps only the stations listed in
config/venue_stations.csv and sums ridership and transfers per station and
hour across all payment methods and fare classes.

Result: one CSV per month in interim/subway_station_hour/ with the columns
    transit_timestamp, station_complex_id, ridership, transfers

Timestamps stay in New York local time without a time zone, as delivered by
the MTA. Hours without entries are missing in the raw data; they are not
filled in here, that happens when the analysis dataset is built.

Usage (inside the repo):
    uv run python -m nycproj.prep.subway_station_hour
    uv run python -m nycproj.prep.subway_station_hour --start 2024-01 --end 2024-03
    uv run python -m nycproj.prep.subway_station_hour --overwrite   # recompute existing months
"""
import argparse
import sys
import time
from pathlib import Path

import pandas as pd

from nycproj.config import INTERIM, RAW

REPO = Path(__file__).resolve().parents[3]
STATIONS_CSV = REPO / "config" / "venue_stations.csv"
SOURCE_DIR = RAW / "mta_subway_hourly" / "monthly"
TARGET_DIR = INTERIM / "subway_station_hour"

COLUMNS = ["transit_timestamp", "transit_mode", "station_complex_id", "ridership", "transfers"]
DTYPES = {
    "transit_timestamp": "string",
    "transit_mode": "string",
    "station_complex_id": "string",
    "ridership": "float64",
    "transfers": "float64",
}
CHUNK_SIZE = 1_000_000
DEFAULT_START = "2024-01"
DEFAULT_END = "2025-12"


def load_station_ids():
    """Unique station IDs from config/venue_stations.csv."""
    df = pd.read_csv(STATIONS_CSV, dtype={"station_complex_id": "string"})
    ids = set(df["station_complex_id"].dropna().str.strip())
    if not ids:
        sys.exit(f"No stations in {STATIONS_CSV}")
    return ids


def month_range(start, end):
    """List of months as 'YYYY-MM' from start up to and including end."""
    return [p.strftime("%Y-%m") for p in pd.period_range(start, end, freq="M")]


def find_source_file(month):
    """Find hourly-YYYY-MM.csv or .csv.gz."""
    for suffix in (".csv", ".csv.gz"):
        path = SOURCE_DIR / f"hourly-{month}{suffix}"
        if path.exists():
            return path
    return None


def parse_timestamps(s):
    """Parse timestamps explicitly. The MTA API returns ISO 8601
    (2025-01-01T00:00:00.000), bulk exports MM/DD/YYYY hh:mm:ss AM/PM."""
    if s.str.contains("T", regex=False).all():
        return pd.to_datetime(s, format="ISO8601")
    return pd.to_datetime(s, format="%m/%d/%Y %I:%M:%S %p")


def process_month(month, ids):
    """Read one month in chunks, filter and sum. Returns the result and summary stats."""
    path = find_source_file(month)
    if path is None:
        raise FileNotFoundError(f"no raw file for {month} in {SOURCE_DIR}")

    parts = []
    raw_rows = 0
    for chunk in pd.read_csv(path, usecols=COLUMNS, dtype=DTYPES, chunksize=CHUNK_SIZE):
        raw_rows += len(chunk)
        chunk = chunk[
            (chunk["transit_mode"] == "subway")
            & chunk["station_complex_id"].str.strip().isin(ids)
        ]
        if chunk.empty:
            continue
        chunk = chunk.assign(station_complex_id=chunk["station_complex_id"].str.strip())
        # pre-aggregate within the chunk to keep memory usage low
        parts.append(
            chunk.groupby(["transit_timestamp", "station_complex_id"], as_index=False)
            [["ridership", "transfers"]].sum()
        )

    if not parts:
        raise ValueError(f"{month}: not a single row found for the selected stations")

    df = (pd.concat(parts)
            .groupby(["transit_timestamp", "station_complex_id"], as_index=False)
            [["ridership", "transfers"]].sum())

    df["transit_timestamp"] = parse_timestamps(df["transit_timestamp"])
    # sum again after parsing, in case the same hour appeared in two notations
    df = (df.groupby(["transit_timestamp", "station_complex_id"], as_index=False)
            [["ridership", "transfers"]].sum()
            .sort_values(["station_complex_id", "transit_timestamp"]))

    # plausibility check: are all timestamps within the expected month?
    wrong_month = (df["transit_timestamp"].dt.strftime("%Y-%m") != month).sum()

    hours_in_month = pd.Period(month, freq="M").days_in_month * 24
    stats = {
        "month": month,
        "file": path.name,
        "raw_rows": raw_rows,
        "result_rows": len(df),
        "stations_found": df["station_complex_id"].nunique(),
        "stations_expected": len(ids),
        "missing_stations": ",".join(sorted(ids - set(df["station_complex_id"]))),
        "hours_in_month": hours_in_month,
        "min_hours_per_station": int(df.groupby("station_complex_id").size().min()),
        "ridership_total": int(df["ridership"].sum()),
        "wrong_month": int(wrong_month),
    }
    return df, stats


def save_month(df, month):
    """Write .tmp in the target directory first, then rename (default ACL, no partial state)."""
    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    target = TARGET_DIR / f"station_hour-{month}.csv"
    tmp = TARGET_DIR / f"station_hour-{month}.csv.tmp"
    df.to_csv(tmp, index=False, date_format="%Y-%m-%d %H:%M:%S")
    tmp.rename(target)
    return target


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", default=DEFAULT_START, help="first month, e.g. 2024-01")
    ap.add_argument("--end", default=DEFAULT_END, help="last month, e.g. 2025-12")
    ap.add_argument("--overwrite", action="store_true", help="recompute existing monthly files")
    args = ap.parse_args()

    ids = load_station_ids()
    print(f"{len(ids)} stations from {STATIONS_CSV.name}, source {SOURCE_DIR}, target {TARGET_DIR}", file=sys.stderr)

    log_rows = []
    for month in month_range(args.start, args.end):
        target = TARGET_DIR / f"station_hour-{month}.csv"
        if target.exists() and not args.overwrite:
            print(f"{month}: exists, skipped", file=sys.stderr)
            continue
        t0 = time.time()
        df, stats = process_month(month, ids)
        save_month(df, month)
        stats["seconds"] = round(time.time() - t0)
        log_rows.append(stats)
        warning = ""
        if stats["missing_stations"]:
            warning += f"  MISSING: {stats['missing_stations']}"
        if stats["wrong_month"]:
            warning += f"  {stats['wrong_month']} rows outside the month"
        print(f"{month}: {stats['raw_rows']:>10,} raw rows -> {stats['result_rows']:>6,} rows, "
              f"{stats['stations_found']}/{stats['stations_expected']} stations, "
              f"min. {stats['min_hours_per_station']}/{stats['hours_in_month']} hours per station, "
              f"{stats['seconds']} s{warning}", file=sys.stderr)

    if log_rows:
        log_path = TARGET_DIR / "_log.csv"
        new = pd.DataFrame(log_rows)
        if log_path.exists():
            old = pd.read_csv(log_path, dtype=str)
            new = pd.concat([old[~old["month"].isin(new["month"])], new.astype(str)])
        new.sort_values("month").to_csv(log_path, index=False)
        print(f"Log: {log_path}", file=sys.stderr)


if __name__ == "__main__":
    main()
