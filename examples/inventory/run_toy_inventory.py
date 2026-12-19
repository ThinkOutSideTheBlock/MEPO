from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from mepo.operations.inventory import solve_deterministic_inventory
scenario = json.loads((Path(__file__).with_name("toy_scenario.json")).read_text())
result = solve_deterministic_inventory(scenario)
output = result.to_dict()
print(json.dumps(output, indent=2))
(ROOT / "outputs" / "0.2").mkdir(parents=True, exist_ok=True)
(ROOT / "outputs" / "0.2" / "toy_inventory_result.json").write_text(json.dumps(output, indent=2))
