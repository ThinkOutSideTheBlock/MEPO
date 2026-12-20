# MEPO 0.11 — Acceptance Criteria

- [ ] Temporal coverage validates IANA timezone, category/location keys, local date/hour, unique rows and exposure hours between 0 and 2.
- [ ] Requests are timezone-aware, unique and must fall within positive-coverage cells after conversion into the declared IANA timezone.
- [ ] No hour-of-day or weekday main effect is fitted where aggregate exposure is zero.
- [ ] Hourly and weekday estimates are each normalized to arithmetic mean one; baseline daily rate reconciles to observed request count/exposure under the fitted model.
- [ ] Complete coverage with zero requests returns baseline rate zero, neutral placeholder multipliers and an explicit unestimated-shape warning.
- [ ] Temporal estimates record exposure, counts, prior strength, convergence, iteration count and limitations.
- [ ] KM conversion filters competing terminal events, retains right-censoring and requires at least one observed return per empirical group.
- [ ] Simulator samples observed KM event mass without inventing a tail beyond the maximum observed follow-up.
- [ ] Residual KM survival is reported as unresolved and keeps the physical asset/owner slot unavailable through the simulation horizon.
- [ ] A segment cannot apply additional extension probability when any Listing in it uses an empirical KM duration curve.
- [ ] Calibration is matched by equipment category, static service zone and Listing ownership channel.
- [ ] Calibration application updates provenance honestly; synthetic + observed becomes mixed.
- [ ] Simulation start date, when supplied, agrees with each segment weekday anchor.
- [ ] CSV assembly round-trips the empirical KM curve and source note.
- [ ] JSON schemas validate temporal inputs, calibration bundles, configs and reports.
- [ ] Documentation explicitly states that cross-zone transfer, time-dependent travel, DST simulation and burst-arrival processes remain out of scope.
- [ ] Synthetic tests are never represented as empirical market evidence.
