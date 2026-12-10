# Quickstart: LangChain Essentials - Python

My notes and exercises for the LangChain Academy course **Quickstart: LangChain Essentials - Python**.

The original course uses Jupyter notebooks. Here I rewrite each lesson as a plain Python file, with my own notes as comments.

## Sources

- **Course:** [LangChain Essentials - Python](https://academy.langchain.com/courses/langchain-essentials-python) on LangChain Academy
- **Original code:** [langchain-ai/lca-langchainV1-essentials](https://github.com/langchain-ai/lca-langchainV1-essentials) (see the `python_local/` folder, the version that uses Ollama)

## License

- Code copied or adapted from the course repository is © 2026 LangChain, Inc., under the MIT License. The full text is in [`LICENSE-upstream`](LICENSE-upstream).
- Files that contain adapted code say so in a comment at the top, for example:

  ```python
  # Adapted from langchain-ai/lca-langchainV1-essentials (python_local/L1_fast_agent.ipynb), MIT License.
  ```

- My own notes and code are under this repository's [MIT License](../../LICENSE).

## Lessons

| # | Lesson | Topic |
| --- | --- | --- |
| 1 | Fast agent | Build a SQL agent with `create_agent` |
| 2 | Messages | How messages carry information between agent parts |
| 3 | Streaming | Show output sooner by streaming it |
| 4 | Tools | Give the model custom or prebuilt tools |
| 5 | Tools with MCP | Use MCP tools through the LangChain MCP adapter |
| 6 | Memory | Keep state between agent calls |
| 7 | Structured output | Get typed, structured answers from the agent |
| 8 | Dynamic prompts | Change the system prompt at run time with middleware |
| 9 | Human in the loop | Pause the agent and ask a human with interrupts |

## Model

I run the lessons with a local [Ollama](https://ollama.com) model, `qwen3.5:4b`, so no API key is needed.

```bash
ollama pull qwen3.5:4b   # only once
```

```python
from langchain.chat_models import init_chat_model

model = init_chat_model("ollama:qwen3.5:4b", temperature=0, reasoning=False)
```

- `reasoning=False` turns off the model's "thinking" step. Answers come much faster (about 2 s instead of 9 s in a simple tool call). Use `reasoning=True` when you want to see how the model reasons.
- A 4B model is small. If a lesson gives poor results (for example structured output or a multi-step SQL agent), try a bigger model. For example:
  - `openai:gpt-5-mini`, with an `OPENAI_API_KEY` in `.env`
  - `openrouter:openai/gpt-5-mini` (any model on [OpenRouter](https://openrouter.ai/models)), with an `OPENROUTER_API_KEY` in `.env`

## How to run

```bash
cd academy/langchain-essentials-python

cp .env.example .env     # optional with Ollama: add API keys if you need them
uv sync                  # creates a .venv for this course only
uv run python <file>.py  # run a whole file
```

To run code line by line, select the `.venv/bin/python` of this folder as the interpreter in your editor and send the selection to the interactive window.

## Notes

- Lesson 5 starts MCP servers with `uvx`, which comes with uv.
- Lesson 1 can use LangSmith Studio. Run it with `uv run langgraph dev`.
- Some lessons use the `Chinook.db` sample database. Download it from the course repository (`python_local/Chinook.db`) into this folder. The repository's `.gitignore` ignores `*.db` files, so it will not be committed.
- The course slides and transcripts are kept locally in `materials/` and are not committed, because they are not covered by the MIT License. Download them from the course page on LangChain Academy.
