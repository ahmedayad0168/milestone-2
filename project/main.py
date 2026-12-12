"""FinCouncil command line entry point.

Usage:
    python main.py                # run sample case 1
    python main.py --case 4       # run sample case 4
    python main.py --list         # list the sample cases and exit
    python main.py --json         # print the raw CouncilResult as JSON
"""

import argparse
import json
import sys
from pathlib import Path

from core.models import CouncilResult, DecisionMemo, ProposalInput
from core.rules import get_doa_tier
from infra.config import get_settings


def load_cases(path: Path | None = None) -> list[dict]:
    """load the sample cases from data/sample_cases.json"""

    cases_path = path or get_settings().sample_cases_path
    with open(cases_path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def print_memo(memo: DecisionMemo) -> None:
    """print the decision memo in a readable committee format"""

    print("=" * 72)
    print("DECISION MEMO")
    print("=" * 72)
    print(f"Decision          : {memo.decision}")
    print(f"Risk level        : {memo.risk_level}")
    print(f"Delegation tier   : {memo.doa_tier}")
    print(f"Human review      : {'required' if memo.needs_human_review else 'not required'}")
    print(f"Sign-off reason   : {memo.signoff_reason}")
    print()
    print("Executive summary")
    print(f"  {memo.executive_summary}")

    for title, findings in (
        ("Compliance findings", memo.compliance_findings),
        ("Financial findings", memo.financial_findings),
        ("Market findings", memo.market_findings),
        ("Recommended actions", memo.recommended_actions),
    ):
        print()
        print(title)
        if not findings:
            print("  (none reported)")
        for finding in findings:
            print(f"  - {finding}")


def print_trace(result: CouncilResult) -> None:
    """print the agent step trace in order"""

    print("=" * 72)
    print(f"AGENT TRACE ({len(result.trace)} steps)")
    print("=" * 72)
    for index, step in enumerate(result.trace, start=1):
        print(f"[{index:02d}] {step.speaker} ({step.step_type})")
        print(f"     {step.content}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="FinCouncil - an AI investment and compliance council"
    )
    parser.add_argument("--case", type=int, default=1, help="1-based sample case index")
    parser.add_argument("--list", action="store_true", help="list sample cases and exit")
    parser.add_argument("--json", action="store_true", help="print the raw CouncilResult as JSON")
    parser.add_argument("--no-trace", action="store_true", help="hide the agent step trace")
    args = parser.parse_args(argv)

    cases = load_cases()

    if args.list:
        for index, case in enumerate(cases, start=1):
            proposal = case["proposal"]
            print(
                f"{index}. {case.get('case_id', 'case')}: {proposal['title']} - "
                f"${proposal['amount']:,.0f} ({get_doa_tier(proposal['amount'])})"
            )
        return 0

    if not 1 <= args.case <= len(cases):
        print(f"error: --case must be between 1 and {len(cases)}", file=sys.stderr)
        return 2

    case = cases[args.case - 1]
    proposal = ProposalInput(**case["proposal"])

    # imported here so --list works even when the llm stack is not installed
    from agents.supervisor import run_council

    try:
        result = run_council(proposal)
    except ValueError as error:  # missing GROQ_API_KEY
        print(f"error: {error}", file=sys.stderr)
        print("hint: copy .env.example to .env and set GROQ_API_KEY", file=sys.stderr)
        return 2

    if args.json:
        print(result.model_dump_json(indent=2))
        return 0

    print(f"FinCouncil run {result.run_id}")
    print(f"Case            {case.get('case_id', 'n/a')}")
    print(f"Proposal        {proposal.title} - ${proposal.amount:,.2f} ({proposal.vendor})")
    print()
    if not args.no_trace:
        print_trace(result)
        print()
    print_memo(result.memo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
