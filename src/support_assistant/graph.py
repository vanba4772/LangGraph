import os
from operator import add
from typing import Annotated, TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from support_assistant.agents import (
    DocumentSpecialistAgent,
    OrchestratorAgent,
    SpecialistResult,
)
from support_assistant.config import SPECIALISTS, SpecialistName


class RoutingPlan(TypedDict):
    specialists: list[SpecialistName]
    query: str


class AssistantState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    plan: RoutingPlan
    specialist_results: Annotated[list[SpecialistResult], add]


def _human_query(state: AssistantState) -> str:
    for message in reversed(state.get("messages", [])):
        if isinstance(message, HumanMessage):
            return str(message.content)
    return ""


def build_graph(model: BaseChatModel | None = None):
    chat_model = model or ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-6-luna"),
        temperature=0,
    )
    orchestrator = OrchestratorAgent(chat_model)
    specialists = {
        name: DocumentSpecialistAgent(name, config, chat_model)
        for name, config in SPECIALISTS.items()
    }

    def plan_routes(state: AssistantState) -> dict:
        query = _human_query(state)
        return {
            "plan": {
                "specialists": orchestrator.plan(query),
                "query": query,
            },
            "specialist_results": [],
        }

    def route_plan(state: AssistantState) -> list[str]:
        routes = state.get("plan", {}).get("specialists", [])
        if not routes:
            return ["orchestrator_fallback"]
        return routes

    def make_specialist_node(agent: DocumentSpecialistAgent):
        def run_specialist(state: AssistantState) -> dict:
            query = state.get("plan", {}).get("query", _human_query(state))
            return {"specialist_results": [agent.answer(query)]}

        return run_specialist

    def synthesize_results(state: AssistantState) -> dict:
        query = state.get("plan", {}).get("query", _human_query(state))
        answer = orchestrator.synthesize(
            query,
            state.get("specialist_results", []),
        )
        return {"messages": [AIMessage(content=answer)]}

    def answer_unrouted(state: AssistantState) -> dict:
        answer = orchestrator.answer_unrouted(state.get("messages", []))
        return {"messages": [AIMessage(content=answer)]}

    builder = StateGraph(AssistantState)
    builder.add_node("orchestrator_plan", plan_routes)
    builder.add_node("orchestrator_synthesize", synthesize_results)
    builder.add_node("orchestrator_fallback", answer_unrouted)
    for name, agent in specialists.items():
        builder.add_node(name, make_specialist_node(agent))

    builder.add_edge(START, "orchestrator_plan")
    builder.add_conditional_edges(
        "orchestrator_plan",
        route_plan,
        {
            **{name: name for name in specialists},
            "orchestrator_fallback": "orchestrator_fallback",
        },
    )
    for name in specialists:
        builder.add_edge(name, "orchestrator_synthesize")
    builder.add_edge("orchestrator_synthesize", END)
    builder.add_edge("orchestrator_fallback", END)
    return builder.compile()
