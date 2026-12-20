"""Generate deterministic synthetic owner-offer and fulfillment events."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import random

from mepo.estimation.contracts import SupplierOfferEventRecord
from mepo.estimation.ingestion import write_records_csv

ROOT = Path(__file__).resolve().parents[2]
SEED = 20261220
N_OFFERS = 1_200


def generate_records() -> list[SupplierOfferEventRecord]:
    rng = random.Random(SEED)
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    categories = ["oxygen_concentrator", "hospital_bed", "wheelchair", "suction_device"]
    locations = ["ZONE-A", "ZONE-B", "ZONE-C", "ZONE-D", "ZONE-E"]
    records: list[SupplierOfferEventRecord] = []

    for index in range(N_OFFERS):
        owner_index = index % 40
        owner_id = f"OWN-{owner_index + 1:03d}"
        category = categories[(index // 3) % len(categories)]
        location = locations[(index // 5) % len(locations)]
        offered_at = start + timedelta(
            days=rng.randrange(0, 180), hours=rng.randrange(0, 24), minutes=rng.randrange(0, 60)
        )
        response_due_at = offered_at + timedelta(hours=12)
        requested_start_at = offered_at + timedelta(days=rng.randrange(2, 15))
        requested_units = rng.choices([1, 2, 3], weights=[0.78, 0.18, 0.04])[0]
        offer_context = rng.choices(
            ["customer_selected_listing", "customer_request_shortlist", "operational_recovery", "capacity_probe"],
            weights=[72, 18, 8, 2],
        )[0]

        response_status = "unknown"
        responded_at = None
        response_closed_at = None
        accepted_units = None
        response_reason = None
        fulfillment_status = "not_applicable"
        fulfillment_resolved_at = None
        fulfilled_units = None
        rental_id = None

        draw = rng.random()
        if draw < 0.012:
            response_status = "pending"
        elif draw < 0.027:
            response_status = "unknown"
        elif draw < 0.040:
            response_status = "withdrawn_by_platform"
            response_closed_at = offered_at + timedelta(hours=rng.uniform(0.2, 5.0))
        elif draw < 0.052:
            response_status = "customer_cancelled_before_response"
            response_closed_at = offered_at + timedelta(hours=rng.uniform(0.2, 5.0))
        else:
            owner_response_propensity = 0.89 - (owner_index % 10) * 0.035
            if rng.random() > owner_response_propensity:
                response_status = "no_response_expired"
                accepted_units = 0
                response_reason = "not_recorded"
                response_closed_at = response_due_at + timedelta(hours=rng.uniform(0.05, 8.0))
            else:
                responded_at = offered_at + timedelta(minutes=rng.uniform(2, 11 * 60))
                owner_acceptance_propensity = 0.78 - (owner_index % 8) * 0.045
                acceptance_draw = rng.random()
                if acceptance_draw < owner_acceptance_propensity:
                    response_status = "accepted"
                    accepted_units = requested_units
                elif requested_units > 1 and acceptance_draw < owner_acceptance_propensity + 0.10:
                    response_status = "partially_accepted"
                    accepted_units = rng.randint(1, requested_units - 1)
                else:
                    response_status = "rejected"
                    accepted_units = 0
                    response_reason = rng.choice([
                        "no_capacity", "schedule_conflict", "asset_unavailable",
                        "condition_or_quality", "delivery_unfeasible", "commercial_terms",
                    ])

                if response_status in {"accepted", "partially_accepted"}:
                    accepted = accepted_units or 0
                    fulfillment_draw = rng.random()
                    if fulfillment_draw < 0.79 or accepted == 1:
                        fulfillment_status = "fulfilled"
                        fulfilled_units = accepted
                    elif fulfillment_draw < 0.86:
                        fulfillment_status = "partially_fulfilled"
                        fulfilled_units = rng.randint(1, accepted - 1)
                    elif fulfillment_draw < 0.91:
                        fulfillment_status = "owner_cancelled"
                        fulfilled_units = 0
                    elif fulfillment_draw < 0.94:
                        fulfillment_status = "owner_no_show"
                        fulfilled_units = 0
                    elif fulfillment_draw < 0.97:
                        fulfillment_status = "owner_unable"
                        fulfilled_units = 0
                    elif fulfillment_draw < 0.985:
                        fulfillment_status = "customer_cancelled_after_acceptance"
                        fulfilled_units = 0
                    elif fulfillment_draw < 0.995:
                        fulfillment_status = "platform_cancelled_after_acceptance"
                        fulfilled_units = 0
                    elif fulfillment_draw < 0.998:
                        fulfillment_status = "pending"
                    else:
                        fulfillment_status = "unknown"

                    if fulfillment_status not in {"pending", "unknown"}:
                        fulfillment_resolved_at = requested_start_at + timedelta(
                            hours=rng.uniform(1, 48)
                        )
                    if fulfillment_status in {"fulfilled", "partially_fulfilled"}:
                        rental_id = f"RNT-SYN-{index + 1:05d}"

        records.append(SupplierOfferEventRecord(
            offer_id=f"OFF-SYN-{index + 1:05d}",
            request_id=f"REQ-SYN-{index + 1:05d}",
            owner_id=owner_id,
            listing_id=f"LST-{owner_index + 1:03d}-{category[:3].upper()}",
            asset_id=f"AST-{owner_index + 1:03d}-{category[:3].upper()}",
            channel="third_party_listing",
            contract_id=f"CON-{owner_index + 1:03d}-{category[:3].upper()}",
            equipment_category=category,
            location_id=location,
            offer_context=offer_context,
            offered_at=offered_at,
            response_due_at=response_due_at,
            requested_start_at=requested_start_at,
            requested_units=requested_units,
            response_status=response_status,
            responded_at=responded_at,
            response_closed_at=response_closed_at,
            accepted_units=accepted_units,
            response_reason=response_reason,
            fulfillment_status=fulfillment_status,
            fulfillment_resolved_at=fulfillment_resolved_at,
            fulfilled_units=fulfilled_units,
            rental_id=rental_id,
        ))
    return records


def main() -> None:
    records = generate_records()
    output = ROOT / "data" / "synthetic" / "supplier" / "supplier_offer_events.csv"
    write_records_csv(output, records)
    provenance = output.parent / "PROVENANCE.txt"
    provenance.write_text(
        "DETERMINISTIC SYNTHETIC SOFTWARE TEST DATA — NOT MARKET EVIDENCE.\n"
        f"seed={SEED}\n"
        f"offer_events={len(records)}\n"
        "Generated solely to test response/acceptance/fulfillment estimators.\n",
        encoding="utf-8",
    )
    print(f"Generated {len(records)} synthetic supplier offer events: {output}")


if __name__ == "__main__":
    main()
