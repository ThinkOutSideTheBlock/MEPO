# MEPO 0.19 — Acceptance Criteria

## Empirical reliability

- [ ] Asset IDs and service-event IDs are unique.
- [ ] Every service event references a known physical asset.
- [ ] Observation boundaries and asset/event timestamps are timezone-aware.
- [ ] Exposure starts at first-listed time where supplied; acquisition time is an explicitly warned fallback.
- [ ] A retired asset requires `retired_at`.
- [ ] Exposure has a strictly positive operating-time denominator after merged service downtime.
- [ ] Overlapping service intervals are unioned before downtime is deducted.
- [ ] Cancelled service episodes do not count as failures or downtime.
- [ ] Repair starts within exposure count as repair-failure proxies; non-repair service types only affect availability.
- [ ] Ongoing and cutoff-crossing service episodes are censored at the observation end.
- [ ] MTTR uses only completed repairs within the observation cutoff.
- [ ] Zero-failure assets report `MTBF=null` and a positive Poisson upper confidence bound, not infinite MTBF.
- [ ] Per-asset and pooled category/model/channel summaries are reported.
- [ ] Input provenance and SHA-256 hashes are preserved.

## Maintenance / replacement analysis

- [ ] Every asset has exactly one `continue` baseline and at least one alternative.
- [ ] Repair and replace alternatives meet action-specific cost contracts.
- [ ] The continue helper uses empirical point or upper-confidence-bound failure rate explicitly.
- [ ] Missing empirical MTTR requires an explicit analyst override.
- [ ] Failure rates after repair/replacement are analyst inputs, never inferred as causal effects by this model.
- [ ] Time-zero action costs and planned downtime, month-end expected failure costs and horizon-end residual/disposal values are discounted consistently.
- [ ] Planned action downtime is deducted from month-one operating exposure.
- [ ] Expected availability is capped to [0,1] and identified as a first-order approximation.
- [ ] Optional availability floor can return a no-feasible-option status.
- [ ] Decision and option outputs validate against published JSON Schemas.

## Reproducibility and boundaries

- [ ] Both CLI `--help` entry points succeed.
- [ ] Synthetic reliability/maintenance demo labels all data and assumptions synthetic.
- [ ] `python -m pytest -q` and `pytest -q` pass.
- [ ] `compileall`, editable install, schema export, `git diff --check`, source ZIP and Git Bundle checks pass.
- [ ] Documentation states that stochastic in-rental failure simulation, technician/spare-part constraints and condition monitoring remain out of scope.
