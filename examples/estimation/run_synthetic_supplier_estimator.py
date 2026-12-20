"""Generate and estimate the deterministic synthetic MEPO 0.6 example."""
from __future__ import annotations

from pathlib import Path

from examples.estimation.generate_synthetic_supplier_data import main as generate
from examples.estimation.run_supplier_reliability_estimator import run_estimator

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    generate()
    data_path = ROOT / "data" / "synthetic" / "supplier" / "supplier_offer_events.csv"
    output_dir = ROOT / "outputs" / "0.6"
    run_estimator(
        input_path=data_path,
        output_dir=output_dir,
        provenance="synthetic",
        provenance_note="Deterministic synthetic fixture; not market evidence.",
    )


if __name__ == "__main__":
    main()
