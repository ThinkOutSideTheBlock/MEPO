# MEPO 1.0 Acceptance Criteria

| Area | Acceptance criterion | Verification artifact |
|---|---|---|
| 0.26 contracts | Strict service timeline, IANA timezone metadata, exclusive cohort cutoff, cost references and explicit rework links | `outsourced_service_contracts.py`, `test_outsourced_service_estimation.py` |
| 0.26 estimator | Stage-entry-specific right censoring, competing risks, response/turnaround SLA separation, conservative cost eligibility | `outsourced_service.py`, Aalen–Johansen hand-calculation tests |
| 0.27 capacity | Shared purchase decisions across scenarios; commitment priority; exogenous service shocks; 1P/3P separation; CVaR diagnostic; nonnegative retirements and outage counts bounded by remaining initial fleet | `risk_capacity.py`, `test_risk_aware_capacity.py` |
| 0.28 operations | Existing positioning/transfer/fleet optimizer evaluated under external asset service-return states | `multilocation_risk.py`, `test_multilocation_risk.py` |
| 0.29 economics | Separate owned revenue, explicit independent-owner commission/remittance, mandatory delivery-fee treatment, refund attribution boundary, customer outcomes and qualified surplus proxies | `marketplace.py`, `test_marketplace_economics.py` |
| 0.30 finance | Stakeholder cash transfers, discounted NPV, lower-tail risk and maximum cumulative funding need; duplicate transaction IDs warned for review, not automatically deduplicated | `unified_finance.py`, `test_unified_finance.py` |
| 0.31 validation | Temporal leakage checks, holdout metrics, comparable baseline subset, policy comparisons and sensitivity diagnostics | `experiments.py`, `test_validation_experiments.py` |
| 1.0 integration | All six reports composed with provenance, hashes, guardrails and readiness state; synthetic demo is not called empirical validation | `decision_framework.py`, `test_mepo_1_0_framework.py` |
| Contracts | Canonical Pydantic models export JSON Schema and example output validates against integrated schema | `scripts/export_outsourced_service_schemas.py`, `scripts/export_research_framework_schemas.py` |
| Reproducibility | Synthetic demo and report artifacts are generated from source fixtures | `examples/research/run_mepo_1_0_synthetic_demo.py` |

## Non-acceptance (explicitly outside scope)

- Live booking, customer account, payment capture/refund execution, procurement order submission, warehouse mutation or dispatch execution.
- Contractor capacity allocation, technician scheduling, queue control, repair execution or repair-quality enforcement.
- Clinical recommendations or safety/compatibility waivers.
- Silent substitution of an independent-owner listing or physical asset.
- Claims of real market/provider performance from synthetic data.
- Causal policy or strategic-equilibrium claims without a credible identification design.
- A single globally optimal monolithic solver across all modules or nonanticipative multi-stage recourse where only conditional scenario optimization is implemented.
