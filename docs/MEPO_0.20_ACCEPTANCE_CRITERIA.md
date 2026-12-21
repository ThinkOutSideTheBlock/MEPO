# MEPO 0.20 — Acceptance Criteria

## Contract and provenance
- [ ] At most one reliability policy exists per physical `asset_id`.
- [ ] Every policy maps to an existing physical asset and matches its channel and owner.
- [ ] Third-party policies require explicit owner IDs; owned policies cannot carry owner IDs.
- [ ] Policy basis is explicit (`observed_estimate`, `analyst_assumption`, `synthetic_fixture`).
- [ ] Synthetic fixtures cannot be silently marked observed, and observed policies cannot be inserted into a fully synthetic config without an explicit provenance change.
- [ ] The economics input requires an explicit repair cost and cost bearer for every estimated asset; owner mapping is required for third-party assets.

## Failure and repair event logic
- [ ] Failure waiting time is exponential with the declared per-1,000-operating-hour rate.
- [ ] Failure clock advances only during an active rental; idle/repair periods do not add operating exposure.
- [ ] Recurrent failures can occur after repair completion within the same rental.
- [ ] Keyed failure streams are deterministic and do not change arrival/choice/duration/supplier random streams.
- [ ] An asset cannot be rented during repair.
- [ ] The current customer remains tied to the selected physical asset; no silent listing substitution occurs.
- [ ] Repair response delay, repair duration and post-repair check are applied in sequence.
- [ ] If repair extends beyond rental return, the asset and third-party owner capacity remain blocked until repair plus post-return service is complete.
- [ ] Repairs still in progress at the simulation horizon are reported as ongoing rather than completed.

## Costs and outputs
- [ ] Platform-borne and owner-borne repair costs are reported separately.
- [ ] Discounted repair cost is reported using the event time.
- [ ] Platform contribution after platform-borne repair cost is separately labelled as a management metric.
- [ ] Per-asset aggregates include failure, repair, downtime, interruption and cost measures.
- [ ] Config and output JSON validate against the published schemas.
- [ ] Legacy simulation configs without reliability policies preserve previous no-failure behavior.

## Adapter and reproducibility
- [ ] The 0.19-to-0.20 adapter reads the 0.19 report and per-asset CSV, including JSON-encoded list cells.
- [ ] Upper confidence bound is the default rate basis; point estimate is explicit.
- [ ] Missing completed repair duration requires a per-asset analyst override.
- [ ] Repair cost, cost bearer, response delay and post-repair check are never inferred from failure rate.
- [ ] Mixed-provenance estimates are not labelled fully observed.
- [ ] Synthetic example is labelled and includes input hashes, seeds, paired baseline, event trace and limitations.
- [ ] Tests, editable install, compileall, CLI help, schema export/validation and `git diff --check` pass.
