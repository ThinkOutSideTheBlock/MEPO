from __future__ import annotations

import json
from pathlib import Path

from mepo.economics.portfolio import AssetPortfolioScenario, solve_asset_portfolio

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
scenario = AssetPortfolioScenario.model_validate(
    json.loads((HERE / "toy_portfolio_scenario.json").read_text(encoding="utf-8"))
)
plan = solve_asset_portfolio(scenario)
result = plan.to_dict()
(ROOT / "outputs" / "0.3").mkdir(parents=True, exist_ok=True)
(ROOT / "outputs" / "0.3" / "toy_portfolio_result.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
)
print(json.dumps({
    "status": result["status"],
    "objective_npv_toman": result["objective_npv_toman"],
    "baseline_npv_no_new_purchase_toman": result.get("financial_summary", {}).get("baseline_npv_no_new_purchase_toman"),
    "incremental_npv_from_new_purchases_toman": result.get("financial_summary", {}).get("incremental_npv_from_new_purchases_toman"),
    "segment_decisions": result["segment_decisions"],
    "solver_gap": result["solver_gap"],
    "input_hash": result["run_metadata"]["input_hash"],
}, indent=2, ensure_ascii=False))
