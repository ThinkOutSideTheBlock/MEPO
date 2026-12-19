"""Run one-factor sensitivity experiments for the synthetic MEPO 0.3 example."""
from __future__ import annotations

import json
from pathlib import Path

from mepo.economics.portfolio import build_asset_portfolio_sensitivity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
payload = json.loads((HERE / "toy_portfolio_scenario.json").read_text(encoding="utf-8"))
results = build_asset_portfolio_sensitivity(
    payload,
    demand_multipliers=[0.5, 1.0, 1.5],
    acquisition_cost_multipliers=[0.8, 1.0, 1.2],
    third_party_price_multipliers=[0.8, 1.0, 1.2],
    logistics_cost_multipliers=[0.8, 1.0, 1.2],
    commission_rate_values=[0.10, 0.15, 0.20],
    annual_discount_rate_values=[0.15, 0.30, 0.45],
)
output_dir = ROOT / "outputs" / "0.3"
output_dir.mkdir(parents=True, exist_ok=True)
(output_dir / "portfolio_sensitivity_results.json").write_text(
    json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
)

lines = [
    "# MEPO 0.3 — One-factor sensitivity results",
    "",
    "**Data provenance:** synthetic scenario only. These shocks are not forecasts, market estimates, or pricing recommendations.",
    "",
    "Each row changes one input dimension while all other scenario inputs remain at the base values. Values called `multiplier` are relative shocks; commission and discount-rate values are absolute rates.",
    "",
    "| Dimension | Input value | Type | NPV (Toman) | Baseline no-buy NPV | Incremental NPV from purchase | New purchases | Status |",
    "|---|---:|---|---:|---:|---:|---:|---|",
]
for row in results:
    def fmt(value):
        return "—" if value is None else f"{value:,.2f}"
    input_label = (
        "segment-specific base rates" if row["input_value"] is None
        else f"{row['input_value']:.3g}"
    )
    lines.append(
        f"| {row['dimension']} | {input_label} | {row['input_value_type']} | "
        f"{fmt(row['objective_npv_toman'])} | {fmt(row['baseline_npv_no_new_purchase_toman'])} | "
        f"{fmt(row['incremental_npv_from_new_purchases_toman'])} | {row['new_purchase_units']} | {row['status']} |"
    )
lines += [
    "",
    "## Interpretation rules",
    "",
    "- Demand multipliers rescale integer cohort counts using round-half-up; they do not represent a probabilistic demand model.",
    "- Acquisition-cost multipliers change purchase cost only; residual values are held fixed, so the shock is not a full inflation or resale-market scenario.",
    "- Third-party price multipliers are analytical shocks to exogenous owner asking prices. MEPO does not set or alter those prices.",
    "- Commission-rate and annual-discount-rate rows use absolute rates, not multipliers.",
    "- A sensitivity result is conditional on the supplied channel-specific demand, capacity, prices and costs. It is not a causal estimate of how customer choice or owner participation responds.",
    "",
]
(output_dir / "portfolio_sensitivity_results.md").write_text("\n".join(lines), encoding="utf-8")
print(f"Wrote {len(results)} one-factor scenarios to {output_dir}")
