# langchain-lab

Tutorials, course notes and experiments with [LangChain](https://python.langchain.com), [LangGraph](https://langchain-ai.github.io/langgraph/) and Deep Agents.

This repository is the companion code for my learning journey and for the content I publish about it. Everything here is written in English.

## Repository layout

| Folder | What it contains |
| --- | --- |
| [`academy/`](academy/) | Notes and exercises following external courses (for example LangChain Academy). Each course is an isolated project. |
| [`tutorials/`](tutorials/) | Original, self-contained tutorials. Each one is meant to be cloned and run on its own. |
| [`projects/`](projects/) | Complete use cases with backend, frontend, database and Docker. Each one runs with `docker compose up`. |
| [`notes/`](notes/) | Loose studies, drafts and experiments. Shares one environment at the repository root. |
| [`shared/`](shared/) | Small helpers reused across tutorials. |

## Getting started

This project uses [uv](https://docs.astral.sh/uv/) and Python 3.12+.

```bash
git clone <this-repo-url>
cd langchain-lab

cp .env.example .env     # add your API keys
uv sync                  # creates .venv for the shared environment (notes/)
```

Tutorials and academy courses are isolated. Enter the folder and sync there:

```bash
cd tutorials/<tutorial-name>
uv sync
uv run python main.py
```

Projects run with Docker:

```bash
cd projects/<project-name>
cp .env.example .env
docker compose up
```

## Creating a new uv project

Every tutorial, academy course and project backend is its own `uv` project. Create a new one with this command:

```bash
uv init --no-package --no-workspace --vcs none --author-from none <name>
```

What each option does:

| Option | Why we use it |
| --- | --- |
| `--no-package` | Creates a simple app with a `main.py`. Without it, uv creates a `src/<name>/` package layout that we do not need. |
| `--no-workspace` | Keeps the project independent. The repository root also has a `pyproject.toml`, and we do not want uv to link the two. |
| `--vcs none` | Does not create a new git repository. The folder already lives inside this one. |
| `--author-from none` | Does not add your name and email to `pyproject.toml`, so they are not published. |

After creating the project:

1. Delete `.python-version` if it says `3.12`. The one at the repository root already covers it.
2. Delete `main.py` if you are not going to use it.
3. Replace the default description (`"Add your description here"`) in `pyproject.toml` with a real one.
4. Add dependencies with `uv add <package>`, not `pip install`. This keeps them in `pyproject.toml` and `uv.lock`.
5. Commit `pyproject.toml` and `uv.lock`. Never commit `.venv/`.

Tips to keep environments separate:

- Do not activate virtual environments by hand. Run code with `uv run`, which always uses the `.venv` of the nearest project.
- If uv warns that `VIRTUAL_ENV` does not match the project environment, run `deactivate` first.
- In Jupyter or VS Code, pick the kernel from the project's own `.venv/bin/python`.

## Conventions

- **Language:** all code, comments, docs and commit messages are in English.
- **Naming:** lowercase folder names with hyphens. Tutorials and projects are numbered in publishing order (`01-first-agent`).
- **Environments:** one `.venv` per tutorial, per academy course and per project backend (`projects/*/backend`). `notes/` uses the root environment. See [Creating a new uv project](#creating-a-new-uv-project).
- **Secrets:** keep keys in `.env` (ignored by git). Update `.env.example` when a new variable is needed.
- **Style:** `uv run ruff check .` and `uv run ruff format .` from the repository root.

## Credits and licensing

Original work in this repository is released under the [MIT License](LICENSE). Material in `academy/` is derived from third-party courses; each course folder links to its source and keeps the original license.
