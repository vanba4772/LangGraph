import json
import re
from pathlib import Path
from typing import TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AnyMessage, HumanMessage, SystemMessage

from support_assistant.config import (
    DOCS_DIR,
    FALLBACK_SYSTEM_PROMPT,
    METADATA_PATH,
    ORCHESTRATOR_SYSTEM_PROMPT,
    SPECIALISTS,
    SYNTHESIS_SYSTEM_PROMPT,
    SpecialistConfig,
    SpecialistName,
)


class RoutingError(ValueError):
    """Raised when the orchestrator cannot return a valid routing decision."""


class Evidence(TypedDict):
    document: str
    section: str
    text: str


class SpecialistResult(TypedDict):
    specialist: SpecialistName
    relevant: bool
    answer: str
    evidence: list[Evidence]
    missing_information: list[str]


def _parse_orchestrator_plan(content: str) -> list[SpecialistName]:
    try:
        plan = json.loads(content)
    except json.JSONDecodeError as error:
        raise RoutingError("Orchestrator returned invalid JSON.") from error

    if not isinstance(plan, dict) or not isinstance(plan.get("specialists"), list):
        raise RoutingError(
            'Orchestrator response must be JSON with a "specialists" array.'
        )

    specialists = plan["specialists"]
    if not all(isinstance(name, str) for name in specialists):
        raise RoutingError("Specialist identifiers must be strings.")

    allowed = set(SPECIALISTS)
    invalid = [name for name in specialists if name not in allowed]
    if invalid:
        raise RoutingError(f"Orchestrator returned unknown specialists: {invalid}.")
    if len(set(specialists)) != len(specialists):
        raise RoutingError("Orchestrator returned duplicate specialists.")

    return specialists


def _extract_sections(document: Path, query: str) -> list[Evidence]:
    if not document.exists():
        raise FileNotFoundError(f"Knowledge-base document not found: {document}")

    text = document.read_text(encoding="utf-8")
    blocks = re.split(r"(?m)(?=^#{1,3} )", text)
    query_terms = {
        term for term in re.findall(r"[a-z0-9]+", query.lower()) if len(term) >= 3
    }

    scored: list[tuple[int, str, str]] = []
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        lines = block.splitlines()
        heading = lines[0].lstrip("# ").strip() if lines else "Document"
        block_terms = set(re.findall(r"[a-z0-9]+", block.lower()))
        score = len(query_terms & block_terms)
        if heading.lower() in {"document", "example financial group"}:
            score -= 1
        scored.append((score, heading, block[:5000]))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [
        {"document": document.name, "section": heading, "text": content}
        for _, heading, content in scored[:8]
    ]


def _parse_specialist_result(
    content: str, specialist: SpecialistName
) -> SpecialistResult:
    try:
        result = json.loads(content)
    except json.JSONDecodeError as error:
        raise ValueError(f"{specialist} specialist returned invalid JSON.") from error

    if not isinstance(result, dict):
        raise ValueError(f"{specialist} specialist must return a JSON object.")

    if result.get("specialist") != specialist:
        raise ValueError(
            f"{specialist} specialist returned an invalid specialist identifier."
        )
    if not isinstance(result.get("relevant"), bool):
        raise ValueError(f"{specialist} specialist must set relevant to a boolean.")
    if not isinstance(result.get("answer"), str):
        raise ValueError(f"{specialist} specialist must return an answer string.")
    if not isinstance(result.get("evidence"), list):
        raise ValueError(f"{specialist} specialist must return an evidence array.")
    if not isinstance(result.get("missing_information"), list):
        raise ValueError(
            f"{specialist} specialist must return a missing_information array."
        )

    for evidence in result["evidence"]:
        if not isinstance(evidence, dict) or not all(
            isinstance(evidence.get(key), str)
            for key in ("document", "section", "text")
        ):
            raise ValueError(f"{specialist} specialist returned malformed evidence.")

    return result


class OrchestratorAgent:
    def __init__(
        self,
        model: BaseChatModel,
        metadata_path: Path = METADATA_PATH,
    ) -> None:
        self.model = model
        self.metadata = metadata_path.read_text(encoding="utf-8")

    def plan(self, query: str) -> list[SpecialistName]:
        prompt = ORCHESTRATOR_SYSTEM_PROMPT.format(metadata=self.metadata)
        response = self.model.invoke(
            [SystemMessage(content=prompt), HumanMessage(content=query)]
        )
        return _parse_orchestrator_plan(str(response.content))

    def synthesize(self, query: str, results: list[SpecialistResult]) -> str:
        response = self.model.invoke(
            [
                SystemMessage(content=SYNTHESIS_SYSTEM_PROMPT),
                HumanMessage(
                    content=(
                        f"User question:\n{query}\n\n"
                        "Specialist results:\n"
                        f"{json.dumps(results, ensure_ascii=False)}"
                    )
                ),
            ]
        )
        return str(response.content)

    def answer_unrouted(self, messages: list[AnyMessage]) -> str:
        response = self.model.invoke(
            [SystemMessage(content=FALLBACK_SYSTEM_PROMPT), *messages]
        )
        return str(response.content)


class DocumentSpecialistAgent:
    def __init__(
        self,
        name: SpecialistName,
        config: SpecialistConfig,
        model: BaseChatModel,
        docs_dir: Path = DOCS_DIR,
    ) -> None:
        self.name = name
        self.config = config
        self.model = model
        self.docs_dir = docs_dir

    def answer(self, query: str) -> SpecialistResult:
        evidence = _extract_sections(
            self.docs_dir / self.config.document,
            query,
        )
        prompt = (
            f"Question: {query}\n\n"
            f"Document: {self.config.title}\n"
            f"Scope: {self.config.scope}\n\n"
            "Retrieved evidence:\n"
            f"{json.dumps(evidence, ensure_ascii=False)}\n\n"
            "Answer from this evidence and return the exact JSON object."
        )
        response = self.model.invoke(
            [
                SystemMessage(content=self.config.system_prompt(self.name)),
                HumanMessage(content=prompt),
            ]
        )
        return _parse_specialist_result(str(response.content), self.name)
