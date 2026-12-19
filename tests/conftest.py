import csv
import json
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "synthetic"


def read_csv(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture

def sample_data():
    config = json.loads((ROOT / "config" / "scenario.json").read_text(encoding="utf-8"))
    owners = {r["owner_id"]: r for r in read_csv("owners.csv")}
    assets_rows = read_csv("assets.csv")
    assets = {r["asset_id"]: r for r in assets_rows}
    locations_rows = read_csv("locations.csv")
    for row in locations_rows:
        row["x_km"] = float(row["x_km"])
        row["y_km"] = float(row["y_km"])
    locations = {r["location_id"]: r for r in locations_rows}
    existing = read_csv("existing_bookings.csv")
    availability_blocks = read_csv("availability_blocks.csv")
    requests = read_csv("booking_requests.csv")
    return config, owners, assets, locations, existing, availability_blocks, requests
