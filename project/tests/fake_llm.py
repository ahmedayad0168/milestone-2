"""Deterministic fake chat model so the full graph can run with no network call."""

from typing import Any, List, Optional

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field

WORKER_NAMES = ["Compliance Auditor", "Quantitative Analyst", "Market Researcher"]

COMMITTEE_SUMMARY = (
    "Recommended decision: APPROVE WITH CONDITIONS. Risk level: MEDIUM. "
    "Compliance: tier 2 delegation of authority, vendor risk assessment required. "
    "Financial: NPV positive and payback under 24 months. "
    "Market: references checked, no public compliance certification found. "
    "Next actions: obtain the SOC 2 report and sign a data processing agreement before signature."
)


class _StructuredRunner:
    """mimics the object returned by BaseChatModel.with_structured_output"""

    def __init__(self, draft: Any):
        self.draft = draft
        self.prompts: list[str] = []

    def invoke(self, messages, config=None, **kwargs):
        self.prompts.append(messages[-1].content)
        return self.draft


def _handoff_tool_name(agent_name: str, handoff_tools: list[str]) -> Optional[str]:
    wanted = agent_name.lower().replace(" ", "_")
    for tool_name in handoff_tools:
        if wanted in tool_name:
            return tool_name
    return None


class FakeCouncilLLM(BaseChatModel):
    """scripted stand-in for ChatGroq: hands off to each specialist once, then summarises"""

    bound_tool_names: List[str] = Field(default_factory=list)
    draft: Optional[Any] = None

    @property
    def _llm_type(self) -> str:
        return "fake-council-llm"

    def bind_tools(self, tools, **kwargs):
        names = [
            getattr(tool, "name", None) or getattr(tool, "__name__", str(tool)) for tool in tools
        ]
        return self.model_copy(update={"bound_tool_names": names})

    def with_structured_output(self, schema, **kwargs):
        draft = self.draft or schema(
            decision="APPROVE WITH CONDITIONS",
            risk_level="MEDIUM",
            executive_summary=COMMITTEE_SUMMARY,
            compliance_findings=["tier 2 delegation of authority - cfo approval required"],
            financial_findings=["npv positive, payback 21.1 months"],
            market_findings=["vendor references checked, no soc 2 report"],
            recommended_actions=["obtain soc 2 report", "sign data processing agreement"],
        )
        return _StructuredRunner(draft)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        handoff_tools = [name for name in self.bound_tool_names if name.startswith("transfer_to_")]
        if handoff_tools:
            message = self._supervisor_turn(messages, handoff_tools)
        else:
            message = AIMessage(content=COMMITTEE_SUMMARY)
        return ChatResult(generations=[ChatGeneration(message=message)])

    def _supervisor_turn(self, messages, handoff_tools: list[str]) -> AIMessage:
        visited = {
            message.name
            for message in messages
            if isinstance(message, ToolMessage) and message.name
        }
        for index, agent_name in enumerate(WORKER_NAMES):
            tool_name = _handoff_tool_name(agent_name, handoff_tools)
            if tool_name is None or tool_name in visited:
                continue
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": tool_name,
                        "args": {"task_description": f"Review the proposal as {agent_name}."},
                        "id": f"call_{index}",
                    }
                ],
            )
        return AIMessage(content=COMMITTEE_SUMMARY)
