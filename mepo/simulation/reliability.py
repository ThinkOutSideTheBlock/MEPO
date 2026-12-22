"""Adapters from empirical MEPO 0.19 asset reliability reports to simulator policies."""
from __future__ import annotations

from typing import Literal

from mepo.economics.reliability import AssetReliabilityOutput
from mepo.simulation.contracts import AssetReliabilityPolicy

RateBasis = Literal["point_estimate", "upper_confidence_bound"]
RepairDurationStatistic = Literal["mean", "median", "p90"]


def build_asset_reliability_policies(
    reliability_output: AssetReliabilityOutput | dict,
    *,
    repair_costs_toman: dict[str, float],
    cost_bearers: dict[str, Literal["platform", "owner"]],
    source_note: str,
    owner_ids: dict[str, str] | None = None,
    rate_basis: RateBasis = "upper_confidence_bound",
    repair_duration_statistic: RepairDurationStatistic = "mean",
    repair_duration_overrides_hours: dict[str, float] | None = None,
    response_delay_by_asset_hours: dict[str, tuple[float, float, float]] | None = None,
    post_repair_check_hours_by_asset: dict[str, float] | None = None,
) -> list[AssetReliabilityPolicy]:
    """Convert a 0.19 reliability report into 0.20 asset-level simulator policies.

    Failure rates come from either the per-asset point estimate or its exact
    Poisson upper confidence bound. Repair duration uses one explicitly chosen
    historical MTTR summary statistic; when it is unavailable, an analyst must
    provide an asset-specific override. Repair cost, cost bearer, response
    delay and post-repair check are always external analyst inputs (except that
    response delay and post-repair check default to an explicit zero assumption).
    """
    if isinstance(reliability_output, AssetReliabilityOutput):
        output = reliability_output
    else:
        output = AssetReliabilityOutput.model_validate(reliability_output)
    if not source_note.strip():
        raise ValueError("source_note must be non-blank")
    if rate_basis not in {"point_estimate", "upper_confidence_bound"}:
        raise ValueError("unsupported rate_basis")
    if repair_duration_statistic not in {"mean", "median", "p90"}:
        raise ValueError("unsupported repair_duration_statistic")

    repair_duration_overrides_hours = repair_duration_overrides_hours or {}
    response_delay_by_asset_hours = response_delay_by_asset_hours or {}
    post_repair_check_hours_by_asset = post_repair_check_hours_by_asset or {}
    owner_ids = owner_ids or {}
    estimates = list(output.asset_estimates)
    asset_ids = {row.asset_id for row in estimates}
    if not asset_ids:
        raise ValueError("reliability report contains no per-asset estimates")
    if asset_ids - set(repair_costs_toman):
        missing = sorted(asset_ids - set(repair_costs_toman))
        raise ValueError(f"repair_costs_toman is missing asset IDs: {missing}")
    if asset_ids - set(cost_bearers):
        missing = sorted(asset_ids - set(cost_bearers))
        raise ValueError(f"cost_bearers is missing asset IDs: {missing}")
    for mapping_name, mapping in (
        ("repair_duration_overrides_hours", repair_duration_overrides_hours),
        ("response_delay_by_asset_hours", response_delay_by_asset_hours),
        ("post_repair_check_hours_by_asset", post_repair_check_hours_by_asset),
        ("owner_ids", owner_ids),
    ):
        unknown = set(mapping) - asset_ids
        if unknown:
            raise ValueError(f"{mapping_name} contains unknown asset IDs: {sorted(unknown)}")

    source_hash_text = ", ".join(
        f"{name}={digest}" for name, digest in sorted(output.report.source_hashes.items())
    ) or "source hashes unavailable"
    condition_note = ""
    if "condition_assessment" in output.report.source_hashes:
        condition_hash = output.report.source_hashes.get("condition_assessment", "unavailable")
        condition_note = (
            f"; condition-adjusted reliability input; condition assessment hash={condition_hash}; "
            "Poisson interval endpoints were scaled by an analyst hazard multiplier, not refitted"
        )
    if output.report.data_provenance == "synthetic":
        policy_basis = "synthetic_fixture"
    elif output.report.data_provenance == "observed":
        policy_basis = "observed_estimate"
    else:
        # A mixed empirical/synthetic estimate must not be labelled purely observed.
        policy_basis = "analyst_assumption"

    policies: list[AssetReliabilityPolicy] = []
    for estimate in sorted(estimates, key=lambda row: row.asset_id):
        asset_id = estimate.asset_id
        if rate_basis == "point_estimate":
            failure_rate = float(estimate.failure_rate_per_1000_operating_hours)
        else:
            failure_rate = float(estimate.failure_rate_ci_upper_per_1000_hours)

        statistic_field = {
            "mean": "mean_time_to_repair_hours",
            "median": "median_repair_duration_hours",
            "p90": "p90_repair_duration_hours",
        }[repair_duration_statistic]
        observed_duration = getattr(estimate, statistic_field)
        if observed_duration is None:
            if asset_id not in repair_duration_overrides_hours:
                raise ValueError(
                    f"asset {asset_id!r} has no observed {repair_duration_statistic} repair duration; "
                    "provide an explicit repair_duration_overrides_hours value"
                )
            repair_duration = float(repair_duration_overrides_hours[asset_id])
            duration_basis_note = f"repair duration analyst override={repair_duration:.6g}h"
        else:
            repair_duration = float(observed_duration)
            duration_basis_note = (
                f"repair duration uses historical {repair_duration_statistic}={repair_duration:.6g}h"
            )
        response_delay = response_delay_by_asset_hours.get(asset_id, (0.0, 0.0, 0.0))
        if len(response_delay) != 3:
            raise ValueError(f"response_delay_by_asset_hours[{asset_id!r}] must contain min/mode/max")
        policy_note = (
            f"{source_note.strip()} | reliability report provenance={output.report.data_provenance}; "
            f"observation window={output.report.observation_start.isoformat()} to "
            f"{output.report.observation_end_exclusive.isoformat()} ({output.report.observation_timezone}); "
            f"rate_basis={rate_basis}; rate={failure_rate:.8g}/1000 operating hours; "
            f"{duration_basis_note}; repair cost and cost bearer analyst-supplied; "
            f"response delay and post-repair check are analyst assumptions{condition_note}; {source_hash_text}"
        )
        if estimate.channel == "third_party_listing" and not owner_ids.get(asset_id):
            raise ValueError(
                f"third-party reliability estimate for asset {asset_id!r} requires an explicit owner_ids mapping"
            )
        policies.append(AssetReliabilityPolicy(
            asset_id=asset_id,
            channel=estimate.channel,
            owner_id=(None if estimate.channel == "owned_listing" else owner_ids[asset_id]),
            failure_rate_per_1000_operating_hours=failure_rate,
            repair_response_delay_min_hours=float(response_delay[0]),
            repair_response_delay_mode_hours=float(response_delay[1]),
            repair_response_delay_max_hours=float(response_delay[2]),
            repair_duration_min_hours=repair_duration,
            repair_duration_mode_hours=repair_duration,
            repair_duration_max_hours=repair_duration,
            post_repair_check_hours=float(post_repair_check_hours_by_asset.get(asset_id, 0.0)),
            repair_cost_per_failure_toman=float(repair_costs_toman[asset_id]),
            cost_bearer=cost_bearers[asset_id],
            policy_basis=policy_basis,
            source_note=policy_note,
        ))
    return policies
