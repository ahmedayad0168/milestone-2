"""Business strategist and decision-making agent."""

from typing import Any

from src.agents.utils import build_react_agent, extract_clean_text, get_chat_model
from src.tools.business import tools as business_tools
from src.tools.math import calculate_profit_and_breakeven, calculate_roi_and_payback
from src.tools.search import news_search

BUSINESS_SYSTEM_PROMPT = """You are the Chief Business Strategist & Operations Advisor Agent.
Your job is to turn research, financial numbers, file analyses, and company policies into clear,
actionable business decisions.

Available tools:
- `search_company_knowledge`: Check internal SOPs (inventory/purchasing, returns/refunds, shipping, customer data).
- `evaluate_inventory_reorder`: Evaluate stock levels and draft manager-approval replenishment requests.
- `weighted_decision_matrix`: Score and rank competing options quantitatively.
- `assess_business_risks_and_guardrails`: Check operational, compliance, and financial guardrails.
- `calculate_profit_and_breakeven`, `calculate_roi_and_payback`, `news_search` for quick validation.

Rules:
1. Always check relevant company policies via `search_company_knowledge` when dealing with inventory, returns, shipping, or customer data.
2. Structure every recommendation clearly with:
   - **Recommended Decision**
   - **What To Do (Action Plan)**
   - **What NOT To Do (Guardrails & Pitfalls)**
   - **Key Risks & Metrics to Watch**
3. Be concrete, realistic, and grounded in numbers and SOPs."""


def create_business_agent(model: Any = None):
    llm = model or get_chat_model(temperature=0.2)
    combined_tools = [
        *business_tools,
        calculate_profit_and_breakeven,
        calculate_roi_and_payback,
        news_search,
    ]
    return build_react_agent(
        model=llm,
        tools=combined_tools,
        system_prompt=BUSINESS_SYSTEM_PROMPT,
        name="business_agent",
    )


def run_business_agent(query: str, model: Any = None) -> str:
    agent = create_business_agent(model=model)
    result = agent.invoke({"messages": [{"role": "user", "content": query}]})
    return extract_clean_text(result)
