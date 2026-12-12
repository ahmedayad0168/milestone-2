"""unit tests for the deterministic rules in core/rules.py"""

import pytest

from core.rules import (
    DEFAULT_DISCOUNT_RATE,
    DOA_CFO_THRESHOLD,
    DOA_CONTROLLER_THRESHOLD,
    compute_financial_metrics,
    evaluate_signoff_requirement,
    get_doa_tier,
)


def test_tier1_at_and_below_controller_threshold():
    assert get_doa_tier(0) == "tier 1 - department manager"
    assert get_doa_tier(DOA_CONTROLLER_THRESHOLD) == "tier 1 - department manager"


def test_tier2_above_controller_threshold_up_to_cfo():
    assert get_doa_tier(DOA_CONTROLLER_THRESHOLD + 0.01) == "tier 2 - chief financial officer"
    assert get_doa_tier(DOA_CFO_THRESHOLD) == "tier 2 - chief financial officer"


def test_tier3_above_cfo_threshold():
    assert get_doa_tier(DOA_CFO_THRESHOLD + 0.01).startswith("tier 3")
    assert "investment committee" in get_doa_tier(250_000)


def test_total_benefit_net_benefit_and_roi():
    metrics = compute_financial_metrics(amount=10_000, expected_annual_benefit=6_000, project_years=2)
    assert metrics["total_cost"] == 10_000
    assert metrics["total_benefit"] == 12_000
    assert metrics["net_benefit"] == 2_000
    assert metrics["roi"] == pytest.approx(20.0)


def test_roi_guards_against_zero_cost():
    metrics = compute_financial_metrics(amount=0, expected_annual_benefit=500, project_years=1)
    assert metrics["roi"] == 0.0


def test_payback_months():
    metrics = compute_financial_metrics(amount=12_000, expected_annual_benefit=6_000, project_years=3)
    assert metrics["payback_months"] == pytest.approx(24.0)


def test_payback_is_none_without_benefit():
    metrics = compute_financial_metrics(amount=5_000, expected_annual_benefit=0, project_years=2)
    assert metrics["payback_months"] is None


def test_npv_discounts_each_year():
    metrics = compute_financial_metrics(amount=1_000, expected_annual_benefit=1_100, project_years=1)
    assert metrics["npv"] == pytest.approx(-1_000 + 1_100 / (1 + DEFAULT_DISCOUNT_RATE))


def test_npv_sums_the_whole_horizon():
    metrics = compute_financial_metrics(
        amount=1_000, expected_annual_benefit=500, project_years=3, discount_rate=0.10
    )
    expected = -1_000 + sum(500 / (1.10**year) for year in (1, 2, 3))
    assert metrics["npv"] == pytest.approx(expected)


def test_npv_grows_with_horizon():
    one_year = compute_financial_metrics(1_000, 900, project_years=1)["npv"]
    five_years = compute_financial_metrics(1_000, 900, project_years=5)["npv"]
    assert five_years > one_year


def test_default_horizon_is_one_year():
    metrics = compute_financial_metrics(amount=1_000, expected_annual_benefit=600)
    assert metrics["total_benefit"] == 600


def test_signoff_not_required_within_policy():
    needs_signoff, reason = evaluate_signoff_requirement(
        amount=10_000, decision="APPROVE", risk_level="LOW"
    )
    assert needs_signoff is False
    assert "standard manager approval" in reason


def test_signoff_required_above_cfo_threshold():
    needs_signoff, reason = evaluate_signoff_requirement(
        amount=DOA_CFO_THRESHOLD + 1, decision="APPROVE", risk_level="LOW"
    )
    assert needs_signoff is True
    assert "amount exceeds CFO threshold" in reason


def test_signoff_required_for_high_risk():
    needs_signoff, reason = evaluate_signoff_requirement(
        amount=1_000, decision="APPROVE WITH CONDITIONS", risk_level="HIGH"
    )
    assert needs_signoff is True
    assert "risk level assessed as high" in reason


@pytest.mark.parametrize("decision", ["REJECT", "ESCALATE", "reject", "escalate"])
def test_signoff_required_for_reject_and_escalate(decision):
    needs_signoff, reason = evaluate_signoff_requirement(
        amount=1_000, decision=decision, risk_level="LOW"
    )
    assert needs_signoff is True
    assert f"decision is {decision}" in reason


def test_signoff_combines_every_reason():
    needs_signoff, reason = evaluate_signoff_requirement(
        amount=200_000, decision="ESCALATE", risk_level="HIGH"
    )
    assert needs_signoff is True
    assert reason.count(";") == 2
    assert reason.endswith(".")
