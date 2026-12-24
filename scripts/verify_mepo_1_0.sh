#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

printf '\n=== MEPO VERSION ===\n'
python - <<'PY'
from pathlib import Path
import re
import mepo
root = Path.cwd()
match = re.search(r'^version\s*=\s*"([^"]+)"', (root / "pyproject.toml").read_text(), re.M)
assert match, "pyproject version not found"
assert mepo.__version__ == match.group(1), (mepo.__version__, match.group(1))
assert mepo.__version__ == "1.0.0"
print(mepo.__version__)
PY

printf '\n=== SCHEMA EXPORT ===\n'
python scripts/export_outsourced_service_schemas.py
python scripts/export_research_framework_schemas.py

printf '\n=== SYNTHETIC 0.26 PIPELINE ===\n'
python -m examples.estimation.generate_synthetic_outsourced_service_data
python -m examples.estimation.run_outsourced_service_calibration

printf '\n=== FULL 1.0 INTEGRATION DEMO ===\n'
python -m examples.research.run_mepo_1_0_synthetic_demo

printf '\n=== TARGETED PHASE TESTS ===\n'
python -m pytest -q \
  tests/test_outsourced_service_estimation.py \
  tests/test_risk_aware_capacity.py \
  tests/test_multilocation_risk.py \
  tests/test_marketplace_economics.py \
  tests/test_unified_finance.py \
  tests/test_validation_experiments.py \
  tests/test_mepo_1_0_framework.py

printf '\n=== SCHEMA META-VALIDATION ===\n'
python - <<'PY'
import json
from pathlib import Path
from jsonschema import Draft202012Validator
root = Path.cwd()
paths = list((root / "schemas" / "research_framework").glob("*.schema.json"))
paths += [p for p in (root / "schemas" / "estimation").glob("outsourced_service_*.schema.json")]
paths += [root / "schemas" / "estimation" / "aalen_johansen_step.schema.json"]
for path in paths:
    Draft202012Validator.check_schema(json.loads(path.read_text(encoding="utf-8")))
print(f"Validated {len(paths)} new JSON Schemas")
PY

printf '\n=== SOURCE HYGIENE ===\n'
python -m compileall -q mepo examples/research examples/estimation/generate_synthetic_outsourced_service_data.py examples/estimation/run_outsourced_service_calibration.py

git diff --check

printf '\n=== FULL PROJECT TEST SUITE ===\n'
python -m pytest -q
