"""Descriptive supplier offer-response and fulfillment reliability estimates.

This module estimates outcomes only for offer events actually sent to owners.
It does not estimate participation among uncontacted owners or causal response
changes under a different commission/incentive policy.
"""
from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
import json
from statistics import mean, median
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator
from scipy.stats import beta

from mepo.estimation.contracts import SupplierOfferEventRecord, validate_unique_ids
from mepo.schemas.contracts import FiniteFloat, NonNegativeFinite, UnitInterval


MODEL_NAME = "descriptive_supplier_offer_response_and_fulfillment_reliability"
MODEL_VERSION = "0.6.0"

_RESPONSE_ELIGIBLE = {"accepted", "partially_accepted", "rejected", "no_response_expired"}
_RESPONSE_OBSERVED = {"accepted", "partially_accepted", "rejected"}
_ACCEPTED = {"accepted", "partially_accepted"}
_FULFILLMENT_RESOLVED = {
    "fulfilled", "partially_fulfilled", "owner_cancelled", "owner_no_show", "owner_unable"
}
_OWNER_FAILURE = {"owner_cancelled", "owner_no_show", "owner_unable"}
_CONFIG = {
    "model": MODEL_NAME,
    "version": MODEL_VERSION,
    "response_eligible_statuses": sorted(_RESPONSE_ELIGIBLE),
    "response_observed_statuses": sorted(_RESPONSE_OBSERVED),
    "accepted_statuses": sorted(_ACCEPTED),
    "fulfillment_reliability_statuses": sorted(_FULFILLMENT_RESOLVED),
    "customer_and_platform_cancellations_excluded_from_owner_reliability": True,
    "confidence_interval": "two-sided exact Clopper-Pearson binomial interval",
    "independence_unit": "offer_id; intervals are not owner-cluster robust",
}


def _sha256_json(value: object) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return sha256(raw).hexdigest()


def _binomial_interval(successes: int, trials: int, confidence: float) -> tuple[float | None, float | None]:
    if trials == 0:
        return None, None
    alpha = 1.0 - confidence
    lower = 0.0 if successes == 0 else float(beta.ppf(alpha / 2.0, successes, trials - successes + 1))
    upper = 1.0 if successes == trials else float(beta.ppf(1.0 - alpha / 2.0, successes + 1, trials - successes))
    return lower, upper


class SupplierReliabilitySummary(BaseModel):
    """One descriptive reliability summary for an overall or grouped segment."""

    model_config = ConfigDict(extra="forbid")

    scope: Literal["overall", "owner", "offer_context", "equipment_category_location", "owner_equipment_category_location"]
    owner_id: str | None = None
    offer_context: Literal["customer_selected_listing", "customer_request_shortlist", "operational_recovery", "capacity_probe"] | None = None
    equipment_category: str | None = None
    location_id: str | None = None
    offer_count_received: int = Field(ge=1)
    response_eligible_offer_count: int = Field(ge=0)
    response_observed_offer_count: int = Field(ge=0)
    accepted_offer_count: int = Field(ge=0)
    rejected_offer_count: int = Field(ge=0)
    no_response_expired_offer_count: int = Field(ge=0)
    pending_offer_count_excluded: int = Field(ge=0)
    unknown_response_offer_count_excluded: int = Field(ge=0)
    withdrawn_offer_count_excluded: int = Field(ge=0)
    customer_cancelled_before_response_count_excluded: int = Field(ge=0)
    response_rate: UnitInterval | None = None
    response_rate_ci_low: UnitInterval | None = None
    response_rate_ci_high: UnitInterval | None = None
    acceptance_given_response_rate: UnitInterval | None = None
    acceptance_given_response_ci_low: UnitInterval | None = None
    acceptance_given_response_ci_high: UnitInterval | None = None
    accepted_offer_rate: UnitInterval | None = None
    accepted_offer_rate_ci_low: UnitInterval | None = None
    accepted_offer_rate_ci_high: UnitInterval | None = None
    requested_units_in_eligible_offers: int = Field(ge=0)
    accepted_units: int = Field(ge=0)
    unit_acceptance_rate: UnitInterval | None = None
    response_latency_mean_hours: NonNegativeFinite | None = None
    response_latency_median_hours: NonNegativeFinite | None = None
    response_latency_p90_hours: NonNegativeFinite | None = None
    accepted_fulfillment_resolved_offer_count: int = Field(ge=0)
    fully_fulfilled_offer_count: int = Field(ge=0)
    partially_fulfilled_offer_count: int = Field(ge=0)
    owner_cancelled_offer_count: int = Field(ge=0)
    owner_no_show_offer_count: int = Field(ge=0)
    owner_unable_to_fulfill_offer_count: int = Field(ge=0)
    customer_cancelled_after_acceptance_count_excluded: int = Field(ge=0)
    platform_cancelled_after_acceptance_count_excluded: int = Field(ge=0)
    pending_fulfillment_count_excluded: int = Field(ge=0)
    unknown_fulfillment_count_excluded: int = Field(ge=0)
    full_fulfillment_rate: UnitInterval | None = None
    full_fulfillment_rate_ci_low: UnitInterval | None = None
    full_fulfillment_rate_ci_high: UnitInterval | None = None
    owner_attributable_failure_rate: UnitInterval | None = None
    owner_attributable_failure_ci_low: UnitInterval | None = None
    owner_attributable_failure_ci_high: UnitInterval | None = None
    accepted_units_in_resolved_fulfillment: int = Field(ge=0)
    fulfilled_units: int = Field(ge=0)
    unit_fulfillment_rate: UnitInterval | None = None

    @model_validator(mode="after")
    def validate_summary_consistency(self):
        if self.response_observed_offer_count != self.accepted_offer_count + self.rejected_offer_count:
            raise ValueError("response_observed_offer_count must equal accepted plus rejected offers")
        if self.response_eligible_offer_count != (
            self.response_observed_offer_count + self.no_response_expired_offer_count
        ):
            raise ValueError("response-eligible offers must equal responded plus no-response-expired offers")
        if self.accepted_offer_count > self.response_observed_offer_count:
            raise ValueError("accepted_offer_count cannot exceed response_observed_offer_count")
        if self.fulfilled_units > self.accepted_units_in_resolved_fulfillment:
            raise ValueError("fulfilled_units cannot exceed accepted units in resolved fulfillment")
        if self.scope in {"owner", "owner_equipment_category_location"} and not self.owner_id:
            raise ValueError("owner-scoped summaries require owner_id")
        if self.scope in {"equipment_category_location", "owner_equipment_category_location"} and (
            not self.equipment_category or not self.location_id
        ):
            raise ValueError("category/location summaries require equipment_category and location_id")
        if self.scope == "offer_context" and self.offer_context is None:
            raise ValueError("offer-context summaries require offer_context")
        if self.scope != "offer_context" and self.offer_context is not None:
            raise ValueError("offer_context is only valid for offer-context summaries")
        return self


class SupplierReliabilityReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_name: str = MODEL_NAME
    model_version: str = MODEL_VERSION
    data_provenance: Literal["synthetic", "observed", "mixed", "unspecified"] = "unspecified"
    data_provenance_note: str = "Provenance must be supplied by the experiment owner."
    input_data_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    independence_unit: str = "offer_id"
    confidence_level: UnitInterval
    offer_count_received: int = Field(ge=1)
    overall: SupplierReliabilitySummary
    owner_summaries: list[SupplierReliabilitySummary] = Field(default_factory=list)
    category_location_summaries: list[SupplierReliabilitySummary] = Field(default_factory=list)
    offer_context_summaries: list[SupplierReliabilitySummary] = Field(default_factory=list)
    owner_segment_summaries: list[SupplierReliabilitySummary] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def confidence_is_open_interval(self):
        if not 0 < self.confidence_level < 1:
            raise ValueError("confidence_level must be strictly between zero and one")
        return self


class SupplierEstimationOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report: SupplierReliabilityReport
    summaries: list[SupplierReliabilitySummary]


def _summarize(
    rows: list[SupplierOfferEventRecord],
    *,
    scope: Literal["overall", "owner", "offer_context", "equipment_category_location", "owner_equipment_category_location"],
    confidence_level: float,
) -> SupplierReliabilitySummary:
    eligible = [row for row in rows if row.response_status in _RESPONSE_ELIGIBLE]
    responded = [row for row in rows if row.response_status in _RESPONSE_OBSERVED]
    accepted = [row for row in rows if row.response_status in _ACCEPTED]
    rejected_count = sum(row.response_status == "rejected" for row in rows)
    no_response_count = sum(row.response_status == "no_response_expired" for row in rows)
    response_count = len(responded)
    accepted_count = len(accepted)

    response_lo, response_hi = _binomial_interval(response_count, len(eligible), confidence_level)
    acceptance_lo, acceptance_hi = _binomial_interval(accepted_count, response_count, confidence_level)
    offer_acceptance_lo, offer_acceptance_hi = _binomial_interval(accepted_count, len(eligible), confidence_level)

    requested_units = sum(row.requested_units for row in eligible)
    accepted_units = sum(row.accepted_units or 0 for row in accepted)
    unit_acceptance = accepted_units / requested_units if requested_units else None

    latencies = [
        (row.responded_at - row.offered_at).total_seconds() / 3600.0
        for row in responded if row.responded_at is not None
    ]

    resolved = [
        row for row in accepted if row.fulfillment_status in _FULFILLMENT_RESOLVED
    ]
    fully_fulfilled = [row for row in resolved if row.fulfillment_status == "fulfilled"]
    partially_fulfilled = [row for row in resolved if row.fulfillment_status == "partially_fulfilled"]
    owner_cancelled = [row for row in resolved if row.fulfillment_status == "owner_cancelled"]
    owner_no_show = [row for row in resolved if row.fulfillment_status == "owner_no_show"]
    owner_unable = [row for row in resolved if row.fulfillment_status == "owner_unable"]
    owner_failure_count = len(owner_cancelled) + len(owner_no_show) + len(owner_unable)

    fulfillment_lo, fulfillment_hi = _binomial_interval(len(fully_fulfilled), len(resolved), confidence_level)
    failure_lo, failure_hi = _binomial_interval(owner_failure_count, len(resolved), confidence_level)
    accepted_units_resolved = sum(row.accepted_units or 0 for row in resolved)
    fulfilled_units = sum(row.fulfilled_units or 0 for row in resolved)

    accepted_pending = sum(row.fulfillment_status == "pending" for row in accepted)
    accepted_unknown = sum(row.fulfillment_status == "unknown" for row in accepted)
    customer_cancelled = sum(row.fulfillment_status == "customer_cancelled_after_acceptance" for row in accepted)
    platform_cancelled = sum(row.fulfillment_status == "platform_cancelled_after_acceptance" for row in accepted)

    kwargs = {}
    if scope in {"owner", "owner_equipment_category_location"}:
        kwargs["owner_id"] = rows[0].owner_id
    if scope == "offer_context":
        kwargs["offer_context"] = rows[0].offer_context
    if scope in {"equipment_category_location", "owner_equipment_category_location"}:
        kwargs["equipment_category"] = rows[0].equipment_category
        kwargs["location_id"] = rows[0].location_id

    return SupplierReliabilitySummary(
        scope=scope,
        **kwargs,
        offer_count_received=len(rows),
        response_eligible_offer_count=len(eligible),
        response_observed_offer_count=response_count,
        accepted_offer_count=accepted_count,
        rejected_offer_count=rejected_count,
        no_response_expired_offer_count=no_response_count,
        pending_offer_count_excluded=sum(row.response_status == "pending" for row in rows),
        unknown_response_offer_count_excluded=sum(row.response_status == "unknown" for row in rows),
        withdrawn_offer_count_excluded=sum(row.response_status == "withdrawn_by_platform" for row in rows),
        customer_cancelled_before_response_count_excluded=sum(
            row.response_status == "customer_cancelled_before_response" for row in rows
        ),
        response_rate=(response_count / len(eligible)) if eligible else None,
        response_rate_ci_low=response_lo,
        response_rate_ci_high=response_hi,
        acceptance_given_response_rate=(accepted_count / response_count) if response_count else None,
        acceptance_given_response_ci_low=acceptance_lo,
        acceptance_given_response_ci_high=acceptance_hi,
        accepted_offer_rate=(accepted_count / len(eligible)) if eligible else None,
        accepted_offer_rate_ci_low=offer_acceptance_lo,
        accepted_offer_rate_ci_high=offer_acceptance_hi,
        requested_units_in_eligible_offers=requested_units,
        accepted_units=accepted_units,
        unit_acceptance_rate=unit_acceptance,
        response_latency_mean_hours=mean(latencies) if latencies else None,
        response_latency_median_hours=median(latencies) if latencies else None,
        response_latency_p90_hours=float(np.quantile(latencies, 0.9)) if latencies else None,
        accepted_fulfillment_resolved_offer_count=len(resolved),
        fully_fulfilled_offer_count=len(fully_fulfilled),
        partially_fulfilled_offer_count=len(partially_fulfilled),
        owner_cancelled_offer_count=len(owner_cancelled),
        owner_no_show_offer_count=len(owner_no_show),
        owner_unable_to_fulfill_offer_count=len(owner_unable),
        customer_cancelled_after_acceptance_count_excluded=customer_cancelled,
        platform_cancelled_after_acceptance_count_excluded=platform_cancelled,
        pending_fulfillment_count_excluded=accepted_pending,
        unknown_fulfillment_count_excluded=accepted_unknown,
        full_fulfillment_rate=(len(fully_fulfilled) / len(resolved)) if resolved else None,
        full_fulfillment_rate_ci_low=fulfillment_lo,
        full_fulfillment_rate_ci_high=fulfillment_hi,
        owner_attributable_failure_rate=(owner_failure_count / len(resolved)) if resolved else None,
        owner_attributable_failure_ci_low=failure_lo,
        owner_attributable_failure_ci_high=failure_hi,
        accepted_units_in_resolved_fulfillment=accepted_units_resolved,
        fulfilled_units=fulfilled_units,
        unit_fulfillment_rate=(fulfilled_units / accepted_units_resolved) if accepted_units_resolved else None,
    )


def estimate_supplier_reliability(
    records: list[SupplierOfferEventRecord],
    *,
    confidence_level: float = 0.95,
    data_provenance: Literal["synthetic", "observed", "mixed", "unspecified"] = "unspecified",
    data_provenance_note: str = "Provenance must be supplied by the experiment owner.",
) -> SupplierEstimationOutput:
    """Estimate response and fulfillment rates for offers actually sent.

    Response denominators include accepted, partially accepted, rejected and
    timed-out/no-response offers. Offers still pending, with unknown outcomes,
    withdrawn by the platform, or cancelled by the customer before response are
    excluded. Fulfillment reliability is conditional on owner-accepted units and
    excludes post-acceptance customer/platform cancellations and unresolved rows.
    """
    if not records:
        raise ValueError("at least one supplier offer event is required")
    if not 0 < confidence_level < 1:
        raise ValueError("confidence_level must be strictly between zero and one")
    validate_unique_ids(records, "offer_id")

    sorted_records = sorted(records, key=lambda row: row.offer_id)
    payload = [row.model_dump(mode="json") for row in sorted_records]
    input_hash = _sha256_json(payload)
    config_hash = _sha256_json({**_CONFIG, "confidence_level": confidence_level})

    overall = _summarize(records, scope="overall", confidence_level=confidence_level)
    owner_groups: dict[str, list[SupplierOfferEventRecord]] = defaultdict(list)
    category_location_groups: dict[tuple[str, str], list[SupplierOfferEventRecord]] = defaultdict(list)
    offer_context_groups: dict[str, list[SupplierOfferEventRecord]] = defaultdict(list)
    owner_segment_groups: dict[tuple[str, str, str], list[SupplierOfferEventRecord]] = defaultdict(list)
    for row in records:
        owner_groups[row.owner_id].append(row)
        category_location_groups[(row.equipment_category, row.location_id)].append(row)
        offer_context_groups[row.offer_context].append(row)
        owner_segment_groups[(row.owner_id, row.equipment_category, row.location_id)].append(row)

    owner_summaries = [
        _summarize(group, scope="owner", confidence_level=confidence_level)
        for _, group in sorted(owner_groups.items())
    ]
    category_summaries = [
        _summarize(group, scope="equipment_category_location", confidence_level=confidence_level)
        for _, group in sorted(category_location_groups.items())
    ]
    offer_context_summaries = [
        _summarize(group, scope="offer_context", confidence_level=confidence_level)
        for _, group in sorted(offer_context_groups.items())
    ]
    owner_segment_summaries = [
        _summarize(group, scope="owner_equipment_category_location", confidence_level=confidence_level)
        for _, group in sorted(owner_segment_groups.items())
    ]

    warnings = [
        "Estimates apply only to actual offer events in the input; uncontacted owners/listings are outside the sampling frame.",
        "Exact binomial confidence intervals treat offer events as independent; repeated offers to an owner are not cluster-adjusted.",
        "These descriptive rates do not identify causal responses to commission, incentives, or policy changes.",
        "Post-acceptance customer/platform cancellations, pending fulfillment, and unknown fulfillment are excluded from owner fulfillment reliability.",
    ]
    if any(
        summary.offer_count_received < 30
        for summary in [*owner_summaries, *category_summaries, *offer_context_summaries, *owner_segment_summaries]
    ):
        warnings.append(
            "At least one grouped estimate has fewer than 30 observed offers; do not rank or act on low-count segment rates."
        )
    if overall.response_eligible_offer_count == 0:
        warnings.append("No response-eligible offer outcomes were observed; response and acceptance rates are not estimable.")
    if overall.accepted_fulfillment_resolved_offer_count == 0:
        warnings.append("No accepted offers have an owner-attributable or fulfilled resolved outcome; fulfillment reliability is not estimable.")

    report = SupplierReliabilityReport(
        data_provenance=data_provenance,
        data_provenance_note=data_provenance_note,
        input_data_sha256=input_hash,
        config_sha256=config_hash,
        confidence_level=confidence_level,
        offer_count_received=len(records),
        overall=overall,
        owner_summaries=owner_summaries,
        category_location_summaries=category_summaries,
        offer_context_summaries=offer_context_summaries,
        owner_segment_summaries=owner_segment_summaries,
        warnings=warnings,
    )
    summaries = [overall, *owner_summaries, *category_summaries, *offer_context_summaries, *owner_segment_summaries]
    return SupplierEstimationOutput(report=report, summaries=summaries)
