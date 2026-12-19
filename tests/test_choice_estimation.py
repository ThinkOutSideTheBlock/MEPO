from collections import defaultdict

import pytest
from pydantic import ValidationError

from examples.estimation.generate_synthetic_choice_data import generate_records
from mepo.estimation.choice import estimate_listing_choice
from mepo.estimation.contracts import ListingExposureRecord, validate_choice_sets


def _by_choice_set(records):
    grouped = defaultdict(list)
    for row in records:
        grouped[row.choice_set_id].append(row)
    return grouped


def test_synthetic_choice_estimator_recovers_expected_directions_and_probability_mass():
    records = generate_records(choice_sets=900, seed=20261220)
    result = estimate_listing_choice(
        records,
        data_provenance="synthetic",
        data_provenance_note="Deterministic software test fixture only.",
    )
    report = result.report
    coefficients = {item.feature: item for item in report.coefficients}

    assert report.choice_sets_used == 900
    assert report.selected_listing_count > 0
    assert report.no_purchase_count > 0
    assert coefficients["quoted_total_100k_toman"].coefficient < 0
    assert coefficients["refundable_deposit_100k_toman"].coefficient < 0
    assert coefficients["displayed_rank_position"].coefficient < 0
    assert coefficients["availability_confirmed"].coefficient > 0
    assert report.optimizer_converged
    assert report.data_provenance == "synthetic"
    assert len(report.input_data_sha256) == 64
    assert len(report.config_sha256) == 64

    probabilities_by_set = defaultdict(float)
    no_purchase_rows = defaultdict(int)
    for row in result.probabilities:
        probabilities_by_set[row.choice_set_id] += row.predicted_probability
        no_purchase_rows[row.choice_set_id] += row.alternative_type == "no_purchase"
    assert len(probabilities_by_set) == report.choice_sets_used
    assert all(abs(total - 1.0) < 1e-9 for total in probabilities_by_set.values())
    assert all(count == 1 for count in no_purchase_rows.values())

    for share in [report.overall_shares, *report.segment_shares]:
        assert abs(share.observed_owned_share + share.observed_third_party_share + share.observed_no_purchase_share - 1.0) < 1e-9
        assert abs(share.predicted_owned_share + share.predicted_third_party_share + share.predicted_no_purchase_share - 1.0) < 1e-9


def test_pending_and_unknown_choice_sets_are_excluded_not_treated_as_no_purchase():
    records = generate_records(choice_sets=900, seed=20261220)
    groups = _by_choice_set(records)
    base = next(iter(groups.values()))
    for resolution, choice_set_id in [("pending", "CS-PENDING"), ("unknown", "CS-UNKNOWN")]:
        for row in base:
            records.append(row.model_copy(update={
                "choice_set_id": choice_set_id,
                "request_id": f"REQ-{choice_set_id}",
                "customer_anon_id": f"CUS-{choice_set_id}",
                "decision_resolution": resolution,
                "chosen": False,
            }))

    result = estimate_listing_choice(records, data_provenance="synthetic", data_provenance_note="test")
    assert result.report.choice_sets_received == 902
    assert result.report.choice_sets_used == 900
    assert result.report.pending_choice_sets_excluded == 1
    assert result.report.unknown_choice_sets_excluded == 1
    assert result.report.no_purchase_count == sum(
        rows[0].decision_resolution == "no_purchase" for rows in _by_choice_set(records).values()
    )


def test_estimator_rejects_sample_without_both_selected_and_no_purchase_outcomes():
    records = generate_records(choice_sets=300, seed=20261220)
    selected_only = [row for row in records if row.decision_resolution == "selected"]
    with pytest.raises(ValueError, match="both selected and no_purchase"):
        estimate_listing_choice(selected_only)


def test_choice_set_resolution_requires_one_chosen_listing_when_selected():
    records = generate_records(choice_sets=900, seed=20261220)
    selected_set = next(rows for rows in _by_choice_set(records).values() if rows[0].decision_resolution == "selected")
    invalid = [row.model_copy(update={"chosen": False}) for row in selected_set]
    with pytest.raises(ValueError, match="marked selected but has no unique chosen listing"):
        validate_choice_sets(invalid)


def test_chosen_listing_cannot_be_marked_no_purchase():
    records = generate_records(choice_sets=900, seed=20261220)
    chosen = next(row for row in records if row.chosen)
    with pytest.raises(ValidationError, match="requires decision_resolution='selected'"):
        ListingExposureRecord.model_validate({
            **chosen.model_dump(),
            "decision_resolution": "no_purchase",
        })


def test_missing_eta_is_omitted_and_reported_not_imputed():
    records = generate_records(choice_sets=900, seed=20261220)
    records[0] = records[0].model_copy(update={"expected_delivery_hours": None})
    result = estimate_listing_choice(records, data_provenance="synthetic", data_provenance_note="test")
    assert "expected_delivery_days" not in result.report.features_used
    assert any("Expected delivery time was omitted" in warning for warning in result.report.warnings)


def test_choice_probability_contract_rejects_invalid_outside_choice_flag():
    records = generate_records(choice_sets=900, seed=20261220)
    result = estimate_listing_choice(records, data_provenance="synthetic", data_provenance_note="test")
    no_purchase_row = next(row for row in result.probabilities if row.alternative_type == "no_purchase")
    if no_purchase_row.decision_resolution == "no_purchase":
        with pytest.raises(ValidationError, match="observed no-purchase indicator must match"):
            type(no_purchase_row).model_validate({**no_purchase_row.model_dump(), "observed_chosen": False})
    else:
        with pytest.raises(ValidationError, match="observed no-purchase indicator must match"):
            type(no_purchase_row).model_validate({**no_purchase_row.model_dump(), "observed_chosen": True})


def test_synthetic_choice_cli_writes_report_and_probability_export():
    import json
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    subprocess.run(
        [sys.executable, "-m", "examples.estimation.run_synthetic_choice_estimator"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    report_path = root / "outputs/0.5/choice_model_report.json"
    probabilities_path = root / "outputs/0.5/choice_probabilities.csv"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["data_provenance"] == "synthetic"
    assert report["choice_sets_used"] == 1800
    assert report["pending_choice_sets_excluded"] == 0
    assert report["unknown_choice_sets_excluded"] == 0
    assert "in-sample fitted values" in " ".join(report["warnings"])
    assert probabilities_path.exists()
    assert len(probabilities_path.read_text(encoding="utf-8").splitlines()) == 7203
    provenance = (root / "data/synthetic/choice/PROVENANCE.txt").read_text(encoding="utf-8")
    assert provenance.startswith("SYNTHETIC DATA ONLY")
