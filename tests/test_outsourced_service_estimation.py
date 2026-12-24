from datetime import date, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from mepo.estimation.contracts import CostEventRecord, ObservationMetadataRecord
from mepo.estimation.outsourced_service import (
    _StageObservation,
    _aalen_johansen,
    estimate_outsourced_service_calibration,
)
from mepo.estimation.outsourced_service_contracts import (
    OutsourcedServiceCaseRecord,
    OutsourcedServiceCostLinkRecord,
    OutsourcedServiceObservationDataset,
)


UTC = timezone.utc
T0 = datetime(2026, 1, 1, 8, 0, tzinfo=UTC)
CUTOFF = datetime(2026, 1, 5, 0, 0, tzinfo=UTC)


def _case(service_case_id: str, **overrides) -> OutsourcedServiceCaseRecord:
    payload = {
        "service_case_id": service_case_id,
        "asset_id": f"ASSET-{service_case_id}",
        "contractor_id": "CONTRACTOR-1",
        "equipment_category": "oxygen_concentrator",
        "model_name": "MODEL-A",
        "location_id": "ZONE-A",
        "channel": "owned_listing",
        "source_reference": f"SOURCE-{service_case_id}",
        "requested_at": T0,
    }
    payload.update(overrides)
    return OutsourcedServiceCaseRecord(**payload)


def _base_cases():
    case_a = _case(
        "A",
        asset_id="ASSET-A",
        requested_at=T0,
        responded_at=T0 + timedelta(hours=1),
        response_outcome="accepted",
        collected_at=T0 + timedelta(hours=2),
        received_by_contractor_at=T0 + timedelta(hours=3),
        repair_started_at=T0 + timedelta(hours=4),
        repair_completed_at=T0 + timedelta(days=1, hours=1),
        dispatched_back_at=T0 + timedelta(days=1, hours=2),
        returned_at=T0 + timedelta(days=1, hours=4),
        released_at=T0 + timedelta(days=1, hours=6),
        response_sla_due_at=T0 + timedelta(hours=2),
        turnaround_sla_due_at=T0 + timedelta(days=1, hours=3),
    )

    case_b = _case(
        "B",
        requested_at=T0 + timedelta(minutes=30),
        responded_at=T0 + timedelta(hours=1, minutes=30),
        response_outcome="accepted",
        collected_at=T0 + timedelta(hours=2, minutes=30),
        received_by_contractor_at=T0 + timedelta(hours=3, minutes=30),
        repair_started_at=T0 + timedelta(hours=5, minutes=30),
        response_sla_due_at=T0 + timedelta(hours=2, minutes=30),
        turnaround_sla_due_at=T0 + timedelta(days=1, hours=4),
    )

    case_c = _case(
        "C",
        responded_at=T0 + timedelta(hours=4),
        response_outcome="rejected",
        response_sla_due_at=T0 + timedelta(hours=2),
    )

    case_d = _case(
        "D",
        case_terminal_at=T0 + timedelta(hours=3),
        case_terminal_outcome="cancelled_by_platform",
        response_sla_due_at=T0 + timedelta(hours=2),
    )

    case_e = _case(
        "E",
        case_terminal_at=T0 + timedelta(hours=1, minutes=30),
        case_terminal_outcome="cancelled_by_requester",
        response_sla_due_at=T0 + timedelta(hours=2),
    )

    case_f = _case(
        "F",
        response_sla_due_at=CUTOFF + timedelta(days=1),
    )

    return [case_a, case_b, case_c, case_d, case_e, case_f]


def _metadata():
    return ObservationMetadataRecord(
        dataset_id="OUTSOURCED-SERVICE-TEST",
        data_provenance="synthetic",
        source_system="unit-test",
        extraction_timestamp=CUTOFF + timedelta(hours=1),
        observation_start=date(2026, 1, 1),
        observation_end_exclusive=date(2026, 1, 5),
        timezone="UTC",
        coverage_notes="Deterministic unit-test fixture only.",
        prepared_by_role="research",
        contains_direct_personal_identifiers=False,
    )


def _dataset(cases=None, costs=None, links=None):
    return OutsourcedServiceObservationDataset(
        metadata=_metadata(),
        observation_end_exclusive_at=CUTOFF,
        service_cases=cases if cases is not None else _base_cases(),
        cost_events=costs or [],
        cost_links=links or [],
    )


def _cost(
    cost_id,
    amount,
    transaction_id,
    *,
    basis="actual_invoice",
    asset_id="ASSET-A",
):
    return CostEventRecord(
        cost_event_id=cost_id,
        occurred_at=T0 + timedelta(days=1, hours=8),
        event_type="repair",
        amount_toman=amount,
        financial_transaction_id=transaction_id,
        asset_id=asset_id,
        payer="platform",
        record_basis=basis,
        source_reference=f"INVOICE-{cost_id}",
    )


def test_aalen_johansen_competing_risks_and_tied_censoring():
    observations = [
        _StageObservation(1.0, "completed"),
        _StageObservation(2.0, "completed"),
        _StageObservation(2.0, "competing"),
        _StageObservation(2.0, "censored"),
        _StageObservation(3.0, "completed"),
    ]

    curve, p50, p90 = _aalen_johansen(observations)

    assert len(curve) == 3

    # At t=1: one of five completes.
    assert curve[0].at_risk == 5
    assert curve[0].completed_events == 1
    assert curve[0].completion_cumulative_incidence == pytest.approx(0.2)

    # At t=2: one completion, one competing event, one censoring.
    # All three are evaluated against the same pre-event risk set of four.
    assert curve[1].at_risk == 4
    assert curve[1].completed_events == 1
    assert curve[1].competing_events == 1
    assert curve[1].right_censored == 1
    assert curve[1].completion_cumulative_incidence == pytest.approx(0.4)
    assert curve[1].competing_cumulative_incidence == pytest.approx(0.2)

    # At t=3, the remaining subject completes.
    assert curve[2].at_risk == 1
    assert curve[2].completion_cumulative_incidence == pytest.approx(0.8)
    assert curve[2].competing_cumulative_incidence == pytest.approx(0.2)

    assert p50 == pytest.approx(3.0)
    assert p90 is None


def test_response_and_end_to_end_use_different_competing_event_semantics():
    report = estimate_outsourced_service_calibration(
        _dataset(),
        minimum_group_count=1,
    )

    response = next(
        row for row in report.stage_estimates
        if row.stage == "response_delay" and row.group_dimension == "overall"
    )
    assert response.observations_entered == 6
    assert response.completed_events == 3  # Two acceptances and one rejection.
    assert response.competing_events == 2  # Two cancellations before response.
    assert response.right_censored == 1  # Still pending at cutoff.

    end_to_end = next(
        row for row in report.stage_estimates
        if row.stage == "end_to_end_unavailability"
        and row.group_dimension == "overall"
    )
    assert end_to_end.observations_entered == 6
    assert end_to_end.completed_events == 1
    assert end_to_end.competing_events == 3  # Rejection plus two cancellations.
    assert end_to_end.right_censored == 2

    turnaround = next(
        row for row in report.stage_estimates
        if row.stage == "contractor_turnaround"
        and row.group_dimension == "overall"
    )
    assert turnaround.observations_entered == 2
    assert turnaround.completed_events == 1
    assert turnaround.right_censored == 1


def test_sla_counts_late_cancellation_as_breach_and_early_cancellation_separately():
    report = estimate_outsourced_service_calibration(
        _dataset(),
        minimum_group_count=1,
    )

    response_sla = next(
        row for row in report.sla_summaries
        if row.measure == "response" and row.group_dimension == "overall"
    )

    assert response_sla.cases_with_deadline == 6
    assert response_sla.observed_outcomes == 4
    assert response_sla.met_deadline == 2
    assert response_sla.breached_deadline == 2
    assert response_sla.terminated_before_completion == 1
    assert response_sla.pending_not_yet_due_at_cutoff == 1
    assert response_sla.pending_overdue_at_cutoff == 0
    assert response_sla.observed_on_time_rate == pytest.approx(0.5)

    turnaround_sla = next(
        row for row in report.sla_summaries
        if row.measure == "contractor_turnaround"
        and row.group_dimension == "overall"
    )

    assert turnaround_sla.cases_with_deadline == 2
    assert turnaround_sla.met_deadline == 1
    assert turnaround_sla.pending_overdue_at_cutoff == 1
    assert turnaround_sla.breached_deadline == 0


def test_costs_exclude_estimates_missing_transaction_ids_and_duplicate_transactions():
    costs = [
        _cost("COST-1", 1000, "TX-1", basis="actual_invoice"),
        _cost("COST-2", 1000, "TX-1", basis="accounting_record"),
        _cost("COST-3", 300, "TX-2", basis="actual_cash_payment"),
        _cost("COST-4", 400, "TX-3", basis="estimate"),
        _cost("COST-5", 500, None, basis="actual_invoice"),
        _cost("COST-6", 700, "TX-6", basis="actual_invoice"),
    ]

    links = [
        OutsourcedServiceCostLinkRecord(
            service_case_id="A",
            cost_event_id=cost_id,
            link_basis="direct_source_reference",
        )
        for cost_id in ("COST-1", "COST-2", "COST-3", "COST-4", "COST-5")
    ]

    report = estimate_outsourced_service_calibration(
        _dataset(costs=costs, links=links),
        minimum_group_count=1,
    )

    quality = report.cost_data_quality
    assert quality.linked_cost_event_count == 5
    assert quality.unlinked_cost_event_count == 1
    assert quality.included_actual_cost_record_count == 1
    assert quality.excluded_estimate_record_count == 1
    assert quality.excluded_missing_transaction_id_count == 1
    assert quality.excluded_duplicate_transaction_record_count == 2
    assert quality.duplicate_transaction_id_count == 1

    overall = next(
        row for row in report.cost_distributions
        if row.group_dimension == "overall"
    )
    assert overall.cost_event_count == 1
    assert overall.cases_with_eligible_cost == 1
    assert overall.total_actual_cost_toman == pytest.approx(300)
    assert overall.mean_case_cost_toman == pytest.approx(300)


def test_explicit_rework_is_counted_without_inference():
    cases = _base_cases()
    predecessor = cases[0]

    rework_case = _case(
        "REWORK-1",
        asset_id=predecessor.asset_id,
        requested_at=predecessor.repair_completed_at + timedelta(hours=1),
        rework_of_service_case_id=predecessor.service_case_id,
        rework_classification="workmanship",
    )

    report = estimate_outsourced_service_calibration(
        _dataset(cases=cases + [rework_case]),
        minimum_group_count=1,
    )

    summary = report.rework_summary
    assert summary.cases_with_rework_link == 1
    assert summary.unique_predecessor_cases == 1
    assert summary.workmanship_rework_cases == 1
    assert summary.confirmed_rework_cases == 1
    assert summary.repeat_failure_cases == 0


def test_contract_rejects_milestones_that_are_out_of_order_in_utc():
    request_time = datetime(
        2026, 1, 1, 10, 0,
        tzinfo=timezone(timedelta(hours=3, minutes=30)),
    )
    earlier_response = datetime(
        2026, 1, 1, 10, 0,
        tzinfo=timezone(timedelta(hours=4, minutes=30)),
    )

    with pytest.raises(ValidationError, match="responded_at cannot precede requested_at"):
        _case(
            "BAD-UTC",
            requested_at=request_time,
            responded_at=earlier_response,
            response_outcome="accepted",
        )


def test_exclusive_observation_cutoff_rejects_event_at_cutoff():
    case = _case(
        "AT-CUTOFF",
        responded_at=CUTOFF,
        response_outcome="accepted",
    )

    with pytest.raises(ValidationError, match="responded_at must be before"):
        _dataset(cases=[case])


def test_dataset_hash_is_deterministic():
    first = estimate_outsourced_service_calibration(
        _dataset(),
        minimum_group_count=1,
    )
    second = estimate_outsourced_service_calibration(
        _dataset(),
        minimum_group_count=1,
    )

    assert first.input_data_sha256 == second.input_data_sha256
    assert first.config_sha256 == second.config_sha256


def test_minimum_group_count_must_be_a_positive_integer():
    with pytest.raises(ValueError, match="minimum_group_count must be a positive integer"):
        estimate_outsourced_service_calibration(_dataset(), minimum_group_count=0)

    with pytest.raises(ValueError, match="minimum_group_count must be a positive integer"):
        estimate_outsourced_service_calibration(_dataset(), minimum_group_count=True)
