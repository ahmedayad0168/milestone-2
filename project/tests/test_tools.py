"""unit tests for agents/tools.py"""

import json
import sys
import types

import pytest

from agents.tools import (
    calculate_financials,
    check_policy,
    load_policies,
    search_policies_text,
    search_web,
)
from core.rules import get_doa_tier


def test_policies_file_has_the_required_schema():
    policies = load_policies()
    assert len(policies) >= 8
    for policy in policies:
        assert {"id", "topic", "rule", "clauses"} <= set(policy)
        assert isinstance(policy["clauses"], list) and policy["clauses"]
    ids = [policy["id"] for policy in policies]
    assert len(ids) == len(set(ids))


def test_policies_cover_the_required_topics():
    text = " ".join(policy["topic"].lower() for policy in load_policies())
    for keyword in (
        "delegation of authority",
        "procurement",
        "vendor risk",
        "data protection",
        "sign-off",
    ):
        assert keyword in text


def test_search_policies_ranks_the_best_match_first():
    text = search_policies_text("delegation of authority threshold")
    assert text.startswith("[POL-DOA")


def test_search_policies_returns_at_most_three_policies():
    text = search_policies_text("vendor risk data protection sign-off")
    assert text.count("[POL-") == 3


def test_search_policies_falls_back_to_the_first_three(tmp_path):
    path = tmp_path / "policies.json"
    path.write_text(
        json.dumps(
            [
                {"id": f"P{index}", "topic": "unrelated", "rule": "nothing", "clauses": ["clause"]}
                for index in range(5)
            ]
        ),
        encoding="utf-8",
    )
    text = search_policies_text("zzz qqq", policies_path=path)
    assert "[P0]" in text
    assert "[P2]" in text
    assert "[P3]" not in text


def test_check_policy_is_a_langchain_tool():
    assert check_policy.name == "check_policy"
    assert "POL-DOA" in check_policy.invoke({"topic": "delegation of authority"})


def test_calculate_financials_returns_doa_tier_and_metrics():
    payload = json.loads(
        calculate_financials.invoke(
            {"amount": 72_000, "expected_annual_benefit": 41_000, "project_years": 3}
        )
    )
    assert payload["doa_tier"] == get_doa_tier(72_000)
    assert {
        "total_cost",
        "total_benefit",
        "net_benefit",
        "roi",
        "payback_months",
        "npv",
    } <= set(payload)
    assert payload["npv"] > 0


def test_calculate_financials_honours_the_discount_rate_argument():
    zero_discount = json.loads(
        calculate_financials.invoke(
            {
                "amount": 1_000,
                "expected_annual_benefit": 1_000,
                "project_years": 1,
                "discount_rate": 0.0,
            }
        )
    )
    default_discount = json.loads(
        calculate_financials.invoke(
            {"amount": 1_000, "expected_annual_benefit": 1_000, "project_years": 1}
        )
    )
    assert zero_discount["npv"] == pytest.approx(0.0)
    assert default_discount["npv"] == pytest.approx(-1_000 + 1_000 / 1.10)


def test_calculate_financials_tool_schema():
    assert calculate_financials.name == "calculate_financials"
    assert set(calculate_financials.args) == {
        "amount",
        "expected_annual_benefit",
        "project_years",
        "discount_rate",
    }


def _fake_ddgs(monkeypatch, results=None, error=None):
    module = types.ModuleType("ddgs")

    class DDGS:
        def __enter__(self):
            return self

        def __exit__(self, *exc_info):
            return False

        def text(self, query, max_results=3):
            if error is not None:
                raise error
            return results or []

    module.DDGS = DDGS
    monkeypatch.setitem(sys.modules, "ddgs", module)


def test_search_web_formats_three_results(monkeypatch):
    _fake_ddgs(
        monkeypatch,
        results=[
            {"title": "HubSpot pricing", "body": "seats from 20 USD", "href": "https://example.test/a"},
            {"title": "HubSpot reviews", "body": "g2 rating", "href": "https://example.test/b"},
            {"title": "HubSpot SOC 2", "body": "trust page", "href": "https://example.test/c"},
        ],
    )
    text = search_web.invoke({"query": "hubspot"})
    assert text.count("- ") == 3
    assert "https://example.test/a" in text


def test_search_web_reports_an_empty_result(monkeypatch):
    _fake_ddgs(monkeypatch, results=[])
    assert search_web.invoke({"query": "hubspot"}).startswith("No results found")


def test_search_web_reports_errors_instead_of_raising(monkeypatch):
    _fake_ddgs(monkeypatch, error=RuntimeError("network down"))
    assert search_web.invoke({"query": "hubspot"}).startswith("Error during web search:")
