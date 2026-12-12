"""unit tests for the pydantic contracts in core/models.py"""

import pytest
from pydantic import ValidationError

from core.models import AgentStepTrace, DecisionMemo, FinancialMetrics, ProposalInput
from core.rules import get_doa_tier


def _proposal(**overrides) -> ProposalInput:
    payload = {
        "title": "Warehouse robotics pilot",
        "department": "Operations",
        "vendor": "Locus Robotics",
        "amount": 72_000.0,
        "expected_annual_benefit": 41_000.0,
        "description": "twelve month pilot",
    }
    payload.update(overrides)
    return ProposalInput(**payload)


def test_proposal_input_defaults_to_a_one_year_horizon():
    assert _proposal().project_years == 1


def test_proposal_input_accepts_a_multi_year_horizon():
    assert _proposal(project_years=5).project_years == 5


def test_proposal_input_rejects_a_zero_year_horizon():
    with pytest.raises(ValidationError):
        _proposal(project_years=0)


def test_decision_memo_accepts_the_committee_vocabulary():
    memo = DecisionMemo(
        decision="APPROVE WITH CONDITIONS",
        risk_level="HIGH",
        doa_tier="tier 2 - chief financial officer",
        needs_human_review=True,
        signoff_reason="risk level assessed as high.",
        executive_summary="committee summary",
    )
    assert memo.decision == "APPROVE WITH CONDITIONS"
    assert memo.compliance_findings == []
    assert memo.recommended_actions == []


def test_decision_memo_rejects_the_old_lowercase_vocabulary():
    with pytest.raises(ValidationError):
        DecisionMemo(
            decision="approve",
            risk_level="low",
            doa_tier="1",
            needs_human_review=False,
            signoff_reason="x",
            executive_summary="y",
        )


def test_decision_memo_accepts_the_free_text_tier_from_the_rules():
    memo = DecisionMemo(
        decision="APPROVE",
        risk_level="LOW",
        doa_tier=get_doa_tier(72_000),
        needs_human_review=False,
        signoff_reason="x",
        executive_summary="y",
    )
    assert memo.doa_tier == "tier 2 - chief financial officer"


def test_agent_step_trace_accepts_every_step_type_extract_trace_produces():
    for step_type in ("tool_call", "human", "ai", "tool", "system"):
        step = AgentStepTrace(speaker="x", step_type=step_type, content="y")
        assert step.step_type == step_type


def test_financial_metrics_allows_a_null_payback():
    metrics = FinancialMetrics(
        total_cost=5_000,
        total_benefit=0,
        net_benefit=-5_000,
        roi=-100.0,
        payback_months=None,
        npv=-5_000,
    )
    assert metrics.payback_months is None
