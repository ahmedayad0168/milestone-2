"""unit tests for the pure-python parts of agents/supervisor.py"""

from fake_llm import FakeCouncilLLM
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agents.supervisor import (
    SUPERVISOR_PROMPT,
    MemoDraft,
    extract_trace,
    format_proposal_prompt,
    synthesize_memo,
)
from agents.workers import create_workers
from core.models import AgentStepTrace, ProposalInput


class ScriptedLLM:
    """returns a scripted MemoDraft from with_structured_output"""

    def __init__(self, draft=None, error: Exception | None = None):
        self.draft = draft
        self.error = error
        self.prompts: list[str] = []

    def with_structured_output(self, schema):
        outer = self

        class _Runner:
            def invoke(self, messages):
                outer.prompts.append(messages[-1].content)
                if outer.error is not None:
                    raise outer.error
                return outer.draft

        return _Runner()


def _proposal(**overrides) -> ProposalInput:
    payload = {
        "title": "Warehouse robotics pilot",
        "department": "Operations",
        "vendor": "Locus Robotics",
        "amount": 72_000.0,
        "expected_annual_benefit": 41_000.0,
        "project_years": 3,
        "description": "twelve month pilot",
    }
    payload.update(overrides)
    return ProposalInput(**payload)


def test_format_proposal_prompt_includes_every_field():
    prompt = format_proposal_prompt(_proposal())
    assert "Warehouse robotics pilot" in prompt
    assert "Operations" in prompt
    assert "Locus Robotics" in prompt
    assert "$72,000.00" in prompt
    assert "$41,000.00" in prompt
    assert "3 years" in prompt
    assert "twelve month pilot" in prompt


def test_supervisor_prompt_names_the_real_handoff_tools():
    for worker in create_workers(FakeCouncilLLM()):
        handoff_tool = "transfer_to_" + worker.name.strip().lower().replace(" ", "_")
        assert handoff_tool in SUPERVISOR_PROMPT


def test_supervisor_prompt_has_no_stale_agent_aliases():
    assert "quant_analyst" not in SUPERVISOR_PROMPT


def test_synthesize_memo_maps_the_structured_draft():
    draft = MemoDraft(
        decision="APPROVE WITH CONDITIONS",
        risk_level="HIGH",
        executive_summary="committee summary",
        compliance_findings=["tier 2"],
        financial_findings=["npv positive"],
        market_findings=["references ok"],
        recommended_actions=["sign dpa"],
    )
    memo = synthesize_memo(
        ScriptedLLM(draft), _proposal(), [HumanMessage(content="x"), AIMessage(content="final")]
    )
    assert memo.decision == "APPROVE WITH CONDITIONS"
    assert memo.risk_level == "HIGH"
    assert memo.doa_tier == "tier 2 - chief financial officer"
    assert memo.executive_summary == "committee summary"
    assert memo.compliance_findings == ["tier 2"]
    assert memo.financial_findings == ["npv positive"]
    assert memo.market_findings == ["references ok"]
    assert memo.recommended_actions == ["sign dpa"]
    assert memo.needs_human_review is True
    assert "risk level assessed as high" in memo.signoff_reason


def test_synthesize_memo_normalises_lowercase_model_output():
    draft = MemoDraft(decision="approve", risk_level="low", executive_summary="summary")
    memo = synthesize_memo(ScriptedLLM(draft), _proposal(), [AIMessage(content="final")])
    assert memo.decision == "APPROVE"
    assert memo.risk_level == "LOW"
    assert memo.needs_human_review is False


def test_synthesize_memo_escalates_an_unknown_decision():
    draft = MemoDraft(decision="maybe later", risk_level="very high", executive_summary="summary")
    memo = synthesize_memo(ScriptedLLM(draft), _proposal(), [AIMessage(content="final")])
    assert memo.decision == "ESCALATE"
    assert memo.risk_level == "MEDIUM"
    assert "decision is ESCALATE" in memo.signoff_reason


def test_synthesize_memo_falls_back_when_structured_output_fails():
    memo = synthesize_memo(
        ScriptedLLM(error=RuntimeError("no structured output")),
        _proposal(),
        [AIMessage(content="raw committee output")],
    )
    assert memo.decision == "APPROVE WITH CONDITIONS"
    assert memo.risk_level == "MEDIUM"
    assert memo.executive_summary == "raw committee output"
    assert memo.compliance_findings == []
    assert memo.recommended_actions == ["Review detailed agent trace before final sign-off."]


def test_synthesize_memo_applies_cfo_threshold():
    draft = MemoDraft(decision="APPROVE", risk_level="LOW", executive_summary="summary")
    memo = synthesize_memo(
        ScriptedLLM(draft), _proposal(amount=240_000.0), [AIMessage(content="final")]
    )
    assert memo.doa_tier.startswith("tier 3")
    assert memo.needs_human_review is True
    assert "amount exceeds CFO threshold" in memo.signoff_reason


def test_synthesize_memo_handles_empty_history():
    draft = MemoDraft(decision="REJECT", risk_level="LOW", executive_summary="summary")
    memo = synthesize_memo(ScriptedLLM(draft), _proposal(), [])
    assert memo.decision == "REJECT"


def test_synthesize_memo_sends_the_committee_output_to_the_model():
    llm = ScriptedLLM(MemoDraft(decision="APPROVE", risk_level="LOW", executive_summary="s"))
    synthesize_memo(llm, _proposal(), [AIMessage(content="the committee output")])
    assert "the committee output" in llm.prompts[0]
    assert "Warehouse robotics pilot" in llm.prompts[0]


def test_extract_trace_records_tool_calls_and_messages():
    messages = [
        HumanMessage(content="Review this proposal"),
        AIMessage(
            content="",
            tool_calls=[
                {"name": "transfer_to_compliance_auditor", "args": {"task": "check"}, "id": "call_1"}
            ],
        ),
        ToolMessage(
            content="handoff complete",
            tool_call_id="call_1",
            name="transfer_to_compliance_auditor",
        ),
        AIMessage(content="Committee summary", name="council_chair"),
        AIMessage(content="   "),
    ]
    trace = extract_trace(messages)

    assert all(isinstance(step, AgentStepTrace) for step in trace)
    assert trace[0].speaker == "human" and trace[0].step_type == "human"
    assert trace[1].step_type == "tool_call"
    assert "transfer_to_compliance_auditor" in trace[1].content
    assert trace[2].speaker == "transfer_to_compliance_auditor"
    assert trace[2].step_type == "tool"
    assert trace[3].speaker == "council_chair" and trace[3].content == "Committee summary"
    assert len(trace) == 4  # the blank message is skipped


def test_extract_trace_handles_block_content():
    messages = [AIMessage(content=[{"type": "text", "text": "block summary"}])]
    trace = extract_trace(messages)
    assert "block summary" in trace[0].content
