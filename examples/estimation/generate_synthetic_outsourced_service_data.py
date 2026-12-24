"""Generate a deterministic synthetic outsourced-service calibration fixture.

Synthetic rows test contracts and estimators only; they do not represent
provider performance or actual medical-equipment marketplace economics.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
import random
from pathlib import Path
from zoneinfo import ZoneInfo

from mepo.estimation.contracts import CostEventRecord, ObservationMetadataRecord
from mepo.estimation.ingestion import write_records_csv
from mepo.estimation.outsourced_service_contracts import (
    OutsourcedServiceCaseRecord,
    OutsourcedServiceCostLinkRecord,
)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "synthetic" / "outsourced_service"
TZ = ZoneInfo("Asia/Tehran")


def generate_fixture():
    rng = random.Random(260026)
    start = datetime(2026, 1, 1, 8, 0, tzinfo=TZ)
    cutoff_date = date(2026, 7, 1)
    cutoff = datetime.combine(cutoff_date, time.min, tzinfo=TZ)
    categories = ["oxygen_concentrator", "hospital_bed", "wheelchair"]
    locations = ["central", "west", "east"]
    cases: list[OutsourcedServiceCaseRecord] = []
    costs: list[CostEventRecord] = []
    links: list[OutsourcedServiceCostLinkRecord] = []
    completed_by_case: dict[str, datetime] = {}

    for index in range(180):
        case_id = f"SVC-{index + 1:04d}"
        asset_id = f"ASSET-{(index % 90) + 1:04d}"
        requested = start + timedelta(hours=10 * index)
        contractor = f"CONTRACTOR-{(index % 4) + 1:02d}"
        category = categories[index % len(categories)]
        location = locations[(index // 3) % len(locations)]
        common = dict(
            service_case_id=case_id,
            asset_id=asset_id,
            contractor_id=None,
            equipment_category=category,
            model_name=f"{category.upper()}-MODEL-{(index % 2) + 1}",
            location_id=location,
            channel="owned_listing" if index % 5 != 0 else "third_party_listing",
            source_reference=f"SYNTHETIC-SERVICE-LOG-{case_id}",
            requested_at=requested,
            response_sla_due_at=requested + timedelta(hours=8),
            quoted_cost_toman=round(rng.uniform(250_000, 1_600_000), 2),
            quote_recorded_at=requested + timedelta(hours=1),
        )
        u = rng.random()
        if u < 0.08:
            # Withdrawn before response: competing event for response delay.
            terminal = requested + timedelta(hours=rng.randint(1, 6))
            cases.append(OutsourcedServiceCaseRecord(
                **common,
                case_terminal_at=terminal,
                case_terminal_outcome="cancelled_by_platform",
            ))
            continue

        if u < 0.23:
            # Contractor rejection is an observed response, not non-response.
            response = requested + timedelta(hours=rng.randint(1, 18))
            cases.append(OutsourcedServiceCaseRecord(
                **{**common, "contractor_id": contractor},
                responded_at=response,
                response_outcome="rejected",
            ))
            continue

        if u < 0.31:
            # No response at cutoff: administrative right censoring.
            cases.append(OutsourcedServiceCaseRecord(**common))
            continue

        response = requested + timedelta(hours=rng.randint(1, 20))
        collected = response + timedelta(hours=rng.randint(1, 14))
        received = collected + timedelta(hours=rng.randint(1, 8))
        repair_start = received + timedelta(hours=rng.randint(2, 48))
        repair_end = repair_start + timedelta(hours=rng.randint(8, 120))
        dispatch = repair_end + timedelta(hours=rng.randint(1, 12))
        returned = dispatch + timedelta(hours=rng.randint(2, 18))
        released = returned + timedelta(hours=rng.randint(1, 12))
        turnaround_due = received + timedelta(hours=72)

        progress = 7 if u < 0.83 else rng.randint(1, 6)
        events = [response, collected, received, repair_start, repair_end, dispatch, returned, released]
        fields = [
            "responded_at", "collected_at", "received_by_contractor_at", "repair_started_at",
            "repair_completed_at", "dispatched_back_at", "returned_at", "released_at",
        ]
        payload = {**common, "contractor_id": contractor, "response_outcome": "accepted"}
        for event_index in range(progress + 1):
            payload[fields[event_index]] = events[event_index]
        if progress >= 2:
            payload["turnaround_sla_due_at"] = turnaround_due

        # A small set of accepted but unresolved cases terminate as a competing event.
        if progress < 7 and index % 13 == 0:
            terminal_at = events[progress] + timedelta(hours=2)
            payload["case_terminal_at"] = terminal_at
            payload["case_terminal_outcome"] = "contractor_withdrew"

        record = OutsourcedServiceCaseRecord(**payload)
        cases.append(record)

        if record.repair_completed_at is not None:
            completed_by_case[case_id] = record.repair_completed_at
            if index % 3 != 0:
                cost_id = f"COST-{index + 1:04d}"
                cost_time = record.repair_completed_at + timedelta(hours=1)
                costs.append(CostEventRecord(
                    cost_event_id=cost_id,
                    occurred_at=cost_time,
                    event_type="repair",
                    amount_toman=round(rng.uniform(300_000, 1_800_000), 2),
                    quantity=1.0,
                    financial_transaction_id=f"TX-{index + 1:04d}",
                    asset_id=asset_id,
                    equipment_category=category,
                    location_id=location,
                    payer="platform" if record.channel == "owned_listing" else "independent_owner",
                    record_basis="actual_invoice",
                    source_reference=f"SYNTHETIC-INVOICE-{cost_id}",
                ))
                links.append(OutsourcedServiceCostLinkRecord(
                    service_case_id=case_id,
                    cost_event_id=cost_id,
                    link_basis="direct_source_reference",
                ))

    # Add explicit rework links only to predecessors with a completed repair.
    predecessor_ids = list(completed_by_case)[:5]
    for offset, predecessor_id in enumerate(predecessor_ids, start=1):
        predecessor = next(row for row in cases if row.service_case_id == predecessor_id)
        requested = completed_by_case[predecessor_id] + timedelta(days=5)
        if requested >= cutoff:
            continue
        case_id = f"REWORK-{offset:02d}"
        cases.append(OutsourcedServiceCaseRecord(
            service_case_id=case_id,
            asset_id=predecessor.asset_id,
            contractor_id=f"CONTRACTOR-{(offset % 4) + 1:02d}",
            equipment_category=predecessor.equipment_category,
            model_name=predecessor.model_name,
            location_id=predecessor.location_id,
            channel=predecessor.channel,
            source_reference=f"SYNTHETIC-REWORK-{case_id}",
            requested_at=requested,
            rework_of_service_case_id=predecessor_id,
            rework_classification=("workmanship" if offset % 2 else "repeat_failure"),
        ))

    metadata = ObservationMetadataRecord(
        dataset_id="mepo-0.26-outsourced-service-synthetic-v1",
        data_provenance="synthetic",
        source_system="MEPO deterministic synthetic generator",
        extraction_timestamp=datetime(2026, 7, 1, 9, 0, tzinfo=TZ),
        observation_start=date(2026, 1, 1),
        observation_end_exclusive=cutoff_date,
        timezone="Asia/Tehran",
        currency="TOMAN",
        coverage_notes="Synthetic fixtures for software verification only; not provider or market evidence.",
        prepared_by_role="research_fixture_generator",
        contains_direct_personal_identifiers=False,
    )
    return cases, costs, links, metadata


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cases, costs, links, metadata = generate_fixture()
    write_records_csv(OUT / "outsourced_service_cases.csv", cases)
    write_records_csv(OUT / "outsourced_service_cost_events.csv", costs)
    write_records_csv(OUT / "outsourced_service_cost_links.csv", links)
    (OUT / "observation_metadata.json").write_text(
        metadata.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    (OUT / "PROVENANCE.txt").write_text(
        "SYNTHETIC ONLY. These records validate parsing and estimator mechanics.\n"
        "They are not observations of any actual contractor, device, customer or market.\n",
        encoding="utf-8",
    )
    print(f"cases={len(cases)} costs={len(costs)} links={len(links)}")
    print(f"output={OUT}")


if __name__ == "__main__":
    main()
