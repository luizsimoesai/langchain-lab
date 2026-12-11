# Adapted from langchain-ai/lca-langchainV1-essentials (python_local/L1_fast_agent.ipynb), MIT License.
"""Lesson 1 - Fast agent: build a SQL agent in a few lines of code.

Builds a ReAct agent that answers questions about the Chinook music store
database. It gets a single tool, `execute_sql`, and no schema: it must discover
the tables, write SQL queries, and fix its own mistakes when a query fails.

Key ideas:
- ReAct means Reasoning and Acting. The agent runs in a loop: the model
  reasons about the request, calls a tool, reads the result (an observation),
  and repeats until it can give a final answer.
- `create_agent` builds this agent in a few lines. It runs on LangGraph, which
  adds persistence, streaming, interrupts, tracing and deployment.
- Runtime context gives tools what they need at run time, such as the
  database, without global variables.
- When a tool returns an error as text, the model reads it and tries again.
  This is how the agent corrects its own SQL.
- The agent does not remember the schema between calls. Memory comes in
  lesson 6.

Run with `uv run python 01_fast_agent.py`. Needs `OPENROUTER_API_KEY` in `.env`
and `Chinook.db` in this folder (see README).
"""

from dataclasses import dataclass

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain.tools import ToolRuntime, tool
from sqlalchemy.exc import SQLAlchemyError

from sql_db import SQLDatabase

# ! Load API keys from .env before creating the model. Never commit .env.
load_dotenv()

# --- Database ---

# ! The prompt asks for read-only queries, but a prompt is not a security
# ! control. `mode=ro` makes SQLite itself reject any write.
db = SQLDatabase.from_uri("sqlite:///file:Chinook.db?mode=ro&uri=true")


# --- Runtime context ---


# * Runtime context is dependency injection: we pass the database when we call
# * the agent, and the tools read it from there.
@dataclass(frozen=True)
class RuntimeContext:
    """Resources the agent's tools need at run time."""

    db: SQLDatabase


# --- Tools ---


# * The model reads the tool's name, docstring and arguments to decide when
# * and how to call it. Write the docstring for the model.
# * `runtime` is filled in by LangChain and hidden from the model. It replaces
# * `get_runtime()`, which the course uses (older pattern).
@tool
def execute_sql(query: str, runtime: ToolRuntime[RuntimeContext]) -> str:
    """Execute a SQLite command and return results."""
    db = runtime.context.db

    try:
        return db.run(query)
    except SQLAlchemyError as e:
        # * Return the error instead of raising it: the model reads it and
        # * fixes its query. This is how the agent corrects itself.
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

# --- Model ---

model = init_chat_model("openrouter:anthropic/claude-haiku-5.5", temperature=0)
# // model = init_chat_model("ollama:qwen3.5:4b", temperature=0, reasoning=False)  # local, no key

# --- Agent ---

agent = create_agent(
    model=model,
    tools=[execute_sql],
    system_prompt=SYSTEM_PROMPT,
    context_schema=RuntimeContext,
)


def ask(question: str) -> None:
    """Send a question to the agent and print each message of the ReAct loop."""
    for step in agent.stream(
        {"messages": [{"role": "user", "content": question}]},
        context=RuntimeContext(db=db),
        stream_mode="values",
    ):
        step["messages"][-1].pretty_print()


# --- Run ---

if __name__ == "__main__":
    # The ReAct loop as a Mermaid diagram. Paste it into https://mermaid.live to see it.
    # print(agent.get_graph(xray=True).draw_mermaid())

    # ? The agent does not know the schema, and forgets it between calls.
    # ? Watch it make mistakes and correct itself (memory comes in lesson 6).
    # ask("Which table has the largest number of entries?")
    ask("Which genre on average has the longest tracks?")
    # ask("Please list all of the tables")

    # TODO: Try your own query, for example "Do you know about a customer named Frank Harris?"
    # // ask("TRY YOUR OWN QUERY HERE")
