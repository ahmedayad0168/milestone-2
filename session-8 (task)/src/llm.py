"""Supervisor agent orchestrating Search, Math, Analyst, and Business specialist agents."""

from typing import Any, List, Tuple

from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

from src.agents.analyst_agent import create_analyst_agent
from src.agents.business_agent import create_business_agent
from src.agents.math_agent import create_math_agent
from src.agents.search_agent import create_search_agent
from src.agents.utils import build_react_agent, extract_clean_text, get_chat_model

SUPERVISOR_SYSTEM_PROMPT = """You are the Executive Business AI Supervisor managing four specialist agents:
1. `ask_search_agent`: Web search, news, ArXiv research papers, Wikipedia, and reading webpages.
2. `ask_math_agent`: Business & financial math (annual income, growth %, CAGR, break-even, ROI, NPV/IRR, loans, unit economics, trend forecasting, equations).
3. `ask_analyst_agent`: Reading & analyzing files (.txt, .md, .pdf, .pptx, .docx, .csv, .xlsx, .json), datasets, numeric series, and synthesizing multi-source findings.
4. `ask_business_agent`: Strategic business decisions, company SOP/policy compliance (knowledge/), inventory reorder evaluation, weighted decision matrices, and clear What-To-Do / What-NOT-To-Do guidance.

Orchestration Rules:
- Route tasks to the right specialist(s). For complex requests, chain specialists in order (e.g., Search or Analyst first to gather facts/numbers -> Math to compute financials -> Business to recommend decisions and Do/Don'ts).
- Pass all relevant context, file paths, and prior agent outputs into each subagent call because subagents do not share memory with each other.
- Synthesize the final answer clearly for the user, preserving exact numbers, file references, and source URLs."""


def create_supervisor_agent(model: Any = None):
    """Build the supervisor agent with all 4 specialist subagents wrapped as tools."""
    llm = model or get_chat_model(temperature=0.2)

    search_subagent = create_search_agent(model=llm)
    math_subagent = create_math_agent(model=llm)
    analyst_subagent = create_analyst_agent(model=llm)
    business_subagent = create_business_agent(model=llm)

    @tool
    def ask_search_agent(request: str) -> str:
        """Delegate web, news, Wikipedia, ArXiv research, or webpage reading tasks to the Search Agent."""
        res = search_subagent.invoke({"messages": [{"role": "user", "content": request}]})
        return extract_clean_text(res)

    @tool
    def ask_math_agent(request: str) -> str:
        """Delegate business equations, income, growth %, ROI, break-even, NPV/IRR, and forecasting to the Math Agent."""
        res = math_subagent.invoke({"messages": [{"role": "user", "content": request}]})
        return extract_clean_text(res)

    @tool
    def ask_analyst_agent(request: str) -> str:
        """Delegate file reading (.txt, .md, .pdf, .pptx, .docx, .csv, .xlsx, .json), data analysis, and synthesis to the Analyst Agent."""
        res = analyst_subagent.invoke({"messages": [{"role": "user", "content": request}]})
        return extract_clean_text(res)

    @tool
    def ask_business_agent(request: str) -> str:
        """Delegate business strategy, SOP compliance, inventory decisions, and Do/Don't recommendations to the Business Agent."""
        res = business_subagent.invoke({"messages": [{"role": "user", "content": request}]})
        return extract_clean_text(res)

    checkpointer = InMemorySaver()
    supervisor = build_react_agent(
        model=llm,
        tools=[ask_search_agent, ask_math_agent, ask_analyst_agent, ask_business_agent],
        system_prompt=SUPERVISOR_SYSTEM_PROMPT,
        name="supervisor_agent",
        checkpointer=checkpointer,
    )
    return supervisor


def run_supervisor(
    query: str,
    thread_id: str = "default",
    supervisor: Any = None,
) -> Tuple[str, List[str]]:
    """Run a user query through the supervisor and return (clean_answer, agents_used)."""
    agent = supervisor or create_supervisor_agent()
    config = {"configurable": {"thread_id": thread_id}}
    result = agent.invoke({"messages": [{"role": "user", "content": query}]}, config=config)

    agents_used: List[str] = []
    for msg in result.get("messages", []):
        tool_calls = getattr(msg, "tool_calls", None) or []
        for tc in tool_calls:
            name = tc.get("name") if isinstance(tc, dict) else getattr(tc, "name", None)
            if name and name not in agents_used:
                agents_used.append(name)

    return extract_clean_text(result), agents_used
