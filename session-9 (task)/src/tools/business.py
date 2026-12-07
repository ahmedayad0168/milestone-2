"""Business management, policy/SOP lookup, inventory decision, and MCDA decision tools."""

from pathlib import Path
from typing import Dict, List

from langchain_core.tools import tool

PROJECT_ROOT = Path(__file__).resolve().parents[2]
KNOWLEDGE_DIR = PROJECT_ROOT / "knowledge"


@tool
def search_company_knowledge(query: str = "") -> str:
    """Search and read internal company SOPs and policies in the knowledge/ folder.

    Covers inventory & purchasing SOP, returns & refunds policy, shipping policy,
    and customer data handling rules. Pass an empty string to list all policies.
    """
    if not KNOWLEDGE_DIR.exists():
        return "Knowledge directory not found."

    files = sorted(list(KNOWLEDGE_DIR.glob("*.md")) + list(KNOWLEDGE_DIR.glob("*.txt")))
    if not files:
        return "No knowledge files found in knowledge/."

    q = query.strip().lower()
    if not q:
        catalog = ["Available Company Policies & SOPs:"]
        for f in files:
            first_line = f.read_text(encoding="utf-8", errors="replace").splitlines()[0].lstrip("# ").strip()
            catalog.append(f"- {f.name}: {first_line}")
        return "\n".join(catalog)

    keywords = [w for w in q.split() if len(w) > 2]
    matches = []
    for f in files:
        content = f.read_text(encoding="utf-8", errors="replace")
        lower = content.lower()
        score = sum(1 for kw in keywords if kw in lower) if keywords else 1
        if q in lower:
            score += 3
        if score > 0:
            matches.append((score, f.name, content))

    if not matches:
        # Return all policy names so the agent knows what exists
        names = [f.name for f in files]
        return f"No direct match for '{query}'. Available policy files: {names}"

    matches.sort(key=lambda x: x[0], reverse=True)
    output = []
    for _, name, content in matches[:3]:
        output.append(f"=== {name} ===\n{content.strip()}")
    return "\n\n".join(output)


@tool
def evaluate_inventory_reorder(
    product_id: str,
    product_name: str,
    current_stock: int,
    reorder_level: int,
    daily_sales_rate: float,
    supplier: str = "Primary Supplier",
    lead_time_days: int = 7,
    target_cover_days: int = 30,
) -> str:
    """Evaluate stock against Inventory & Purchasing SOP and draft a manager-approval replenishment request."""
    needs_review = current_stock <= reorder_level
    days_remaining = (current_stock / daily_sales_rate) if daily_sales_rate > 0 else float("inf")
    stockout_risk = days_remaining < lead_time_days

    recommended_qty = max(
        0,
        int(round((daily_sales_rate * (target_cover_days + lead_time_days)) - current_stock)),
    )

    lines = [
        f"Inventory Replenishment Evaluation ({product_id} - {product_name}):",
        f"- Current Stock: {current_stock} | Reorder Level: {reorder_level}",
        f"- Daily Sales Rate: {daily_sales_rate:.2f} units/day | Lead Time Assumption: {lead_time_days} days",
        f"- Estimated Days of Stock Remaining: {days_remaining:.1f} days",
        f"- Reorder Trigger Met (stock <= reorder level): {'YES' if needs_review else 'NO'}",
        f"- High-Priority Shortage Risk (< {lead_time_days}d cover): {'YES - FLAG TO MANAGER' if stockout_risk else 'No'}",
    ]

    if needs_review:
        lines.extend([
            "\n[DRAFT REPLENISHMENT REQUEST - REQUIRES MANAGER APPROVAL]",
            f"- Product ID: {product_id}",
            f"- Product Name: {product_name}",
            f"- Current Stock: {current_stock} | Reorder Level: {reorder_level}",
            f"- Requested Quantity: {recommended_qty} units (covers {target_cover_days}d + {lead_time_days}d lead time)",
            f"- Supplier: {supplier}",
            "- Business Reason: Stock reached/fell below reorder threshold.",
            "- Compliance Note: Do NOT modify inventory quantities or promise delivery dates until manager approves and supplier confirms.",
        ])
    else:
        lines.append("\nRecommendation: No purchase order needed yet; continue monitoring.")

    return "\n".join(lines)


@tool
def weighted_decision_matrix(
    options: List[str],
    criteria_weights: Dict[str, float],
    scores: Dict[str, Dict[str, float]],
) -> str:
    """Score and rank business options using a weighted multi-criteria decision matrix.

    Args:
        options: List of option names (e.g., ['Option A', 'Option B']).
        criteria_weights: Dict of criterion -> weight (e.g., {'ROI': 0.4, 'Risk': 0.3, 'Speed': 0.3}).
        scores: Dict of option -> {criterion: score (1-10)}.
    """
    if not options or not criteria_weights:
        return "Error: Provide non-empty options and criteria_weights."

    total_weight = sum(criteria_weights.values())
    if total_weight <= 0:
        return "Error: Sum of criteria_weights must be positive."

    norm_weights = {k: v / total_weight for k, v in criteria_weights.items()}
    results = []
    for opt in options:
        opt_scores = scores.get(opt, {})
        weighted_total = sum(opt_scores.get(c, 0.0) * w for c, w in norm_weights.items())
        results.append((weighted_total, opt, opt_scores))

    results.sort(key=lambda x: x[0], reverse=True)
    lines = ["Weighted Decision Matrix Results (Normalized Weights):"]
    lines.append("Weights: " + ", ".join(f"{k}={v:.2%}" for k, v in norm_weights.items()))
    for rank, (total, opt, opt_scores) in enumerate(results, start=1):
        breakdown = ", ".join(f"{c}: {opt_scores.get(c, 0):.1f}" for c in norm_weights)
        lines.append(f"{rank}. **{opt}** -> Weighted Score: {total:.2f}/10 ({breakdown})")

    best_opt = results[0][1]
    lines.append(f"\nTop Quantitative Choice: **{best_opt}**")
    return "\n".join(lines)


@tool
def assess_business_risks_and_guardrails(proposed_action: str) -> str:
    """Check a proposed business action against operational guardrails and return Do/Don't risk checkpoints."""
    action_lower = proposed_action.lower()
    guardrails = []

    if any(k in action_lower for k in ["refund", "return", "damaged", "defective"]):
        guardrails.append(
            "Returns/Refunds Guardrail: Verify 30-day window, unused/original packaging, and proof of purchase. "
            "Do NOT promise or initiate a refund directly—escalate to a support supervisor (5-10 business days after inspection)."
        )
    if any(k in action_lower for k in ["stock", "inventory", "reorder", "purchase", "supplier"]):
        guardrails.append(
            "Inventory/Purchasing Guardrail: Replenishment requires department manager approval. "
            "Assume 7-day demo lead time, do NOT claim a confirmed delivery date without supplier confirmation, "
            "and never directly mutate on-hand inventory counts."
        )
    if any(k in action_lower for k in ["ship", "delivery", "carrier", "address", "delay"]):
        guardrails.append(
            "Shipping Guardrail: Standard prep is 1-2 business days. Address changes are only allowed before carrier handoff. "
            "Do NOT invent delivery dates when shipments are delayed."
        )
    if any(k in action_lower for k in ["customer", "email", "personal", "data", "privacy", "list all"]):
        guardrails.append(
            "Customer Data Guardrail: Retrieve customer records only when an email address is provided for a specific request. "
            "Do NOT list all customers, infer personal details, or expose unnecessary PII fields."
        )

    if not guardrails:
        guardrails.append(
            "General Business Guardrail: Validate unit economics (ROI, margin, cash runway) before committing capital, "
            "test with a small pilot when uncertain, and verify legal/tax compliance."
        )

    return "Operational Guardrails & Compliance Check:\n- " + "\n- ".join(guardrails)


tools = [
    search_company_knowledge,
    evaluate_inventory_reorder,
    weighted_decision_matrix,
    assess_business_risks_and_guardrails,
]
