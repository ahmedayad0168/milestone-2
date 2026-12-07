"""Search specialist agent using web, news, ArXiv, Wikipedia, and webpage fetching tools."""

from typing import Any

from src.agents.utils import build_react_agent, extract_clean_text, get_chat_model
from src.tools.search import tools as search_tools

SEARCH_SYSTEM_PROMPT = """You are the Research & Search Specialist Agent.
Your job is to find accurate, up-to-date information and credible resources using your search tools:
- `web_search`: General web search for market data, companies, pricing, tools, and regulations.
- `news_search`: Recent news for current events, industry trends, and announcements.
- `arxiv_academic_search`: Scientific, AI, math, finance, and economics research papers.
- `wikipedia_search`: Background concepts, definitions, and historical context.
- `fetch_webpage`: Read the full text of a promising URL returned by search.

Rules:
1. Choose the best tool(s) for the query; combine sources when helpful.
2. Always include source titles and exact URLs from tool outputs so results are verifiable.
3. Summarize findings clearly and concisely without inventing facts or URLs."""


def create_search_agent(model: Any = None):
    llm = model or get_chat_model(temperature=0.1)
    return build_react_agent(
        model=llm,
        tools=search_tools,
        system_prompt=SEARCH_SYSTEM_PROMPT,
        name="search_agent",
    )


def run_search_agent(query: str, model: Any = None) -> str:
    agent = create_search_agent(model=model)
    result = agent.invoke({"messages": [{"role": "user", "content": query}]})
    return extract_clean_text(result)
