# MEPO 0.21 — Acceptance Criteria

- [ ] Preventive tasks have unique task IDs and unique physical asset IDs within a planning horizon.
- [ ] Every task day is within its inclusive allowed window.
- [ ] Only skill-compatible team/day candidates are generated.
- [ ] Daily team-hour capacity is shared across every task/category assigned to the same team.
- [ ] A mandatory task receives exactly one team/day assignment or the plan is infeasible.
- [ ] Optional tasks may be deferred; deferral penalty is explicit.
- [ ] Minimum expected availability filters remove candidates that do not meet the declared floor.
- [ ] Expected corrective-failure cost uses the baseline failure intensity before service and the explicit multiplier after successful service.
- [ ] Direct maintenance cost, scheduled downtime opportunity cost, expected repair cost and expected repair downtime are separate inputs.
- [ ] Within-day schedules are sequential and do not overlap for a team; every task fits in the declared shift/capacity.
- [ ] Solver time-limit incumbents are not labelled `optimal`.
- [ ] Plan output contains input hash, solver metadata, candidate evaluations, selected options and limitations.
- [ ] Only an optimal plan is accepted by the simulation adapter.
- [ ] Simulation config rejects unknown assets, overlapping asset windows, overlapping team windows, invalid owner cost bearers, out-of-horizon windows and PM/transfer overlaps.
- [ ] A maintenance window starts only when the asset is idle and not transferring/reserved; otherwise it is counted as missed.
- [ ] A successful maintenance window blocks the physical asset until the completion time and applies the supplied failure-rate multiplier only after completion.
- [ ] A missed maintenance window does not change the effective failure-rate multiplier and is not automatically rescheduled.
- [ ] Platform/owner direct maintenance cost is attributed to the declared bearer; owner costs do not reduce platform contribution.
- [ ] Customer-selected Listing and physical-asset identity are preserved; no silent substitution is introduced.
- [ ] CSV scenario assembly, JSON schedule ingestion, CLI planner and end-to-end synthetic demo work.
- [ ] All new JSON Schemas validate examples; `compileall`, full pytest suite, CLI smoke tests, `git diff --check`, manifest, source ZIP and Bundle checks pass.
- [ ] Synthetic demo outputs are explicitly labelled synthetic and are not represented as observed marketplace evidence.

- [ ] Simulation CSV assembler reads the scheduled preventive-maintenance CSV format and preserves task IDs and post-maintenance multipliers.
- [ ] Preventive-maintenance windows overlapping a transfer of the same physical asset are rejected during config validation.
- [ ] Direct-cost override IDs supplied to the plan adapter exactly match scheduled task IDs.
