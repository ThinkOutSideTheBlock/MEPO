# MEPO Research and Development Workflow

## Repository rule

This is the single source-of-truth repository. Do not create a separate project directory for each release. Work in feature branches; merge only after tests, model validation, documentation, and decision-log updates pass.

## Standard lifecycle for every model

1. **Decision brief:** identify the economic/operational decision, decision owner, horizon, unit of analysis, and non-goals.
2. **Data contract:** define schema, units, provenance, missingness, bounds, ownership/channel semantics, and validation rules.
3. **Mathematical specification:** define sets, indices, parameters, variables, objective, constraints, assumptions, and optimality scope.
4. **Toy instance:** provide a hand-calculated example with a known answer.
5. **Implementation:** implement a modular model; keep estimation, optimization, simulation, and reporting separate.
6. **Independent verification:** use brute-force enumeration, an independent formulation, analytical bounds, or an external benchmark where appropriate.
7. **Adversarial tests:** include infeasibility, missing values, NaN/Inf, invalid signs, boundary values, degenerate cases, and invariants.
8. **Experiments:** run baseline, sensitivity, scenario and (when relevant) out-of-sample tests.
9. **Result contract:** save inputs/config, hashes, solver/version, status, objective, units, optimality scope, assumptions, limitations, and outputs.
10. **Decision report:** distinguish facts, estimates, assumptions, model recommendations, and decisions requiring human approval.

## Branching and versioning

- `main`: only validated and reproducible states.
- `feat/<model-or-task>`: feature development.
- `audit/<scope>`: independent audit fixes and evidence.
- Tag releases as `v0.3.1`, `v0.4.0`, etc.
- Do not rewrite or silently replace a prior release. Use commits and changelog entries.

## Experiment directory convention

- `experiments/real_data/raw/`: immutable source extracts; never commit personal or sensitive data.
- `experiments/real_data/processed/`: de-identified, reconciled, documented inputs.
- `experiments/synthetic/baseline/`: reproducible synthetic baselines.
- `experiments/synthetic/stress/`: adversarial/stress datasets.
- `experiments/results/<run_id>/`: run-specific configs, hashes, solver metadata, and outputs.
- `reports/audits/`: independent audits and adjudications.
- `reports/decision_memos/`: business-facing investment/policy recommendations.
- `notebooks/`: exploratory only; production model logic belongs in `mepo/`.

## Acceptance rule

A solver status of `optimal` is not sufficient. A model is accepted only within a declared scope and after its input contract, mathematical formulation, independent check, edge-case tests, reproducibility, and decision interpretation have been reviewed.
