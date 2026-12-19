"""Pooled listing-choice estimation with an explicit no-purchase alternative.

The estimator is an observational multinomial logit baseline. It estimates
relative associations in the choice sets that were actually displayed; it is
not a causal price-elasticity estimator or a market-wide demand forecast.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import exp, isfinite, log
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator
from scipy.optimize import brentq, minimize
from scipy.special import logsumexp
from scipy.stats import norm

from mepo.estimation.contracts import ListingExposureRecord, validate_choice_sets
from mepo.schemas.contracts import FiniteFloat, NonNegativeFinite, PositiveFinite, UnitInterval


MODEL_NAME = "pooled_multinomial_logit_listing_choice_with_no_purchase"
MODEL_VERSION = "0.5.0"

_FEATURE_LABELS = {
    "listing_option_intercept": ("Listing vs no-purchase constant", "utility units"),
    "quoted_total_100k_toman": ("Quoted total", "per 100,000 Toman"),
    "refundable_deposit_100k_toman": ("Refundable deposit", "per 100,000 Toman"),
    "expected_delivery_days": ("Expected delivery time", "days"),
    "displayed_rank_position": ("Displayed rank", "positions after first"),
    "is_third_party": ("Third-party listing vs owned", "indicator"),
    "availability_confirmed": ("Availability confirmed at exposure", "indicator"),
    "quality_verified": ("Quality verified at exposure", "indicator"),
}
_MODEL_CONFIG = {
    "model": MODEL_NAME,
    "version": MODEL_VERSION,
    "utility_specification": "pooled_multinomial_logit_with_no_purchase_utility_zero",
    "quoted_total_scale_toman": 100_000.0,
    "deposit_scale_toman": 100_000.0,
    "eta_scale_hours": 24.0,
    "rank_encoding": "displayed_rank_minus_one",
    "eta_missing_policy": "omit_eta_if_any_included_exposure_is_missing",
    "confidence_interval": 0.95,
    "optimizer": "BFGS",
    "optimizer_gtol": 1e-8,
    "optimizer_max_iterations": 5000,
    "features": _FEATURE_LABELS,
}


def _sha256_json(value) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return sha256(encoded).hexdigest()


class ChoiceCoefficientEstimate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feature: str
    label: str
    unit: str
    coefficient: FiniteFloat
    standard_error: NonNegativeFinite
    z_statistic: FiniteFloat
    p_value: UnitInterval
    odds_ratio: PositiveFinite
    odds_ratio_ci_95_low: PositiveFinite
    odds_ratio_ci_95_high: PositiveFinite


class ChoiceShareSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope: Literal["overall", "equipment_category_location"]
    equipment_category: str | None = None
    location_id: str | None = None
    choice_sets: int = Field(ge=1)
    observed_owned_share: UnitInterval
    observed_third_party_share: UnitInterval
    observed_no_purchase_share: UnitInterval
    predicted_owned_share: UnitInterval
    predicted_third_party_share: UnitInterval
    predicted_no_purchase_share: UnitInterval

    @model_validator(mode="after")
    def shares_sum_to_one(self):
        for prefix in ("observed", "predicted"):
            total = sum(getattr(self, f"{prefix}_{suffix}_share") for suffix in (
                "owned", "third_party", "no_purchase"
            ))
            if abs(total - 1.0) > 1e-6:
                raise ValueError(f"{prefix} choice shares must sum to one")
        if self.scope == "equipment_category_location" and (
            not self.equipment_category or not self.location_id
        ):
            raise ValueError("segment choice shares require equipment_category and location_id")
        return self


class ChoiceFitReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_name: str = MODEL_NAME
    model_version: str = MODEL_VERSION
    data_provenance: Literal["synthetic", "observed", "mixed", "unspecified"] = "unspecified"
    data_provenance_note: str = "Provenance must be supplied by the experiment owner."
    input_data_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    independence_unit: str = "choice_set_id"
    choice_sets_received: int = Field(ge=1)
    choice_sets_used: int = Field(ge=1)
    pending_choice_sets_excluded: int = Field(ge=0)
    unknown_choice_sets_excluded: int = Field(ge=0)
    listing_alternatives_used: int = Field(ge=1)
    selected_listing_count: int = Field(ge=1)
    no_purchase_count: int = Field(ge=1)
    mean_displayed_alternatives: PositiveFinite
    features_used: list[str]
    features_dropped: list[str] = Field(default_factory=list)
    coefficients: list[ChoiceCoefficientEstimate]
    log_likelihood: FiniteFloat
    null_log_likelihood: FiniteFloat
    mcfadden_pseudo_r_squared: FiniteFloat
    aic: FiniteFloat
    bic: FiniteFloat
    optimizer_converged: bool
    optimizer_message: str
    optimizer_iterations: int = Field(ge=0)
    overall_shares: ChoiceShareSummary
    segment_shares: list[ChoiceShareSummary] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ChoiceAlternativeProbability(BaseModel):
    model_config = ConfigDict(extra="forbid")

    choice_set_id: str
    request_id: str | None = None
    alternative_type: Literal["listing", "no_purchase"]
    listing_id: str | None = None
    equipment_category: str
    location_id: str
    channel: Literal["owned_listing", "third_party_listing"] | None = None
    observed_chosen: bool
    predicted_probability: UnitInterval
    decision_resolution: Literal["selected", "no_purchase"]

    @model_validator(mode="after")
    def alternative_fields_are_consistent(self):
        if self.alternative_type == "listing" and (self.listing_id is None or self.channel is None):
            raise ValueError("listing probability rows require listing_id and channel")
        if self.alternative_type == "no_purchase" and (self.listing_id is not None or self.channel is not None):
            raise ValueError("no_purchase probability rows cannot have listing_id or channel")
        if self.alternative_type == "listing" and self.observed_chosen and self.decision_resolution != "selected":
            raise ValueError("a chosen listing requires decision_resolution='selected'")
        if self.alternative_type == "no_purchase" and self.observed_chosen != (self.decision_resolution == "no_purchase"):
            raise ValueError("observed no-purchase indicator must match decision_resolution")
        return self


class ChoiceEstimationOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report: ChoiceFitReport
    probabilities: list[ChoiceAlternativeProbability]


def _raw_features(record: ListingExposureRecord, include_eta: bool) -> dict[str, float]:
    values = {
        "listing_option_intercept": 1.0,
        "quoted_total_100k_toman": float(record.quoted_total_toman) / 100_000.0,
        "refundable_deposit_100k_toman": float(record.refundable_deposit_toman) / 100_000.0,
        "displayed_rank_position": float(record.displayed_rank - 1),
        "is_third_party": float(record.channel == "third_party_listing"),
        "availability_confirmed": float(record.availability_confirmed_at_exposure),
        "quality_verified": float(record.quality_verified_at_exposure),
    }
    if include_eta:
        assert record.expected_delivery_hours is not None
        values["expected_delivery_days"] = float(record.expected_delivery_hours) / 24.0
    return values


def _build_choice_matrices(
    choice_sets: list[tuple[str, list[ListingExposureRecord]]],
    include_eta: bool,
) -> tuple[list[np.ndarray], list[int | None], list[str], list[str]]:
    candidates = [
        "listing_option_intercept",
        "quoted_total_100k_toman",
        "refundable_deposit_100k_toman",
        "expected_delivery_days",
        "displayed_rank_position",
        "is_third_party",
        "availability_confirmed",
        "quality_verified",
    ]
    if not include_eta:
        candidates.remove("expected_delivery_days")

    raw_sets: list[list[dict[str, float]]] = []
    outcomes: list[int | None] = []
    stacked_rows: list[np.ndarray] = []
    for _, alternatives in choice_sets:
        raw = [_raw_features(row, include_eta) for row in alternatives]
        raw_sets.append(raw)
        chosen = next((index for index, row in enumerate(alternatives) if row.chosen), None)
        outcomes.append(chosen)
        # The no-purchase alternative is the final row; all listing features are zero for it.
        values = np.asarray([[item[name] for name in candidates] for item in raw], dtype=float)
        stacked_rows.append(np.vstack([values, np.zeros((1, len(candidates)), dtype=float)]))

    stacked = np.vstack(stacked_rows)
    selected_indices: list[int] = []
    selected_names: list[str] = []
    dropped_names: list[str] = []
    current_rank = 0
    for index, name in enumerate(candidates):
        trial_indices = selected_indices + [index]
        trial_rank = int(np.linalg.matrix_rank(stacked[:, trial_indices], tol=1e-10))
        if trial_rank > current_rank:
            selected_indices.append(index)
            selected_names.append(name)
            current_rank = trial_rank
        else:
            dropped_names.append(name)

    if not selected_names or selected_names[0] != "listing_option_intercept":
        raise ValueError("choice model cannot identify a listing-vs-no-purchase baseline")

    matrices: list[np.ndarray] = []
    for raw in raw_sets:
        alt = np.asarray([[item[name] for name in selected_names] for item in raw], dtype=float)
        matrices.append(np.vstack([alt, np.zeros((1, len(selected_names)), dtype=float)]))
    return matrices, outcomes, selected_names, dropped_names


def _stack_choice_matrices(
    matrices: list[np.ndarray], outcomes: list[int | None]
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n_sets = len(matrices)
    max_alternatives = max(matrix.shape[0] for matrix in matrices)
    n_features = matrices[0].shape[1]
    tensor = np.zeros((n_sets, max_alternatives, n_features), dtype=float)
    mask = np.zeros((n_sets, max_alternatives), dtype=bool)
    targets = np.zeros(n_sets, dtype=int)
    for index, (matrix, chosen_index) in enumerate(zip(matrices, outcomes)):
        count = matrix.shape[0]
        tensor[index, :count, :] = matrix
        mask[index, :count] = True
        targets[index] = count - 1 if chosen_index is None else chosen_index
    return tensor, mask, targets


def _loglik_gradient_hessian(
    beta: np.ndarray,
    tensor: np.ndarray,
    mask: np.ndarray,
    targets: np.ndarray,
    need_hessian: bool = False,
):
    utilities = np.einsum("nkp,p->nk", tensor, beta)
    utilities = np.where(mask, utilities, -np.inf)
    normalizers = logsumexp(utilities, axis=1)
    probabilities = np.exp(utilities - normalizers[:, None])
    rows = np.arange(tensor.shape[0])
    log_likelihood = float(np.sum(utilities[rows, targets] - normalizers))
    chosen_features = tensor[rows, targets, :]
    expected_features = np.einsum("nk,nkp->np", probabilities, tensor)
    gradient = np.sum(chosen_features - expected_features, axis=0)
    if not need_hessian:
        return log_likelihood, gradient
    second_moment = np.einsum("nk,nki,nkj->ij", probabilities, tensor, tensor)
    outer_means = np.einsum("ni,nj->ij", expected_features, expected_features)
    hessian = second_moment - outer_means
    return log_likelihood, gradient, hessian


def _fit_model(matrices: list[np.ndarray], outcomes: list[int | None], feature_names: list[str]):
    tensor, mask, targets = _stack_choice_matrices(matrices, outcomes)

    def objective(beta):
        log_likelihood, gradient = _loglik_gradient_hessian(beta, tensor, mask, targets)
        return -log_likelihood, -gradient

    initial = np.zeros(len(feature_names), dtype=float)
    result = minimize(
        objective,
        initial,
        method="BFGS",
        jac=True,
        options={"gtol": 1e-8, "maxiter": 5000},
    )
    log_likelihood, gradient, hessian = _loglik_gradient_hessian(
        result.x, tensor, mask, targets, True
    )
    gradient_norm = float(np.linalg.norm(gradient, ord=np.inf))
    if not result.success and gradient_norm > 1e-5:
        raise ValueError(
            "choice model optimizer did not converge: "
            f"{result.message}; infinity-norm gradient={gradient_norm:.3g}"
        )

    eigenvalues = np.linalg.eigvalsh(hessian)
    largest = float(np.max(eigenvalues))
    smallest = float(np.min(eigenvalues))
    if not isfinite(largest) or smallest <= max(1e-12, largest * 1e-12):
        raise ValueError(
            "choice model information matrix is singular or ill-conditioned; "
            "more variation or more resolved choice sets are required"
        )
    condition_number = largest / smallest
    if condition_number > 1e10:
        raise ValueError(
            "choice model information matrix is ill-conditioned "
            f"(condition number {condition_number:.3g}); do not interpret unstable coefficients"
        )
    covariance = np.linalg.inv(hessian)
    standard_errors = np.sqrt(np.diag(covariance))
    if not np.all(np.isfinite(standard_errors)):
        raise ValueError("choice model produced non-finite standard errors")
    return result, log_likelihood, standard_errors, gradient_norm


def _log_likelihood_for_intercept(
    matrices: list[np.ndarray], outcomes: list[int | None]
) -> float:
    """Closed-form one-dimensional null likelihood for a listing intercept."""
    listing_counts = np.asarray([matrix.shape[0] - 1 for matrix in matrices], dtype=float)
    selected_count = sum(outcome is not None for outcome in outcomes)

    def score(intercept: float) -> float:
        odds = listing_counts * np.exp(intercept)
        return float(selected_count - np.sum(odds / (1.0 + odds)))

    intercept = float(brentq(score, -60.0, 60.0))
    log_denominators = np.logaddexp(0.0, np.log(listing_counts) + intercept)
    return float(selected_count * intercept - np.sum(log_denominators))


def _summary(
    grouped_sets: list[tuple[str, list[ListingExposureRecord]]],
    grouped_probabilities: list[np.ndarray],
    scope: Literal["overall", "equipment_category_location"],
    category: str | None = None,
    location: str | None = None,
) -> ChoiceShareSummary:
    n = len(grouped_sets)
    observed_owned = observed_third = observed_none = 0
    predicted_owned = predicted_third = predicted_none = 0.0
    for (_, rows), probabilities in zip(grouped_sets, grouped_probabilities):
        chosen_row = next((row for row in rows if row.chosen), None)
        if chosen_row is None:
            observed_none += 1
        elif chosen_row.channel == "owned_listing":
            observed_owned += 1
        else:
            observed_third += 1

        for row, probability in zip(rows, probabilities[:-1]):
            if row.channel == "owned_listing":
                predicted_owned += float(probability)
            else:
                predicted_third += float(probability)
        predicted_none += float(probabilities[-1])

    return ChoiceShareSummary(
        scope=scope,
        equipment_category=category,
        location_id=location,
        choice_sets=n,
        observed_owned_share=observed_owned / n,
        observed_third_party_share=observed_third / n,
        observed_no_purchase_share=observed_none / n,
        predicted_owned_share=predicted_owned / n,
        predicted_third_party_share=predicted_third / n,
        predicted_no_purchase_share=predicted_none / n,
    )


def estimate_listing_choice(
    records: list[ListingExposureRecord],
    *,
    data_provenance: Literal["synthetic", "observed", "mixed", "unspecified"] = "unspecified",
    data_provenance_note: str = "Provenance must be supplied by the experiment owner.",
) -> ChoiceEstimationOutput:
    """Estimate listing choice from resolved, actually displayed choice sets.

    A selected set has exactly one chosen listing. A no-purchase set has no
    chosen listing. Pending/unknown sets are validated but excluded rather than
    being misclassified as a no-purchase outcome.
    """
    if not records:
        raise ValueError("listing-choice estimation requires at least one exposure row")
    validate_choice_sets(records)
    canonical_input = [
        row.model_dump(mode="json")
        for row in sorted(records, key=lambda item: (item.choice_set_id, item.listing_id))
    ]
    input_data_sha256 = _sha256_json(canonical_input)
    config_sha256 = _sha256_json(_MODEL_CONFIG)

    by_id: dict[str, list[ListingExposureRecord]] = defaultdict(list)
    for record in records:
        by_id[record.choice_set_id].append(record)
    all_sets = sorted(by_id.items(), key=lambda item: item[0])
    pending_count = sum(rows[0].decision_resolution == "pending" for _, rows in all_sets)
    unknown_count = sum(rows[0].decision_resolution == "unknown" for _, rows in all_sets)
    resolved_sets = [
        (choice_set_id, rows) for choice_set_id, rows in all_sets
        if rows[0].decision_resolution in {"selected", "no_purchase"}
    ]
    if not resolved_sets:
        raise ValueError("no resolved choice sets found; pending/unknown sets cannot be used as outcomes")

    selected_count = sum(any(row.chosen for row in rows) for _, rows in resolved_sets)
    no_purchase_count = len(resolved_sets) - selected_count
    if selected_count == 0 or no_purchase_count == 0:
        raise ValueError(
            "the resolved estimation sample must contain both selected and no_purchase choice sets "
            "to identify the no-purchase alternative"
        )

    include_eta = all(row.expected_delivery_hours is not None for _, rows in resolved_sets for row in rows)
    matrices, outcomes, feature_names, dropped_features = _build_choice_matrices(resolved_sets, include_eta)
    result, log_likelihood, standard_errors, gradient_norm = _fit_model(matrices, outcomes, feature_names)
    null_log_likelihood = _log_likelihood_for_intercept(matrices, outcomes)
    n_sets = len(resolved_sets)
    n_parameters = len(feature_names)
    pseudo_r2 = 1.0 - log_likelihood / null_log_likelihood
    aic = 2 * n_parameters - 2 * log_likelihood
    bic = log(n_sets) * n_parameters - 2 * log_likelihood

    coefficients: list[ChoiceCoefficientEstimate] = []
    for feature, beta, standard_error in zip(feature_names, result.x, standard_errors):
        z_value = float(beta / standard_error)
        p_value = float(2.0 * norm.sf(abs(z_value)))
        low = float(exp(beta - 1.96 * standard_error))
        high = float(exp(beta + 1.96 * standard_error))
        odds_ratio = float(exp(beta))
        if not all(isfinite(value) for value in (low, high, odds_ratio)) or low <= 0 or high <= 0:
            raise ValueError(f"coefficient {feature} is too extreme for a finite odds-ratio interval")
        label, unit = _FEATURE_LABELS[feature]
        coefficients.append(ChoiceCoefficientEstimate(
            feature=feature,
            label=label,
            unit=unit,
            coefficient=float(beta),
            standard_error=float(standard_error),
            z_statistic=z_value,
            p_value=p_value,
            odds_ratio=odds_ratio,
            odds_ratio_ci_95_low=low,
            odds_ratio_ci_95_high=high,
        ))

    set_probabilities: list[np.ndarray] = []
    prediction_rows: list[ChoiceAlternativeProbability] = []
    for (choice_set_id, rows), matrix in zip(resolved_sets, matrices):
        probabilities = np.exp(matrix @ result.x - logsumexp(matrix @ result.x))
        set_probabilities.append(probabilities)
        decision = rows[0].decision_resolution
        for row, probability in zip(rows, probabilities[:-1]):
            prediction_rows.append(ChoiceAlternativeProbability(
                choice_set_id=choice_set_id,
                request_id=row.request_id,
                alternative_type="listing",
                listing_id=row.listing_id,
                equipment_category=row.equipment_category,
                location_id=row.location_id,
                channel=row.channel,
                observed_chosen=row.chosen,
                predicted_probability=float(probability),
                decision_resolution=decision,
            ))
        prediction_rows.append(ChoiceAlternativeProbability(
            choice_set_id=choice_set_id,
            request_id=rows[0].request_id,
            alternative_type="no_purchase",
            listing_id=None,
            equipment_category=rows[0].equipment_category,
            location_id=rows[0].location_id,
            channel=None,
            observed_chosen=decision == "no_purchase",
            predicted_probability=float(probabilities[-1]),
            decision_resolution=decision,
        ))

    overall = _summary(resolved_sets, set_probabilities, "overall")
    segmented: list[ChoiceShareSummary] = []
    segment_indices: dict[tuple[str, str], list[int]] = defaultdict(list)
    for index, (_, rows) in enumerate(resolved_sets):
        segment_indices[(rows[0].equipment_category, rows[0].location_id)].append(index)
    for (category, location), indices in sorted(segment_indices.items()):
        segment_sets = [resolved_sets[index] for index in indices]
        segment_probs = [set_probabilities[index] for index in indices]
        segmented.append(_summary(
            segment_sets, segment_probs, "equipment_category_location", category, location
        ))

    warnings = [
        "Pooled coefficients assume the same preference parameters across equipment categories and locations.",
        "The no-purchase alternative is explicit; pending and unknown decision sets are excluded.",
        "Price and other coefficients are observational associations, not causal effects or causal price elasticities.",
        "The multinomial-logit specification assumes independence of irrelevant alternatives (IIA).",
        "Displayed rank may be endogenous because the platform controls listing order.",
        "Standard errors are model-based and treat choice_set_id as the independent sampling unit.",
        "Reported probabilities/shares are in-sample fitted values; no holdout validation or out-of-sample forecast is performed.",
    ]
    if pending_count:
        warnings.append(f"Excluded {pending_count} pending choice set(s); they are not no-purchase outcomes.")
    if unknown_count:
        warnings.append(f"Excluded {unknown_count} unknown-resolution choice set(s); they are not no-purchase outcomes.")
    if not include_eta:
        warnings.append("Expected delivery time was omitted because at least one included exposure has no recorded ETA.")
    if dropped_features:
        warnings.append("Dropped non-identifiable or linearly dependent feature(s): " + ", ".join(dropped_features) + ".")
    repeated_customers = [
        customer_id for customer_id, count in Counter(
            rows[0].customer_anon_id for _, rows in resolved_sets if rows[0].customer_anon_id
        ).items() if count > 1
    ]
    if repeated_customers:
        warnings.append(
            f"{len(repeated_customers)} customer ID(s) occur in multiple choice sets; "
            "the reported standard errors are not customer-clustered."
        )
    if not result.success:
        warnings.append(f"Optimizer reported: {result.message}; gradient infinity norm={gradient_norm:.3g}.")

    report = ChoiceFitReport(
        data_provenance=data_provenance,
        data_provenance_note=data_provenance_note,
        input_data_sha256=input_data_sha256,
        config_sha256=config_sha256,
        choice_sets_received=len(all_sets),
        choice_sets_used=len(resolved_sets),
        pending_choice_sets_excluded=pending_count,
        unknown_choice_sets_excluded=unknown_count,
        listing_alternatives_used=sum(len(rows) for _, rows in resolved_sets),
        selected_listing_count=selected_count,
        no_purchase_count=no_purchase_count,
        mean_displayed_alternatives=sum(len(rows) for _, rows in resolved_sets) / n_sets,
        features_used=feature_names,
        features_dropped=dropped_features,
        coefficients=coefficients,
        log_likelihood=log_likelihood,
        null_log_likelihood=null_log_likelihood,
        mcfadden_pseudo_r_squared=pseudo_r2,
        aic=aic,
        bic=bic,
        optimizer_converged=bool(result.success or gradient_norm <= 1e-5),
        optimizer_message=str(result.message),
        optimizer_iterations=int(getattr(result, "nit", 0)),
        overall_shares=overall,
        segment_shares=segmented,
        warnings=warnings,
    )
    return ChoiceEstimationOutput(report=report, probabilities=prediction_rows)
