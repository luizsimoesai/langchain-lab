# Adapted from langchain-ai/lca-langchainV1-essentials (python/L5_tools_with_mcp.ipynb), MIT License.
"""Lesson 5 - Tools with MCP: give the agent tools that live in another program.

Connects to an MCP server that knows about time zones, loads its tools and
gives them to an agent, which then answers what time it is in San Francisco.
The code uses `MCPAdapter`, from the current docs. The course's version, with
`MultiServerMCPClient`, is kept as a comment at the end.

Key ideas:
- MCP (Model Context Protocol) is an open standard that connects applications
  to external tools and data. Any MCP client can use any MCP server.
- For the model nothing changes: it still sees a name, a description and an
  argument schema. The difference is that they come from the MCP server.
- The tool also runs on the MCP server. The agent's tool node only sends the
  request and receives the result, as a ToolMessage.
- The code is async (`await`, `ainvoke`) because it communicates with another
  program. MCP tools don't support the sync `invoke`.

Run with `uv run python 05_tools_with_mcp.py`. Needs `OPENROUTER_API_KEY` in
`.env` and `uvx` (it comes with uv), which downloads and starts the server.
"""

import asyncio

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model

# ! `langchain.mcp` is in beta (it prints a LangChainBetaWarning) and may change.
from langchain.mcp import MCPAdapter

load_dotenv()

# --- Model ---

model = init_chat_model("openrouter:openai/gpt-6-luna", temperature=0)
# // model = init_chat_model("openrouter:anthropic/claude-haiku-5.5", temperature=0)
# // model = init_chat_model("ollama:qwen3.5:4b", temperature=0, reasoning=False)  # local, no key


# --- MCP server ---

# * A server with a "command" is started as a local program, and the two sides
# * talk through standard input and output (stdio). A remote server has a
# * "url" instead.
# ! A local MCP server runs code on your computer with your permissions. Only
# ! use servers you trust, and pin the version.
MCP_CONFIG = {
    "mcpServers": {
        "time": {
            "command": "uvx",
            # The course pins 2026.10.10, which only speaks the older MCP
            # protocol. This version speaks the current one.
            "args": ["mcp-server-time==2026.12.18"],
        }
    }
}


# --- Run ---


# `await` only works inside an async function, so this lesson needs a main().
async def main() -> None:
    """Load the MCP tools, create the agent and ask for the time."""
    # --- 1. Load the tools from the server ---

    # * `async with` keeps one connection open for all the calls inside it, and
    # * closes it at the end.
    async with MCPAdapter(MCP_CONFIG) as adapter:
        mcp_tools = await adapter.list_tools()

        # ? Same information as in lesson 4, but we didn't write any of it.
        print(f"Loaded {len(mcp_tools)} MCP tools\n")
        for mcp_tool in mcp_tools:
            print(f"name: {mcp_tool.name}")
            print(f"description: {mcp_tool.description}")
            print(f"args: {mcp_tool.args}\n")

        # --- 2. Use them in an agent ---

        # * MCP tools go in `tools`, like any other tool. You can mix both.
        agent_with_mcp = create_agent(
            model=model,
            tools=mcp_tools,
            system_prompt="You are a helpful assistant",
        )

        # ? Look at the tool call: the model turns "SF" into the time zone
        # ? "America/Los_Angeles".
        result = await agent_with_mcp.ainvoke(
            {
                "messages": [
                    {"role": "user", "content": "What's the time in SF right now?"}
                ]
            }
        )
        for msg in result["messages"]:
            msg.pretty_print()

        # TODO: Ask something that needs another tool, like `convert_time`.
        # // result = await agent_with_mcp.ainvoke(
        # //     {"messages": [{"role": "user", "content": "When it's 9:00 in SF, what time is it in Tokyo?"}]}
        # // )
        # // print(result["messages"][-1].content)


if __name__ == "__main__":
    asyncio.run(main())


# --- Course version (older) ---

# The course uses the separate `langchain-mcp-adapters` package, which
# `langchain.mcp` replaces. The main differences: `MultiServerMCPClient` became
# `MCPAdapter`, `get_tools()` became `list_tools()`, and "transport" is no
# longer written, because it is inferred from "command" or "url".
# ! You can't install both in the same environment: the old package needs
# ! `mcp<2` and the new one needs `mcp>=2`.
# // from langchain_mcp_adapters.client import MultiServerMCPClient
# //
# // mcp_client = MultiServerMCPClient(
# //     {
# //         "time": {
# //             "transport": "stdio",
# //             "command": "uvx",
# //             "args": ["--with", "mcp<2", "mcp-server-time==2026.10.10"],
# //         }
# //     }
# // )
# // mcp_tools = await mcp_client.get_tools()
