"""Generate and estimate the deterministic synthetic MEPO 0.5 choice example."""
from __future__ import annotations

from pathlib import Path

from examples.estimation.generate_synthetic_choice_data import main as generate
from examples.estimation.run_listing_choice_estimator import run_estimator

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    generate()
    data_path = ROOT / "data" / "synthetic" / "choice" / "listing_exposures.csv"
    output_dir = ROOT / "outputs" / "0.5"
    run_estimator(
        input_path=data_path,
        output_dir=output_dir,
        provenance="synthetic",
        provenance_note="Deterministic synthetic fixture; not market evidence.",
    )


if __name__ == "__main__":
    main()
