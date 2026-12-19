from __future__ import annotations
import csv, json
from pathlib import Path
from mepo.operations.task_generation import generate_daily_tasks

ROOT = Path(__file__).parent
DATA = ROOT / "data" / "synthetic"

def read_csv(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def write_csv(path, rows):
    if not rows:
        raise ValueError("No logistics tasks generated for the configured planning date")
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader(); writer.writerows(rows)

config = json.loads((ROOT / "config" / "scenario.json").read_text(encoding="utf-8"))
assets = {r["asset_id"]: r for r in read_csv("assets.csv")}
locations_rows = read_csv("locations.csv")
for row in locations_rows:
    row["x_km"] = float(row["x_km"]); row["y_km"] = float(row["y_km"])
locations = {r["location_id"]: r for r in locations_rows}
rentals = read_csv("confirmed_rentals.csv")
tasks = generate_daily_tasks(rentals, assets, locations, config["logistics"]["planning_date"])
write_csv(DATA / "logistics_tasks.csv", tasks)
print(f"Generated {len(tasks)} tasks for {config['logistics']['planning_date']}")
