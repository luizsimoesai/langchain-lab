# Adapted from langchain-ai/lca-langchainV1-essentials (python_local/L2_messages.ipynb), MIT License.
"""Lesson 2 - Messages: how information flows between the parts of an agent.

Shows the message types (system, human, AI and tool), the formats you can use
to write them (message objects, dictionaries and strings), and what a message
carries besides its text, such as token usage and the name of the model.

Key ideas:
- Messages are how the parts of an agent share information. There are four
  types: SystemMessage (how the agent behaves), HumanMessage (the request),
  AIMessage (anything the model produces, including tool calls) and
  ToolMessage (the result of a tool call).
- Messages are not passed from node to node. They are stored in the agent's
  state, a shared history: each model call sees everything so far, and the
  result holds the whole conversation, with the answer as the last message.
- The system prompt is the most important message. Make it clear, specific
  and complete, and measure changes to it with evaluations (LangSmith).
- Messages have the same format for every provider, so you can change the
  model without changing your code.

Run with `uv run python 02_messages.py`. Needs `OPENROUTER_API_KEY` in `.env`.
"""

from pprint import pprint

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain.messages import HumanMessage
from langchain.tools import tool

load_dotenv()

# --- Model ---

model = init_chat_model("openrouter:anthropic/claude-haiku-5.5", temperature=0)
# // model = init_chat_model("ollama:qwen3.5:4b", temperature=0, reasoning=False)  # local, no key


# --- Tools ---


# * When the agent calls a tool, the tool's return value comes back to the
# * model as a ToolMessage.
@tool
def check_haiku_lines(text: str) -> str:
    """Check if the given haiku text has exactly 3 lines.

    Returns an error message if it does not.
    """
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    print(f"checking haiku, it has {len(lines)} lines:\n{text}\n")

    if len(lines) != 3:
        return f"Incorrect! This haiku has {len(lines)} lines. A haiku must have exactly 3 lines."
    return "Correct, this haiku has 3 lines."


# --- Agents ---

# * The system prompt becomes a SystemMessage. It defines how the agent behaves.
comedian = create_agent(model=model, system_prompt="You are a full-stack comedian")

poet = create_agent(model=model, system_prompt="You are a terse sports poet.")

haiku_poet = create_agent(
    model=model,
    tools=[check_haiku_lines],
    system_prompt="You are a sports poet who only writes Haiku. You always check your work.",
)


# --- Run ---

if __name__ == "__main__":
    # --- 1. Human and AI messages ---

    result = comedian.invoke({"messages": [HumanMessage("Hello, how are you?")]})

    # * The result holds the whole conversation, not only the answer.
    # * The last message is the model's answer, an AIMessage.
    print(result["messages"][-1].content)
    print(type(result["messages"][-1]))
    for msg in result["messages"]:
        print(f"{msg.type}: {msg.content}\n")

    # --- 2. Other formats: dictionaries and strings ---

    # * A dictionary with "role" and "content" is turned into a message object.
    # * Roles: "system" (SystemMessage), "user" (HumanMessage) and
    # * "assistant" (AIMessage).
    result = poet.invoke(
        {"messages": [{"role": "user", "content": "Write a haiku about sprinters"}]}
    )
    print(result["messages"][-1].content)

    # * A plain string is read as a user message (a HumanMessage).
    # ! It works, but the agent's input type expects a list of messages or
    # ! dictionaries, so mypy flags it. Prefer the list in real code.
    result = poet.invoke({"messages": "Tell me about baseball"})  # type: ignore[call-overload]
    print(result["messages"][-1].content)

    # --- 3. Tool messages ---

    result = haiku_poet.invoke(
        {"messages": [{"role": "user", "content": "Please write me a poem"}]}
    )

    # ? How many messages? Usually 4: human -> AI (tool call) -> tool -> AI (answer).
    print(len(result["messages"]))
    for msg in result["messages"]:
        msg.pretty_print()

    # --- 4. What else a message carries ---

    last = result["messages"][-1]
    print(repr(last))  # every field of the message
    pprint(last.usage_metadata)  # tokens in and out, the same for every provider
    pprint(last.response_metadata)  # provider details: model name, finish reason...

    # TODO: Try your own system prompt and question, then look at the messages.
    # // my_agent = create_agent(model=model, tools=[check_haiku_lines], system_prompt="Your SYSTEM prompt here")
    # // result = my_agent.invoke({"messages": [{"role": "user", "content": "Write a haiku about the moon."}]})
    # // for msg in result["messages"]:
    # //     msg.pretty_print()
