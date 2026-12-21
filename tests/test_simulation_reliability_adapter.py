from __future__ import annotations

from datetime import datetime, timezone

import pytest

from mepo.economics.reliability import estimate_asset_reliability
from mepo.estimation.contracts import AssetRegistryRecord, AssetServiceEventRecord
from mepo.simulation.reliability import build_asset_reliability_policies

UTC = timezone.utc


def _output(*, completed_repair: bool = True, channel: str = "owned_listing"):
    owner_id = "OWNER-1" if channel == "third_party_listing" else "PLATFORM"
    asset = AssetRegistryRecord(
        asset_id="ASSET-1", equipment_category="oxygen_concentrator",
        model_name="OXY-A", channel=channel, owner_id=owner_id,
        location_id="ZONE-1", acquired_at=datetime(2025, 1, 1, tzinfo=UTC),
        first_listed_at=datetime(2025, 1, 1, tzinfo=UTC),
        technical_status="verified_operational",
    )
    if completed_repair:
        event = AssetServiceEventRecord(
            service_event_id="SVC-1", asset_id="ASSET-1", service_type="repair",
            unavailable_from=datetime(2025, 2, 1, tzinfo=UTC),
            available_again_at=datetime(2025, 2, 1, 6, tzinfo=UTC), status="completed",
        )
    else:
        event = AssetServiceEventRecord(
            service_event_id="SVC-1", asset_id="ASSET-1", service_type="repair",
            unavailable_from=datetime(2025, 2, 1, tzinfo=UTC),
            available_again_at=None, status="ongoing",
        )
    return estimate_asset_reliability(
        [asset], [event],
        observation_start=datetime(2025, 1, 1, tzinfo=UTC),
        observation_end_exclusive=datetime(2025, 3, 1, tzinfo=UTC),
        observation_timezone="UTC", data_provenance="observed",
        data_provenance_note="synthetic test source to validate estimator adapter",
        source_hashes={"fixture": "a" * 64},
    )


def test_adapter_uses_explicit_upper_confidence_bound_and_cost_inputs():
    output = _output()
    policies = build_asset_reliability_policies(
        output,
        repair_costs_toman={"ASSET-1": 125_000},
        cost_bearers={"ASSET-1": "platform"},
        source_note="Analyst cost input from cost-event reconciliation.",
        rate_basis="upper_confidence_bound",
        repair_duration_statistic="mean",
    )
    assert len(policies) == 1
    policy = policies[0]
    estimate = output.asset_estimates[0]
    assert policy.failure_rate_per_1000_operating_hours == estimate.failure_rate_ci_upper_per_1000_hours
    assert policy.repair_duration_min_hours == estimate.mean_time_to_repair_hours
    assert policy.repair_cost_per_failure_toman == 125_000
    assert policy.policy_basis == "observed_estimate"
    assert "fixture=" in policy.source_note
    assert "analyst-supplied" in policy.source_note


def test_adapter_requires_repair_duration_override_when_no_repair_completed():
    output = _output(completed_repair=False)
    with pytest.raises(ValueError, match="provide an explicit repair_duration_overrides_hours"):
        build_asset_reliability_policies(
            output,
            repair_costs_toman={"ASSET-1": 100},
            cost_bearers={"ASSET-1": "platform"},
            source_note="Test source.",
        )
    policies = build_asset_reliability_policies(
        output,
        repair_costs_toman={"ASSET-1": 100},
        cost_bearers={"ASSET-1": "platform"},
        source_note="Test source.",
        repair_duration_overrides_hours={"ASSET-1": 12},
        rate_basis="point_estimate",
    )
    assert policies[0].repair_duration_min_hours == 12
    assert "analyst override" in policies[0].source_note


def test_adapter_requires_explicit_owner_mapping_for_third_party_assets():
    output = _output(channel="third_party_listing")
    arguments = dict(
        repair_costs_toman={"ASSET-1": 100},
        cost_bearers={"ASSET-1": "owner"},
        source_note="Test source.",
    )
    with pytest.raises(ValueError, match="requires an explicit owner_ids mapping"):
        build_asset_reliability_policies(output, **arguments)
    policies = build_asset_reliability_policies(
        output, owner_ids={"ASSET-1": "OWNER-1"}, **arguments
    )
    assert policies[0].owner_id == "OWNER-1"
    assert policies[0].cost_bearer == "owner"


def test_adapter_rejects_missing_cost_and_unknown_asset_mappings():
    output = _output()
    with pytest.raises(ValueError, match="repair_costs_toman is missing"):
        build_asset_reliability_policies(
            output, repair_costs_toman={}, cost_bearers={"ASSET-1": "platform"},
            source_note="Test source.",
        )
    with pytest.raises(ValueError, match="unknown asset IDs"):
        build_asset_reliability_policies(
            output, repair_costs_toman={"ASSET-1": 100},
            cost_bearers={"ASSET-1": "platform"}, source_note="Test source.",
            response_delay_by_asset_hours={"UNKNOWN": (0, 0, 0)},
        )


def test_adapter_labels_mixed_provenance_as_analyst_assumption():
    output = _output()
    output.report.data_provenance = "mixed"
    policies = build_asset_reliability_policies(
        output,
        repair_costs_toman={"ASSET-1": 100},
        cost_bearers={"ASSET-1": "platform"},
        source_note="Mixed source test.",
        rate_basis="upper_confidence_bound",
    )
    assert policies[0].policy_basis == "analyst_assumption"
    assert "observation window=" in policies[0].source_note


def test_adapter_cli_reads_csv_json_array_fields_and_writes_policies(tmp_path):
    import json
    import os
    import subprocess
    import sys
    from pathlib import Path

    from mepo.estimation.ingestion import write_records_csv

    output = _output()
    report_path = tmp_path / "reliability_report.json"
    estimates_path = tmp_path / "asset_estimates.csv"
    economics_path = tmp_path / "policy_economics.json"
    result_path = tmp_path / "policies.json"
    report_path.write_text(output.report.model_dump_json(indent=2), encoding="utf-8")
    write_records_csv(estimates_path, output.asset_estimates)
    economics_path.write_text(json.dumps({
        "repair_costs_toman": {"ASSET-1": 125000},
        "cost_bearers": {"ASSET-1": "platform"},
        "source_note": "Synthetic CLI adapter integration fixture.",
    }), encoding="utf-8")
    repo_root = Path(__file__).resolve().parents[1]
    env = dict(os.environ)
    env["PYTHONPATH"] = str(repo_root)
    completed = subprocess.run(
        [
            sys.executable, "-m", "examples.simulation.build_asset_reliability_policies",
            "--reliability-report", str(report_path),
            "--asset-estimates", str(estimates_path),
            "--policy-economics", str(economics_path),
            "--output", str(result_path),
        ],
        cwd=repo_root, env=env, text=True, capture_output=True, check=False,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    policies = json.loads(result_path.read_text(encoding="utf-8"))
    assert len(policies) == 1
    assert policies[0]["asset_id"] == "ASSET-1"
    assert policies[0]["repair_cost_per_failure_toman"] == 125000
