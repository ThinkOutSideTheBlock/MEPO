# MEPO 0.4.0 — Demand and Rental-Duration Estimation Specification

## Scope

0.4.0 adds a controlled empirical-estimation layer. It does not fit a predictive machine-learning model and does not claim seasonality or causal demand effects. Its purpose is to convert properly captured source observations into first descriptive inputs for later optimization.

## Model A — Monthly demand-arrival rate

For equipment category `c`, location `g` and observed month/window `m`:

- `N_cgm`: count of distinct customer rental-intent requests in the period, including unfulfilled requests.
- `E_cgm`: number of calendar days in the declared observed portion of the period.
- `lambda_hat_cgm = N_cgm / E_cgm` requests/day.
- `rate_30_cgm = 30 * lambda_hat_cgm` requests per 30 calendar days.

Under a homogeneous Poisson count assumption, the exact confidence interval for the daily rate is:

\[
\lambda_L = \begin{cases}0 & N=0\\\frac{1}{2E}\chi^2_{\alpha/2,2N} & N>0\end{cases},\qquad
\lambda_U=\frac{1}{2E}\chi^2_{1-\alpha/2,2(N+1)}.
\]

The reported interval is multiplied by 30. It is a descriptive Poisson interval, not a seasonality-adjusted forecast. If arrivals are overdispersed, serially dependent, or the request register is incomplete, the Poisson interval may be too narrow or the rate biased.

Outcomes are counted separately: converted, lost due to unavailability, lost due to price, lost due to delivery time, and other/unknown. This avoids treating paid rentals as the only observed demand.

## Model B — Rental duration with right censoring

For rental episode `i`:

- start = actual physical `delivered_at`;
- observed end = `actual_return_at` if returned;
- otherwise censoring time = `observed_through_at` (data extraction/cutoff time).

Observed duration is elapsed calendar time in days. `event_observed=1` for an actual return and `0` for a right-censored active rental.

Kaplan-Meier survival:

\[
\hat S(t)=\prod_{t_j\le t}\left(1-\frac{d_j}{n_j}\right),
\]

where `n_j` is the at-risk set immediately before time `t_j` and `d_j` is the number of actual returns at that time. The median is the first time survival is at most 0.5. Restricted mean duration through horizon `tau` is the area under the estimated survival curve through `tau`.

**Key assumption:** right censoring is non-informative within each equipment-category/location/channel group. Known lost/stolen equipment or unresolved non-return is not an ordinary independent censoring event; it needs separate competing-risk or operational-risk treatment.

## Why these models are first

- They are interpretable and testable with small datasets.
- They preserve lost demand rather than learning only from successful rentals.
- Kaplan-Meier avoids treating ongoing rentals as if they had ended on the extraction date.
- Their outputs can become explicit demand/duration inputs for the multi-period inventory and portfolio models.

## What is deliberately deferred

- seasonal/weekday regression and count models beyond Poisson;
- causal correction for stockouts and selective exposure;
- discrete-choice and price-elasticity estimation;
- supplier capacity response to commission;
- predictive failure/repair models;
- stochastic programming and simulation optimization.

Those require adequate coverage and/or additional exposure, availability, supplier and asset-event records. No model will infer customer choice from completed rentals alone.

## Result interpretation

Every estimate must retain its observation window, group definition, sample size, confidence level, provenance and warnings. Synthetic data validate implementation only. Observed data with incomplete demand capture must be labelled as a lower-bound or partial-coverage rate, not total market demand.


## Right-censoring horizon rule

The restricted mean rental duration (RMST) is only computed through a horizon supported by observed follow-up. An explicit `restriction_horizon_days` greater than the maximum follow-up in the estimation group is rejected; the estimator does not extrapolate the survival curve as flat beyond observed support. For cross-group comparisons, use a common horizon no greater than the minimum maximum-follow-up across the groups being compared.

## Partial calendar-month coverage

`SegmentMonthCoverageRecord.calendar_days` stores the true calendar-month length. `observed_days` counts only complete demand-capture days inside both the declared observation window and that calendar month. The estimation function's `calendar_days` output denotes the number of calendar days in the overlap with the declared analysis window; `exposure_days` may be lower when source capture is incomplete.


## Competing terminal events

Rental episodes with `termination_status=lost`, `written_off`, or `other_terminal_event` are not ordinary administrative right-censoring. The 0.4 Kaplan-Meier return-duration estimator rejects them if supplied directly and the batch pipeline excludes them from KM while reporting their count. A future competing-risks estimator is required to model their cumulative incidence without treating loss as routine non-informative censoring.
