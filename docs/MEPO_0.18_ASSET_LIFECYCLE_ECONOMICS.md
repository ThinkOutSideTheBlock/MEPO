# MEPO 0.18 — Asset Lifecycle Economics

## Purpose

MEPO 0.18 adds an explicit discounted cash-flow valuation for platform-owned medical equipment and an optional lifecycle-cost mode in the integrated multi-category, multi-trip sourcing and fleet MILP.

The intent is to prevent a purchase candidate from being compared with third-party supply using only its acquisition invoice while omitting installation, maintenance, expected repairs, insurance, downtime opportunity cost, disposal and residual recovery.

All inputs are analyst-supplied. The model does not infer a failure distribution or market salvage value.

## Lifecycle profile contract

One `AssetLifecycleProfile` is recorded per physical platform-owned asset for which a lifecycle valuation is required.

| Field | Meaning |
|---|---|
| `asset_id` | Stable physical asset identifier; must match the integrated asset registry |
| `acquisition_cost_toman` | Acquisition cash outflow; for a purchase candidate it must equal `IntegratedAsset.purchase_cost_toman` |
| `installation_commissioning_cost_toman` | Explicit one-time initial installation/commissioning cash outflow |
| `useful_life_months` | Economic useful life used for discounting and management depreciation |
| `residual_value_toman` | Expected end-of-life recovery before disposal cost |
| `annual_discount_rate` | Effective annual discount rate in the interval [0, 1] |
| `planned_maintenance_cost_per_month_toman` | Expected scheduled maintenance cash cost per month |
| `expected_repair_cost_per_month_toman` | Analyst-estimated expected repair cash cost per month; not a fitted event distribution |
| `insurance_cost_per_month_toman` | Insurance/coverage cost per month |
| `expected_downtime_hours_per_month` | Expected hours unavailable due to planned/unplanned maintenance and repair |
| `downtime_opportunity_cost_per_hour_toman` | Explicit cost per downtime hour; it may represent a documented replacement-capacity or opportunity cost |
| `end_of_life_disposal_cost_toman` | End-of-life removal/disposal cash cost |

No monetary or downtime field is defaulted to zero. A zero is a deliberate explicit assumption. The profile is only valid for `owned_listing` assets; platform-owned purchase candidates must have a profile whenever lifecycle mode is activated.

## Discounted cash-flow valuation

Acquisition and installation occur at time zero. Monthly recurring costs occur at month-end. Disposal cost and residual recovery occur at the end of useful life.

Let:

- `C0 = acquisition + installation`
- `M`, `R`, and `I` denote monthly maintenance, expected repair and insurance costs
- `H` be expected downtime hours per month and `q` the downtime opportunity cost per hour
- `D` be the end-of-life disposal cost and `S` the residual recovery
- `L` be useful life in months
- `r_a` be the effective annual discount rate and `r_m = (1 + r_a)^(1/12) - 1`

Then:

\[
NPV_{cost}=C_0+\sum_{m=1}^{L}\frac{M+R+I+Hq}{(1+r_m)^m}+\frac{D-S}{(1+r_m)^L}.
\]

The monthly equivalent uniform cost is:

\[
EAC_m=NPV_{cost}\frac{r_m}{1-(1+r_m)^{-L}},
\]

with `EAC_m = NPV_cost / L` when `r_m = 0`. The daily equivalent cost uses the documented average month length of `365.2425 / 12` days.

Management economic depreciation is calculated separately using straight line:

\[
Dep_m=\frac{C_0-S}{L}.
\]

Depreciation is a non-cash management allocation and is **not** added to the NPV a second time. This is not a statutory, tax or IFRS/GAAP depreciation schedule.

## How lifecycle mode enters the integrated MILP

Lifecycle mode activates automatically when `lifecycle_profiles` is non-empty.

- Every purchase candidate must have exactly one matching lifecycle profile.
- Candidate acquisition cost must match `purchase_cost_toman`.
- The capital-budget constraint uses acquisition plus installation/commissioning cash outflow.
- The operational objective does not charge the full acquisition invoice again. It charges the candidate's equivalent daily ownership cost for each 24-hour planning period from its `available_from_period` through the end of the planning horizon.
- The selected purchase's total capex is reported separately as `purchase_capex_toman`.
- `purchase_cost_toman` on `IntegratedOperationsPlan` remains the legacy purchase-objective charge: it equals acquisition cost in legacy mode and is zero in lifecycle mode. This preserves old results while making the objective components explicit.
- `lifecycle_ownership_cost_toman` is the EAC allocation over the active planning periods and is included in the objective.
- `economic_depreciation_toman` is a separate reporting measure and is not included in the objective.
- Lifecycle profiles for already-owned assets are valuation-only in 0.18: their acquisition is sunk and the current integrated model has no disposal/replacement decision. Their recurring costs are not added to the objective.

This is a short-horizon operating policy model using a full-life equivalent daily ownership charge. It does not optimize over the entire useful life or produce a complete investment NPV including future rental demand. The full lifecycle NPV is reported for analyst comparison, while the integrated model uses EAC to put lifecycle ownership cost on the same daily planning-period scale as operational contribution, route cost and unmet-demand penalty.

## Avoiding double counting

When lifecycle mode is active, `platform_net_contribution_per_rental_toman` should exclude the profile's planned maintenance, expected repair, insurance and downtime opportunity-cost components. Otherwise those costs will be represented once inside contribution and again through the lifecycle EAC. It should also exclude purchase capex and transfer/vehicle costs, which are modeled separately.

The downtime opportunity cost may overlap with unmet-demand penalties or lost contribution elsewhere. The analyst must document the intended measure and avoid charging the same lost service twice. A profile's expected repair and downtime estimates are inputs, not independent estimates inferred from MEPO's current data.

Third-party assets do not receive platform-owned lifecycle profiles. Their contribution must reflect the platform's actual commission/settlement economics and platform-borne costs only.

## CSV ingestion

The normal integrated scenario CSV set remains unchanged. To activate lifecycle mode, add the optional file:

`asset_lifecycle_profiles.csv`

Its exact header is published in `data/templates/integrated_operations/asset_lifecycle_profiles_template.csv`. If the file is absent or empty, the assembler remains in legacy capex mode. If it contains rows, all purchase candidates must have matching rows; blank required numbers are rejected. The file's SHA-256 is added to `input_source_hashes`.

Example:

```bash
python -m examples.operations.assemble_integrated_operations \
  --input-dir /path/to/scenario_csvs \
  --metadata /path/to/scenario_metadata.json \
  --output-json /path/to/scenario_0_18.json

python -m examples.operations.run_integrated_operations \
  --input /path/to/scenario_0_18.json \
  --output-dir /path/to/results
```

For valuation-only use outside the integrated MILP:

```bash
python -m examples.economics.value_asset_lifecycle \
  --input /path/to/lifecycle_profiles.json \
  --output /path/to/lifecycle_valuation_report.json
```

The JSON input to the standalone CLI must have a top-level `profiles` array.

## Data and privacy

Use de-identified asset IDs. Do not include supplier personal identifiers, bank details, customer information, clinical data or exact home addresses. Retain source invoices, repair work orders and service logs in the secure business repository and only send MEPO the minimum aggregate fields needed for the analysis.

A field must be blank in the source or rejected if it is unknown; do not manufacture a zero. To record a genuine zero cost, explicitly document why it is zero and the source period.

## Known limitations

- Monthly repair cost and downtime are expected-value inputs; no Weibull, recurrent-event, competing-risk or condition-based maintenance model is included.
- Costs are constant in nominal terms; no inflation, escalation, tax, financing amortization, refund, warranty recovery or uncertain salvage price is modeled.
- Useful life and residual value are deterministic.
- No utilization-dependent wear curve or asset replacement decision is modeled.
- Existing owned-asset profiles are valuation-only; only discrete purchase candidates influence the integrated objective.
- EAC is prorated over 24-hour planning periods from candidate availability; unused post-horizon life is not explicitly scheduled in the operational MILP.
- A profile's downtime opportunity cost can overlap with service penalties or contributions; analyst reconciliation is required.
- Passing tests validates calculation and software contracts, not the empirical accuracy of costs, useful life or residual values.
