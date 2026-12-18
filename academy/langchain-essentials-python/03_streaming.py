# Adapted from langchain-ai/lca-langchainV1-essentials (python_local/L3_streaming.ipynb), MIT License.
"""Lesson 3 - Streaming: show the agent's output as soon as it is ready.

Runs the same comedian agent with `invoke` (no streaming) and with the two
most common stream modes, `values` and `messages`. Then a weather tool sends
its own progress updates with the `custom` mode, mixed with `values`.
Each example is shown twice, in the course's format (v1) and in the format of
the current docs (v2), to follow how streaming is changing in the library. The
last section streams the model's tokens and the tool events in one loop.

Key ideas:
- Streaming reduces latency: the user sees data as soon as it exists, instead
  of waiting for the final result. This matters in chatbots and other
  interactive apps.
- `invoke` returns everything at once, at the end.
- `values` streams the full state after each step of the agent loop: after
  the model call, after the tool call, and so on.
- `messages` streams the model's output token by token, the lowest latency
  possible. It is what you see in ChatGPT or Claude.
- `custom` streams any data you choose, for example progress updates from
  inside a tool, through a stream writer.
- You can stream several modes at once. Then each chunk says which mode it
  came from.
- Output formats: v1 (the course, still the default) gives plain data or
  `(mode, data)` tuples. v2 (current docs) always gives a dict with `type`,
  `ns` and `data`. v3 (`stream_events`) was an experiment, now deprecated.

Run with `uv run python 03_streaming.py`. Needs `OPENROUTER_API_KEY` in `.env`.
"""

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain.messages import AIMessageChunk
from langchain.tools import ToolRuntime, tool

load_dotenv()

# --- Model ---

model = init_chat_model("openrouter:anthropic/claude-haiku-5.5", temperature=0)
# // model = init_chat_model("ollama:qwen3.5:4b", temperature=0, reasoning=False)  # local, no key


# --- Tools ---


# * A stream writer sends data out right away in the "custom" stream mode,
# * before the tool returns.
# Two ways to get the same writer, both current:
# - `get_stream_writer()` from langgraph.config, as in the course and the
#   docs' example. It gives only the writer.
# - `runtime.stream_writer`, from the `ToolRuntime` the agent injects (used
#   here). The same runtime also gives the tool the state, context and store.
#   The model doesn't see the `runtime` parameter, only `city`.
# ! With either way, the tool only works when an agent calls it: outside an
# ! agent run there is no writer (or runtime) to give it, so it fails.
@tool
def get_weather(city: str, runtime: ToolRuntime) -> str:
    """Get weather for a given city."""
    # // writer = get_stream_writer()  # course version
    writer = runtime.stream_writer
    writer(f"Looking up data for city: {city}")
    writer(f"Acquired data for city: {city}")
    return f"It's always sunny in {city}!"


# --- Agents ---

comedian = create_agent(model=model, system_prompt="You are a full-stack comedian")

weather_agent = create_agent(model=model, tools=[get_weather])


# --- Run ---

if __name__ == "__main__":
    # --- 1. No streaming (invoke) ---

    # ? Notice the wait: the joke appears all at once, only at the end.
    result = comedian.invoke(
        {"messages": [{"role": "user", "content": "Tell me a joke"}]}
    )
    print(result["messages"][-1].content)

    # --- 2. stream_mode="values" ---

    # * One chunk per step of the agent loop, each with the full state.
    # * The last message is the newest one: first the human, then the AI.

    # Course (v1, the default): each chunk is the state itself.
    for step in comedian.stream(
        {"messages": [{"role": "user", "content": "Tell me a Dad joke"}]},
        stream_mode="values",
    ):
        step["messages"][-1].pretty_print()

    # Current (v2): each chunk is a dict. "type" is the mode and "data" the state.
    # * Checking part["type"] also tells mypy what "data" holds.
    # ? "ns" (namespace) says which graph sent the chunk: () is the agent
    # ? itself, and it is filled only for subgraphs such as subagents.
    for part in comedian.stream(
        {"messages": [{"role": "user", "content": "Tell me a Dad joke"}]},
        stream_mode="values",
        version="v2",
    ):
        if part["type"] == "values":
            part["data"]["messages"][-1].pretty_print()

    # --- 3. stream_mode="messages" ---

    # * One chunk per token: the message chunk plus metadata (which node,
    # * which model...).
    # * `end=""` and `flush=True` print the tokens on one line, as they arrive.

    # Course (v1): each chunk is a (message chunk, metadata) tuple.
    # ! The v1 type hints don't know the chunk is a message, so mypy flags
    # ! `.content`. It works at run time.
    for token, _metadata in comedian.stream(
        {"messages": [{"role": "user", "content": "Write me a family friendly poem."}]},
        stream_mode="messages",
    ):
        print(token.content, end="", flush=True)  # type: ignore[union-attr]
    print()

    # Current (v2): the same tuple, inside "data". After the type check,
    # mypy knows the chunk is a message, so no warning.
    # * The docs read `token.text` (only the text) or `token.content_blocks`
    # * (text, reasoning, tool calls...) instead of `token.content`, whose
    # * shape changes from one provider to another.
    for part in comedian.stream(
        {"messages": [{"role": "user", "content": "Write me a family friendly poem."}]},
        stream_mode="messages",
        version="v2",
    ):
        if part["type"] == "messages":
            token, _metadata = part["data"]
            print(token.text, end="", flush=True)
    print()

    # --- 4. Tools can stream too: stream_mode="custom" ---

    # Course (v1): with a list of modes, each chunk is a (mode, data) tuple:
    # ("values", state) after each step, ("custom", text) from the tool.
    for chunk in weather_agent.stream(
        {"messages": [{"role": "user", "content": "What is the weather in SF?"}]},
        stream_mode=["values", "custom"],
    ):
        print(chunk)

    # ? Only the custom mode: just the two updates from the tool.
    for chunk in weather_agent.stream(
        {"messages": [{"role": "user", "content": "What is the weather in SF?"}]},
        stream_mode=["custom"],
    ):
        print(chunk)

    # Current (v2): same dict for one mode or many, so the loop doesn't
    # change when you add a mode. Check part["type"] to know the mode.
    for part in weather_agent.stream(
        {"messages": [{"role": "user", "content": "What is the weather in SF?"}]},
        stream_mode=["values", "custom"],
        version="v2",
    ):
        if part["type"] == "custom":
            print(f"custom: {part['data']}")
        elif part["type"] == "values":
            print(f"values: {len(part['data']['messages'])} messages")

    # --- 5. Tokens and tool events together (current docs, not in the course) ---

    # * The "tools" mode sends an event when each tool call starts, finishes or
    # * fails. With "messages", one loop shows everything the agent is doing.
    for part in weather_agent.stream(
        {"messages": [{"role": "user", "content": "What is the weather in SF?"}]},
        stream_mode=["messages", "tools"],
        version="v2",
    ):
        if part["type"] == "messages":
            token, _metadata = part["data"]
            # "messages" also sends each tool's ToolMessage. Keep only the
            # model's tokens.
            if isinstance(token, AIMessageChunk):
                print(token.text, end="", flush=True)
        elif part["type"] == "tools":
            event = part["data"]
            if event["event"] == "tool-started":
                print(f"[tool started: {event['tool_name']}]")
            elif event["event"] == "tool-finished":
                print("[tool finished]")
    print()

    # ! History: `stream_events(version="v3")` did this with one object per
    # ! message or tool call. It is deprecated since LangGraph 1.3 and will be
    # ! removed in 1.4. The loop above replaces it.
    # // stream = weather_agent.stream_events(
    # //     {"messages": [{"role": "user", "content": "What is the weather in SF?"}]},
    # //     version="v3",
    # // )
    # // for kind, item in stream.interleave("messages", "tool_calls"):
    # //     if kind == "messages":
    # //         for text in item.text:
    # //             print(text, end="", flush=True)
    # //     elif kind == "tool_calls":
    # //         print(f"[tool call: {item.tool_name}]")

    # TODO: Try other modes and queries. For example, keep both modes but
    # TODO: print only the custom data, in v1 and in v2.
    # // for mode, data in weather_agent.stream(
    # //     {"messages": [{"role": "user", "content": "What is the weather in SF?"}]},
    # //     stream_mode=["values", "custom"],
    # // ):
    # //     if mode == "custom":
    # //         print(data)
