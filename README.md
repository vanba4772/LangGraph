# LangGraph Exercise

A small, ready-to-run LangChain and LangGraph document-grounded support assistant.

## Setup

Requires Python 3.11 or newer. Create and activate a virtual environment, then install the project:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

Copy `.env.example` to `.env` and add an OpenAI API key to run the assistant:

```text
OPENAI_API_KEY=your-key
OPENAI_MODEL=gpt-6-luna
```

Run the example:

```powershell
python -m support_assistant.cli "My order arrived damaged. What should I do?"
```

Run tests (no API key required):

```powershell
pytest
```

The graph now includes an orchestrator and four document-specialist subagents:

- Earnings specialist
- Privacy specialist
- Workforce specialist
- AI governance specialist

The orchestrator uses the chat model to interpret the question semantically and
select relevant specialists according to the topics, `good_for_questions`, and
`not_for_questions` guidance in `docs/metadata.yaml`. It then synthesizes their
structured JSON results into a final answer. Agent prompts and document scopes
are in `src/support_assistant/config.py`, agent behavior is in
`src/support_assistant/agents.py`, and graph wiring is in
`src/support_assistant/graph.py`.

See [Graph Design and Flow](docs/graph_design.md) for the architecture overview,
flow diagram, and plain-English descriptions of every node and edge.

## Project overview

The graph keeps an orchestrator fallback for questions outside the supplied
document domains. The fake-model tests demonstrate graph behavior and specialist
routing without network access or credentials.

The graph and state live in `src/support_assistant/graph.py`; the command-line entry point is in `src/support_assistant/cli.py`.
