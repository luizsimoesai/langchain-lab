# Adapted from langchain-ai/lca-langchainV1-essentials (python_local/L4_tools.ipynb), MIT License.
"""Lesson 4 - Tools: let the agent act, and describe tools so it uses them well.

Builds a calculator tool twice. The basic version gets its name, description
and argument types from the function itself. The detailed version sets its
own name and description and reads each argument's description from the
docstring, so the agent calls it even for integers. The last section shows
how the current docs handle errors raised inside a tool.

Key ideas:
- Tools are the "act" part of a ReAct agent, and their results are the
  observations the model sees next. You can write your own tools or use
  existing tool libraries.
- The model never runs the tool. It reads the tool's name, description and
  argument schema to decide when to call it and with which arguments. The
  agent's tool node runs the function.
- `@tool` builds that schema from the function: the name from the function
  name, the description from the docstring and the argument types from the
  type hints.
- The description has a big impact. With a vague one, the model may do the
  math itself instead of calling the tool.
- `@tool("name", description=..., parse_docstring=True)` renames the tool,
  replaces its description and adds per-argument descriptions from a
  Google-style docstring. This is useful to give one shared tool
  agent-specific instructions.

Run with `uv run python 04_tools.py`. Needs `OPENROUTER_API_KEY` in `.env`.
"""

from collections.abc import Callable
from typing import Any, Literal

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import wrap_tool_call
from langchain.chat_models import init_chat_model
from langchain.messages import ToolMessage
from langchain.tools import tool
from langchain.tools.tool_node import ToolCallRequest
from langgraph.types import Command

load_dotenv()

# --- Model ---

# ? GPT-6 Luna shows the lesson's point better: with the basic description it
# ? sometimes does the math itself for integers. Claude Haiku usually calls the
# ? tool anyway.
model = init_chat_model("openrouter:openai/gpt-6-luna", temperature=0)
# // model = init_chat_model("openrouter:anthropic/claude-haiku-5.5", temperature=0)
# // model = init_chat_model("ollama:qwen3.5:4b", temperature=0, reasoning=False)  # local, no key


# --- Tools ---


# * The model sees: name = "real_number_calculator" (the function name),
# * description = the docstring, and the arguments with their types.
# * `Literal` becomes a list of allowed values, so the model can only pick one.
@tool
def real_number_calculator(
    a: float, b: float, operation: Literal["add", "subtract", "multiply", "divide"]
) -> float:
    """Perform basic arithmetic operations on two real numbers."""
    print("🧮 Invoking calculator tool")
    if operation == "add":
        return a + b
    elif operation == "subtract":
        return a - b
    elif operation == "multiply":
        return a * b
    elif operation == "divide":
        if b == 0:
            raise ValueError("Division by zero is not allowed.")
        return a / b
    else:
        raise ValueError(f"Invalid operation: {operation}")


# * `"calculator"` replaces the name, and `description` replaces the docstring's
# * summary. `parse_docstring=True` reads the `Args:` section, so each argument
# * gets its own description in the schema.
# The docs recommend snake_case tool names: some providers reject spaces or
# special characters.
@tool(
    "calculator",
    parse_docstring=True,
    description=(
        "Perform basic arithmetic operations on two real numbers. "
        "Use this whenever you have operations on any numbers, even if they are integers."
    ),
)
def detailed_calculator(
    a: float, b: float, operation: Literal["add", "subtract", "multiply", "divide"]
) -> float:
    """Perform basic arithmetic operations on two real numbers.

    Args:
        a (float): The first number.
        b (float): The second number.
        operation (Literal["add", "subtract", "multiply", "divide"]):
            The arithmetic operation to perform.

            - `"add"`: Returns the sum of `a` and `b`.
            - `"subtract"`: Returns the result of `a - b`.
            - `"multiply"`: Returns the product of `a` and `b`.
            - `"divide"`: Returns the result of `a / b`. Raises an error if `b` is zero.

    Returns:
        float: The numerical result of the specified operation.

    Raises:
        ValueError: If an invalid operation is provided or division by zero is attempted.
    """
    print("🧮 Invoking calculator tool")
    if operation == "add":
        return a + b
    elif operation == "subtract":
        return a - b
    elif operation == "multiply":
        return a * b
    elif operation == "divide":
        if b == 0:
            raise ValueError("Division by zero is not allowed.")
        return a / b
    else:
        raise ValueError(f"Invalid operation: {operation}")


# --- Middleware ---


# ! By default, an error raised inside a tool (like division by zero) stops
# ! the whole agent run. Only invalid arguments from the model are sent back
# ! to it as a message.
# * The current docs handle tool errors with middleware: `wrap_tool_call` runs
# * around every tool call, so it can catch the error and send it back to the
# * model as a ToolMessage. The model then explains it or tries again.
@wrap_tool_call
def handle_tool_errors(
    request: ToolCallRequest,
    handler: Callable[[ToolCallRequest], ToolMessage | Command[Any]],
) -> ToolMessage | Command[Any]:
    """Return tool errors to the model instead of stopping the agent."""
    try:
        return handler(request)
    except ValueError as e:
        return ToolMessage(
            content=f"Tool error: Please check your input and try again. ({e})",
            tool_call_id=request.tool_call["id"],
        )


# --- Agents ---

basic_agent = create_agent(
    model=model,
    tools=[real_number_calculator],
    system_prompt="You are a helpful assistant",
)

detailed_agent = create_agent(
    model=model,
    tools=[detailed_calculator],
    system_prompt="You are a helpful assistant",
)

safe_agent = create_agent(
    model=model,
    tools=[detailed_calculator],
    system_prompt="You are a helpful assistant",
    middleware=[handle_tool_errors],
)


# --- Run ---

if __name__ == "__main__":
    # --- 1. What the model sees ---

    # * This is the schema sent to the model. In the course video, the same
    # * data appears in the metadata tab of the LangSmith trace.
    for calculator in (real_number_calculator, detailed_calculator):
        print(f"name: {calculator.name}")
        print(f"description: {calculator.description}")
        print(f"args: {calculator.args}\n")

    # ? `parse_docstring=True` keeps only the first paragraph of each argument:
    # ? the bullet list under `operation` doesn't reach the model.

    # --- 2. Basic calculator ---

    # ? Did you see "🧮 Invoking calculator tool"? Then the model called the tool.
    result = basic_agent.invoke(
        {"messages": [{"role": "user", "content": "what is 3.1125 * 4.1234"}]}
    )
    print(result["messages"][-1].content)

    # ? With integers, the model may skip the tool and do the math itself.
    # ? Results vary from run to run and from model to model (see the Model
    # ? section).
    result = basic_agent.invoke(
        {"messages": [{"role": "user", "content": "what is 3 * 4"}]}
    )
    print(result["messages"][-1].content)

    # ? Often skipped too, although the inputs are real numbers.
    result = basic_agent.invoke(
        {"messages": [{"role": "user", "content": "what is 3.0 * 4.0"}]}
    )
    print(result["messages"][-1].content)

    # --- 3. Detailed calculator ---

    # * The new description says to use the tool even for integers.
    result = detailed_agent.invoke(
        {"messages": [{"role": "user", "content": "what is 3.0 * 4.0"}]}
    )
    print(result["messages"][-1].content)

    result = detailed_agent.invoke(
        {"messages": [{"role": "user", "content": "what is 3 * 4"}]}
    )
    print(result["messages"][-1].content)

    # --- 4. Tool errors (current docs) ---

    # ? Without the middleware, this would raise ValueError and stop the run.
    # // detailed_agent.invoke({"messages": [{"role": "user", "content": "what is 5 / 0"}]})
    result = safe_agent.invoke(
        {"messages": [{"role": "user", "content": "what is 5 / 0"}]}
    )
    for msg in result["messages"]:
        msg.pretty_print()

    # TODO: Create a tool of your own and try it here.
    # // @tool
    # // def your_tool(a: float, b: float) -> float:
    # //     """Perform your favorite operation.
    # //
    # //     Args:
    # //         a (float): operator a description
    # //         b (float): operator b description
    # //
    # //     Returns:
    # //         float: description
    # //     """
    # //     ...
    # //
    # // my_agent = create_agent(model=model, tools=[your_tool], system_prompt="You are a helpful assistant")
    # // result = my_agent.invoke({"messages": [{"role": "user", "content": "Your question here"}]})
    # // print(result["messages"][-1].content)
