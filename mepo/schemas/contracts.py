"""Canonical Pydantic contracts for MEPO research-model boundaries.

These contracts validate analytical inputs. They do not implement booking,
payment, dispatch, or any production marketplace workflow.
"""
from __future__ import annotations

from datetime import datetime
from math import isfinite
import hashlib
import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, BeforeValidator, model_validator

def _reject_boolean_numeric(value):
    if isinstance(value, bool):
        raise ValueError("boolean values are not valid numeric inputs")
    return value


FiniteFloat = Annotated[float, BeforeValidator(_reject_boolean_numeric), Field(allow_inf_nan=False)]
NonNegativeFinite = Annotated[float, BeforeValidator(_reject_boolean_numeric), Field(ge=0, allow_inf_nan=False)]
PositiveFinite = Annotated[float, BeforeValidator(_reject_boolean_numeric), Field(gt=0, allow_inf_nan=False)]
UnitInterval = Annotated[float, BeforeValidator(_reject_boolean_numeric), Field(ge=0, le=1, allow_inf_nan=False)]


class MEPOModel(BaseModel):
    model_config = ConfigDict(extra="allow", validate_assignment=True)


class LocationInput(MEPOModel):
    location_id: str = Field(min_length=1)
    x_km: FiniteFloat
    y_km: FiniteFloat


class RouteTaskInput(MEPOModel):
    task_id: str = Field(min_length=1)
    task_type: Literal[
        "supplier_pickup", "customer_pickup", "customer_delivery", "supplier_return"
    ]
    x_km: FiniteFloat
    y_km: FiniteFloat
    service_min: NonNegativeFinite
    earliest_min: NonNegativeFinite
    latest_min: NonNegativeFinite
    load_units: PositiveFinite
    load_delta: FiniteFloat
    # Optional physical payload dimensions. They are signed just like
    # load_delta: positive at pickup and negative at delivery. Zero keeps
    # legacy routing tasks dimension-neutral.
    load_delta_kg: FiniteFloat = 0.0
    load_delta_m3: FiniteFloat = 0.0
    equipment_category: str | None = None
    pair_id: str | None = None
    pair_role: Literal["pickup", "delivery"] | None = None
    location_id: str | None = None
    asset_id: str | None = None
    transfer_id: str | None = None
    # Optional minimum time from completion of this pair's pickup service to
    # start of its delivery service. Used for externally calibrated lane time.
    min_elapsed_after_pair_pickup_min: NonNegativeFinite | None = None

    @model_validator(mode="after")
    def validate_task_semantics(self):
        if self.equipment_category is not None and not self.equipment_category.strip():
            raise ValueError("equipment_category must be null or a non-blank identifier")
        if self.latest_min < self.earliest_min:
            raise ValueError("latest_min must be greater than or equal to earliest_min")
        expected_positive = self.task_type in {"supplier_pickup", "customer_pickup"}
        if expected_positive and self.load_delta <= 0:
            raise ValueError("pickup task must have positive load_delta")
        if not expected_positive and self.load_delta >= 0:
            raise ValueError("delivery/return task must have negative load_delta")
        if abs(abs(self.load_delta) - self.load_units) > 1e-8:
            raise ValueError("abs(load_delta) must equal load_units")
        if expected_positive and (self.load_delta_kg < 0 or self.load_delta_m3 < 0):
            raise ValueError("pickup payload dimensions must be non-negative")
        if not expected_positive and (self.load_delta_kg > 0 or self.load_delta_m3 > 0):
            raise ValueError("delivery payload dimensions must be non-positive")
        if self.pair_id:
            expected_role = "pickup" if expected_positive else "delivery"
            if self.pair_role != expected_role:
                raise ValueError(f"{self.task_type} requires pair_role={expected_role!r}")
        elif self.pair_role is not None:
            raise ValueError("pair_role cannot be set without pair_id")
        if self.min_elapsed_after_pair_pickup_min is not None:
            if not self.pair_id or self.pair_role != "delivery":
                raise ValueError("min_elapsed_after_pair_pickup_min is allowed only on a paired delivery task")
        return self


class VehicleInput(MEPOModel):
    vehicle_id: str = Field(min_length=1)
    capacity_units: PositiveFinite
    shift_start_min: NonNegativeFinite
    shift_end_min: NonNegativeFinite
    fixed_activation_cost_toman: NonNegativeFinite
    cost_per_km_toman: NonNegativeFinite
    driver_cost_per_hour_toman: NonNegativeFinite
    # Integrated multi-trip scheduling: sequential service at the common depot
    # after a trip returns. This is separate from a driver rest requirement.
    depot_turnaround_min: NonNegativeFinite = 30.0
    # Minimum non-overlapping driver rest after depot turnaround and before
    # the next departure. Zero means no break rule has been declared.
    driver_rest_between_trips_min: NonNegativeFinite = 0.0
    # None means no constraint is declared for that dimension. In integrated
    # scenarios, if a vehicle declares a dimension, every transferable asset
    # must provide the corresponding measurement.
    max_payload_weight_kg: PositiveFinite | None = None
    max_payload_volume_m3: PositiveFinite | None = None
    # None means all categories are supported; a non-empty list is explicit.
    supported_equipment_categories: list[str] | None = None

    @model_validator(mode="after")
    def validate_shift(self):
        if self.shift_end_min < self.shift_start_min:
            raise ValueError("shift_end_min must be >= shift_start_min")
        if self.supported_equipment_categories is not None:
            values = [value.strip() for value in self.supported_equipment_categories]
            if not values or any(not value for value in values):
                raise ValueError("supported_equipment_categories must be null or a non-empty list of non-blank categories")
            if len(values) != len(set(values)):
                raise ValueError("supported_equipment_categories must be unique")
            object.__setattr__(self, "supported_equipment_categories", values)
        return self


class RentalTaskInput(MEPOModel):
    """Input record for task generation; status is mandatory and never inferred."""
    booking_id: str = Field(min_length=1)
    asset_id: str = Field(min_length=1)
    customer_location_id: str = Field(min_length=1)
    rental_start: datetime
    rental_end: datetime
    status: Literal[
        "confirmed", "cancelled", "rejected", "owner_pending", "owner_accepted",
        "payment_pending", "payment_authorized", "payment_failed", "hold_expired",
        "returned", "closed",
    ]
    route_load_units: PositiveFinite | None = None

    @model_validator(mode="after")
    def validate_rental_period(self):
        if self.rental_end <= self.rental_start:
            raise ValueError("rental_end must be later than rental_start")
        return self


class BookingCalendarRecord(MEPOModel):
    booking_id: str = Field(min_length=1)
    asset_id: str = Field(min_length=1)
    start: datetime
    end: datetime
    status: Literal[
        "confirmed", "pending_hold", "in_progress", "awaiting_owner_confirmation",
        "owner_pending", "payment_pending", "payment_authorized", "cancelled",
        "rejected", "owner_rejected", "payment_failed", "hold_expired",
    ]
    hold_expires_at: datetime | None = None
    pre_start_buffer_hours: NonNegativeFinite | None = None
    post_rental_buffer_hours: NonNegativeFinite | None = None

    @model_validator(mode="after")
    def validate_period(self):
        if self.end <= self.start:
            raise ValueError("booking end must be later than start")
        provisional_states = {
            "pending_hold", "awaiting_owner_confirmation", "owner_pending",
            "payment_pending", "payment_authorized",
        }
        if self.status in provisional_states and self.hold_expires_at is None:
            raise ValueError(f"{self.status} booking must have hold_expires_at")
        return self


class FinancialPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    commission_base_treatment: Literal["gross_equipment_rental"] = "gross_equipment_rental"
    commission_base_adjustment_policy: Literal[
        "no_discount_tax_refund_or_chargeback_adjustments_in_synthetic_0_1_f"
    ] = "no_discount_tax_refund_or_chargeback_adjustments_in_synthetic_0_1_f"
    delivery_fee_treatment: Literal["gross_principal", "net_pass_through"] = "gross_principal"
    deposit_treatment: Literal["liability_excluded_from_gmv"] = "liability_excluded_from_gmv"
    refund_treatment: Literal["none"] = "none"
    tax_treatment: Literal["none"] = "none"
    chargeback_treatment: Literal["none"] = "none"
    contribution_measure: Literal["management_contribution_not_ifrs_revenue"] = (
        "management_contribution_not_ifrs_revenue"
    )
    payment_processor_fee_rate: UnitInterval = 0.008
    payment_fee_base: Literal["equipment_rental_plus_delivery_fee"] = "equipment_rental_plus_delivery_fee"


class FinancialInput(MEPOModel):
    ownership_type: Literal["owned", "third_party"]
    equipment_rental_amount_toman: NonNegativeFinite
    commission_rate: UnitInterval
    delivery_fee_collected_toman: NonNegativeFinite
    delivery_cost_toman: NonNegativeFinite
    payment_cost_toman: NonNegativeFinite | None = None
    support_cost_toman: NonNegativeFinite
    maintenance_cost_toman: NonNegativeFinite
    capital_cost_toman: NonNegativeFinite
    expected_risk_cost_toman: NonNegativeFinite
    refundable_deposit_toman: NonNegativeFinite
    payment_cost_rate: UnitInterval | None = None
    payment_fee_base_toman: NonNegativeFinite | None = None
    financial_policy: FinancialPolicy | None = None

    @model_validator(mode="after")
    def validate_payment_fee(self):
        if self.payment_cost_rate is not None:
            if self.payment_fee_base_toman is None:
                raise ValueError("payment_fee_base_toman is required when payment_cost_rate is set")
            if self.payment_cost_toman is not None:
                raise ValueError("provide payment_cost_rate/base OR fixed payment_cost_toman, not both")
        elif self.payment_cost_toman is None:
            raise ValueError("payment cost must be explicit: provide fixed payment_cost_toman or payment_cost_rate/base")
        return self


class ModelRunMetadata(MEPOModel):
    model_name: str = Field(min_length=1)
    model_version: str = "0.2.0"
    optimality_scope: str = Field(min_length=1)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    input_contract_version: str = "0.2.0"
    input_hash: str = Field(min_length=64, max_length=64)
    config_hash: str = Field(min_length=64, max_length=64)
    solver_name: str | None = None
    solver_version: str | None = None
    termination_status: str | None = None
    solver_gap: NonNegativeFinite | None = None
    time_limit_seconds: PositiveFinite | None = None
    random_seed: int | None = None


def stable_payload_hash(payload) -> str:
    """Hash a JSON-compatible payload deterministically; reject NaN/Inf with a useful path."""
    def check_finite(value, path="payload"):
        if isinstance(value, BaseModel):
            check_finite(value.model_dump(mode="python"), path)
        elif isinstance(value, dict):
            for key, child in value.items():
                check_finite(child, f"{path}.{key}")
        elif isinstance(value, (list, tuple)):
            for index, child in enumerate(value):
                check_finite(child, f"{path}[{index}]")
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            if not isfinite(float(value)):
                raise ValueError(f"{path} must be finite")
        elif hasattr(value, "item") and callable(value.item):
            # Handle NumPy scalar values without adding a NumPy dependency here.
            try:
                scalar = value.item()
            except (ValueError, TypeError):
                return
            if isinstance(scalar, (int, float)) and not isinstance(scalar, bool):
                if not isfinite(float(scalar)):
                    raise ValueError(f"{path} must be finite")

    check_finite(payload)
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, default=str, allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_run_metadata(
    model_name: str,
    optimality_scope: str,
    assumptions: list[str] | None = None,
    limitations: list[str] | None = None,
    *,
    input_payload=None,
    config_payload=None,
    input_hash: str | None = None,
    config_hash: str | None = None,
    solver_name: str | None = None,
    solver_version: str | None = None,
    termination_status: str | None = None,
    solver_gap: float | None = None,
    time_limit_seconds: float | None = None,
    random_seed: int | None = None,
    model_version: str = "0.2.0",
    input_contract_version: str = "0.2.0",
) -> dict:
    """Create mandatory provenance metadata for an analytical model result."""
    if input_hash is None and input_payload is None:
        raise ValueError("Every model run must provide input_payload or input_hash")
    if config_hash is None and config_payload is None:
        raise ValueError("Every model run must provide config_payload or config_hash")
    return ModelRunMetadata(
        model_name=model_name,
        model_version=model_version,
        input_contract_version=input_contract_version,
        optimality_scope=optimality_scope,
        assumptions=assumptions or [],
        limitations=limitations or [],
        input_hash=input_hash or stable_payload_hash(input_payload),
        config_hash=config_hash or stable_payload_hash(config_payload),
        solver_name=solver_name,
        solver_version=solver_version,
        termination_status=termination_status,
        solver_gap=solver_gap,
        time_limit_seconds=time_limit_seconds,
        random_seed=random_seed,
    ).model_dump()


def ensure_finite_nonnegative(mapping: dict, names: list[str], context: str) -> None:
    """Reusable guard for numeric config blocks that are not Pydantic models."""
    for name in names:
        value = mapping[name]
        if isinstance(value, bool):
            raise ValueError(f"{context}.{name} must be numeric, not boolean")
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{context}.{name} must be numeric") from exc
        if not isfinite(number) or number < 0:
            raise ValueError(f"{context}.{name} must be finite and non-negative")


def validate_scenario_config(config: dict) -> dict:
    """Validate all numeric leaves are finite and validate supported policies.

    This is a research-model configuration contract, not a business-policy
    recommendation. Unsupported financial treatments fail rather than being
    echoed while silently applying different arithmetic.
    """
    def walk(value, path="config"):
        if isinstance(value, dict):
            for key, child in value.items():
                walk(child, f"{path}.{key}")
        elif isinstance(value, list):
            for idx, child in enumerate(value):
                walk(child, f"{path}[{idx}]")
        elif isinstance(value, bool) or value is None or isinstance(value, str):
            return
        elif isinstance(value, (int, float)):
            if not isfinite(float(value)):
                raise ValueError(f"{path} must be finite")

    walk(config)
    marketplace = config.get("marketplace", {})
    if "temporary_hold_minutes" in marketplace:
        hold_minutes = marketplace["temporary_hold_minutes"]
        if (isinstance(hold_minutes, bool) or not isfinite(float(hold_minutes))
                or int(float(hold_minutes)) != float(hold_minutes) or int(float(hold_minutes)) <= 0):
            raise ValueError("marketplace.temporary_hold_minutes must be a finite positive integer")
    for category, rate in marketplace.get("commission_rates_by_category", {}).items():
        if isinstance(rate, bool):
            raise ValueError(f"marketplace.commission_rates_by_category.{category} must be numeric, not boolean")
        if not 0 <= float(rate) <= 1:
            raise ValueError(f"marketplace.commission_rates_by_category.{category} must be in [0, 1]")
    logistics = config.get("logistics", {})
    speed_raw = logistics.get("average_vehicle_speed_kmh", 25.0)
    if isinstance(speed_raw, bool):
        raise ValueError("logistics.average_vehicle_speed_kmh must be numeric, not boolean")
    speed = float(speed_raw)
    if speed <= 0:
        raise ValueError("logistics.average_vehicle_speed_kmh must be positive")
    for key in ("distance_cost_per_km_toman", "driver_cost_per_hour_toman", "vehicle_activation_cost_toman"):
        if key in logistics:
            ensure_finite_nonnegative(logistics, [key], "logistics")
    booking = config.get("booking", {})
    notice = booking.get("minimum_notice_minutes", 0)
    if isinstance(notice, bool) or int(notice) != float(notice) or int(notice) < 0:
        raise ValueError("booking.minimum_notice_minutes must be a non-negative integer")
    for key in ("pre_start_buffer_hours_default", "post_rental_buffer_hours_default"):
        if key in booking:
            ensure_finite_nonnegative(booking, [key], "booking")
    # Reuse the pricing validator so Boolean/non-finite rate-card values fail
    # at the configuration boundary, not later during quote generation.
    from mepo.economics.pricing import validate_owned_rate_card
    if config.get("owned_pricing", {}).get("rates"):
        validate_owned_rate_card(config)
    FinancialPolicy.model_validate(config.get("financial_policy", {}))
    return {
        "valid": True,
        "numeric_values_finite": True,
        "supported_financial_policy": True,
        "run_metadata": build_run_metadata(
            "scenario_configuration_validation",
            "deterministic_contract_validation_not_optimization",
            ["all numeric configuration leaves must be finite", "only explicitly supported financial treatments are accepted"],
            ["does not validate real-world market calibration or legal/accounting suitability"],
            input_payload=config,
            config_payload=config,
        ),
    }
