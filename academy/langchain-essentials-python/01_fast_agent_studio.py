# Adapted from langchain-ai/lca-langchainV1-essentials (python_local/studio/sql_agent2.py), MIT License.
"""Lesson 1 - Fast agent, Studio version: the same SQL agent, ready for LangSmith Studio.

Lets you chat with the SQL agent from 01_fast_agent.py in LangSmith Studio and
watch each step of its ReAct loop. Studio can only send JSON, so the tool uses
the module's database directly instead of runtime context.

Key ideas:
- LangSmith Studio is a visual debugger for agents. It shows the graph (the
  model and tools loop), every message, and each tool call with its result.
- `langgraph dev` starts a local server for the agent. langgraph.json tells
  it which module-level `agent` to load. Studio talks to that server.
- Studio calls the agent through the server and can only send JSON. That is
  why this version has no runtime context: a database cannot travel as JSON.
- With `LANGSMITH_TRACING=true`, LangChain sends each step to LangSmith, and
  Studio shows the full trace: prompts, tokens and time.

Run with `uv run langgraph dev` (see langgraph.json). Needs `OPENROUTER_API_KEY`
and `LANGSMITH_API_KEY` in `.env`, and `Chinook.db` in this folder.
"""

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain.tools import tool
from sqlalchemy.exc import SQLAlchemyError

from sql_db import SQLDatabase

load_dotenv()

# --- Database ---

# ! Same read-only database as in 01_fast_agent.py.
db = SQLDatabase.from_uri("sqlite:///file:Chinook.db?mode=ro&uri=true")


# --- Tools ---


# * Difference from 01_fast_agent.py: no runtime context. Studio calls the agent
# * through a server and can only send JSON, not a Python object like `db`.
# * So the tool uses the module's `db` directly.
@tool
def execute_sql(query: str) -> str:
    """Execute a SQLite command and return results."""
    try:
        return db.run(query)
    except SQLAlchemyError as e:
        return f"Error: {e}"


# --- System prompt ---

SYSTEM_PROMPT = """You are a careful SQLite analyst.

Rules:
- Think step-by-step.
- When you need data, call the tool `execute_sql` with ONE SELECT query.
- Read-only only; no INSERT/UPDATE/DELETE/ALTER/DROP/CREATE/REPLACE/TRUNCATE.
- Limit to 5 rows of output unless the user explicitly asks otherwise.
- If the tool returns 'Error:', revise the SQL and try again.
- Prefer explicit column lists; avoid SELECT *.
"""

# --- Agent ---

model = init_chat_model("openrouter:anthropic/claude-haiku-5.5", temperature=0)

# * Studio finds this module-level `agent` through langgraph.json.
agent = create_agent(
    model=model,
    tools=[execute_sql],
    system_prompt=SYSTEM_PROMPT,
)
