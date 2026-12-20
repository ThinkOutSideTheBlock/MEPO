"""Run the synthetic MEPO 0.8 robust integrated-sourcing example."""
from __future__ import annotations

import json
from pathlib import Path

from mepo.economics.stochastic_sourcing import (
    IntegratedSourcingScenario,
    compare_nominal_and_robust_sourcing,
    solve_integrated_sourcing,
)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
source = json.loads((HERE / "stochastic_sourcing_scenario.json").read_text(encoding="utf-8"))
model = IntegratedSourcingScenario.model_validate(source)
plan = solve_integrated_sourcing(model)
result = plan.to_dict()

output_dir = ROOT / "outputs" / "0.8"
output_dir.mkdir(parents=True, exist_ok=True)
(output_dir / "stochastic_sourcing_plan.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
with (output_dir / "state_outcomes.csv").open("w", encoding="utf-8", newline="") as stream:
    import csv
    writer = csv.DictWriter(stream, fieldnames=list(result["state_outcomes"][0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(result["state_outcomes"])
with (output_dir / "segment_decisions.csv").open("w", encoding="utf-8", newline="") as stream:
    import csv
    writer = csv.DictWriter(stream, fieldnames=list(result["segment_decisions"][0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(result["segment_decisions"])

comparison = compare_nominal_and_robust_sourcing(model)
(output_dir / "nominal_vs_robust_comparison.json").write_text(
    json.dumps(comparison, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)

report_lines = [
    "# MEPO 0.8 — Synthetic robust sourcing run",
    "",
    "> Synthetic software-validation scenario only. This is not a forecast, market estimate, "
    "investment recommendation, or evidence about actual suppliers or customers.",
    "",
    f"- Status: `{result['status']}`",
    f"- Nominal expected NPV under robust-selected plan: {result['expected_npv_toman']:,.0f} Toman",
    f"- Worst-case expected NPV under probability intervals: {result['robust_expected_npv_toman']:,.0f} Toman",
    f"- Nominal CVaR shortfall: {result['cvar_shortfall_toman']:,.0f} Toman",
    f"- Robust risk-adjusted objective: {result['risk_adjusted_objective_toman']:,.0f} Toman",
    f"- Nominal service violation probability: {result['nominal_service_violation_probability']:.2%}",
    f"- Conservative robust service-violation bound: {result['conservative_service_violation_probability_bound']:.2%}",
    f"- Minimum system fulfilment target: {result['minimum_system_fulfilment_rate']:.2%}",
    f"- Maximum accepted service-failure probability: {result['chance_constraint_epsilon']:.2%}",
    f"- No-purchase baseline expected NPV: {result['baseline_expected_npv_toman']:,.0f} Toman",
    f"- Incremental expected NPV from selected purchases: {result['incremental_expected_npv_from_purchases_toman']:,.0f} Toman",
    f"- Solver gap: {result['solver_gap']}",
    f"- Input SHA-256: `{result['run_metadata']['input_hash']}`",
    "",
    "## Like-for-like nominal versus robust policy comparison",
    "",
    "| Measure | Deterministic reference policy | Nominal stochastic | Distributionally robust |",
    "|---|---:|---:|---:|",
    f"| Full-state expected NPV | {comparison['deterministic_reference_full_state_expected_npv_toman']:,.0f} | {comparison['nominal_plan']['expected_npv_toman']:,.0f} | {comparison['robust_plan']['expected_npv_toman']:,.0f} |",
    f"| Full-state robust expected NPV | {comparison['deterministic_reference_full_state_robust_expected_npv_toman']:,.0f} | {comparison['nominal_plan']['robust_expected_npv_toman']:,.0f} | {comparison['robust_plan']['robust_expected_npv_toman']:,.0f} |",
    f"| Objective value | {comparison['deterministic_reference_full_state_evaluation']['risk_adjusted_objective_toman']:,.0f} | {comparison['nominal_plan']['risk_adjusted_objective_toman']:,.0f} | {comparison['robust_plan']['risk_adjusted_objective_toman']:,.0f} |",
    f"| New bilirubin units | {comparison['purchase_decisions']['deterministic_reference_state'].get('bilirubin_central', 0)} | {comparison['purchase_decisions']['nominal'].get('bilirubin_central', 0)} | {comparison['purchase_decisions']['robust'].get('bilirubin_central', 0)} |",
    f"| New bed units | {comparison['purchase_decisions']['deterministic_reference_state'].get('hospital_bed_central', 0)} | {comparison['purchase_decisions']['nominal'].get('hospital_bed_central', 0)} | {comparison['purchase_decisions']['robust'].get('hospital_bed_central', 0)} |",
    "",
    f"The deterministic reference state is `{comparison['deterministic_reference_state_id']}`. It is a single-state purchase policy, not a mean-state approximation.",
    "",
    "## Owned purchase decisions",
    "",
    "| Segment | New purchases | Expected owned fulfilled | Expected 3P fulfilled | Expected unmet |",
    "|---|---:|---:|---:|---:|",
]
for row in result["segment_decisions"]:
    report_lines.append(
        f"| {row['segment_id']} | {row['recommended_new_purchase_units']} | "
        f"{row['expected_owned_fulfilled_units']:.2f} | {row['expected_third_party_fulfilled_units']:.2f} | "
        f"{row['expected_unmet_units']:.2f} |"
    )
report_lines += [
    "",
    "## Joint uncertainty states",
    "",
    "| State | Nominal p | Worst-case q | NPV | Service rate | Meets target? | Demand | Fulfilled | Unmet |",
    "|---|---:|---:|---:|---:|---|---:|---:|---:|",
]
for row in result["state_outcomes"]:
    report_lines.append(
        f"| {row['state_id']} | {row['probability']:.2%} | {row['worst_case_probability']:.2%} | "
        f"{row['scenario_npv_toman']:,.0f} | {row['system_fulfilment_rate']:.1%} | "
        f"{row['meets_system_service_target']} | {row['demand_units']} | {row['fulfilled_units']} | {row['unmet_units']} |"
    )
report_lines += [
    "",
    "## Interpretation boundary",
    "",
    "The scenario probabilities, probability intervals, joint demand/supply states, channel-specific demand, price and cost inputs are synthetic. "
    "Purchase recommendations are conditional on this fixture. The model assumes state observation before fulfilment recourse "
    "and does not substitute a customer-selected listing, change owner asking prices, or estimate causal customer/supplier response. "
    "CVaR remains nominal-probability CVaR; the chance constraint uses a conservative sum of state upper probability bounds.",
    "",
]
(output_dir / "stochastic_sourcing_report.md").write_text("\n".join(report_lines), encoding="utf-8")

print(json.dumps({
    "status": result["status"],
    "risk_adjusted_objective_toman": result["risk_adjusted_objective_toman"],
    "expected_npv_toman": result["expected_npv_toman"],
    "robust_expected_npv_toman": result["robust_expected_npv_toman"],
    "cvar_shortfall_toman": result["cvar_shortfall_toman"],
    "nominal_service_violation_probability": result["nominal_service_violation_probability"],
    "conservative_service_violation_probability_bound": result["conservative_service_violation_probability_bound"],
    "nominal_vs_robust_purchase_decisions": comparison["purchase_decisions"],
    "baseline_expected_npv_toman": result["baseline_expected_npv_toman"],
    "incremental_expected_npv_from_purchases_toman": result["incremental_expected_npv_from_purchases_toman"],
    "segment_decisions": result["segment_decisions"],
    "state_outcomes": result["state_outcomes"],
    "solver_gap": result["solver_gap"],
    "input_hash": result["run_metadata"]["input_hash"],
}, indent=2, ensure_ascii=False))
