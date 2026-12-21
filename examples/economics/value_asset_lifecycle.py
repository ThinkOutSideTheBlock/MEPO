"""Value explicit asset lifecycle assumptions from a JSON profile bundle."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from mepo.economics.lifecycle import build_lifecycle_valuation_report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="JSON object with a 'profiles' array")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    payload = json.loads(args.input.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("profiles"), list):
        raise ValueError("input JSON must be an object containing a profiles array")
    report = build_lifecycle_valuation_report(payload["profiles"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report.model_dump_json(indent=2) + "\\n", encoding="utf-8")
    print(f"Valued {len(report.valuations)} asset lifecycle profiles; wrote {args.output}")


if __name__ == "__main__":
    main()
