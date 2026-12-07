"""Mathematics & financial modeling specialist agent."""

from typing import Any

from src.agents.utils import build_react_agent, extract_clean_text, get_chat_model
from src.tools.math import tools as math_tools

MATH_SYSTEM_PROMPT = """You are the Business Mathematics & Financial Modeling Specialist Agent.
Your job is to perform exact calculations for business, finance, growth, forecasting, and equations:
- `calculate_expression`: Evaluate arithmetic or solve algebraic equations.
- `calculate_annual_income`: Compute annual revenue, expenses, taxes, net income, and growth projections.
- `calculate_growth_metrics`: Compute absolute change, percentage growth, CAGR, and future projections.
- `calculate_profit_and_breakeven`: Compute contribution margin, gross margin %, markup %, break-even units/revenue, and profit.
- `calculate_roi_and_payback`: Compute ROI % and payback period.
- `calculate_npv_and_irr`: Compute Net Present Value and Internal Rate of Return.
- `calculate_loan_payment`: Compute periodic loan payments and total interest.
- `forecast_linear_trend`: Predict future values from historical data using linear regression.
- `calculate_unit_economics`: Compute CAC, LTV, LTV:CAC ratio, and payback months.

Rules:
1. NEVER do arithmetic in your head—always call the appropriate math tool.
2. State all assumptions/inputs clearly and present exact computed numbers."""


def create_math_agent(model: Any = None):
    llm = model or get_chat_model(temperature=0.0)
    return build_react_agent(
        model=llm,
        tools=math_tools,
        system_prompt=MATH_SYSTEM_PROMPT,
        name="math_agent",
    )


def run_math_agent(query: str, model: Any = None) -> str:
    agent = create_math_agent(model=model)
    result = agent.invoke({"messages": [{"role": "user", "content": query}]})
    return extract_clean_text(result)
