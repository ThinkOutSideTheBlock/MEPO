"""Descriptive marketplace economics and strategic-behaviour evidence (MEPO 0.29).

This module separates platform, independent-owner and customer outcomes. It
summarizes observed transactions and may attach existing observational choice
and owner-offer estimates. It does not identify causal policy effects or solve
a strategic equilibrium.
"""
from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
import json
from statistics import mean, median
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator

from mepo.estimation.choice import ChoiceEstimationOutput
from mepo.estimation.supplier import SupplierEstimationOutput
from mepo.schemas import FiniteFloat, NonNegativeFinite, UnitInterval, build_run_metadata


class MarketplaceContract(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class MarketplaceTransactionRecord(MarketplaceContract):
    transaction_id: str = Field(min_length=1)
    segment_id: str = Field(min_length=1)
    equipment_category: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    channel: Literal["owned_listing", "third_party_listing"]
    transaction_status: Literal["completed", "partially_refunded", "refunded"]

    equipment_rental_gmv_toman: NonNegativeFinite
    commission_rate: UnitInterval | None = None
    actual_owner_remittance_toman: NonNegativeFinite | None = None
    owner_service_cost_toman: NonNegativeFinite | None = None
    owner_minimum_acceptable_net_toman: NonNegativeFinite | None = None

    customer_delivery_fee_collected_toman: NonNegativeFinite = 0.0
    customer_refund_toman: NonNegativeFinite = 0.0
    platform_delivery_cost_toman: NonNegativeFinite = 0.0
    payment_processing_cost_toman: NonNegativeFinite = 0.0
    platform_service_cost_toman: NonNegativeFinite = 0.0

    customer_stated_value_toman: NonNegativeFinite | None = None
    delivery_fee_treatment: Literal["gross_principal", "net_pass_through"]
    source_reference: str = Field(min_length=1)
    data_provenance: Literal["observed", "mixed", "synthetic"]

    @model_validator(mode="after")
    def validate_channel_economics(self):
        if self.customer_refund_toman > (
            self.equipment_rental_gmv_toman + self.customer_delivery_fee_collected_toman + 1e-8
        ):
            raise ValueError("customer_refund_toman cannot exceed the recorded customer gross charge")
        if self.channel == "owned_listing":
            if self.commission_rate is not None and self.commission_rate != 0:
                raise ValueError("owned_listing transactions cannot carry an independent-owner commission")
            if self.actual_owner_remittance_toman is not None or self.owner_service_cost_toman is not None:
                raise ValueError("owned_listing transactions cannot carry independent-owner remittance/cost fields")
            if self.owner_minimum_acceptable_net_toman is not None:
                raise ValueError("owner minimum acceptable net is only valid for third-party listings")
        if self.channel == "third_party_listing":
            if self.commission_rate is None:
                raise ValueError("third_party_listing transactions require an explicit commission_rate, including explicit zero")
            if self.actual_owner_remittance_toman is not None and self.actual_owner_remittance_toman > self.equipment_rental_gmv_toman + 1e-8:
                raise ValueError("actual owner remittance cannot exceed rental GMV")
        gross_charge = float(self.equipment_rental_gmv_toman + self.customer_delivery_fee_collected_toman)
        if self.transaction_status == "completed" and self.customer_refund_toman > 0:
            raise ValueError("completed transactions cannot carry a refund; use partially_refunded/refunded")
        if self.transaction_status == "partially_refunded" and not (0 < self.customer_refund_toman < gross_charge):
            raise ValueError("partially_refunded transactions require a positive refund below the recorded gross charge")
        if self.transaction_status == "refunded" and abs(
            self.customer_refund_toman - (self.equipment_rental_gmv_toman + self.customer_delivery_fee_collected_toman)
        ) > 1e-6:
            raise ValueError("refunded transactions require a full refund of recorded customer gross charge")
        return self


class MarketplaceSegmentSummary(MarketplaceContract):
    segment_id: str | None = None
    channel: Literal["owned_listing", "third_party_listing"] | None = None
    transaction_count: int = Field(ge=1)
    equipment_rental_gmv_toman: NonNegativeFinite
    platform_rental_revenue_toman: NonNegativeFinite
    platform_commission_revenue_toman: NonNegativeFinite
    theoretical_owner_remittance_toman: NonNegativeFinite
    observed_owner_remittance_toman: NonNegativeFinite
    owner_cash_margin_observed_toman: FiniteFloat | None
    customer_cash_paid_toman: NonNegativeFinite
    customer_surplus_proxy_toman: FiniteFloat | None
    owner_participation_surplus_proxy_toman: FiniteFloat | None
    joint_observed_surplus_proxy_toman: FiniteFloat | None
    platform_delivery_fee_reported_revenue_toman: NonNegativeFinite
    platform_delivery_pass_through_variance_toman: FiniteFloat
    refunds_without_payer_attribution_toman: NonNegativeFinite
    platform_operating_cost_toman: NonNegativeFinite
    platform_management_contribution_toman: FiniteFloat
    customer_value_observation_count: int = Field(ge=0)
    owner_remittance_observation_count: int = Field(ge=0)
    owner_cost_observation_count: int = Field(ge=0)
    owner_reservation_value_observation_count: int = Field(ge=0)


class MarketplaceEconomicsReport(MarketplaceContract):
    report_name: str = "descriptive_marketplace_economics_and_participant_outcomes"
    report_version: str = "0.29.0"
    dataset_id: str
    data_provenance: Literal["observed", "mixed", "synthetic"]
    transaction_count: int = Field(ge=1)
    overall_by_channel: list[MarketplaceSegmentSummary]
    segment_summaries: list[MarketplaceSegmentSummary]
    choice_evidence: ChoiceEstimationOutput | None = None
    owner_offer_evidence: SupplierEstimationOutput | None = None
    input_data_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    run_metadata: dict[str, Any]


def _hash(payload: object) -> str:
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def _summarize_group(
    rows: list[MarketplaceTransactionRecord],
    *,
    segment_id: str | None,
    channel: Literal["owned_listing", "third_party_listing"] | None,
) -> MarketplaceSegmentSummary:
    gmv = sum(float(row.equipment_rental_gmv_toman) for row in rows)
    commission = sum(
        float(row.equipment_rental_gmv_toman) * float(row.commission_rate or 0.0)
        for row in rows if row.channel == "third_party_listing"
    )
    owned_revenue = sum(
        float(row.equipment_rental_gmv_toman)
        for row in rows if row.channel == "owned_listing"
    )
    third_party_commission = commission
    theoretical_owner_remittance = sum(
        float(row.equipment_rental_gmv_toman) * (1.0 - float(row.commission_rate or 0.0))
        for row in rows if row.channel == "third_party_listing"
    )
    observed_owner_rows = [row for row in rows if row.actual_owner_remittance_toman is not None]
    owner_cost_rows = [row for row in rows if row.owner_service_cost_toman is not None]
    owner_margin_rows = [
        row for row in rows
        if row.actual_owner_remittance_toman is not None and row.owner_service_cost_toman is not None
    ]
    owner_margin = sum(
        float(row.actual_owner_remittance_toman) - float(row.owner_service_cost_toman)
        for row in owner_margin_rows
    ) if owner_margin_rows else None

    delivery_fee = sum(float(row.customer_delivery_fee_collected_toman) for row in rows)
    refunds = sum(float(row.customer_refund_toman) for row in rows)
    customer_paid = max(0.0, gmv + delivery_fee - refunds)
    customer_values = [row for row in rows if row.customer_stated_value_toman is not None]
    customer_surplus = sum(
        float(row.customer_stated_value_toman)
        - float(row.equipment_rental_gmv_toman)
        - float(row.customer_delivery_fee_collected_toman)
        + float(row.customer_refund_toman)
        for row in customer_values
    ) if customer_values else None

    owner_reservation_rows = [
        row for row in rows
        if row.actual_owner_remittance_toman is not None
        and row.owner_minimum_acceptable_net_toman is not None
    ]
    owner_surplus = sum(
        float(row.actual_owner_remittance_toman) - float(row.owner_minimum_acceptable_net_toman)
        for row in owner_reservation_rows
    ) if owner_reservation_rows else None
    joint_surplus = None
    if customer_surplus is not None and owner_surplus is not None:
        # This is an observed-value proxy only; omitted externalities/capital costs
        # prevent it from being interpreted as total economic welfare.
        joint_surplus = customer_surplus + owner_surplus

    gross_delivery_revenue = sum(
        float(row.customer_delivery_fee_collected_toman)
        for row in rows if row.delivery_fee_treatment == "gross_principal"
    )
    pass_through_variance = sum(
        float(row.customer_delivery_fee_collected_toman) - float(row.platform_delivery_cost_toman)
        for row in rows if row.delivery_fee_treatment == "net_pass_through"
    )
    delivery_cost = sum(
        float(row.platform_delivery_cost_toman)
        for row in rows if row.delivery_fee_treatment == "gross_principal"
    )
    payment_cost = sum(float(row.payment_processing_cost_toman) for row in rows)
    platform_service_cost = sum(float(row.platform_service_cost_toman) for row in rows)
    platform_revenue = owned_revenue + third_party_commission + gross_delivery_revenue
    platform_cost = delivery_cost + payment_cost + platform_service_cost

    return MarketplaceSegmentSummary(
        segment_id=segment_id,
        channel=channel,
        transaction_count=len(rows),
        equipment_rental_gmv_toman=gmv,
        platform_rental_revenue_toman=owned_revenue + third_party_commission,
        platform_commission_revenue_toman=third_party_commission,
        theoretical_owner_remittance_toman=theoretical_owner_remittance,
        observed_owner_remittance_toman=sum(float(row.actual_owner_remittance_toman) for row in observed_owner_rows),
        owner_cash_margin_observed_toman=owner_margin,
        customer_cash_paid_toman=customer_paid,
        customer_surplus_proxy_toman=customer_surplus,
        owner_participation_surplus_proxy_toman=owner_surplus,
        joint_observed_surplus_proxy_toman=joint_surplus,
        platform_delivery_fee_reported_revenue_toman=gross_delivery_revenue,
        platform_delivery_pass_through_variance_toman=pass_through_variance,
        refunds_without_payer_attribution_toman=refunds,
        platform_operating_cost_toman=platform_cost,
        platform_management_contribution_toman=platform_revenue - platform_cost,
        customer_value_observation_count=len(customer_values),
        owner_remittance_observation_count=len(observed_owner_rows),
        owner_cost_observation_count=len(owner_cost_rows),
        owner_reservation_value_observation_count=len(owner_reservation_rows),
    )


def summarize_marketplace_economics(
    transactions: list[MarketplaceTransactionRecord | dict[str, Any]],
    *,
    dataset_id: str,
    data_provenance: Literal["observed", "mixed", "synthetic"],
    data_provenance_note: str,
    choice_evidence: ChoiceEstimationOutput | None = None,
    owner_offer_evidence: SupplierEstimationOutput | None = None,
) -> MarketplaceEconomicsReport:
    rows = [row if isinstance(row, MarketplaceTransactionRecord) else MarketplaceTransactionRecord.model_validate(row) for row in transactions]
    if not rows:
        raise ValueError("at least one marketplace transaction is required")
    ids = [row.transaction_id for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate transaction_id values")
    provenance = {row.data_provenance for row in rows}
    if data_provenance == "observed" and provenance != {"observed"}:
        raise ValueError("observed report provenance requires all transaction rows to be observed")
    if data_provenance == "synthetic" and provenance - {"synthetic"}:
        raise ValueError("synthetic report provenance cannot include observed/mixed transaction rows")

    grouped_channel: dict[str, list[MarketplaceTransactionRecord]] = defaultdict(list)
    grouped_segment: dict[tuple[str, str], list[MarketplaceTransactionRecord]] = defaultdict(list)
    for row in rows:
        grouped_channel[row.channel].append(row)
        grouped_segment[(row.segment_id, row.channel)].append(row)

    by_channel = [
        _summarize_group(group, segment_id=None, channel=channel)
        for channel, group in sorted(grouped_channel.items())
    ]
    by_segment = [
        _summarize_group(group, segment_id=segment_id, channel=channel)
        for (segment_id, channel), group in sorted(grouped_segment.items())
    ]

    warnings = [
        "Marketplace choice and owner-offer evidence are observational and do not identify causal policy effects.",
        "Platform rental revenue for third-party listings is commission, not third-party GMV.",
        "Customer and owner surplus fields are partial stated-value proxies, not complete welfare measures.",
        "Platform management contribution is before refund payer attribution; refunds are separately reported and must be reconciled in the financial cash ledger.",
    ]
    if any(float(row.customer_refund_toman) > 0 for row in rows):
        warnings.append("Refund amounts are not assigned to platform versus independent-owner payer in this module; do not interpret gross contribution as post-refund net contribution.")
    if data_provenance == "synthetic":
        warnings.append("Synthetic transaction rows validate code mechanics only and are not market evidence.")
    if not choice_evidence:
        warnings.append("No listing-choice model output was attached; customer choice behaviour is not estimated in this report.")
    elif choice_evidence.report.data_provenance != data_provenance and data_provenance != "mixed":
        warnings.append("Choice-model provenance differs from transaction dataset provenance.")
    if not owner_offer_evidence:
        warnings.append("No independent-owner offer model output was attached; owner offer response is not estimated in this report.")
    elif owner_offer_evidence.report.data_provenance != data_provenance and data_provenance != "mixed":
        warnings.append("Owner-offer model provenance differs from transaction dataset provenance.")
    if not any(row.customer_stated_value_toman is not None for row in rows):
        warnings.append("Customer surplus is not estimable because customer stated-value observations are absent.")
    if not any(row.owner_minimum_acceptable_net_toman is not None for row in rows):
        warnings.append("Owner participation surplus is not estimable because owner reservation-value observations are absent.")

    input_payload = [row.model_dump(mode="json") for row in rows]
    metadata = build_run_metadata(
        model_name="descriptive_marketplace_economics_and_strategic_behaviour_evidence",
        optimality_scope="descriptive transaction decomposition by ownership channel and marketplace segment",
        assumptions=[
            "third-party commission is calculated on equipment rental GMV only",
            "third-party GMV is not platform rental revenue",
            "delivery fee reporting follows each transaction's mandatory explicit principal/pass-through treatment",
            "third-party commission rates must be provided explicitly, including an explicit zero rate",
            "customer stated value and owner reservation values are reported only when observed explicitly",
        ],
        limitations=[
            "no causal commission, price, ranking or participation effect is identified",
            "no strategic equilibrium or owner price-setting optimization is solved",
            "partial surplus proxies omit externalities and full lifecycle/capital costs",
            "refunds are reported but payer attribution is not inferred; cash-ledger events are required to assign refund responsibility",
            "transaction-level averages do not correct for selection or repeated-customer/owner dependence",
        ],
        input_payload=input_payload,
        config_payload={"dataset_id": dataset_id, "data_provenance": data_provenance},
        model_version="0.29.0",
    )
    return MarketplaceEconomicsReport(
        dataset_id=dataset_id,
        data_provenance=data_provenance,
        transaction_count=len(rows),
        overall_by_channel=by_channel,
        segment_summaries=by_segment,
        choice_evidence=choice_evidence,
        owner_offer_evidence=owner_offer_evidence,
        input_data_sha256=_hash(input_payload),
        warnings=warnings,
        limitations=[
            "descriptive associations must not be presented as causal policy effects",
            "independent-owner prices and capacities remain owner-controlled inputs",
            "synthetic evidence is not empirical market validation",
        ],
        run_metadata=metadata,
    )
