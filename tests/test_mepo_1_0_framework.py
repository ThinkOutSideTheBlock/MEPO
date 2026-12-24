from __future__ import annotations

from jsonschema import Draft202012Validator

from examples.research.run_mepo_1_0_synthetic_demo import build_demo_report
from mepo.research.decision_framework import MEPOOnePointZeroReport


def test_complete_framework_composes_all_roadmap_phases_with_synthetic_boundary():
    report = build_demo_report()

    assert report.package_completeness == "complete"
    assert report.framework_version == "1.0.0"
    assert report.decision_readiness == "synthetic_software_verified"
    assert {row.phase for row in report.phase_evidence} == {
        "0.26", "0.27", "0.28", "0.29", "0.30", "0.31"
    }
    assert report.outsourced_service_calibration.data_provenance == "synthetic"
    assert report.risk_aware_capacity_plan.data_provenance == "synthetic"
    assert report.marketplace_economics_report.data_provenance == "synthetic"
    assert report.unified_financial_plan.data_provenance == "synthetic"
    assert report.validation_experiment_report.evidence_status == "synthetic_software_evidence_only"
    assert any("not a single globally optimal" in warning for warning in report.warnings)
    assert any("No live booking" in warning for warning in report.warnings)


def test_integrated_framework_json_schema_accepts_demo_report():
    report = build_demo_report()
    schema = MEPOOnePointZeroReport.model_json_schema(mode="validation")
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(report.model_dump(mode="json"))


def test_exported_research_framework_schemas_are_valid():
    from pathlib import Path
    import json

    root = Path(__file__).resolve().parents[1]
    schema_paths = sorted((root / "schemas" / "research_framework").glob("*.schema.json"))
    assert len(schema_paths) >= 30
    for path in schema_paths:
        schema = json.loads(path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
