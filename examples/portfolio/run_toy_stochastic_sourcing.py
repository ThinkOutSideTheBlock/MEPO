"""Run the deterministic synthetic MEPO 0.7 scenario-sourcing example."""
from __future__ import annotations

import json
from pathlib import Path

from mepo.economics.stochastic_sourcing import IntegratedSourcingScenario, solve_integrated_sourcing

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
source = json.loads((HERE / "stochastic_sourcing_scenario.json").read_text(encoding="utf-8"))
model = IntegratedSourcingScenario.model_validate(source)
plan = solve_integrated_sourcing(model)
result = plan.to_dict()

output_dir = ROOT / "outputs" / "0.7"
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

report_lines = [
    "# MEPO 0.7 — Synthetic integrated sourcing run",
    "",
    "> Synthetic software-validation scenario only. This is not a forecast, market estimate, "
    "investment recommendation, or evidence about actual suppliers or customers.",
    "",
    f"- Status: `{result['status']}`",
    f"- Expected NPV: {result['expected_npv_toman']:,.0f} Toman",
    f"- CVaR shortfall: {result['cvar_shortfall_toman']:,.0f} Toman",
    f"- Risk-adjusted objective: {result['risk_adjusted_objective_toman']:,.0f} Toman",
    f"- No-purchase baseline expected NPV: {result['baseline_expected_npv_toman']:,.0f} Toman",
    f"- Incremental expected NPV from selected purchases: {result['incremental_expected_npv_from_purchases_toman']:,.0f} Toman",
    f"- Solver gap: {result['solver_gap']}",
    f"- Input SHA-256: `{result['run_metadata']['input_hash']}`",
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
    "| State | Probability | Scenario NPV | Demand | Fulfilled | Unmet |",
    "|---|---:|---:|---:|---:|---:|",
]
for row in result["state_outcomes"]:
    report_lines.append(
        f"| {row['state_id']} | {row['probability']:.2%} | {row['scenario_npv_toman']:,.0f} | "
        f"{row['demand_units']} | {row['fulfilled_units']} | {row['unmet_units']} |"
    )
report_lines += [
    "",
    "## Interpretation boundary",
    "",
    "The scenario probabilities, joint demand/supply states, channel-specific demand, price and cost inputs are synthetic. "
    "Purchase recommendations are conditional on this fixture. The model assumes state observation before fulfilment recourse "
    "and does not substitute a customer-selected listing, change owner asking prices, or estimate causal customer/supplier response.",
    "",
]
(output_dir / "stochastic_sourcing_report.md").write_text("\n".join(report_lines), encoding="utf-8")

print(json.dumps({
    "status": result["status"],
    "risk_adjusted_objective_toman": result["risk_adjusted_objective_toman"],
    "expected_npv_toman": result["expected_npv_toman"],
    "cvar_shortfall_toman": result["cvar_shortfall_toman"],
    "baseline_expected_npv_toman": result["baseline_expected_npv_toman"],
    "incremental_expected_npv_from_purchases_toman": result["incremental_expected_npv_from_purchases_toman"],
    "segment_decisions": result["segment_decisions"],
    "state_outcomes": result["state_outcomes"],
    "solver_gap": result["solver_gap"],
    "input_hash": result["run_metadata"]["input_hash"],
}, indent=2, ensure_ascii=False))
