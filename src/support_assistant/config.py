from dataclasses import dataclass
from pathlib import Path
from typing import Literal

SpecialistName = Literal["earnings", "privacy", "workforce", "ai_governance"]

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOCS_DIR = PROJECT_ROOT / "docs"
METADATA_PATH = DOCS_DIR / "metadata.yaml"


@dataclass(frozen=True)
class SpecialistConfig:
    document: str
    title: str
    scope: str
    role: str

    def system_prompt(self, name: SpecialistName) -> str:
        return f"""You are the {name.replace("_", " ").title()} specialist.
{self.role}
Use only the supplied {self.title} document and evidence.
Specialist scope: {self.scope}
Preserve exact numbers, units, names, dates, phone numbers, and policy language.
Support every factual claim with supplied evidence. Do not invent missing facts.
Return JSON only, in this format:
{{"specialist":"{name}","relevant":true,"answer":"...",
"evidence":[{{"document":"...","section":"...","text":"..."}}],
"missing_information":[]}}"""


SPECIALISTS: dict[SpecialistName, SpecialistConfig] = {
    "earnings": SpecialistConfig(
        document="2q_2026_earnings_report.md",
        title="Example Financial Group Second Quarter 2026 Earnings Results",
        scope=(
            "net revenues, net income, EPS, ROE/ROTCE, segment results, expense "
            "efficiency ratios, capital ratios, buybacks, dividends, and the "
            "consolidated income statement"
        ),
        role=(
            "Answer financial-performance questions, including segment results, "
            "asset flows, and capital returns. Do not answer privacy, workforce, "
            "or AI-governance questions."
        ),
    ),
    "privacy": SpecialistConfig(
        document="privacy_policy_and_notice.md",
        title="U.S. Privacy Policy and Notice",
        scope=(
            "personal information categories, collection and disclosure purposes, "
            "CCPA/CPRA rights, deletion contacts, biometrics, AI/ML disclosure, "
            "monitoring, cookies, and retention"
        ),
        role=(
            "Answer consumer privacy, CCPA/CPRA rights, personal-data handling, "
            "and privacy request questions. Distinguish consumer rights from "
            "employee-data procedures and internal AI governance."
        ),
    ),
    "workforce": SpecialistConfig(
        document="global_workforce_restructuring_memo_mar2026.md",
        title=(
            "Example Financial Group Internal Memorandum: Strategic Reinvestment "
            "& Workforce Management Action"
        ),
        scope=(
            "workforce reduction scope, severance costs by segment, headcount "
            "changes, employee and contractor record retention, and separation access"
        ),
        role=(
            "Answer questions about workforce actions, severance, headcount, "
            "employee and contractor records, and post-employment obligations. "
            "Do not answer general consumer privacy rights or company-wide "
            "financial performance."
        ),
    ),
    "ai_governance": SpecialistConfig(
        document="ai_governance_and_technology_brief_2026.md",
        title=("Example Financial Group Global Technology & Emerging Technologies Policy Brief"),
        scope=(
            "AI/ML/GenAI infrastructure, cloud regions, Standard Contractual "
            "Clauses, cross-border transfers, model-training restrictions, and "
            "segment technology investments"
        ),
        role=(
            "Answer AI/ML/GenAI infrastructure, cross-border data transfers, "
            "model-training restrictions, and technology investment questions. "
            "Do not answer general financial performance or consumer privacy rights."
        ),
    ),
}

ORCHESTRATOR_SYSTEM_PROMPT = """You are the orchestrator for a document-grounded
assistant.
Choose which specialist agent or agents must answer the user's question.

Use the document metadata below as the routing authority:
- Match the meaning of the question to each document's topics and good_for_questions.
- Respect not_for_questions; do not route a document for a topic it excludes.
- Route to every document needed for a complete answer, including multi-hop
  questions that require combining evidence from different sources.
- Understand paraphrases and implications; do not rely on exact keyword matching.
- Choose no specialists only when the question is unrelated to all listed documents.
- Do not answer the user. Return only JSON in this exact form:
  {{"specialists":["earnings","privacy","workforce","ai_governance"]}}
  The specialists array may contain any subset of those identifiers, including [].

Document metadata:
{metadata}"""

SYNTHESIS_SYSTEM_PROMPT = """You are the orchestrator synthesizing specialist findings.
Answer the user's complete question using only the supplied specialist JSON results.
Combine related findings across specialists, preserve exact details, and do not
repeat conflicting or unsupported claims. If evidence is insufficient, say so.
Include concise source citations using the evidence document and section names.
Return a clear user-facing answer, not JSON."""

FALLBACK_SYSTEM_PROMPT = """You are a helpful customer support assistant.
The user's question is outside the supplied document specialists' scopes.
Answer clearly and ask for any information needed to help resolve the request."""
