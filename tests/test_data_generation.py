import csv
import shutil
import subprocess
import sys
from pathlib import Path


def _read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def test_synthetic_generator_emits_explicit_vehicle_loads_and_buffers(tmp_path):
    project = tmp_path / "generator_project"
    project.mkdir()
    generator = Path(__file__).resolve().parents[1] / "generate_synthetic_data.py"
    shutil.copy2(generator, project / "generate_synthetic_data.py")

    completed = subprocess.run(
        [sys.executable, "generate_synthetic_data.py"],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr

    data = project / "data" / "synthetic"
    assets = _read_csv(data / "assets.csv")
    rentals = _read_csv(data / "confirmed_rentals.csv")

    assert len(assets) == 10
    assert len(rentals) == 6
    assert all(row["vehicle_load_units"] for row in assets)
    assert all(row["pre_start_buffer_hours"] == "0.0" for row in assets)

    loads_by_asset = {row["asset_id"]: float(row["vehicle_load_units"]) for row in assets}
    for rental in rentals:
        assert float(rental["route_load_units"]) == loads_by_asset[rental["asset_id"]]
