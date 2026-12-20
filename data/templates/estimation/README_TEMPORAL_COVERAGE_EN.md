# Hourly Temporal Coverage Template

Analyst-prepared coverage table, not a daily operations form. Emit one row per equipment category, location, local date and local hour.

- `observed_hours`: source exposure in that local hour, from 0 to 2. Zero means unobserved/unreliable source coverage, not zero demand. Two can represent a repeated local hour during a daylight-saving fall-back.
- `timezone_name`: IANA zone such as `Asia/Tehran` or `Europe/Berlin`.
- Request timestamps must be timezone-aware and are converted into this zone before their local date/hour is counted.
- Keep covered zero-request cells with positive exposure. Do not remove them or substitute missing source periods with zero demand.
- Every hour-of-day and weekday must have positive aggregate exposure for the main effects to be identifiable.

Run `python -m examples.simulation.calibrate_from_history`. See `docs/MEPO_0.11_EMPIRICAL_SIMULATION_CALIBRATION.md`.
