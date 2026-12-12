"""end to end graph test using a deterministic fake model (no network, no api key)"""

from fake_llm import COMMITTEE_SUMMARY, FakeCouncilLLM

from agents.supervisor import build_council_graph, run_council
from core.models import CouncilResult, ProposalInput


def _proposal(amount: float = 72_000.0) -> ProposalInput:
    return ProposalInput(
        title="Warehouse robotics pilot",
        department="Operations",
        vendor="Locus Robotics",
        amount=amount,
        expected_annual_benefit=41_000.0,
        project_years=3,
        description="twelve month pilot of six picking robots",
    )


def test_graph_compiles_with_a_fake_model():
    graph = build_council_graph(FakeCouncilLLM())
    assert graph is not None
    assert hasattr(graph, "invoke")
    assert "council_chair" in graph.get_graph().nodes


def test_graph_has_one_node_per_specialist():
    nodes = build_council_graph(FakeCouncilLLM()).get_graph().nodes
    for name in ("Compliance Auditor", "Quantitative Analyst", "Market Researcher"):
        assert name in nodes


def test_run_council_returns_a_complete_result():
    result = run_council(_proposal(), llm=FakeCouncilLLM())

    assert isinstance(result, CouncilResult)
    assert result.run_id and result.run_id.startswith("fincouncil-")
    assert result.proposal.title == "Warehouse robotics pilot"
    assert result.memo.decision == "APPROVE WITH CONDITIONS"
    assert result.memo.doa_tier == "tier 2 - chief financial officer"
    assert result.memo.executive_summary == COMMITTEE_SUMMARY
    assert result.trace, "the trace must record the committee steps"


def test_run_council_trace_shows_each_specialist_handoff():
    result = run_council(_proposal(), llm=FakeCouncilLLM())
    handoffs = " ".join(step.content for step in result.trace if step.step_type == "tool_call")
    assert "transfer_to_compliance_auditor" in handoffs
    assert "transfer_to_quantitative_analyst" in handoffs
    assert "transfer_to_market_researcher" in handoffs


def test_run_council_requires_human_review_above_the_cfo_threshold():
    result = run_council(_proposal(amount=240_000.0), llm=FakeCouncilLLM())
    assert result.memo.doa_tier.startswith("tier 3")
    assert result.memo.needs_human_review is True
    assert "amount exceeds CFO threshold" in result.memo.signoff_reason


def test_run_council_falls_back_to_a_memo_without_structured_output():
    class NoStructuredOutput(FakeCouncilLLM):
        def with_structured_output(self, schema, **kwargs):
            raise RuntimeError("structured output not supported")

    result = run_council(_proposal(), llm=NoStructuredOutput())
    assert result.memo.decision == "APPROVE WITH CONDITIONS"
    assert result.memo.executive_summary == COMMITTEE_SUMMARY


def test_run_council_result_serialises_to_json():
    result = run_council(_proposal(), llm=FakeCouncilLLM())
    payload = result.model_dump_json()
    assert '"run_id"' in payload
    assert '"needs_human_review"' in payload
