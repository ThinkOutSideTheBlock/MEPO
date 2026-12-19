"""Shared, validated result contract for MEPO estimation experiments."""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from mepo.estimation.demand import MonthlyDemandEstimate
from mepo.estimation.duration import RentalDurationEstimate
from mepo.schemas.contracts import ModelRunMetadata


class EstimationRunReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report_id: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    model_version: str = "0.4.0"
    data_provenance: Literal["synthetic", "observed", "mixed"]
    data_provenance_note: str = Field(min_length=1)
    observation_start: date
    observation_end_exclusive: date
    demand_request_records: int = Field(ge=0)
    rental_episode_records: int = Field(ge=0)
    rental_duration_records_excluded_competing_risks: int = Field(default=0, ge=0)
    source_record_counts: dict[str, int] = Field(default_factory=dict)
    validation_warnings: list[str] = Field(default_factory=list)
    demand_estimates: list[MonthlyDemandEstimate]
    rental_duration_estimates: list[RentalDurationEstimate]
    run_metadata: ModelRunMetadata

    @model_validator(mode="after")
    def validate_report_window(self):
        if self.observation_end_exclusive <= self.observation_start:
            raise ValueError("observation_end_exclusive must follow observation_start")
        return self

    def to_dict(self) -> dict:
        return self.model_dump(mode="json")
