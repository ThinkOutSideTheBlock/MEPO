"""Canonical empirical contracts for outsourced-service calibration.

These records describe observed contractor-service events. They do not
represent contractor scheduling, capacity allocation, or repair execution.
"""
from __future__ import annotations

from datetime import datetime, time, timezone
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field, field_validator, model_validator

from mepo.estimation.contracts import (
    CostEventRecord,
    EstimationRecord,
    ObservationMetadataRecord,
    OwnershipChannel,
)
from mepo.schemas.contracts import NonNegativeFinite


class OutsourcedServiceCaseRecord(EstimationRecord):
    """One observed outsourced-service case with an explicit event timeline."""

    service_case_id: str = Field(min_length=1)
    asset_id: str = Field(min_length=1)
    contractor_id: str | None = None
    equipment_category: str = Field(min_length=1)
    model_name: str | None = None
    location_id: str = Field(min_length=1)
    channel: OwnershipChannel

    source_reference: str = Field(min_length=1)
    requested_at: datetime

    # A response is an observed event whether the contractor accepts or rejects.
    # A missing response is pending unless the case has a terminal event.
    responded_at: datetime | None = None
    response_outcome: Literal["accepted", "rejected"] | None = None

    # Physical and contractor-side milestones.
    collected_at: datetime | None = None
    received_by_contractor_at: datetime | None = None
    repair_started_at: datetime | None = None
    repair_completed_at: datetime | None = None
    dispatched_back_at: datetime | None = None
    returned_at: datetime | None = None
    released_at: datetime | None = None

    # Explicit contractual deadlines; never inferred from observed durations.
    response_sla_due_at: datetime | None = None
    turnaround_sla_due_at: datetime | None = None

    # A terminal event before normal completion is a competing event.
    case_terminal_at: datetime | None = None
    case_terminal_outcome: Literal[
        "cancelled_by_platform",
        "cancelled_by_requester",
        "contractor_withdrew",
        "asset_lost",
        "written_off",
        "other",
    ] | None = None

    # Rework is explicit; it is never inferred from repeated cases on one asset.
    rework_of_service_case_id: str | None = None
    rework_classification: Literal[
        "workmanship",
        "incomplete_repair",
        "repeat_failure",
        "other_or_unknown",
    ] | None = None

    quoted_cost_toman: NonNegativeFinite | None = None
    quote_recorded_at: datetime | None = None

    @field_validator(
        "requested_at",
        "responded_at",
        "collected_at",
        "received_by_contractor_at",
        "repair_started_at",
        "repair_completed_at",
        "dispatched_back_at",
        "returned_at",
        "released_at",
        "response_sla_due_at",
        "turnaround_sla_due_at",
        "case_terminal_at",
        "quote_recorded_at",
    )
    @classmethod
    def timestamps_must_be_timezone_aware(cls, value):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("timestamps must include a timezone offset")
        return value

    @model_validator(mode="after")
    def validate_timeline_and_semantics(self):
        response_fields = (self.responded_at, self.response_outcome)
        if (response_fields[0] is None) != (response_fields[1] is None):
            raise ValueError("responded_at and response_outcome must both be present or absent")

        terminal_fields = (self.case_terminal_at, self.case_terminal_outcome)
        if (terminal_fields[0] is None) != (terminal_fields[1] is None):
            raise ValueError("case_terminal_at and case_terminal_outcome must both be present or absent")

        quote_fields = (self.quoted_cost_toman, self.quote_recorded_at)
        if (quote_fields[0] is None) != (quote_fields[1] is None):
            raise ValueError("quoted_cost_toman and quote_recorded_at must both be present or absent")

        milestones = [
            ("responded_at", self.responded_at),
            ("collected_at", self.collected_at),
            ("received_by_contractor_at", self.received_by_contractor_at),
            ("repair_started_at", self.repair_started_at),
            ("repair_completed_at", self.repair_completed_at),
            ("dispatched_back_at", self.dispatched_back_at),
            ("returned_at", self.returned_at),
            ("released_at", self.released_at),
        ]

        previous_name = "requested_at"
        previous_time = self.requested_at
        for name, value in milestones:
            if value is None:
                continue
            if value.astimezone(timezone.utc) < previous_time.astimezone(timezone.utc):
                raise ValueError(f"{name} cannot precede {previous_name}")
            previous_name = name
            previous_time = value

        prerequisites = {
            "collected_at": "responded_at",
            "received_by_contractor_at": "collected_at",
            "repair_started_at": "received_by_contractor_at",
            "repair_completed_at": "repair_started_at",
            "dispatched_back_at": "repair_completed_at",
            "returned_at": "dispatched_back_at",
            "released_at": "returned_at",
        }
        for milestone, prerequisite in prerequisites.items():
            if getattr(self, milestone) is not None and getattr(self, prerequisite) is None:
                raise ValueError(f"{milestone} requires {prerequisite}")

        if self.responded_at is not None and self.contractor_id is None:
            raise ValueError("a recorded contractor response requires contractor_id")

        if self.response_outcome == "rejected":
            downstream = [
                self.collected_at,
                self.received_by_contractor_at,
                self.repair_started_at,
                self.repair_completed_at,
                self.dispatched_back_at,
                self.returned_at,
                self.released_at,
            ]
            if any(value is not None for value in downstream):
                raise ValueError("a rejected service case cannot have downstream service milestones")

        if (self.response_sla_due_at is not None and
                self.response_sla_due_at.astimezone(timezone.utc) <= self.requested_at.astimezone(timezone.utc)):
            raise ValueError("response_sla_due_at must follow requested_at")

        if self.turnaround_sla_due_at is not None:
            if self.received_by_contractor_at is None:
                raise ValueError("turnaround_sla_due_at requires received_by_contractor_at")
            if (self.turnaround_sla_due_at.astimezone(timezone.utc) <=
                    self.received_by_contractor_at.astimezone(timezone.utc)):
                raise ValueError("turnaround_sla_due_at must follow contractor receipt")

        if (self.quote_recorded_at is not None and
                self.quote_recorded_at.astimezone(timezone.utc) < self.requested_at.astimezone(timezone.utc)):
            raise ValueError("quote_recorded_at cannot precede requested_at")

        if self.case_terminal_at is not None:
            if self.released_at is not None:
                raise ValueError("a normally released case cannot also have a terminal outcome")
            if self.case_terminal_at.astimezone(timezone.utc) < previous_time.astimezone(timezone.utc):
                raise ValueError("case_terminal_at cannot precede the last observed service milestone")
            if (self.quote_recorded_at is not None and
                    self.case_terminal_at.astimezone(timezone.utc) < self.quote_recorded_at.astimezone(timezone.utc)):
                raise ValueError("case_terminal_at cannot precede quote_recorded_at")

        if (self.rework_of_service_case_id is None) != (self.rework_classification is None):
            raise ValueError(
                "rework_of_service_case_id and rework_classification must both be present or absent"
            )
        if self.rework_of_service_case_id == self.service_case_id:
            raise ValueError("a service case cannot be its own rework predecessor")

        return self


class OutsourcedServiceCostLinkRecord(EstimationRecord):
    """Explicit link from a canonical cost event to one service case.

    Cost amounts and accounting provenance remain in CostEventRecord.
    """

    service_case_id: str = Field(min_length=1)
    cost_event_id: str = Field(min_length=1)
    link_basis: Literal["direct_source_reference", "manual_reconciliation"]
    link_note: str | None = None

    @model_validator(mode="after")
    def validate_manual_link_note(self):
        if self.link_basis == "manual_reconciliation" and not self.link_note:
            raise ValueError("manual_reconciliation requires link_note")
        return self


class OutsourcedServiceObservationDataset(EstimationRecord):
    """Cohort dataset and observation cutoff for one calibration run."""

    metadata: ObservationMetadataRecord
    observation_end_exclusive_at: datetime
    service_cases: list[OutsourcedServiceCaseRecord]
    cost_events: list[CostEventRecord] = Field(default_factory=list)
    cost_links: list[OutsourcedServiceCostLinkRecord] = Field(default_factory=list)

    @field_validator("observation_end_exclusive_at")
    @classmethod
    def cutoff_must_be_timezone_aware(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("observation_end_exclusive_at must include a timezone offset")
        return value

    @model_validator(mode="after")
    def validate_dataset_integrity(self):
        zone = ZoneInfo(self.metadata.timezone)
        cutoff_local = datetime.combine(
            self.metadata.observation_end_exclusive,
            time.min,
            tzinfo=zone,
        )
        if self.observation_end_exclusive_at.astimezone(zone) != cutoff_local:
            raise ValueError(
                "observation_end_exclusive_at must equal midnight on metadata.observation_end_exclusive "
                "in metadata.timezone"
            )

        if not self.service_cases:
            raise ValueError("at least one service case is required")

        case_ids = [row.service_case_id for row in self.service_cases]
        if len(case_ids) != len(set(case_ids)):
            raise ValueError("duplicate service_case_id values found")

        cost_ids = [row.cost_event_id for row in self.cost_events]
        if len(cost_ids) != len(set(cost_ids)):
            raise ValueError("duplicate cost_event_id values found")

        cases_by_id = {row.service_case_id: row for row in self.service_cases}
        costs_by_id = {row.cost_event_id: row for row in self.cost_events}

        start_local = datetime.combine(
            self.metadata.observation_start,
            time.min,
            tzinfo=zone,
        )
        cutoff = self.observation_end_exclusive_at

        for case in self.service_cases:
            requested_local = case.requested_at.astimezone(zone)
            if (requested_local.astimezone(timezone.utc) < start_local.astimezone(timezone.utc)
                    or case.requested_at.astimezone(timezone.utc) >= cutoff.astimezone(timezone.utc)):
                raise ValueError(
                    f"service case {case.service_case_id} is outside the observation cohort; "
                    "requested_at must fall within the declared observation window"
                )

            for field_name in (
                "requested_at",
                "responded_at",
                "collected_at",
                "received_by_contractor_at",
                "repair_started_at",
                "repair_completed_at",
                "dispatched_back_at",
                "returned_at",
                "released_at",
                "case_terminal_at",
                "quote_recorded_at",
            ):
                value = getattr(case, field_name)
                if (value is not None and
                        value.astimezone(timezone.utc) >= cutoff.astimezone(timezone.utc)):
                    raise ValueError(
                        f"{case.service_case_id}.{field_name} must be before the exclusive observation cutoff"
                    )

            if case.rework_of_service_case_id is not None:
                predecessor = cases_by_id.get(case.rework_of_service_case_id)
                if predecessor is None:
                    raise ValueError(
                        f"{case.service_case_id} references an unknown rework predecessor"
                    )
                if predecessor.asset_id != case.asset_id:
                    raise ValueError("a rework predecessor must refer to the same physical asset")
                if predecessor.repair_completed_at is None:
                    raise ValueError("a rework predecessor must have a completed repair")
                if case.requested_at.astimezone(timezone.utc) <= predecessor.repair_completed_at.astimezone(timezone.utc):
                    raise ValueError("rework request must follow the predecessor repair completion")

        for cost in self.cost_events:
            cost_local = cost.occurred_at.astimezone(zone)
            if (cost_local.astimezone(timezone.utc) < start_local.astimezone(timezone.utc)
                    or cost.occurred_at.astimezone(timezone.utc) >= cutoff.astimezone(timezone.utc)):
                raise ValueError(
                    f"cost event {cost.cost_event_id} is outside the declared observation window"
                )

        linked_cost_ids: set[str] = set()
        link_keys: set[tuple[str, str]] = set()

        for link in self.cost_links:
            if link.service_case_id not in cases_by_id:
                raise ValueError(f"cost link references unknown service_case_id {link.service_case_id}")
            if link.cost_event_id not in costs_by_id:
                raise ValueError(f"cost link references unknown cost_event_id {link.cost_event_id}")

            key = (link.service_case_id, link.cost_event_id)
            if key in link_keys:
                raise ValueError("duplicate service_case_id/cost_event_id cost link")
            link_keys.add(key)

            # A cost event can be allocated to only one case because the canonical
            # cost contract has no allocation-share field.
            if link.cost_event_id in linked_cost_ids:
                raise ValueError("a cost_event_id cannot be linked to multiple service cases")
            linked_cost_ids.add(link.cost_event_id)

            case = cases_by_id[link.service_case_id]
            cost = costs_by_id[link.cost_event_id]

            if cost.asset_id is not None and cost.asset_id != case.asset_id:
                raise ValueError("linked cost event asset_id does not match the service case asset_id")
            if cost.occurred_at.astimezone(timezone.utc) < case.requested_at.astimezone(timezone.utc):
                raise ValueError("linked cost event cannot precede the service case request")

        return self
