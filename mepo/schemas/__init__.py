"""Canonical, validated input and run-metadata contracts for MEPO models."""

from .contracts import (
    BookingCalendarRecord,
    FinancialInput,
    FinancialPolicy,
    FiniteFloat,
    UnitInterval,
    LocationInput,
    ModelRunMetadata,
    PositiveFinite,
    NonNegativeFinite,
    RentalTaskInput,
    RouteTaskInput,
    VehicleInput,
    validate_scenario_config,
    build_run_metadata,
    stable_payload_hash,
)

__all__ = [
    "BookingCalendarRecord", "FinancialInput", "FinancialPolicy", "LocationInput",
    "ModelRunMetadata", "FiniteFloat", "UnitInterval", "PositiveFinite", "NonNegativeFinite", "RentalTaskInput", "RouteTaskInput", "VehicleInput",
    "validate_scenario_config",
    "build_run_metadata", "stable_payload_hash",
]
