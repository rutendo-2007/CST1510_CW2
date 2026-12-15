"""
fetch_data.py - Week 8: get data from an API and save it as DATA/raw.csv.

Run it:  python fetch_data.py
"""

from pathlib import Path

import pandas as pd
import requests

# ---- Settings ----
URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
PARAMS = {"format": "geojson", "minmagnitude": 2.5, "limit": 500}
RECORDS_KEY = "features"
RENAME = {
    "properties_mag": "threat_mag",
    "properties_place": "target_zone",
    "properties_alert": "alert_status",
    "properties_time": "loaded_at_time",
    "properties_sig": "threat_level",
}
KEEP = [
    "target_zone",
    "threat_mag",
    "loaded_at_time",
    "depth_km",
    "threat_level",
    "latitude",
    "longitude",
]
MUST_HAVE = ["target_zone", "threat_mag"]

RAW_FILE = Path(__file__).parent / "DATA" / "raw.csv"


# ---- functions ----


def get_data(url, params):
    """Ask the API for data. Returns the JSON reply, or None if something went wrong."""
    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as error:
        print("Could not get the data:", error)
        return None


def make_table(data, records_key):
    """Turn the JSON reply into a pandas table."""
    if not data:
        return pd.DataFrame()

    records = data.get(records_key) if records_key else data

    if isinstance(records, dict):
        records = [records]
    elif not isinstance(records, list) or len(records) == 0:
        return pd.DataFrame()

    return pd.json_normalize(records, sep="_")


def _extract_lon(coords):
    """GeoJSON coordinates are (longitude, latitude, depth_km); return longitude."""
    if isinstance(coords, (list, tuple)) and len(coords) >= 2:
        return coords[0]
    return None


def _extract_lat(coords):
    """GeoJSON coordinates are (longitude, latitude, depth_km); return latitude."""
    if isinstance(coords, (list, tuple)) and len(coords) >= 2:
        return coords[1]
    return None


def _extract_depth_km(coords):
    """GeoJSON coordinates are (longitude, latitude, depth_km); return depth_km."""
    if isinstance(coords, (list, tuple)) and len(coords) >= 3:
        return coords[2]
    return None


def tidy_data(df):
    """Rename, keep, validate, sort, and clean the columns."""
    if df.empty:
        return df

    starting_rows = len(df)
    df = df.rename(columns=RENAME)

    # Extract coordinates safely and format millisecond timestamps as readable strings
    if "geometry_coordinates" in df.columns:
        df["longitude"] = df["geometry_coordinates"].apply(_extract_lon)
        df["latitude"] = df["geometry_coordinates"].apply(_extract_lat)
        df["depth_km"] = df["geometry_coordinates"].apply(_extract_depth_km)
    else:
        df["longitude"] = None
        df["latitude"] = None
        df["depth_km"] = None

    df["loaded_at_time"] = pd.to_datetime(df["loaded_at_time"], unit="ms", errors="coerce").dt.strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    for col in KEEP:
        if col not in df.columns:
            df[col] = None
    df = df[KEEP]

    # Trim extra spaces so zone names group and sort consistently
    df["target_zone"] = df["target_zone"].astype(str).str.strip()

    df = df.dropna(subset=MUST_HAVE)
    df = df[df["threat_mag"] >= 0]
    df = df.drop_duplicates()

    # Sort A-Z by target_zone and reset row numbers for a clean CSV
    df = df.sort_values(by="target_zone", ascending=True, ignore_index=True)

    print(f"Kept {len(df)} of {starting_rows} raw records after cleaning.")
    return df


def save_data(df, path):
    """Save the table as a CSV file."""
    if df.empty:
        print("No rows to save; skipping CSV export.")
        return

    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    print(f"Saved {len(df)} rows to {path}")


if __name__ == "__main__":
    data = get_data(URL, PARAMS)
    if data is not None:
        table = make_table(data, RECORDS_KEY)
        table = tidy_data(table)
        print(table.head())
        save_data(table, RAW_FILE)