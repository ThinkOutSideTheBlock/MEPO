"""Listing quote logic with immutable third-party prices and marginal tiers."""
from __future__ import annotations

from typing import Any
from math import isfinite

from mepo.schemas import build_run_metadata

DURATION_BANDS = ((1, 3, "1-3"), (4, 7, "4-7"), (8, 14, "8-14"), (15, 10_000, "15+"))


def _duration_band(days: int) -> str:
    if days <= 3:
        return "1-3"
    if days <= 7:
        return "4-7"
    if days <= 14:
        return "8-14"
    return "15+"


def _multiplier_for_day(day: int, duration_multipliers: dict[str, Any]) -> float:
    return float(duration_multipliers.get(_duration_band(day), 1.0))


def validate_owned_rate_card(config: dict, max_days: int = 60) -> dict[str, Any]:
    """Validate total-price monotonicity and non-increasing average unit price.

    This is a fail-fast config validation, not a market-price recommendation.
    """
    if isinstance(max_days, bool) or not isfinite(float(max_days)) or int(max_days) != float(max_days) or max_days < 1:
        raise ValueError("max_days must be a finite positive integer")
    errors: list[str] = []
    rates = config.get("owned_pricing", {}).get("rates", {})
    if not rates:
        raise ValueError("Owned rate card must contain at least one equipment category")
    for category, rate in rates.items():
        if isinstance(rate["base_daily_toman"], bool):
            raise ValueError(f"{category}: base_daily_toman must be numeric, not boolean")
        base = float(rate["base_daily_toman"])
        if not isfinite(base) or base <= 0:
            errors.append(f"{category}: base_daily_toman must be finite and positive")
            continue
        duration = rate.get("duration_multipliers", {})
        expected_bands = {band for _, _, band in DURATION_BANDS}
        missing = expected_bands - set(duration)
        if missing:
            errors.append(f"{category}: missing duration bands {sorted(missing)}")
            continue
        if any(isinstance(duration[band], bool) for _, _, band in DURATION_BANDS):
            raise ValueError(f"{category}: duration multipliers must be numeric, not boolean")
        band_multipliers = [float(duration[band]) for _, _, band in DURATION_BANDS]
        if any(not isfinite(value) or value < 0 for value in band_multipliers):
            errors.append(f"{category}: duration multipliers must be finite and non-negative")
            continue
        if any(band_multipliers[i] < band_multipliers[i + 1] - 1e-12
               for i in range(len(band_multipliers) - 1)):
            errors.append(f"{category}: marginal daily multipliers must be non-increasing by duration band")
        for region, region_factor_raw in rate.get("region_multipliers", {"default": 1.0}).items():
            if isinstance(region_factor_raw, bool):
                raise ValueError(f"{category}/{region}: region multiplier must be numeric, not boolean")
            region_factor = float(region_factor_raw)
            if not isfinite(region_factor) or region_factor < 0:
                errors.append(f"{category}/{region}: region multiplier must be finite and non-negative")
                continue
            previous_total = 0.0
            previous_unit = None
            for days in range(1, max_days + 1):
                total = sum(base * region_factor * _multiplier_for_day(day, duration)
                            for day in range(1, days + 1))
                unit = total / days
                if total + 1e-8 < previous_total:
                    errors.append(
                        f"{category}/{region}: total price decreases at {days-1}->{days} days "
                        f"({previous_total:.2f}->{total:.2f})"
                    )
                if previous_unit is not None and unit > previous_unit + 1e-8:
                    errors.append(
                        f"{category}/{region}: average daily price increases at {days-1}->{days} days "
                        f"({previous_unit:.6f}->{unit:.6f})"
                    )
                previous_total, previous_unit = total, unit
    if errors:
        raise ValueError("Invalid owned rate card:\n- " + "\n- ".join(errors))
    return {
        "valid": True,
        "max_days_checked": max_days,
        "categories_checked": len(rates),
        "run_metadata": build_run_metadata(
            "owned_rate_card_validation",
            "exhaustive_integer_duration_validation_over_configured_categories_and_regions",
            ["marginal rates are finite, non-negative and non-increasing", "total price is non-decreasing and average daily price is non-increasing"],
            ["validation establishes mathematical monotonicity, not market-optimal pricing"],
            input_payload=config,
            config_payload=config,
        ),
    }


def quote_listing(asset: dict, rental_days: int, customer_region: str, config: dict,
                 market_reference_daily_toman: float | None = None) -> dict:
    try:
        numeric_days = float(rental_days)
    except (TypeError, ValueError) as exc:
        raise ValueError("rental_days must be a positive integer") from exc
    if isinstance(rental_days, bool) or not isfinite(numeric_days) or int(numeric_days) != numeric_days or numeric_days <= 0:
        raise ValueError("rental_days must be a finite positive integer")
    rental_days = int(rental_days)
    if market_reference_daily_toman is not None:
        market_reference_daily_toman = float(market_reference_daily_toman)
        if not isfinite(market_reference_daily_toman) or market_reference_daily_toman < 0:
            raise ValueError("market_reference_daily_toman must be finite and non-negative")

    if asset["ownership_type"] == "third_party":
        # Do not mutate asset or owner asking price. Price is exogenous to platform.
        if isinstance(asset["owner_daily_price_toman"], bool):
            raise ValueError("third-party owner_daily_price_toman must be numeric, not boolean")
        daily = float(asset["owner_daily_price_toman"])
        if not isfinite(daily) or daily < 0:
            raise ValueError("third-party owner_daily_price_toman must be finite and non-negative")
        rental_amount = daily * rental_days
        return {
            "asset_id": asset["asset_id"],
            "ownership_type": "third_party",
            "price_set_by": "independent_owner",
            "daily_price_toman": daily,
            "rental_days": rental_days,
            "equipment_rental_amount_toman": rental_amount,
            "market_reference_daily_toman": market_reference_daily_toman,
            "run_metadata": build_run_metadata(
                "third_party_listing_quote",
                "deterministic_owner_price_times_rental_duration",
                ["third-party asking price is owner-set and exogenous", "platform does not mutate owner price"],
                ["does not estimate owner response or customer price elasticity"],
                input_payload={"asset": asset, "rental_days": rental_days, "customer_region": customer_region,
                               "config": config, "market_reference_daily_toman": market_reference_daily_toman},
                config_payload=config,
            ),
        }

    if asset["ownership_type"] != "owned":
        raise ValueError(f"Unknown ownership_type: {asset['ownership_type']}")

    validate_owned_rate_card(config)
    rates = config["owned_pricing"]["rates"].get(asset["equipment_type"])
    if rates is None:
        raise KeyError(f"No owned rate card for {asset['equipment_type']}")
    region_factor_raw = rates.get("region_multipliers", {}).get(customer_region, 1.0)
    base_daily_raw = rates["base_daily_toman"]
    if isinstance(region_factor_raw, bool) or isinstance(base_daily_raw, bool):
        raise ValueError("owned rate-card numeric values cannot be boolean")
    region_factor = float(region_factor_raw)
    base_daily = float(base_daily_raw)
    if not isfinite(region_factor) or region_factor < 0:
        raise ValueError("region multiplier must be finite and non-negative")
    if not isfinite(base_daily) or base_daily <= 0:
        raise ValueError("base daily price must be finite and positive")
    duration_multipliers = rates["duration_multipliers"]

    # Marginal-tier pricing: each additional day uses that day's tier rate.
    # This guarantees total price does not decrease with duration when all
    # marginal rates are non-negative; average daily price is non-increasing
    # when marginal rates are non-increasing.
    breakdown = []
    total = 0.0
    for day in range(1, rental_days + 1):
        multiplier = _multiplier_for_day(day, duration_multipliers)
        marginal_price = base_daily * region_factor * multiplier
        total += marginal_price
        breakdown.append({
            "day": day,
            "duration_band": _duration_band(day),
            "duration_multiplier": multiplier,
            "marginal_price_toman": marginal_price,
        })
    average_daily = total / rental_days
    return {
        "asset_id": asset["asset_id"],
        "ownership_type": "owned",
        "price_set_by": "platform",
        "pricing_method": "marginal_tier",
        "base_daily_price_toman": base_daily,
        "region_multiplier": region_factor,
        "rental_days": rental_days,
        "daily_equivalent_toman": average_daily,
        "equipment_rental_amount_toman": total,
        "marginal_tier_breakdown": breakdown,
        "market_reference_daily_toman": market_reference_daily_toman,
        "run_metadata": build_run_metadata(
            "owned_asset_marginal_tier_quote",
            "deterministic_rate_card_calculation_not_price_optimization",
            ["marginal daily rates are non-negative and non-increasing by tier", "rate card is validated through max_days"],
            ["no demand elasticity or strategic owner response model", "synthetic rate card is not a market recommendation"],
            input_payload={"asset": asset, "rental_days": rental_days, "customer_region": customer_region,
                           "config": config, "market_reference_daily_toman": market_reference_daily_toman},
            config_payload=config,
        ),
    }
