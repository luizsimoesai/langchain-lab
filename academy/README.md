# academy

Notes and exercises following external courses, such as LangChain Academy.

## Rules

- One folder per course, each an isolated `uv` project (own `pyproject.toml`, `uv.lock` and `.venv`).
- Each course folder has a `README.md` with a short summary, a link to the source and the original license.
- Keep third-party material clearly separated from my own notes. Original explanations and new examples belong in [`../tutorials`](../tutorials/).

## Template

```
academy/<course-name>/
├── README.md        # summary, source link, license
├── pyproject.toml
├── uv.lock
└── module-1/ ...
```

Create a new one with:

```bash
cd academy
uv init --no-package --no-workspace --vcs none --author-from none <course-name>
```

Then follow the cleanup steps in [Creating a new uv project](../README.md#creating-a-new-uv-project).

## Studying a single course

You do not need the root environment to follow a course. Each course folder has everything it needs:

```bash
git clone <this-repo-url>
cd langchain-lab/academy/<course-name>

cp .env.example .env     # add your API keys
uv sync                  # creates a .venv for this course only
uv run python <file>.py  # run a script with the course environment
```

For notebooks, open them in VS Code and pick the kernel from the course's `.venv/bin/python`.

You do not need to install Python first. If your machine has no compatible version, uv downloads one.
