"""Run MEPO 0.25.2 rolling-horizon state diff and re-rooting."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from mepo.operations.rolling_horizon import (
    RollingHorizonStateDiffInput,
    RollingHorizonStateDiffResult,
    compare_rolling_horizon_states,
)

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA_DIR = ROOT / "schemas" / "operations"


def write_schemas(schema_dir: Path) -> None:
    schema_dir.mkdir(parents=True, exist_ok=True)
    specifications = (
        (
            "rolling_horizon_state_diff_input.schema.json",
            RollingHorizonStateDiffInput,
        ),
        (
            "rolling_horizon_state_diff_result.schema.json",
            RollingHorizonStateDiffResult,
        ),
    )
    for filename, model in specifications:
        payload = model.model_json_schema(mode="validation")
        payload["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        payload["title"] = model.__name__
        (schema_dir / filename).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"schema={schema_dir / filename}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Rolling-horizon comparison input JSON")
    parser.add_argument("--output", type=Path, help="Rolling-horizon result JSON")
    parser.add_argument(
        "--write-schemas", action="store_true",
        help="Generate the 0.25.2 input and result JSON Schemas",
    )
    parser.add_argument(
        "--schema-dir", type=Path, default=DEFAULT_SCHEMA_DIR,
        help="Schema output directory when --write-schemas is used",
    )
    args = parser.parse_args()

    if args.write_schemas:
        write_schemas(args.schema_dir)
    if args.input is None and args.output is None and args.write_schemas:
        return
    if args.input is None or args.output is None:
        parser.error("--input and --output are required unless only --write-schemas is requested")

    payload = json.loads(args.input.read_text(encoding="utf-8"))
    comparison = RollingHorizonStateDiffInput.model_validate(payload)
    result = compare_rolling_horizon_states(comparison)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"state_change_count={len(result.state_changes)}")
    print(f"recommendation_duplicate_count={len(result.recommendation_duplicates)}")
    print(f"diagnostic_count={len(result.diagnostics)}")
    print(f"planning_readiness={result.re_rooted_planning_input.readiness_status}")
    print(
        "readiness_reason_count="
        f"{len(result.re_rooted_planning_input.readiness_reasons)}"
    )
    print(
        "readiness_reason_codes="
        f"{sorted({row.code for row in result.re_rooted_planning_input.readiness_reasons})}"
    )
    print(f"legacy_planner_compatibility={result.re_rooted_planning_input.legacy_spare_planner_compatibility.status}")
    print(f"input_hash={result.input_hash}")
    print(f"result={args.output}")


if __name__ == "__main__":
    main()
