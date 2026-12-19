"""Generate synthetic-only records for MEPO 0.4 estimator demonstrations."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
import numpy as np

from mepo.estimation.contracts import DemandRequestRecord, RentalDurationRecord, SegmentMonthCoverageRecord
from mepo.estimation.ingestion import write_records_csv

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "synthetic" / "estimation"
SEED = 20261219


def main() -> None:
    rng = np.random.default_rng(SEED)
    tz = timezone(timedelta(hours=3, minutes=30))
    start = date(2026, 1, 1)
    end_exclusive = date(2026, 7, 1)
    days = (end_exclusive - start).days
    segments = [
        ("bilirubin_device", "central", 1.10),
        ("bilirubin_device", "west", 0.55),
        ("hospital_bed", "central", 0.65),
        ("hospital_bed", "west", 0.35),
    ]
    requests: list[DemandRequestRecord] = []
    request_no = 1
    for category, location, daily_rate in segments:
        for day_offset in range(days):
            current_day = start + timedelta(days=day_offset)
            count = int(rng.poisson(daily_rate))
            for _ in range(count):
                hour = int(rng.integers(8, 21))
                minute = int(rng.integers(0, 60))
                received = datetime.combine(current_day, time(hour, minute), tzinfo=tz)
                outcome = str(rng.choice(
                    ["converted_to_rental", "lost_no_availability", "lost_price",
                     "lost_delivery_time", "customer_withdrew"],
                    p=[0.64, 0.14, 0.10, 0.07, 0.05],
                ))
                has_considered_listing = outcome in {
                    "converted_to_rental", "lost_price", "lost_delivery_time"
                }
                channel = None
                listing_id = None
                rental_amount = None
                delivery_fee = None
                if has_considered_listing:
                    channel = str(rng.choice(["owned_listing", "third_party_listing"], p=[0.4, 0.6]))
                    listing_id = f"LST-{category[:3].upper()}-{location.upper()}-{channel[:3].upper()}"
                    base = 320_000 if category == "bilirubin_device" else 190_000
                    rental_amount = float(base * int(rng.integers(2, 8)))
                    delivery_fee = float(int(rng.integers(60_000, 160_001)))
                planned_days = float(int(rng.integers(2, 15)))
                requested_start = received + timedelta(days=int(rng.integers(0, 4)))
                requests.append(DemandRequestRecord(
                    request_id=f"REQ-{request_no:05d}",
                    request_received_at=received,
                    equipment_category=category,
                    location_id=location,
                    requested_start_at=requested_start,
                    requested_duration_days=planned_days,
                    outcome=outcome,
                    selected_listing_id=listing_id,
                    selected_channel=channel,
                    quoted_rental_amount_toman=rental_amount,
                    quoted_delivery_fee_toman=delivery_fee,
                    source_channel=str(rng.choice(["phone", "website", "messenger", "referral"], p=[0.35, 0.25, 0.30, 0.10])),
                    lost_reason_note=("synthetic stockout" if outcome == "lost_no_availability" else None),
                ))
                request_no += 1

    as_of = datetime.combine(end_exclusive, time(0, 0), tzinfo=tz)
    rentals: list[RentalDurationRecord] = []
    rental_no = 1
    for request in requests:
        if request.outcome != "converted_to_rental":
            continue
        start_at = request.requested_start_at or request.request_received_at
        delivery_delay_hours = int(rng.integers(0, 49))
        delivered_at = start_at + timedelta(hours=delivery_delay_hours)
        duration_days = float(max(1, int(rng.gamma(shape=2.8, scale=2.2))))
        actual_return = delivered_at + timedelta(days=duration_days)
        if actual_return > as_of:
            actual_return_value = None
            observed_through = as_of
        else:
            actual_return_value = actual_return
            observed_through = None
        # Do not include an episode that had not physically started by cutoff.
        if delivered_at >= as_of:
            continue
        rentals.append(RentalDurationRecord(
            rental_id=f"RNT-{rental_no:05d}",
            request_id=request.request_id,
            asset_id=f"AST-{request.equipment_category[:3].upper()}-{rental_no % 18:02d}",
            listing_id=request.selected_listing_id or f"SYN-LST-{rental_no:04d}",
            equipment_category=request.equipment_category,
            location_id=request.location_id,
            channel=request.selected_channel or "third_party_listing",
            delivered_at=delivered_at,
            planned_return_at=delivered_at + timedelta(days=float(request.requested_duration_days or duration_days)),
            actual_return_at=actual_return_value,
            observed_through_at=observed_through,
            termination_status="ongoing" if actual_return_value is None else "returned",
        ))
        rental_no += 1

    coverage_rows: list[SegmentMonthCoverageRecord] = []
    for category, location, _ in segments:
        for month_start in [date(2026, m, 1) for m in range(1, 7)]:
            if month_start.month == 12:
                month_end = date(month_start.year + 1, 1, 1)
            else:
                month_end = date(month_start.year, month_start.month + 1, 1)
            calendar_days = (month_end - month_start).days
            coverage_rows.append(SegmentMonthCoverageRecord(
                equipment_category=category, location_id=location, period_start=month_start,
                calendar_days=calendar_days, observed_days=calendar_days,
                coverage_source="synthetic_complete_observation_window",
            ))

    OUT.mkdir(parents=True, exist_ok=True)
    write_records_csv(OUT / "demand_requests.csv", requests)
    write_records_csv(OUT / "rental_episodes.csv", rentals)
    write_records_csv(OUT / "segment_month_coverage.csv", coverage_rows)
    (OUT / "PROVENANCE.txt").write_text(
        f"SYNTHETIC DATA ONLY\nseed={SEED}\nobservation_start={start}\n"
        f"observation_end_exclusive={end_exclusive}\nrequests={len(requests)}\n"
        f"rental_episodes={len(rentals)}\ncoverage_rows={len(coverage_rows)}\nNo generated value is an empirical market estimate.\n",
        encoding="utf-8",
    )
    print(f"Generated {len(requests)} synthetic requests and {len(rentals)} rental episodes")
    print(f"Output: {OUT}")


if __name__ == "__main__":
    main()
