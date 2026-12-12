"""tests for the CLI entry point and the data files it reads (no network, no api key)"""

import json

import pytest

import main as cli
from core.models import AgentStepTrace, CouncilResult, DecisionMemo, ProposalInput
from core.rules import get_doa_tier


def _stub_result(proposal: ProposalInput) -> CouncilResult:
    return CouncilResult(
        proposal=proposal,
        memo=DecisionMemo(
            decision="APPROVE WITH CONDITIONS",
            risk_level="MEDIUM",
            doa_tier=get_doa_tier(proposal.amount),
            needs_human_review=False,
            signoff_reason="within policy bounds: standard manager approval applies",
            executive_summary="stub committee summary",
            compliance_findings=["tier 2 delegation of authority"],
            financial_findings=["npv positive"],
            market_findings=[],
            recommended_actions=["obtain the soc 2 report"],
        ),
        trace=[AgentStepTrace(speaker="council_chair", step_type="ai", content="summary")],
        run_id="fincouncil-test",
    )


def _patch_run_council(monkeypatch, result_factory=_stub_result):
    import agents.supervisor as supervisor

    seen: list[ProposalInput] = []

    def fake_run_council(proposal, llm=None):
        seen.append(proposal)
        return result_factory(proposal)

    monkeypatch.setattr(supervisor, "run_council", fake_run_council)
    return seen


def test_list_prints_every_sample_case(capsys):
    assert cli.main(["--list"]) == 0
    out = capsys.readouterr().out
    assert "case-1-tier1-crm-seat-consolidation" in out
    assert "case-4-escalation-transcription-vendor" in out
    assert "tier 3 - chief executive officer, investment committee" in out


def test_case_index_out_of_range_exits_2(capsys):
    assert cli.main(["--case", "99"]) == 2
    assert "--case must be between 1 and 4" in capsys.readouterr().err


def test_missing_api_key_prints_a_hint_and_exits_2(monkeypatch, capsys):
    import agents.supervisor as supervisor

    def missing_key(proposal, llm=None):
        raise ValueError("GROQ_API_KEY is missing.")

    monkeypatch.setattr(supervisor, "run_council", missing_key)
    assert cli.main(["--case", "1"]) == 2
    err = capsys.readouterr().err
    assert "GROQ_API_KEY is missing" in err
    assert ".env.example" in err


def test_run_prints_the_trace_and_the_memo(monkeypatch, capsys):
    seen = _patch_run_council(monkeypatch)
    assert cli.main(["--case", "2"]) == 0
    out = capsys.readouterr().out
    assert "fincouncil-test" in out
    assert "AGENT TRACE (1 steps)" in out
    assert "DECISION MEMO" in out
    assert "APPROVE WITH CONDITIONS" in out
    assert seen[0].project_years == 3


def test_no_trace_hides_the_trace(monkeypatch, capsys):
    _patch_run_council(monkeypatch)
    assert cli.main(["--case", "2", "--no-trace"]) == 0
    out = capsys.readouterr().out
    assert "AGENT TRACE" not in out
    assert "DECISION MEMO" in out


def test_json_flag_prints_the_raw_result(monkeypatch, capsys):
    _patch_run_council(monkeypatch)
    assert cli.main(["--case", "3", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["run_id"] == "fincouncil-test"
    assert payload["proposal"]["amount"] == 240_000.0
    assert payload["memo"]["doa_tier"].startswith("tier 3")


def test_every_sample_case_is_a_valid_proposal():
    for case in cli.load_cases():
        proposal = ProposalInput(**case["proposal"])
        assert proposal.amount > 0
        assert proposal.project_years >= 1


def test_every_sample_case_declares_the_tier_the_rules_return():
    for case in cli.load_cases():
        assert get_doa_tier(case["proposal"]["amount"]) == case["expected_doa_tier"]


def test_sample_case_ids_are_unique():
    ids = [case["case_id"] for case in cli.load_cases()]
    assert len(ids) == len(set(ids))
