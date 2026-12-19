"""Order-level management contribution with explicit financial treatments.

This module does not determine IFRS/GAAP principal-agent conclusions. Output is
management contribution for a synthetic research prototype only.
"""
from __future__ import annotations

from mepo.schemas import FinancialInput, FinancialPolicy, build_run_metadata

DEFAULT_FINANCIAL_POLICY = {
    "commission_base_treatment": "gross_equipment_rental",
    "commission_base_adjustment_policy": "no_discount_tax_refund_or_chargeback_adjustments_in_synthetic_0_1_f",
    "delivery_fee_treatment": "gross_principal",
    "deposit_treatment": "liability_excluded_from_gmv",
    "refund_treatment": "none",
    "tax_treatment": "none",
    "chargeback_treatment": "none",
    "contribution_measure": "management_contribution_not_ifrs_revenue",
}

OWNED_LIFECYCLE_INPUTS_TBD = {
    "acquisition_cost_toman": None,
    "useful_life_years": None,
    "residual_value_toman": None,
    "discount_rate": None,
    "maintenance_annual_toman": None,
    "idle_fraction": None,
    "insurance_annual_toman": None,
    "repair_distribution": None,
    "downtime_fraction": None,
    "replacement_cycle_years": None,
}


def calculate_transaction_economics(
    ownership_type: str,
    equipment_rental_amount_toman: float,
    commission_rate: float,
    delivery_fee_collected_toman: float | None = None,
    delivery_cost_toman: float | None = None,
    payment_cost_toman: float | None = None,
    support_cost_toman: float | None = None,
    maintenance_cost_toman: float | None = None,
    capital_cost_toman: float | None = None,
    expected_risk_cost_toman: float | None = None,
    refundable_deposit_toman: float | None = None,
    payment_cost_rate: float | None = None,
    payment_fee_base_toman: float | None = None,
    financial_policy: dict | None = None,
) -> dict:
    """Calculate simplified platform management contribution and owner payout.

    Every cost/fee amount must be explicitly supplied; zero is valid only when
    deliberately provided. When payment_cost_rate is supplied, the fee is
    derived from the explicit payment_fee_base_toman. Otherwise a fixed payment
    fee is required. Refundable deposits are liabilities and excluded.
    """
    validated = FinancialInput.model_validate({
        "ownership_type": ownership_type,
        "equipment_rental_amount_toman": equipment_rental_amount_toman,
        "commission_rate": commission_rate,
        "delivery_fee_collected_toman": delivery_fee_collected_toman,
        "delivery_cost_toman": delivery_cost_toman,
        "payment_cost_toman": payment_cost_toman,
        "support_cost_toman": support_cost_toman,
        "maintenance_cost_toman": maintenance_cost_toman,
        "capital_cost_toman": capital_cost_toman,
        "expected_risk_cost_toman": expected_risk_cost_toman,
        "refundable_deposit_toman": refundable_deposit_toman,
        "payment_cost_rate": payment_cost_rate,
        "payment_fee_base_toman": payment_fee_base_toman,
        "financial_policy": financial_policy,
    })
    ownership_type = validated.ownership_type
    equipment_rental_amount_toman = float(validated.equipment_rental_amount_toman)
    commission_rate = float(validated.commission_rate)
    delivery_fee_collected_toman = float(validated.delivery_fee_collected_toman)
    delivery_cost_toman = float(validated.delivery_cost_toman)
    payment_cost_toman = validated.payment_cost_toman
    support_cost_toman = float(validated.support_cost_toman)
    maintenance_cost_toman = float(validated.maintenance_cost_toman)
    capital_cost_toman = float(validated.capital_cost_toman)
    expected_risk_cost_toman = float(validated.expected_risk_cost_toman)
    refundable_deposit_toman = float(validated.refundable_deposit_toman)
    payment_cost_rate = validated.payment_cost_rate
    payment_fee_base_toman = validated.payment_fee_base_toman

    if payment_cost_rate is not None:
        payment_cost_toman = float(payment_cost_rate) * float(payment_fee_base_toman)
    else:
        payment_cost_toman = float(payment_cost_toman)

    policy_model = FinancialPolicy.model_validate(financial_policy or {})
    policy = policy_model.model_dump()

    if ownership_type == "third_party":
        commission = equipment_rental_amount_toman * commission_rate
        supplier_payout = equipment_rental_amount_toman - commission
        platform_rental_revenue = commission
        owned_asset_cost = 0.0
    elif ownership_type == "owned":
        commission = 0.0
        supplier_payout = 0.0
        platform_rental_revenue = equipment_rental_amount_toman
        owned_asset_cost = maintenance_cost_toman + capital_cost_toman
    else:
        raise ValueError("ownership_type must be 'third_party' or 'owned'")

    if policy["delivery_fee_treatment"] == "gross_principal":
        delivery_fee_revenue = delivery_fee_collected_toman
        delivery_cost_expense = delivery_cost_toman
        pass_through_variance = 0.0
    elif policy["delivery_fee_treatment"] == "net_pass_through":
        # Pass-through amounts are excluded from platform revenue and costs.
        # Any mismatch is reported separately and excluded from contribution
        # until a commercial settlement policy is specified.
        delivery_fee_revenue = 0.0
        delivery_cost_expense = 0.0
        pass_through_variance = delivery_fee_collected_toman - delivery_cost_toman
    else:  # FinancialPolicy currently rejects unsupported treatments.
        raise ValueError("Unsupported delivery_fee_treatment")

    platform_revenue = platform_rental_revenue + delivery_fee_revenue
    operating_cost = (delivery_cost_expense + payment_cost_toman + support_cost_toman
                      + owned_asset_cost + expected_risk_cost_toman)
    contribution = platform_revenue - operating_cost

    result = {
        "ownership_type": ownership_type,
        "gmv_equipment_rental_toman": equipment_rental_amount_toman,
        "commission_base_toman": equipment_rental_amount_toman if ownership_type == "third_party" else 0.0,
        "commission_rate": commission_rate if ownership_type == "third_party" else 0.0,
        "commission_revenue_toman": commission,
        "platform_rental_revenue_toman": platform_rental_revenue,
        "delivery_fee_collected_toman": delivery_fee_collected_toman,
        "delivery_fee_revenue_toman": delivery_fee_revenue,
        "delivery_fee_cost_expense_toman": delivery_cost_expense,
        "delivery_fee_net_pass_through_variance_toman": pass_through_variance,
        "platform_revenue_toman": platform_revenue,
        "supplier_payout_toman": supplier_payout,
        "delivery_cost_toman": delivery_cost_toman,
        "payment_cost_toman": payment_cost_toman,
        "payment_cost_rate": payment_cost_rate,
        "payment_fee_base_toman": payment_fee_base_toman,
        "support_cost_toman": support_cost_toman,
        "owned_asset_cost_toman": owned_asset_cost,
        "expected_risk_cost_toman": expected_risk_cost_toman,
        "platform_contribution_toman": contribution,
        "refundable_deposit_excluded_toman": refundable_deposit_toman,
        **policy,
        "economic_comparison_valid": False,
        "economic_comparison_status": "illustrative_arithmetic_not_economic_comparison",
        "lifecycle_inputs_present": dict(OWNED_LIFECYCLE_INPUTS_TBD),
        "lifecycle_inputs_applicability": (
            "required_for_owned_asset_npv_but_missing" if ownership_type == "owned"
            else "not_applicable_to_platform_owned_asset_cost_model_for_this_3p_transaction"
        ),
        "run_metadata": build_run_metadata(
            "order_level_management_contribution",
            "deterministic_management_accounting_contribution_not_external_revenue_recognition",
            ["commission applies to equipment rental amount only", "refundable deposits are excluded", f"delivery fee treatment is {policy['delivery_fee_treatment']}"],
            ["no tax/refund/chargeback adjustments in 0.1-G", "owned lifecycle cost inputs are incomplete", "not an IFRS/GAAP principal-agent conclusion"],
            input_payload={
                "ownership_type": ownership_type,
                "equipment_rental_amount_toman": equipment_rental_amount_toman,
                "commission_rate": commission_rate,
                "delivery_fee_collected_toman": delivery_fee_collected_toman,
                "delivery_cost_toman": delivery_cost_toman,
                "payment_cost_toman": payment_cost_toman,
                "payment_cost_rate": payment_cost_rate,
                "payment_fee_base_toman": payment_fee_base_toman,
                "support_cost_toman": support_cost_toman,
                "maintenance_cost_toman": maintenance_cost_toman,
                "capital_cost_toman": capital_cost_toman,
                "expected_risk_cost_toman": expected_risk_cost_toman,
                "refundable_deposit_toman": refundable_deposit_toman,
                "financial_policy": policy,
            },
            config_payload=policy,
        ),
    }
    return result
