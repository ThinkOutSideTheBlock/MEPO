"""Generate synthetic listing exposures with selected and explicit no-purchase outcomes."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from scipy.special import softmax

from mepo.estimation.contracts import ListingExposureRecord
from mepo.estimation.ingestion import write_records_csv

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "synthetic" / "choice"
SEED = 20261220
TRUE_COEFFICIENTS = {
    "listing_option_intercept": 1.35,
    "quoted_total_100k_toman": -0.060,
    "refundable_deposit_100k_toman": -0.025,
    "expected_delivery_days": -0.12,
    "displayed_rank_position": -0.18,
    "is_third_party": -0.22,
    "availability_confirmed": 0.42,
    "quality_verified": 0.32,
}


def generate_records(choice_sets: int = 1800, seed: int = SEED) -> list[ListingExposureRecord]:
    rng = np.random.default_rng(seed)
    tz = timezone(timedelta(hours=3, minutes=30))
    start = datetime(2026, 1, 1, tzinfo=tz)
    categories = ["bilirubin_device", "hospital_bed"]
    locations = ["central", "west"]
    records: list[ListingExposureRecord] = []

    beta = np.asarray(list(TRUE_COEFFICIENTS.values()), dtype=float)
    for set_no in range(1, choice_sets + 1):
        category = categories[(set_no - 1) % len(categories)]
        location = locations[((set_no - 1) // len(categories)) % len(locations)]
        exposed_at = start + timedelta(
            days=int(rng.integers(0, 180)),
            hours=int(rng.integers(8, 21)),
            minutes=int(rng.integers(0, 60)),
        )
        requested_start = exposed_at + timedelta(days=int(rng.integers(0, 4)))
        duration_days = float(rng.integers(2, 15))
        alternative_count = int(rng.integers(2, 5))
        alternatives: list[dict] = []
        ranks = rng.permutation(np.arange(1, alternative_count + 1))

        for alternative_no in range(1, alternative_count + 1):
            rental_amount = float(rng.integers(350_000, 1_550_001))
            delivery_fee = float(rng.integers(45_000, 190_001))
            service_fee = float(rng.integers(0, 95_001))
            deposit = float(rng.integers(350_000, 2_000_001))
            total = rental_amount + delivery_fee + service_fee
            eta_hours = float(rng.integers(2, 49))
            channel = str(rng.choice(
                ["owned_listing", "third_party_listing"], p=[0.42, 0.58]
            ))
            available = bool(rng.random() < 0.88)
            quality = bool(rng.random() < 0.82)
            rank = int(ranks[alternative_no - 1])
            alternatives.append({
                "listing_id": f"LST-{set_no:04d}-{alternative_no}",
                "channel": channel,
                "rental": rental_amount,
                "delivery": delivery_fee,
                "service": service_fee,
                "deposit": deposit,
                "total": total,
                "eta": eta_hours,
                "available": available,
                "quality": quality,
                "rank": rank,
            })

        utilities = []
        for item in alternatives:
            x = np.asarray([
                1.0,
                item["total"] / 100_000.0,
                item["deposit"] / 100_000.0,
                item["eta"] / 24.0,
                float(item["rank"] - 1),
                float(item["channel"] == "third_party_listing"),
                float(item["available"]),
                float(item["quality"]),
            ])
            utilities.append(float(x @ beta))
        probabilities = softmax(np.asarray(utilities + [0.0], dtype=float))
        chosen_index = int(rng.choice(len(alternatives) + 1, p=probabilities))
        if chosen_index == len(alternatives):
            resolution = "no_purchase"
            chosen_index = None
        else:
            resolution = "selected"

        choice_set_id = f"CS-{set_no:05d}"
        request_id = f"REQ-CS-{set_no:05d}"
        customer_id = f"CUS-{set_no:05d}"
        for index, item in enumerate(alternatives):
            records.append(ListingExposureRecord(
                choice_set_id=choice_set_id,
                request_id=request_id,
                customer_anon_id=customer_id,
                decision_resolution=resolution,
                exposed_at=exposed_at,
                equipment_category=category,
                location_id=location,
                requested_start_at=requested_start,
                requested_duration_days=duration_days,
                listing_id=item["listing_id"],
                channel=item["channel"],
                displayed=True,
                chosen=(chosen_index == index),
                displayed_rank=item["rank"],
                quoted_rental_amount_toman=item["rental"],
                quoted_delivery_fee_toman=item["delivery"],
                platform_service_fee_toman=item["service"],
                refundable_deposit_toman=item["deposit"],
                quoted_total_toman=item["total"],
                expected_delivery_hours=item["eta"],
                availability_confirmed_at_exposure=item["available"],
                quality_verified_at_exposure=item["quality"],
            ))
    return records


def main() -> None:
    records = generate_records()
    OUT.mkdir(parents=True, exist_ok=True)
    write_records_csv(OUT / "listing_exposures.csv", records)
    no_purchase_sets = sum(
        row.decision_resolution == "no_purchase" for row in {
            item.choice_set_id: item for item in records
        }.values()
    )
    (OUT / "PROVENANCE.txt").write_text(
        "SYNTHETIC DATA ONLY\n"
        f"seed={SEED}\nchoice_sets=1800\nexposure_rows={len(records)}\n"
        f"no_purchase_choice_sets={no_purchase_sets}\n"
        f"true_coefficients={TRUE_COEFFICIENTS}\n"
        "No generated value is an empirical market estimate.\n",
        encoding="utf-8",
    )
    print(f"Generated {len(records)} listing exposures across 1800 synthetic choice sets")
    print(f"Output: {OUT}")


if __name__ == "__main__":
    main()
