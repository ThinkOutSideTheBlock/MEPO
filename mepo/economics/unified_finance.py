"""Unified stakeholder cash-flow planning and downside-risk reporting (MEPO 0.30).

Cash movements are represented as transfers between named participants. The
same transfer is negative for the payer and positive for the recipient, which
prevents commission, remittance and customer-receipt cash from being counted
as unrelated revenue lines. Accrual/allocation evidence is retained but not
included in cash NPV unless explicitly represented as a cash movement.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from hashlib import sha256
import json
from math import isfinite
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, model_validator

from mepo.schemas import NonNegativeFinite, PositiveFinite, UnitInterval, build_run_metadata


FinancialParty = Literal["platform", "independent_owner", "customer", "external_provider", "capital_provider", "government"]
FinancialEventBasis = Literal["cash_movement", "settlement_allocation", "accrual_non_cash"]
FinancialEventCategory = Literal[
    "customer_rental_payment", "platform_commission_retention", "owner_remittance",
    "delivery_fee", "logistics", "outsourced_service", "asset_capex", "asset_resale",
    "maintenance", "insurance", "payment_processing", "refund", "working_capital",
    "tax", "financing", "other",
]


class FinancialPlanningContract(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class FinancialScenarioProbability(FinancialPlanningContract):
    scenario_id: str = Field(min_length=1)
    probability: UnitInterval


class FinancialCashflowEvent(FinancialPlanningContract):
    event_id: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    event_date: date
    from_party: FinancialParty
    to_party: FinancialParty
    amount_toman: NonNegativeFinite
    category: FinancialEventCategory
    event_basis: FinancialEventBasis = "cash_movement"
    source_model: str = Field(min_length=1)
    source_reference: str = Field(min_length=1)
    transaction_id: str | None = None
    payer_attribution_note: str | None = None

    @model_validator(mode="after")
    def validate_transfer(self):
        if self.from_party == self.to_party:
            raise ValueError("from_party and to_party must differ for a transfer event")
        if self.event_basis == "cash_movement" and float(self.amount_toman) < 0:
            raise ValueError("cash movement amount must be non-negative")
        return self


class UnifiedFinancialPlanningInput(FinancialPlanningContract):
    plan_id: str = Field(min_length=1)
    valuation_date: date
    annual_discount_rate: UnitInterval
    cvar_confidence_level: UnitInterval = 0.95
    scenarios: list[FinancialScenarioProbability]
    events: list[FinancialCashflowEvent]
    data_provenance: Literal["observed", "mixed", "synthetic"]
    data_provenance_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_plan(self):
        if not 0.5 <= float(self.cvar_confidence_level) < 1.0:
            raise ValueError("cvar_confidence_level must be in [0.5, 1)")
        if not self.scenarios:
            raise ValueError("at least one financial scenario is required")
        ids = [row.scenario_id for row in self.scenarios]
        if len(ids) != len(set(ids)):
            raise ValueError("financial scenario IDs must be unique")
        if abs(sum(float(row.probability) for row in self.scenarios) - 1.0) > 1e-8:
            raise ValueError("financial scenario probabilities must sum to one")
        event_ids = [row.event_id for row in self.events]
        if len(event_ids) != len(set(event_ids)):
            raise ValueError("financial event IDs must be unique")
        scenario_ids = set(ids)
        for event in self.events:
            if event.scenario_id not in scenario_ids:
                raise ValueError(f"event {event.event_id} references an unknown scenario")
            if event.event_date < self.valuation_date:
                raise ValueError(f"event {event.event_id} precedes valuation_date")
        source_refs = [row.source_reference for row in self.events if row.event_basis == "cash_movement"]
        if len(source_refs) != len(set(source_refs)):
            raise ValueError("cash-movement source_reference values must be unique to prevent double counting")
        if self.data_provenance == "observed" and any(
            row.event_basis == "cash_movement" and row.source_model.lower().startswith("synthetic")
            for row in self.events
        ):
            raise ValueError("observed plan cannot include synthetic cash-movement source rows")
        return self


class FinancialScenarioStakeholderResult(FinancialPlanningContract):
    scenario_id: str
    probability: UnitInterval
    party: FinancialParty
    nominal_net_cashflow_toman: float
    discounted_npv_toman: float
    maximum_cumulative_funding_need_toman: NonNegativeFinite
    cash_movement_count: StrictInt = Field(ge=0)


class FinancialStakeholderRiskSummary(FinancialPlanningContract):
    party: FinancialParty
    expected_npv_toman: float
    lower_tail_var_toman: float
    lower_tail_cvar_toman: float
    expected_funding_need_toman: NonNegativeFinite
    worst_case_funding_need_toman: NonNegativeFinite


class UnifiedFinancialPlanReport(FinancialPlanningContract):
    plan_id: str
    scenario_count: StrictInt = Field(ge=1)
    total_event_count: StrictInt = Field(ge=0)
    cash_movement_count: StrictInt = Field(ge=0)
    excluded_settlement_allocation_count: StrictInt = Field(ge=0)
    excluded_non_cash_accrual_count: StrictInt = Field(ge=0)
    duplicate_transaction_id_count: StrictInt = Field(ge=0)
    stakeholder_summaries: list[FinancialStakeholderRiskSummary]
    scenario_stakeholder_results: list[FinancialScenarioStakeholderResult]
    platform_expected_npv_toman: float
    platform_lower_tail_var_toman: float
    platform_lower_tail_cvar_toman: float
    platform_expected_working_capital_need_toman: NonNegativeFinite
    platform_worst_case_working_capital_need_toman: NonNegativeFinite
    input_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    data_provenance: Literal["observed", "mixed", "synthetic"]
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    run_metadata: dict[str, Any]


def _hash(payload: object) -> str:
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def _lower_tail(values: list[tuple[float, float]], confidence: float) -> tuple[float, float]:
    ordered = sorted(values, key=lambda row: row[0])
    cumulative = 0.0
    var = ordered[0][0]
    for value, probability in ordered:
        cumulative += probability
        if cumulative >= (1.0 - confidence) - 1e-12:
            var = value
            break
    tail_mass = 1.0 - confidence
    remaining = tail_mass
    total = 0.0
    for value, probability in ordered:
        take = min(probability, remaining)
        total += value * take
        remaining -= take
        if remaining <= 1e-12:
            break
    return var, total / tail_mass


def build_unified_financial_plan(
    plan: UnifiedFinancialPlanningInput | dict[str, Any],
) -> UnifiedFinancialPlanReport:
    model = plan if isinstance(plan, UnifiedFinancialPlanningInput) else UnifiedFinancialPlanningInput.model_validate(plan)
    scenarios = {row.scenario_id: float(row.probability) for row in model.scenarios}
    events_by_scenario: dict[str, list[FinancialCashflowEvent]] = defaultdict(list)
    for event in model.events:
        events_by_scenario[event.scenario_id].append(event)

    parties: tuple[FinancialParty, ...] = (
        "platform", "independent_owner", "customer", "external_provider", "capital_provider", "government"
    )
    results: list[FinancialScenarioStakeholderResult] = []
    values_by_party: dict[str, list[tuple[float, float]]] = defaultdict(list)
    working_by_party: dict[str, list[tuple[float, float]]] = defaultdict(list)

    cash_count = sum(row.event_basis == "cash_movement" for row in model.events)
    settlement_count = sum(row.event_basis == "settlement_allocation" for row in model.events)
    accrual_count = sum(row.event_basis == "accrual_non_cash" for row in model.events)
    transaction_counts: dict[str, int] = defaultdict(int)
    for row in model.events:
        if row.transaction_id:
            transaction_counts[row.transaction_id] += 1
    duplicate_transactions = sum(count > 1 for count in transaction_counts.values())

    discount_rate = float(model.annual_discount_rate)
    confidence = float(model.cvar_confidence_level)
    for scenario_id, probability in sorted(scenarios.items()):
        scenario_events = sorted(
            (row for row in events_by_scenario[scenario_id] if row.event_basis == "cash_movement"),
            key=lambda row: (row.event_date, row.event_id),
        )
        for party in parties:
            nominal = 0.0
            npv = 0.0
            cumulative = 0.0
            minimum_cumulative = 0.0
            movement_count = 0
            daily_signed: dict[date, float] = defaultdict(float)
            for event in scenario_events:
                signed = 0.0
                if event.from_party == party:
                    signed -= float(event.amount_toman)
                if event.to_party == party:
                    signed += float(event.amount_toman)
                if signed == 0.0:
                    continue
                movement_count += 1
                nominal += signed
                daily_signed[event.event_date] += signed
                days = (event.event_date - model.valuation_date).days
                discount = (1.0 + discount_rate) ** (days / 365.2425)
                npv += signed / discount
            # Intraday settlement order is not modeled; aggregate same-date
            # movements before measuring a cumulative cash deficit.
            for event_date in sorted(daily_signed):
                cumulative += daily_signed[event_date]
                minimum_cumulative = min(minimum_cumulative, cumulative)
            funding_need = max(0.0, -minimum_cumulative)
            results.append(FinancialScenarioStakeholderResult(
                scenario_id=scenario_id,
                probability=probability,
                party=party,
                nominal_net_cashflow_toman=nominal,
                discounted_npv_toman=npv,
                maximum_cumulative_funding_need_toman=funding_need,
                cash_movement_count=movement_count,
            ))
            values_by_party[party].append((npv, probability))
            working_by_party[party].append((funding_need, probability))

    summaries: list[FinancialStakeholderRiskSummary] = []
    for party in parties:
        party_results = [row for row in results if row.party == party]
        expected_npv = sum(float(row.discounted_npv_toman) * float(row.probability) for row in party_results)
        var, cvar = _lower_tail(values_by_party[party], confidence)
        expected_funding = sum(value * p for value, p in working_by_party[party])
        worst_funding = max(value for value, _ in working_by_party[party])
        summaries.append(FinancialStakeholderRiskSummary(
            party=party,
            expected_npv_toman=expected_npv,
            lower_tail_var_toman=var,
            lower_tail_cvar_toman=cvar,
            expected_funding_need_toman=expected_funding,
            worst_case_funding_need_toman=worst_funding,
        ))

    platform = next(row for row in summaries if row.party == "platform")
    warnings = [
        "Cash NPV is calculated from explicit transfers; settlement allocations and non-cash accruals are excluded.",
        "Management cash-flow analysis is not an IFRS/GAAP revenue-recognition or tax conclusion.",
        "All amounts are nominal Toman; inflation, taxes and financing are included only when explicit cash events are supplied.",
    ]
    if settlement_count:
        warnings.append("Settlement-allocation rows are retained in input lineage but excluded from cash NPV to prevent duplicate recognition.")
    if accrual_count:
        warnings.append("Non-cash accrual rows are excluded from cash NPV.")
    if duplicate_transactions:
        warnings.append("Some transaction IDs appear on multiple transfer legs; inspect event-level lineage to confirm the split is intentional.")
    if model.data_provenance == "synthetic":
        warnings.append("Synthetic cash flows are software evidence only and do not establish business economics.")

    input_payload = model.model_dump(mode="json")
    metadata = build_run_metadata(
        model_name="unified_multi_stakeholder_financial_planning",
        optimality_scope="scenario-based discounted cash-flow, stakeholder attribution, working-capital and lower-tail NPV analysis",
        assumptions=[
            "every cash movement is a transfer from one participant to another",
            "the same transfer is negative to payer and positive to recipient",
            "only event_basis=cash_movement enters cash NPV and working-capital calculations",
            "discounting uses an effective annual rate and ACT/365.2425 time convention",
        ],
        limitations=[
            "no automatic accounting classification or statutory reporting conclusion",
            "cash-flow completeness depends on upstream source adapters and explicit event mapping",
            "working-capital need is the maximum cumulative deficit from zero opening cash; opening balances are not modeled",
            "scenario probabilities are analyst-supplied and must be validated separately",
        ],
        input_payload=input_payload,
        config_payload={"annual_discount_rate": discount_rate, "cvar_confidence_level": confidence},
        model_version="0.30.0",
    )
    return UnifiedFinancialPlanReport(
        plan_id=model.plan_id,
        scenario_count=len(model.scenarios),
        total_event_count=len(model.events),
        cash_movement_count=cash_count,
        excluded_settlement_allocation_count=settlement_count,
        excluded_non_cash_accrual_count=accrual_count,
        duplicate_transaction_id_count=duplicate_transactions,
        stakeholder_summaries=summaries,
        scenario_stakeholder_results=results,
        platform_expected_npv_toman=platform.expected_npv_toman,
        platform_lower_tail_var_toman=platform.lower_tail_var_toman,
        platform_lower_tail_cvar_toman=platform.lower_tail_cvar_toman,
        platform_expected_working_capital_need_toman=platform.expected_funding_need_toman,
        platform_worst_case_working_capital_need_toman=platform.worst_case_funding_need_toman,
        input_sha256=_hash(input_payload),
        data_provenance=model.data_provenance,
        warnings=warnings,
        limitations=[
            "source-event mapping is explicit; the framework does not silently synthesize missing financial flows",
            "stakeholder NPV is a management cash metric rather than external financial-statement income",
        ],
        run_metadata=metadata,
    )
