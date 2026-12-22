# MEPO 0.21 — Preventive Maintenance Scheduling and Reliability-Aware Simulation

## 1. Purpose

MEPO 0.19 estimates repairable-asset reliability from service history and compares explicit continue/repair/replace economic alternatives. MEPO 0.20 injects corrective failures into the discrete-event simulator. MEPO 0.21 adds a planning layer for preventive maintenance and connects the selected windows to that simulator.

The release has two distinct components:

1. A deterministic binary MILP that assigns each preventive-maintenance task to a feasible day and qualified maintenance team, under shared team-hour capacity.
2. A simulation contract and event path that reserves a physical asset during the selected maintenance window and applies an explicit post-maintenance failure-rate multiplier only after successful completion.

The feature is a planning / research model. It does not create maintenance work orders in a live system, contact teams, or dispatch technicians.

## 2. Input contracts

### 2.1 Preventive maintenance task

One `PreventiveMaintenanceTask` is accepted per physical `asset_id` in a planning horizon. Principal fields:

- `task_id`, `asset_id`, `equipment_category`, `required_skill`;
- inclusive `earliest_day_index` and `latest_day_index` (zero-based);
- `duration_hours`, which in this release is both the asset block duration and team-hour consumption;
- direct maintenance cost and downtime opportunity cost per hour;
- baseline failure rate per 1,000 operating hours;
- post-maintenance failure-rate multiplier in `[0,1]`;
- operating hours per day;
- expected corrective-repair cost and duration;
- mandatory/optional status, optional deferral penalty, and optional minimum expected availability floor;
- action kind, cost bearer, and a source note.

`post_maintenance_failure_rate_multiplier` is not estimated by the 0.19 Poisson reliability estimator. It must come from defensible comparative evidence or be explicitly labelled an analyst assumption / synthetic fixture. A multiplier of 0.25 means the model assumes the post-maintenance failure intensity is 25% of baseline.

### 2.2 Maintenance team

A `MaintenanceTeamCapacity` has a unique ID, a set of skills, an hourly daily capacity vector for the full horizon, and a daily shift start hour. The team capacity is shared across all categories and assets assigned to the team. The vector length must equal the planning horizon and the maximum daily capacity must fit before hour 24.

The optimizer first chooses task/day/team assignments. It then orders selected tasks within a team/day by task ID and packs them sequentially from the shift start. This is deterministic and conflict-free for the declared team-hour capacities.

## 3. Mathematical model

Let:

- \(i\in I\) be preventive-maintenance tasks;
- \(d\in D_i\) be feasible days in task \(i\)'s allowed window;
- \(k\in K_i\) be teams that have the required skill;
- \(x_{idk}\in\{0,1\}\) indicate that task \(i\) is scheduled on day \(d\) by team \(k\);
- \(z_i\in\{0,1\}\) indicate deferral, only for optional tasks.

Each mandatory task is scheduled once; each optional task is either scheduled once or deferred:

\[
\sum_{d\in D_i}\sum_{k\in K_i}x_{idk}+z_i=1,
\]

where \(z_i=0\) for mandatory tasks.

Daily shared team capacity is enforced across every equipment category:

\[
\sum_{i}\sum_{k}\sum_{d} h_i x_{idk}\,\mathbf{1}[k=k',d=d'] \leq H_{k'd'}.
\]

Only skill-compatible teams and task-window days generate a variable. Tasks whose service duration exceeds a team's available hours for that day are excluded from that candidate set.

### 3.1 Expected corrective-failure cost

For task \(i\), let \(\lambda_i\) be failures per 1,000 operating hours, \(u_i\) operating hours per day, \(m_i\) the post-maintenance failure-rate multiplier, and \(H\) the planning horizon in days.

For a maintenance day \(d\), the day-level approximation is:

\[
E[N_i(d)] = \frac{\lambda_i u_i}{1000}\left(d + m_i(H-d-1)\right).
\]

The service day itself contributes no operating exposure in the failure-cost calculation. This is a coarse day-level approximation, not an hourly hazard integration; it can understate expected failures when the device could have operated before the service start on that day. The expected corrective loss per failure is:

\[
L_i = C_i^{repair} + T_i^{repair}\,C_i^{downtime/hour}.
\]

The candidate objective includes discounted expected corrective loss before and after maintenance, direct maintenance cost, scheduled downtime opportunity cost, and (for optional tasks only) the explicit deferral penalty. Expected failures are discounted at daily midpoints; the maintenance action is discounted at the selected day index.

Expected availability is calculated from declared operating exposure less scheduled downtime and expected corrective repair downtime. Candidate options below an explicit minimum availability floor are removed before solving.

The reported task baseline for savings comparison is the same constant-rate model with no maintenance and without the optional deferral penalty.

## 4. Output and solver scope

The plan reports:

- termination status (`optimal`, `time_limit`, `infeasible`, or `solver_error`);
- selected task/team/day, absolute start/end hour, cost bearer and action kind;
- expected failure count and expected availability by task;
- selected-option expected NPV cost and no-maintenance baseline cost;
- candidate evaluations, solver metadata, input hash and limitations.

An `optimal` status means optimal over the generated task × feasible day × skill-compatible team assignment candidates and daily team-hour constraints. It does not mean globally optimal maintenance planning under a full continuous-time crew-routing or spare-parts model.

A time-limited incumbent is reported as `time_limit`, not `optimal`. The simulation adapter refuses non-optimal plans.

## 5. Simulator integration

The plan adapter creates `ScheduledPreventiveMaintenance` windows for scheduled tasks and omits deferred tasks. The simulator validates:

- every asset ID exists;
- each maintenance window ends within the simulation horizon;
- windows for one asset do not overlap;
- windows for one team do not overlap;
- owner-borne maintenance cost is only allowed on a third-party asset;
- scheduled maintenance does not overlap a pre-scheduled transfer of the same asset.

At maintenance start:

- an idle asset is reserved until the window end;
- if the asset is rented, already unavailable, reserved for transfer or in transit, the window is marked `missed`;
- no customer is moved to another Listing or asset;
- direct maintenance cost is assigned to the declared platform/owner cost bearer only when the window starts.

At successful completion, the asset's effective failure-rate multiplier is updated to the task's explicit post-maintenance value. Future in-rental failure draws use that adjusted rate. A missed window does not change the rate. The event simulator does not automatically reschedule a missed task.

The adapter transfers the optimizer's direct maintenance cost to the simulation. The optimizer's discounted objective and the event simulator's platform contribution are separate outputs; do not add them together as if they were one profit measure. Opportunity cost is used in the planning objective, while the simulator reflects realized capacity loss through availability / fulfilment outcomes.

## 6. Reproduction

Run the synthetic end-to-end example:

```bash
python -m examples.economics.run_preventive_maintenance_demo
```

Assemble a scenario from templates / analyst-prepared files:

```bash
python -m examples.economics.assemble_preventive_maintenance_scenario \
  --metadata data/templates/preventive_maintenance/maintenance_planning_metadata_template.json \
  --tasks /path/to/maintenance_tasks.csv \
  --teams /path/to/maintenance_teams.csv \
  --output /path/to/preventive_maintenance_scenario.json
```

Run the planner:

```bash
python -m examples.economics.run_preventive_maintenance_planner \
  --input /path/to/preventive_maintenance_scenario.json \
  --output-dir outputs/preventive_maintenance
```

Apply the exported `scheduled_preventive_maintenance.json` to a simulation config with the Python adapter, or assemble from CSV with `--scheduled-preventive-maintenance`:

```bash
python -m examples.simulation.assemble_simulation_config \
  --metadata /path/to/simulation_metadata.json \
  --segments /path/to/segments.csv \
  --choices /path/to/choices.csv \
  --listings /path/to/listings.csv \
  --suppliers /path/to/suppliers.csv \
  --scheduled-preventive-maintenance /path/to/scheduled_preventive_maintenance.json \
  --output /path/to/simulation_config.json
```

## 7. Data and governance

Reuse `asset_registry`, `asset_service_events`, `cost_events`, and reliability outputs from version 0.19. Do not invent failure rates, repair cost, maintenance effectiveness, operating hours, or opportunity cost. If the post-maintenance multiplier has no observed basis, record the source as an analyst assumption and use scenario/sensitivity analysis rather than presenting it as measured effectiveness.

Do not import customer names, phone numbers, exact home addresses, clinical information, bank information, or owner personal identifiers. Asset and team IDs must be stable pseudonymous IDs.

## 8. Limitations

- Constant-rate Poisson failures; no age-dependent hazard, degradation or condition-monitoring prognostics.
- One preventive task per physical asset per planning horizon.
- The service day has zero operating exposure in the expected-failure cost approximation.
- `duration_hours` is used as both asset downtime and technician-hour consumption.
- Technician capacity is pooled skill-hours per day; no technician routing, travel, parts inventory, crew setup or break scheduling is optimized.
- The optimizer does not know future rentals or stochastic asset occupancy. The event simulator evaluates execution feasibility ex post; a busy window is missed and not automatically rescheduled.
- Preventive maintenance is assumed to change subsequent failure intensity only by the explicit supplied multiplier; causal effectiveness is not estimated.
- No customer compensation, warranty recovery, regulatory service certification, or statutory accounting is calculated.
- All demo inputs and outputs are synthetic software-validation fixtures, not observed marketplace evidence or maintenance recommendations.

## 9. Economic perspective

The planner objective is a **total resource-cost / system-cost** view: direct maintenance and expected corrective costs enter the scheduling objective regardless of whether `cost_bearer` is `platform` or `owner`. `cost_bearer` controls simulator attribution and reporting; it does not convert the planner objective into platform-only profit maximization. A platform-only objective would require a separately defined transfer/contract model for owner-borne costs and incentives. The optimizer's NPV cost is not the event simulator's realized platform contribution and must not be added to it.
