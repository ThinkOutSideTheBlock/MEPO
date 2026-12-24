"""Descriptive empirical calibration of outsourced-service timelines.

This module estimates observed milestone durations with right censoring and
competing risks. It does not schedule, assign, execute, or optimize contractor
repair work.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timezone
from dataclasses import dataclass
from hashlib import sha256
import json
from math import ceil
from statistics import mean, median
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from mepo.estimation.outsourced_service_contracts import (
    OutsourcedServiceCaseRecord,
    OutsourcedServiceObservationDataset,
)
from mepo.schemas.contracts import NonNegativeFinite, UnitInterval


ServiceStage = Literal[
    "response_delay",
    "handover_delay",
    "outbound_transit",
    "contractor_queue",
    "repair_duration",
    "contractor_post_repair_delay",
    "return_transit",
    "release_delay",
    "contractor_turnaround",
    "end_to_end_unavailability",
]

CaseGroupDimension = Literal[
    "overall",
    "channel",
    "contractor_id",
    "equipment_category",
    "model_name",
    "location_id",
]

CostGroupDimension = Literal[
    "overall",
    "channel",
    "contractor_id",
    "equipment_category",
    "model_name",
    "location_id",
    "event_type",
    "payer",
]

SLAMeasure = Literal["response", "contractor_turnaround"]

_CASE_GROUP_DIMENSIONS = (
    "channel",
    "contractor_id",
    "equipment_category",
    "model_name",
    "location_id",
)

_COST_GROUP_DIMENSIONS = (
    *_CASE_GROUP_DIMENSIONS,
    "event_type",
    "payer",
)

_STAGE_SPECS: tuple[tuple[ServiceStage, str, str], ...] = (
    ("response_delay", "requested_at", "responded_at"),
    ("handover_delay", "responded_at", "collected_at"),
    ("outbound_transit", "collected_at", "received_by_contractor_at"),
    ("contractor_queue", "received_by_contractor_at", "repair_started_at"),
    ("repair_duration", "repair_started_at", "repair_completed_at"),
    ("contractor_post_repair_delay", "repair_completed_at", "dispatched_back_at"),
    ("return_transit", "dispatched_back_at", "returned_at"),
    ("release_delay", "returned_at", "released_at"),
    ("contractor_turnaround", "received_by_contractor_at", "dispatched_back_at"),
    ("end_to_end_unavailability", "requested_at", "released_at"),
)


class AalenJohansenStep(BaseModel):
    """One event-time step in a two-outcome Aalen-Johansen estimator."""

    model_config = ConfigDict(extra="forbid")

    duration_hours: NonNegativeFinite
    at_risk: int = Field(ge=1)
    completed_events: int = Field(ge=0)
    competing_events: int = Field(ge=0)
    right_censored: int = Field(ge=0)
    completion_cumulative_incidence: UnitInterval
    competing_cumulative_incidence: UnitInterval

    @model_validator(mode="after")
    def validate_step(self):
        removed = self.completed_events + self.competing_events + self.right_censored
        if removed > self.at_risk:
            raise ValueError("events and censoring cannot exceed the risk set")
        if (
            self.completion_cumulative_incidence
            + self.competing_cumulative_incidence
            > 1.0 + 1e-9
        ):
            raise ValueError("cumulative incidences cannot sum to more than one")
        return self


class OutsourcedServiceStageEstimate(BaseModel):
    """Completion incidence and time quantiles for one stage and one group."""

    model_config = ConfigDict(extra="forbid")

    stage: ServiceStage
    group_dimension: CaseGroupDimension
    group_value: str | None = None

    observations_entered: int = Field(ge=1)
    completed_events: int = Field(ge=0)
    competing_events: int = Field(ge=0)
    right_censored: int = Field(ge=0)

    completion_cif_at_max_observed_follow_up: UnitInterval
    competing_cif_at_max_observed_follow_up: UnitInterval
    completion_cif_p50_hours: NonNegativeFinite | None
    completion_cif_p90_hours: NonNegativeFinite | None

    estimator: str = "aalen_johansen_with_right_censoring"
    cumulative_incidence_curve: list[AalenJohansenStep]

    @model_validator(mode="after")
    def validate_summary(self):
        if (
            self.completed_events + self.competing_events + self.right_censored
            != self.observations_entered
        ):
            raise ValueError("stage outcome counts must sum to observations_entered")

        if not self.cumulative_incidence_curve:
            raise ValueError("cumulative_incidence_curve cannot be empty")

        times = [step.duration_hours for step in self.cumulative_incidence_curve]
        if times != sorted(set(times)):
            raise ValueError("survival-curve times must be strictly increasing")

        completion = [
            step.completion_cumulative_incidence for step in self.cumulative_incidence_curve
        ]
        competing = [
            step.competing_cumulative_incidence for step in self.cumulative_incidence_curve
        ]

        if any(b + 1e-10 < a for a, b in zip(completion, completion[1:])):
            raise ValueError("completion cumulative incidence cannot decrease")
        if any(b + 1e-10 < a for a, b in zip(competing, competing[1:])):
            raise ValueError("competing cumulative incidence cannot decrease")

        last = self.cumulative_incidence_curve[-1]
        if abs(
            last.completion_cumulative_incidence
            - self.completion_cif_at_max_observed_follow_up
        ) > 1e-9:
            raise ValueError("final completion probability does not match the curve")
        if abs(
            last.competing_cumulative_incidence
            - self.competing_cif_at_max_observed_follow_up
        ) > 1e-9:
            raise ValueError("final competing probability does not match the curve")

        return self


class OutsourcedServiceSLASummary(BaseModel):
    """Deadline performance, keeping unresolved and terminated cases separate."""

    model_config = ConfigDict(extra="forbid")

    measure: SLAMeasure
    group_dimension: CaseGroupDimension
    group_value: str | None = None

    cases_with_deadline: int = Field(ge=1)
    observed_outcomes: int = Field(ge=0)
    met_deadline: int = Field(ge=0)
    breached_deadline: int = Field(ge=0)
    pending_overdue_at_cutoff: int = Field(ge=0)
    pending_not_yet_due_at_cutoff: int = Field(ge=0)
    terminated_before_completion: int = Field(ge=0)

    observed_on_time_rate: UnitInterval | None

    @model_validator(mode="after")
    def validate_counts(self):
        if self.met_deadline + self.breached_deadline != self.observed_outcomes:
            raise ValueError("met and breached counts must sum to observed_outcomes")

        total = (
            self.observed_outcomes
            + self.pending_overdue_at_cutoff
            + self.pending_not_yet_due_at_cutoff
            + self.terminated_before_completion
        )
        if total != self.cases_with_deadline:
            raise ValueError("SLA disposition counts must sum to cases_with_deadline")

        expected = (
            self.met_deadline / self.observed_outcomes
            if self.observed_outcomes
            else None
        )
        if expected is None:
            if self.observed_on_time_rate is not None:
                raise ValueError("rate must be None when no deadline outcome is observed")
        elif self.observed_on_time_rate is None or abs(
            self.observed_on_time_rate - expected
        ) > 1e-9:
            raise ValueError("observed_on_time_rate has an incorrect denominator")

        return self


class OutsourcedServiceCostDataQuality(BaseModel):
    model_config = ConfigDict(extra="forbid")

    linked_cost_event_count: int = Field(ge=0)
    unlinked_cost_event_count: int = Field(ge=0)
    included_actual_cost_record_count: int = Field(ge=0)
    excluded_estimate_record_count: int = Field(ge=0)
    excluded_missing_transaction_id_count: int = Field(ge=0)
    excluded_duplicate_transaction_record_count: int = Field(ge=0)
    duplicate_transaction_id_count: int = Field(ge=0)


class OutsourcedServiceCostDistribution(BaseModel):
    """Distribution of observed eligible actual cost totals across cases."""

    model_config = ConfigDict(extra="forbid")

    group_dimension: CostGroupDimension
    group_value: str | None = None

    cost_event_count: int = Field(ge=1)
    cases_with_eligible_cost: int = Field(ge=1)
    total_actual_cost_toman: NonNegativeFinite
    mean_case_cost_toman: NonNegativeFinite
    median_case_cost_toman: NonNegativeFinite
    p90_case_cost_toman: NonNegativeFinite
    minimum_case_cost_toman: NonNegativeFinite
    maximum_case_cost_toman: NonNegativeFinite


class OutsourcedServiceReworkSummary(BaseModel):
    """Counts of explicitly linked rework cases, not an exposure-adjusted rate."""

    model_config = ConfigDict(extra="forbid")

    cases_with_rework_link: int = Field(ge=0)
    unique_predecessor_cases: int = Field(ge=0)
    workmanship_rework_cases: int = Field(ge=0)
    incomplete_repair_rework_cases: int = Field(ge=0)
    repeat_failure_cases: int = Field(ge=0)
    other_or_unknown_rework_cases: int = Field(ge=0)
    confirmed_rework_cases: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_rework_counts(self):
        total = (
            self.workmanship_rework_cases
            + self.incomplete_repair_rework_cases
            + self.repeat_failure_cases
            + self.other_or_unknown_rework_cases
        )
        if total != self.cases_with_rework_link:
            raise ValueError("rework classification counts must sum to cases_with_rework_link")
        if self.confirmed_rework_cases != (
            self.workmanship_rework_cases + self.incomplete_repair_rework_cases
        ):
            raise ValueError("confirmed rework includes workmanship and incomplete repair only")
        if self.unique_predecessor_cases > self.cases_with_rework_link:
            raise ValueError("unique predecessor count cannot exceed rework case count")
        return self


class OutsourcedServiceCalibrationReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_name: str = "descriptive_outsourced_service_calibration"
    model_version: str = "0.26.0-dev"

    dataset_id: str
    data_provenance: Literal["observed", "mixed", "synthetic"]
    source_system: str
    coverage_notes: str

    observation_start: str
    observation_end_exclusive_at: str

    input_data_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    minimum_group_count: int = Field(ge=1)

    case_count: int = Field(ge=1)
    accepted_response_cases: int = Field(ge=0)
    rejected_response_cases: int = Field(ge=0)
    no_response_cases: int = Field(ge=0)
    released_cases: int = Field(ge=0)
    terminal_cases: int = Field(ge=0)

    stage_estimates: list[OutsourcedServiceStageEstimate]
    sla_summaries: list[OutsourcedServiceSLASummary]
    cost_data_quality: OutsourcedServiceCostDataQuality
    cost_distributions: list[OutsourcedServiceCostDistribution]
    rework_summary: OutsourcedServiceReworkSummary

    warnings: list[str] = Field(default_factory=list)


@dataclass(frozen=True)
class _StageObservation:
    duration_hours: float
    outcome: Literal["completed", "competing", "censored"]


def _stable_sha256(payload: object) -> str:
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


def _partition_cases(
    cases: list[OutsourcedServiceCaseRecord],
    dimension: str,
) -> list[tuple[str | None, list[OutsourcedServiceCaseRecord]]]:
    if dimension == "overall":
        return [(None, cases)]

    grouped: dict[str | None, list[OutsourcedServiceCaseRecord]] = defaultdict(list)
    for case in cases:
        grouped[getattr(case, dimension)].append(case)

    return [
        (value, grouped[value])
        for value in sorted(grouped, key=lambda item: (item is not None, item or ""))
    ]


def _stage_observation(
    case: OutsourcedServiceCaseRecord,
    stage: ServiceStage,
    cutoff,
) -> _StageObservation | None:
    spec = next(item for item in _STAGE_SPECS if item[0] == stage)
    _, origin_field, endpoint_field = spec

    # Only accepted cases enter the post-response handover stage.
    if stage == "handover_delay" and case.response_outcome != "accepted":
        return None

    origin = getattr(case, origin_field)
    if origin is None:
        return None

    endpoint = getattr(case, endpoint_field)
    competing_at = case.case_terminal_at

    # A rejected response is a competing event for end-to-end release,
    # but remains an observed response in the response-delay estimator.
    if stage == "end_to_end_unavailability" and case.response_outcome == "rejected":
        endpoint = None
        competing_at = case.responded_at

    if endpoint is not None:
        end = endpoint
        outcome: Literal["completed", "competing", "censored"] = "completed"
    elif competing_at is not None:
        end = competing_at
        outcome = "competing"
    else:
        end = cutoff
        outcome = "censored"

    duration = (
        end.astimezone(timezone.utc) - origin.astimezone(timezone.utc)
    ).total_seconds() / 3600.0
    if duration < -1e-10:
        raise ValueError(
            f"negative duration for {case.service_case_id} in stage {stage}"
        )

    return _StageObservation(max(0.0, duration), outcome)


def _aalen_johansen(
    observations: list[_StageObservation],
) -> tuple[list[AalenJohansenStep], float | None, float | None]:
    if not observations:
        raise ValueError("Aalen-Johansen requires at least one observation")

    survival = 1.0
    completion_cif = 0.0
    competing_cif = 0.0
    at_risk = len(observations)

    event_times = sorted({row.duration_hours for row in observations})
    curve: list[AalenJohansenStep] = []

    for event_time in event_times:
        completed = sum(
            row.duration_hours == event_time and row.outcome == "completed"
            for row in observations
        )
        competing = sum(
            row.duration_hours == event_time and row.outcome == "competing"
            for row in observations
        )
        censored = sum(
            row.duration_hours == event_time and row.outcome == "censored"
            for row in observations
        )

        if at_risk < 1 or completed + competing + censored > at_risk:
            raise ValueError("invalid risk set in Aalen-Johansen estimator")

        # Both event types are evaluated against the same pre-event risk set.
        completion_cif += survival * completed / at_risk
        competing_cif += survival * competing / at_risk
        survival *= 1.0 - (completed + competing) / at_risk

        # Floating-point accumulation can exceed the probability simplex by
        # a few ulps (for example 1.0000000000000004). Preserve the exact
        # Aalen-Johansen proportions while enforcing valid probability bounds.
        total_cif = completion_cif + competing_cif
        if total_cif > 1.0:
            completion_cif /= total_cif
            competing_cif /= total_cif
        completion_cif = min(1.0, max(0.0, completion_cif))
        competing_cif = min(1.0, max(0.0, competing_cif))

        curve.append(
            AalenJohansenStep(
                duration_hours=event_time,
                at_risk=at_risk,
                completed_events=completed,
                competing_events=competing,
                right_censored=censored,
                completion_cumulative_incidence=completion_cif,
                competing_cumulative_incidence=competing_cif,
            )
        )

        at_risk -= completed + competing + censored

    def quantile(probability: float) -> float | None:
        for step in curve:
            if step.completion_cumulative_incidence + 1e-12 >= probability:
                return step.duration_hours
        return None

    return curve, quantile(0.50), quantile(0.90)


def _estimate_stage_group(
    cases: list[OutsourcedServiceCaseRecord],
    *,
    stage: ServiceStage,
    dimension: CaseGroupDimension,
    group_value: str | None,
    cutoff,
) -> OutsourcedServiceStageEstimate | None:
    observations = [
        row
        for case in cases
        if (row := _stage_observation(case, stage, cutoff)) is not None
    ]

    if not observations:
        return None

    curve, p50, p90 = _aalen_johansen(observations)
    completed = sum(row.outcome == "completed" for row in observations)
    competing = sum(row.outcome == "competing" for row in observations)
    censored = sum(row.outcome == "censored" for row in observations)

    return OutsourcedServiceStageEstimate(
        stage=stage,
        group_dimension=dimension,
        group_value=group_value,
        observations_entered=len(observations),
        completed_events=completed,
        competing_events=competing,
        right_censored=censored,
        completion_cif_at_max_observed_follow_up=curve[-1].completion_cumulative_incidence,
        competing_cif_at_max_observed_follow_up=curve[-1].competing_cumulative_incidence,
        completion_cif_p50_hours=p50,
        completion_cif_p90_hours=p90,
        cumulative_incidence_curve=curve,
    )


def _sla_group_summary(
    cases: list[OutsourcedServiceCaseRecord],
    *,
    measure: SLAMeasure,
    dimension: CaseGroupDimension,
    group_value: str | None,
    cutoff,
) -> OutsourcedServiceSLASummary | None:
    if measure == "response":
        eligible = [case for case in cases if case.response_sla_due_at is not None]
    else:
        eligible = [case for case in cases if case.turnaround_sla_due_at is not None]

    if not eligible:
        return None

    met = 0
    breached = 0
    pending_overdue = 0
    pending_not_due = 0
    terminated = 0

    for case in eligible:
        if measure == "response":
            deadline = case.response_sla_due_at
            observed = case.responded_at
        else:
            deadline = case.turnaround_sla_due_at
            observed = case.dispatched_back_at

        assert deadline is not None

        if observed is not None:
            if observed.astimezone(timezone.utc) <= deadline.astimezone(timezone.utc):
                met += 1
            else:
                breached += 1
        elif case.case_terminal_at is not None:
            # A terminal event after the deadline does not erase an SLA breach.
            if case.case_terminal_at.astimezone(timezone.utc) >= deadline.astimezone(timezone.utc):
                breached += 1
            else:
                terminated += 1
        elif cutoff.astimezone(timezone.utc) > deadline.astimezone(timezone.utc):
            pending_overdue += 1
        else:
            pending_not_due += 1

    observed_count = met + breached
    rate = met / observed_count if observed_count else None

    return OutsourcedServiceSLASummary(
        measure=measure,
        group_dimension=dimension,
        group_value=group_value,
        cases_with_deadline=len(eligible),
        observed_outcomes=observed_count,
        met_deadline=met,
        breached_deadline=breached,
        pending_overdue_at_cutoff=pending_overdue,
        pending_not_yet_due_at_cutoff=pending_not_due,
        terminated_before_completion=terminated,
        observed_on_time_rate=rate,
    )


def _nearest_rank(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    index = max(0, ceil(probability * len(ordered)) - 1)
    return ordered[index]


def _cost_group_value(case, cost, dimension: str):
    if dimension == "overall":
        return None
    if dimension in {"event_type", "payer"}:
        return getattr(cost, dimension)
    return getattr(case, dimension)


def _cost_distributions(
    dataset: OutsourcedServiceObservationDataset,
) -> tuple[
    OutsourcedServiceCostDataQuality,
    list[OutsourcedServiceCostDistribution],
]:
    cases_by_id = {case.service_case_id: case for case in dataset.service_cases}
    costs_by_id = {cost.cost_event_id: cost for cost in dataset.cost_events}

    links_by_cost_id = {
        link.cost_event_id: link.service_case_id for link in dataset.cost_links
    }
    linked_ids = set(links_by_cost_id)

    transaction_counts = Counter(
        cost.financial_transaction_id
        for cost in dataset.cost_events
        if cost.financial_transaction_id is not None
    )
    duplicate_transaction_ids = {
        transaction_id
        for transaction_id, count in transaction_counts.items()
        if count > 1
    }

    included: list[tuple[OutsourcedServiceCaseRecord, object]] = []
    excluded_estimate = 0
    excluded_missing_transaction = 0
    excluded_duplicate_transaction = 0

    for cost_id in sorted(linked_ids):
        cost = costs_by_id[cost_id]

        if cost.record_basis == "estimate":
            excluded_estimate += 1
            continue

        if cost.financial_transaction_id is None:
            excluded_missing_transaction += 1
            continue

        if cost.financial_transaction_id in duplicate_transaction_ids:
            excluded_duplicate_transaction += 1
            continue

        case = cases_by_id[links_by_cost_id[cost_id]]
        included.append((case, cost))

    quality = OutsourcedServiceCostDataQuality(
        linked_cost_event_count=len(linked_ids),
        unlinked_cost_event_count=len(dataset.cost_events) - len(linked_ids),
        included_actual_cost_record_count=len(included),
        excluded_estimate_record_count=excluded_estimate,
        excluded_missing_transaction_id_count=excluded_missing_transaction,
        excluded_duplicate_transaction_record_count=excluded_duplicate_transaction,
        duplicate_transaction_id_count=len(duplicate_transaction_ids),
    )

    if not included:
        return quality, []

    summaries: list[OutsourcedServiceCostDistribution] = []

    dimensions = ("overall", *_COST_GROUP_DIMENSIONS)
    for dimension in dimensions:
        grouped: dict[str | None, list[tuple[OutsourcedServiceCaseRecord, object]]] = defaultdict(list)

        for case, cost in included:
            value = _cost_group_value(case, cost, dimension)
            grouped[value].append((case, cost))

        for group_value in sorted(
            grouped,
            key=lambda item: (item is not None, item or ""),
        ):
            rows = grouped[group_value]
            case_totals: dict[str, float] = defaultdict(float)

            for case, cost in rows:
                # amount_toman is used as recorded. The current generic cost
                # contract does not define whether it is unit-priced or total.
                case_totals[case.service_case_id] += float(cost.amount_toman)

            totals = list(case_totals.values())

            summaries.append(
                OutsourcedServiceCostDistribution(
                    group_dimension=dimension,
                    group_value=group_value,
                    cost_event_count=len(rows),
                    cases_with_eligible_cost=len(totals),
                    total_actual_cost_toman=sum(totals),
                    mean_case_cost_toman=mean(totals),
                    median_case_cost_toman=median(totals),
                    p90_case_cost_toman=_nearest_rank(totals, 0.90),
                    minimum_case_cost_toman=min(totals),
                    maximum_case_cost_toman=max(totals),
                )
            )

    return quality, summaries


def _rework_summary(
    cases: list[OutsourcedServiceCaseRecord],
) -> OutsourcedServiceReworkSummary:
    linked = [case for case in cases if case.rework_of_service_case_id is not None]

    workmanship = sum(case.rework_classification == "workmanship" for case in linked)
    incomplete = sum(case.rework_classification == "incomplete_repair" for case in linked)
    repeat_failure = sum(case.rework_classification == "repeat_failure" for case in linked)
    other = sum(case.rework_classification == "other_or_unknown" for case in linked)

    return OutsourcedServiceReworkSummary(
        cases_with_rework_link=len(linked),
        unique_predecessor_cases=len(
            {case.rework_of_service_case_id for case in linked}
        ),
        workmanship_rework_cases=workmanship,
        incomplete_repair_rework_cases=incomplete,
        repeat_failure_cases=repeat_failure,
        other_or_unknown_rework_cases=other,
        confirmed_rework_cases=workmanship + incomplete,
    )


def estimate_outsourced_service_calibration(
    dataset: OutsourcedServiceObservationDataset,
    *,
    minimum_group_count: int = 30,
) -> OutsourcedServiceCalibrationReport:
    """Estimate observed outsourced-service timing, SLA, cost, and rework metrics.

    Aalen-Johansen completion quantiles are defined from the cumulative
    incidence of the target milestone in the presence of competing events.
    A p50 or p90 is None when the corresponding cumulative incidence is not
    reached within observed support.
    """
    if (
        isinstance(minimum_group_count, bool)
        or not isinstance(minimum_group_count, int)
        or minimum_group_count < 1
    ):
        raise ValueError("minimum_group_count must be a positive integer")

    cases = dataset.service_cases
    cutoff = dataset.observation_end_exclusive_at

    stage_estimates: list[OutsourcedServiceStageEstimate] = []
    sla_summaries: list[OutsourcedServiceSLASummary] = []
    warnings = [
        "Estimates are descriptive associations, not causal contractor effects.",
        "Aalen-Johansen estimates rely on non-informative right censoring within each reported group.",
        "Group-specific cumulative incidences are not contractor rankings; follow-up and case mix may differ.",
        "Rework outputs are explicit observed counts, not follow-up-adjusted rework rates.",
        "No contractor capacity, technician assignment, queue, or repair execution is optimized.",
    ]

    dimensions = ("overall", *_CASE_GROUP_DIMENSIONS)

    for stage, _, _ in _STAGE_SPECS:
        for dimension in dimensions:
            for group_value, subset in _partition_cases(cases, dimension):
                estimate = _estimate_stage_group(
                    subset,
                    stage=stage,
                    dimension=dimension,
                    group_value=group_value,
                    cutoff=cutoff,
                )
                if estimate is None:
                    continue

                stage_estimates.append(estimate)
                if estimate.observations_entered < minimum_group_count:
                    warnings.append(
                        f"Small stage group: stage={stage}, "
                        f"{dimension}={group_value!r}, "
                        f"n={estimate.observations_entered}; interpret cautiously."
                    )

    for measure in ("response", "contractor_turnaround"):
        for dimension in dimensions:
            for group_value, subset in _partition_cases(cases, dimension):
                summary = _sla_group_summary(
                    subset,
                    measure=measure,
                    dimension=dimension,
                    group_value=group_value,
                    cutoff=cutoff,
                )
                if summary is not None:
                    sla_summaries.append(summary)

    cost_quality, cost_distributions = _cost_distributions(dataset)
    rework = _rework_summary(cases)

    if cost_quality.excluded_estimate_record_count:
        warnings.append("Estimated cost records are excluded from actual-cost distributions.")
    if cost_quality.excluded_missing_transaction_id_count:
        warnings.append(
            "Actual cost records without financial_transaction_id are excluded because "
            "duplicate accounting representations cannot be checked reliably."
        )
    if cost_quality.excluded_duplicate_transaction_record_count:
        warnings.append(
            "All linked actual cost records with repeated financial_transaction_id values "
            "are excluded; the generic cost contract has no allocation-share semantics."
        )
    if cost_quality.included_actual_cost_record_count:
        warnings.append(
            "Cost amounts are reported as recorded; quantity is not applied because "
            "CostEventRecord does not define amount_toman as unit price or line total."
        )
        warnings.append(
            "Transaction-ID deduplication cannot detect duplicate representations that "
            "use different transaction IDs."
        )
    else:
        warnings.append("No linked actual cost records were eligible for cost distributions.")

    canonical_input = dataset.model_dump(mode="json")
    config = {"minimum_group_count": minimum_group_count}

    return OutsourcedServiceCalibrationReport(
        dataset_id=dataset.metadata.dataset_id,
        data_provenance=dataset.metadata.data_provenance,
        source_system=dataset.metadata.source_system,
        coverage_notes=dataset.metadata.coverage_notes,
        observation_start=dataset.metadata.observation_start.isoformat(),
        observation_end_exclusive_at=cutoff.isoformat(),
        input_data_sha256=_stable_sha256(canonical_input),
        config_sha256=_stable_sha256(config),
        minimum_group_count=minimum_group_count,
        case_count=len(cases),
        accepted_response_cases=sum(case.response_outcome == "accepted" for case in cases),
        rejected_response_cases=sum(case.response_outcome == "rejected" for case in cases),
        no_response_cases=sum(case.responded_at is None for case in cases),
        released_cases=sum(case.released_at is not None for case in cases),
        terminal_cases=sum(case.case_terminal_at is not None for case in cases),
        stage_estimates=stage_estimates,
        sla_summaries=sla_summaries,
        cost_data_quality=cost_quality,
        cost_distributions=cost_distributions,
        rework_summary=rework,
        warnings=warnings,
    )
