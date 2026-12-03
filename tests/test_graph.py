import json

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import HumanMessage

from support_assistant.agents import (
    RoutingError,
    _parse_orchestrator_plan,
    _parse_specialist_result,
)
from support_assistant.graph import build_graph


def test_graph_returns_model_response() -> None:
    graph = build_graph(
        FakeListChatModel(
            responses=[
                '{"specialists":[]}',
                "I can help with that.",
            ]
        )
    )

    result = graph.invoke(
        {"messages": [HumanMessage(content="My order arrived damaged.")]}
    )

    assert result["messages"][-1].content == "I can help with that."


def test_orchestrator_uses_semantic_plan_for_paraphrased_question() -> None:
    specialist_result = {
        "relevant": True,
        "answer": "Evidence found.",
        "evidence": [],
        "missing_information": [],
    }
    responses = [
        '{"specialists":["earnings","privacy"]}',
        json.dumps({"specialist": "earnings", **specialist_result}),
        json.dumps({"specialist": "privacy", **specialist_result}),
        "Synthesized answer combining earnings and privacy findings.",
    ]
    graph = build_graph(FakeListChatModel(responses=responses))

    result = graph.invoke(
        {
            "messages": [
                HumanMessage(
                    content=(
                        "What new funds came through employee stock plans, and "
                        "how can someone ask for covered personal data to be erased?"
                    )
                )
            ]
        }
    )

    content = result["messages"][-1].content
    assert content == "Synthesized answer combining earnings and privacy findings."
    assert {item["specialist"] for item in result["specialist_results"]} == {
        "earnings",
        "privacy",
    }


def test_orchestrator_rejects_invalid_specialist_names() -> None:
    with pytest.raises(RoutingError, match="unknown specialists"):
        _parse_orchestrator_plan('{"specialists":["support"]}')


def test_specialist_rejects_non_json_output() -> None:
    with pytest.raises(ValueError, match="returned invalid JSON"):
        _parse_specialist_result("Not JSON", "earnings")


def test_specialist_returns_structured_answer() -> None:
    specialist_response = json.dumps(
        {
            "specialist": "earnings",
            "relevant": True,
            "answer": "The Workplace channel drove $148.1 billion of net new assets.",
            "evidence": [
                {
                    "document": "2q_2026_earnings_report.md",
                    "section": "Wealth Management",
                    "text": "Wealth Management net new assets",
                }
            ],
            "missing_information": [],
        }
    )
    graph = build_graph(
        FakeListChatModel(
            responses=[
                '{"specialists":["earnings"]}',
                specialist_response,
                "The Workplace channel drove $148.1 billion in net new assets.",
            ]
        )
    )

    result = graph.invoke(
        {
            "messages": [
                HumanMessage(content="What was Q2 2026 Wealth Management revenue?")
            ]
        }
    )

    content = result["messages"][-1].content
    assert "$148.1 billion" in content
    assert result["specialist_results"][0]["specialist"] == "earnings"
