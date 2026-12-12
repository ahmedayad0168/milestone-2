# imports
from typing import Literal
from pydantic import BaseModel, Field

class ProposalInput(BaseModel):
    """ input describing a business, vendor, or product for the ai council """

    title: str = Field(..., description="The title of the proposal")
    department: str = Field(..., description="The department submitting proposal")
    vendor: str = Field(..., description="The vendor submitting proposal")
    amount: float = Field(..., description="The amount requested for proposal")
    expected_annual_benefit: float = Field(..., description="The expected annual benefit of the proposal")
    project_years: int = Field(default=1, ge=1, description="The number of years the annual benefit is counted over")
    description: str = Field(..., description="description of the proposal")

class FinancialMetrics(BaseModel):
    """ deterministic financial calculation putput produced by python tools """

    total_cost: float = Field(..., description="The total cost of the proposal")
    total_benefit: float = Field(..., description="The total benefit of the proposal")
    net_benefit: float = Field(..., description="The net benefit of the proposal")
    roi: float = Field(..., description="The return on investment of the proposal")
    payback_months: float | None = Field(..., description="The payback period in months of the proposal, null when there is no annual benefit")
    npv: float = Field(..., description="The net present value of the proposal")

class DecisionMemo(BaseModel):
    """ structured decision memo ouptut """

    decision: Literal["APPROVE", "APPROVE WITH CONDITIONS", "REJECT", "ESCALATE"] = Field(..., description="The decision of the proposal")
    risk_level: Literal["LOW", "MEDIUM", "HIGH"] = Field(..., description="The risk level of the proposal")
    doa_tier: str = Field(..., description="The delegation of authority tier returned by core.rules.get_doa_tier")
    needs_human_review: bool = Field(..., description="Whether the proposal needs human review")
    signoff_reason: str = Field(..., description="Why human review is or is not required")
    executive_summary: str = Field(..., description="The executive summary of the proposal")
    compliance_findings: list[str] = Field(default_factory=list, description="Compliance findings reported by the committee")
    financial_findings: list[str] = Field(default_factory=list, description="Financial findings reported by the committee")
    market_findings: list[str] = Field(default_factory=list, description="Market findings reported by the committee")
    recommended_actions: list[str] = Field(default_factory=list, description="The recommended next actions for the proposal")

class AgentStepTrace(BaseModel):
    """ human-readable log entry of one agent tool for ui and cli display """

    speaker:str = Field(..., description="The speaker of the agent step trace")
    step_type: str = Field(..., description="The type of the agent step trace: tool_call, human, ai, tool or system")
    content: str = Field(..., description="The content of the agent step trace")

class CouncilResult(BaseModel):
    """ complete output returned by the ai council for proposal """

    proposal: ProposalInput
    memo: DecisionMemo
    trace: list[AgentStepTrace] = Field(default_factory=list)
    run_id:str|None = None
