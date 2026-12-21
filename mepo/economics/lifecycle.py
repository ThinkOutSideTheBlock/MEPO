"""Discounted asset lifecycle cost and economic-depreciation calculations.

This module provides management decision-support valuations. It is not a
statutory depreciation schedule, tax calculation, or accounting conclusion.
"""
from __future__ import annotations

from math import isfinite

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from mepo.schemas import NonNegativeFinite, PositiveFinite, UnitInterval, build_run_metadata, stable_payload_hash


AVERAGE_MONTH_DAYS = 365.2425 / 12.0
AVERAGE_MONTH_HOURS = AVERAGE_MONTH_DAYS * 24.0


class AssetLifecycleProfile(BaseModel):
    """Explicit monthly expected-cost profile for one platform-owned asset."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    asset_id: str = Field(min_length=1)
    acquisition_cost_toman: PositiveFinite
    installation_commissioning_cost_toman: NonNegativeFinite
    useful_life_months: StrictInt = Field(gt=0, le=600)
    residual_value_toman: NonNegativeFinite
    annual_discount_rate: UnitInterval
    planned_maintenance_cost_per_month_toman: NonNegativeFinite
    expected_repair_cost_per_month_toman: NonNegativeFinite
    insurance_cost_per_month_toman: NonNegativeFinite
    expected_downtime_hours_per_month: NonNegativeFinite
    downtime_opportunity_cost_per_hour_toman: NonNegativeFinite
    end_of_life_disposal_cost_toman: NonNegativeFinite

    @model_validator(mode="after")
    def validate_economic_bounds(self):
        if not self.asset_id.strip():
            raise ValueError("asset_id must be non-blank")
        depreciable_basis = (
            float(self.acquisition_cost_toman)
            + float(self.installation_commissioning_cost_toman)
        )
        if float(self.residual_value_toman) > depreciable_basis:
            raise ValueError("residual_value_toman cannot exceed acquisition plus installation cost")
        if float(self.expected_downtime_hours_per_month) > AVERAGE_MONTH_HOURS:
            raise ValueError("expected_downtime_hours_per_month cannot exceed average calendar-month hours")
        return self


class AssetLifecycleValuation(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    asset_id: str
    useful_life_months: int
    acquisition_cost_toman: NonNegativeFinite
    installation_commissioning_cost_toman: NonNegativeFinite
    initial_capex_toman: NonNegativeFinite
    planned_maintenance_pv_toman: NonNegativeFinite
    expected_repair_pv_toman: NonNegativeFinite
    insurance_pv_toman: NonNegativeFinite
    downtime_pv_toman: NonNegativeFinite
    disposal_cost_pv_toman: NonNegativeFinite
    residual_value_pv_toman: NonNegativeFinite
    net_terminal_cost_pv_toman: float
    lifecycle_npv_cost_toman: float
    equivalent_monthly_ownership_cost_toman: float
    equivalent_daily_ownership_cost_toman: float
    straight_line_economic_depreciation_per_month_toman: NonNegativeFinite
    annual_discount_rate: UnitInterval
    monthly_discount_rate: NonNegativeFinite
    calculation_hash: str


class LifecycleValuationReport(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    valuation_method: str = "discounted_expected_lifecycle_cost_with_eac"
    depreciation_method: str = "straight_line_economic_depreciation_for_management_reporting_only"
    currency: str = "Toman"
    valuations: list[AssetLifecycleValuation]
    run_metadata: dict


def value_asset_lifecycle(profile: AssetLifecycleProfile | dict) -> AssetLifecycleValuation:
    """Calculate lifecycle NPV cost and equivalent ownership charge.

    Monthly costs are assumed paid at each month-end. Acquisition and
    installation are paid at time zero. Residual recovery and disposal cost
    occur at the end of useful life. All amounts are nominal Toman amounts;
    the annual discount rate is converted to an effective monthly rate.
    """
    item = profile if isinstance(profile, AssetLifecycleProfile) else AssetLifecycleProfile.model_validate(profile)
    annual_rate = float(item.annual_discount_rate)
    monthly_rate = (1.0 + annual_rate) ** (1.0 / 12.0) - 1.0
    life = int(item.useful_life_months)

    def pv_monthly(amount: float) -> float:
        if amount == 0.0:
            return 0.0
        if monthly_rate == 0.0:
            return amount * life
        return amount * (1.0 - (1.0 + monthly_rate) ** (-life)) / monthly_rate

    maintenance_pv = pv_monthly(float(item.planned_maintenance_cost_per_month_toman))
    repair_pv = pv_monthly(float(item.expected_repair_cost_per_month_toman))
    insurance_pv = pv_monthly(float(item.insurance_cost_per_month_toman))
    monthly_downtime_cost = (
        float(item.expected_downtime_hours_per_month)
        * float(item.downtime_opportunity_cost_per_hour_toman)
    )
    downtime_pv = pv_monthly(monthly_downtime_cost)
    terminal_discount = (1.0 + monthly_rate) ** (-life)
    disposal_pv = float(item.end_of_life_disposal_cost_toman) * terminal_discount
    residual_pv = float(item.residual_value_toman) * terminal_discount
    net_terminal_pv = disposal_pv - residual_pv
    initial_capex = (
        float(item.acquisition_cost_toman)
        + float(item.installation_commissioning_cost_toman)
    )
    npv = initial_capex + maintenance_pv + repair_pv + insurance_pv + downtime_pv + net_terminal_pv
    if not isfinite(npv):
        raise ValueError("lifecycle NPV is not finite")

    if monthly_rate == 0.0:
        eac_monthly = npv / life
    else:
        capital_recovery_factor = monthly_rate / (1.0 - (1.0 + monthly_rate) ** (-life))
        eac_monthly = npv * capital_recovery_factor
    eac_daily = eac_monthly / AVERAGE_MONTH_DAYS
    depreciation_monthly = max(0.0, initial_capex - float(item.residual_value_toman)) / life

    calculation_payload = {
        "profile": item.model_dump(mode="json"),
        "method": "month_end_cash_flows; time_zero_capex; terminal_disposal_minus_residual; effective_monthly_discounting",
        "average_month_days": AVERAGE_MONTH_DAYS,
    }
    return AssetLifecycleValuation(
        asset_id=item.asset_id,
        useful_life_months=life,
        acquisition_cost_toman=float(item.acquisition_cost_toman),
        installation_commissioning_cost_toman=float(item.installation_commissioning_cost_toman),
        initial_capex_toman=initial_capex,
        planned_maintenance_pv_toman=maintenance_pv,
        expected_repair_pv_toman=repair_pv,
        insurance_pv_toman=insurance_pv,
        downtime_pv_toman=downtime_pv,
        disposal_cost_pv_toman=disposal_pv,
        residual_value_pv_toman=residual_pv,
        net_terminal_cost_pv_toman=net_terminal_pv,
        lifecycle_npv_cost_toman=npv,
        equivalent_monthly_ownership_cost_toman=eac_monthly,
        equivalent_daily_ownership_cost_toman=eac_daily,
        straight_line_economic_depreciation_per_month_toman=depreciation_monthly,
        annual_discount_rate=annual_rate,
        monthly_discount_rate=monthly_rate,
        calculation_hash=stable_payload_hash(calculation_payload),
    )


def build_lifecycle_valuation_report(profiles: list[AssetLifecycleProfile | dict]) -> LifecycleValuationReport:
    valuations = [value_asset_lifecycle(profile) for profile in profiles]
    input_payload = [
        item.model_dump(mode="json") if isinstance(item, AssetLifecycleProfile) else item
        for item in profiles
    ]
    return LifecycleValuationReport(
        valuations=valuations,
        run_metadata=build_run_metadata(
            model_name="asset_lifecycle_economics",
            optimality_scope="deterministic discounted-cash-flow valuation under explicit monthly expected-cost assumptions",
            assumptions=[
                "acquisition and installation cash outflows occur at time zero",
                "monthly operating costs occur at each month end",
                "residual recovery and disposal cost occur at the end of useful life",
                "monthly discount rate is derived from an effective annual discount rate",
                "economic depreciation is straight-line and is reported separately from cash-flow NPV",
            ],
            limitations=[
                "expected repair and downtime costs are monthly analyst inputs, not fitted failure distributions",
                "no inflation, tax, financing schedule, changing utilization, or salvage-price uncertainty is modelled",
                "straight-line economic depreciation is a management metric, not statutory or tax depreciation",
                "downtime opportunity cost can double count service shortfall if the same loss is also charged elsewhere",
            ],
            input_payload=input_payload,
            config_payload={"average_month_days": AVERAGE_MONTH_DAYS},
        ),
    )
