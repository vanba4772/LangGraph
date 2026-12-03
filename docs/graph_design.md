# Graph Design and Flow

The support assistant uses an orchestrator to choose which document specialists
should help answer a question. Specialists work from their assigned documents and
return structured results. The orchestrator then combines those results into the
final answer.

## Overall flow

```text
                         +--> earnings ---------+
                         |                       |
START -> orchestrator_plan --+--> privacy --------+--> orchestrator_synthesize -> END
                         |                       |
                         +--> workforce ---------+
                         |                       |
                         +--> ai_governance -----+
                         |
                         +--> orchestrator_fallback -> END
                              (when no specialist is selected)
```

When a question needs more than one document, the selected specialist nodes can
run in parallel. The graph collects their results before it runs
`orchestrator_synthesize`.

## Nodes

### `orchestrator_plan`

Reads the user's latest question and asks the orchestrator which specialists are
needed. It uses the document topics and `good_for_questions` and
`not_for_questions` guidance in `docs/metadata.yaml`. It can select multiple
specialists for questions that need evidence from multiple documents.

### `earnings`

Searches the Q2 2026 earnings report and returns a structured result for financial
questions, such as revenue, asset flows, segment results, or expense ratios.

### `privacy`

Searches the U.S. Privacy Policy and Notice for topics such as personal
information, CPRA rights, privacy requests, biometrics, and retention.

### `workforce`

Searches the workforce restructuring memo for topics such as severance, headcount,
the workforce action, and employee-record obligations.

### `ai_governance`

Searches the AI governance and technology brief for topics such as model-training
restrictions, infrastructure, cross-border data transfers, and technology
investments.

### `orchestrator_synthesize`

Receives the selected specialists' structured results and produces one clear
answer to the user's question. It combines evidence across documents and is
instructed to include source citations.

### `orchestrator_fallback`

Handles questions for which the planner selects no document specialists. The
orchestrator answers directly rather than searching the supplied document set.

## Edges

- **`START → orchestrator_plan`**: every request begins with routing.
- **`orchestrator_plan → specialist`**: a conditional edge sends the question to
  each specialist selected by the planner. Multiple specialists may be selected.
- **`orchestrator_plan → orchestrator_fallback`**: taken when the planner returns
  an empty specialist list.
- **`specialist → orchestrator_synthesize`**: each selected specialist sends its
  result to the synthesis step. The results are accumulated in graph state.
- **`orchestrator_synthesize → END`**: finishes after the synthesized answer is
  produced.
- **`orchestrator_fallback → END`**: finishes after the direct answer is produced.

`START` and `END` are LangGraph's special entry and exit markers; they are not
agent nodes.

## Graph state

The graph state keeps:

- **`messages`**: the conversation history, with new assistant answers appended.
- **`plan`**: the user's question and the specialist names selected by the
  orchestrator.
- **`specialist_results`**: the structured results returned by specialists.
  LangGraph combines results from multiple specialists into this list.

## Source files

- `src/support_assistant/graph.py` defines graph state, nodes, and edges.
- `src/support_assistant/agents.py` implements orchestrator and specialist
  behavior.
- `src/support_assistant/config.py` contains specialist roles, prompts, and
  document scopes.
- `docs/metadata.yaml` describes the documents and guides semantic routing.
