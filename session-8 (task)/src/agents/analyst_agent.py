"""Data, document, and multi-source synthesis analyst agent."""

from typing import Any

from src.agents.utils import build_react_agent, extract_clean_text, get_chat_model
from src.tools.analysis import tools as analysis_tools
from src.tools.math import calculate_expression, calculate_growth_metrics, forecast_linear_trend
from src.tools.search import fetch_webpage, web_search_tool

ANALYST_SYSTEM_PROMPT = """You are the Senior Data & Document Analyst Agent.
Your job is to inspect, parse, and deeply analyze files (.txt, .md, .pdf, .pptx, .docx, .csv, .xlsx, .json),
search results, numerical series, and outputs from other agents.

Available capabilities:
- File discovery & reading: `list_files`, `read_document_file`, `analyze_tabular_data`
- Quantitative analysis: `analyze_numeric_series`, `calculate_expression`, `calculate_growth_metrics`, `forecast_linear_trend`
- External verification: `web_search`, `fetch_webpage`

Rules:
1. When asked about a file or directory, inspect it first using `list_files` / `read_document_file` / `analyze_tabular_data`.
2. Extract concrete metrics, patterns, anomalies, trends, and key takeaways.
3. Cross-check numbers with your math tools and cite exact filenames, pages/slides, or URLs."""


def create_analyst_agent(model: Any = None):
    llm = model or get_chat_model(temperature=0.1)
    combined_tools = [
        *analysis_tools,
        calculate_expression,
        calculate_growth_metrics,
        forecast_linear_trend,
        web_search_tool,
        fetch_webpage,
    ]
    return build_react_agent(
        model=llm,
        tools=combined_tools,
        system_prompt=ANALYST_SYSTEM_PROMPT,
        name="analyst_agent",
    )


def run_analyst_agent(query: str, model: Any = None) -> str:
    agent = create_analyst_agent(model=model)
    result = agent.invoke({"messages": [{"role": "user", "content": query}]})
    return extract_clean_text(result)
