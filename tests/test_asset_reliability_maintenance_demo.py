from __future__ import annotations

import json

from examples.economics.run_reliability_maintenance_demo import run_demo


def test_synthetic_demo_exercises_both_public_cli_pipelines(tmp_path):
    reliability, decision = run_demo(tmp_path)

    assert reliability.report.data_provenance == "synthetic"
    assert len(reliability.asset_estimates) == 3
    assert decision.data_provenance == "synthetic"
    assert decision.decisions[0].recommended_action_kind == "repair"

    expected = [
        "asset_registry_synthetic.csv",
        "asset_service_events_synthetic.csv",
        "observation_metadata_synthetic.json",
        "maintenance_options_synthetic.csv",
        "maintenance_decision_metadata_synthetic.json",
        "reliability_cli/asset_reliability_report.json",
        "maintenance_cli/maintenance_decision_report.json",
    ]
    for relative_path in expected:
        assert (tmp_path / relative_path).is_file(), relative_path

    reliability_cli = json.loads((tmp_path / "reliability_cli/asset_reliability_report.json").read_text())
    maintenance_cli = json.loads((tmp_path / "maintenance_cli/maintenance_decision_report.json").read_text())
    assert reliability_cli["data_provenance"] == "synthetic"
    assert maintenance_cli["data_provenance"] == "synthetic"
