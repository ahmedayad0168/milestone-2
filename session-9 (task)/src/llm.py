"""LangGraph Swarm orchestrator connecting Search, Math, Analyst, and Business agents."""

from typing import Any, Iterator, List, Tuple

from langgraph.checkpoint.memory import InMemorySaver
from langgraph_swarm import create_swarm

from src.agents.analyst_agent import create_analyst_agent
from src.agents.business_agent import create_business_agent
from src.agents.math_agent import create_math_agent
from src.agents.search_agent import create_search_agent
from src.agents.utils import extract_clean_text, get_chat_model


def create_swarm_app(model: Any = None, default_active_agent: str = "business_agent"):
    """Compile the multi-agent Swarm graph with InMemorySaver checkpointer."""
    llm = model or get_chat_model(temperature=0.2)

    search_agent = create_search_agent(model=llm)
    math_agent = create_math_agent(model=llm)
    analyst_agent = create_analyst_agent(model=llm)
    business_agent = create_business_agent(model=llm)

    workflow = create_swarm(
        agents=[business_agent, search_agent, math_agent, analyst_agent],
        default_active_agent=default_active_agent,
    )
    checkpointer = InMemorySaver()
    return workflow.compile(checkpointer=checkpointer)


def run_swarm(
    query: str,
    thread_id: str = "default",
    swarm_app: Any = None,
) -> Tuple[str, List[str], str]:
    """Run a user query through the Swarm and return (clean_answer, agents_visited, active_agent)."""
    app = swarm_app or create_swarm_app()
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 25}
    result = app.invoke({"messages": [{"role": "user", "content": query}]}, config=config)

    agents_visited: List[str] = []
    for msg in result.get("messages", []):
        name = getattr(msg, "name", None)
        if name and name.endswith("_agent") and name not in agents_visited:
            agents_visited.append(name)

    active_agent = result.get("active_agent", "business_agent")
    return extract_clean_text(result), agents_visited, active_agent


def stream_swarm_events(
    query: str,
    thread_id: str = "default",
    swarm_app: Any = None,
) -> Iterator[Tuple[str, str]]:
    """Yield (event_type, content) tuples for streaming UIs like Open WebUI.

    event_type is 'status' (agent handoff/tool call) or 'final' (clean final answer).
    """
    app = swarm_app or create_swarm_app()
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 25}
    seen_agents: List[str] = []
    last_state = None

    for chunk in app.stream(
        {"messages": [{"role": "user", "content": query}]},
        config=config,
        stream_mode="values",
    ):
        last_state = chunk
        active = chunk.get("active_agent")
        if active and active not in seen_agents:
            seen_agents.append(active)
            yield ("status", f"Active agent: `{active}`")

    if last_state:
        yield ("final", extract_clean_text(last_state))
    else:
        yield ("final", "No response generated.")
