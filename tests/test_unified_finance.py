from __future__ import annotations

from datetime import date, timedelta
import pytest

from mepo.economics.unified_finance import (
    FinancialCashflowEvent,
    FinancialScenarioProbability,
    UnifiedFinancialPlanningInput,
    build_unified_financial_plan,
)


def _event(event_id, scenario_id, event_date, from_party, to_party, amount, source):
    return FinancialCashflowEvent(
        event_id=event_id, scenario_id=scenario_id, event_date=event_date,
        from_party=from_party, to_party=to_party, amount_toman=amount,
        category="other", source_model="test-fixture", source_reference=source,
    )


def test_unified_finance_calculates_stakeholder_npv_lower_tail_and_working_capital():
    day0 = date(2026, 1, 1)
    events = [
        _event("good-customer", "good", day0, "customer", "platform", 1000, "g1"),
        _event("good-owner", "good", day0, "platform", "independent_owner", 800, "g2"),
        _event("good-logistics", "good", day0 + timedelta(days=1), "platform", "external_provider", 50, "g3"),
        _event("bad-customer", "bad", day0, "customer", "platform", 1000, "b1"),
        _event("bad-owner", "bad", day0, "platform", "independent_owner", 900, "b2"),
        _event("bad-logistics", "bad", day0 + timedelta(days=1), "platform", "external_provider", 200, "b3"),
        FinancialCashflowEvent(
            event_id="allocation", scenario_id="good", event_date=day0,
            from_party="platform", to_party="independent_owner", amount_toman=200,
            category="platform_commission_retention", event_basis="settlement_allocation",
            source_model="test-fixture", source_reference="allocation-1",
        ),
    ]
    plan = UnifiedFinancialPlanningInput(
        plan_id="unified-finance-test", valuation_date=day0,
        annual_discount_rate=0.0, cvar_confidence_level=0.9,
        scenarios=[
            FinancialScenarioProbability(scenario_id="good", probability=0.8),
            FinancialScenarioProbability(scenario_id="bad", probability=0.2),
        ],
        events=events, data_provenance="synthetic", data_provenance_note="Test only",
    )
    report = build_unified_financial_plan(plan)
    assert report.platform_expected_npv_toman == pytest.approx(100)
    assert report.platform_lower_tail_var_toman == pytest.approx(-100)
    assert report.platform_lower_tail_cvar_toman == pytest.approx(-100)
    assert report.platform_expected_working_capital_need_toman == pytest.approx(20)
    assert report.platform_worst_case_working_capital_need_toman == pytest.approx(100)
    assert report.excluded_settlement_allocation_count == 1


def test_financial_plan_rejects_duplicate_cash_source_reference():
    day = date(2026, 1, 1)
    base = dict(
        event_date=day, from_party="customer", to_party="platform",
        amount_toman=100, category="customer_rental_payment",
        source_model="test", source_reference="same-source",
    )
    with pytest.raises(ValueError, match="source_reference values must be unique"):
        UnifiedFinancialPlanningInput(
            plan_id="duplicate-source", valuation_date=day,
            annual_discount_rate=0,
            scenarios=[FinancialScenarioProbability(scenario_id="s", probability=1)],
            events=[
                FinancialCashflowEvent(event_id="a", scenario_id="s", **base),
                FinancialCashflowEvent(event_id="b", scenario_id="s", **base),
            ], data_provenance="synthetic", data_provenance_note="Test only",
        )
