"""Break an agent on purpose, then see which questions make raven-1 notice.

Each of the 16 runs in `runs.py` is graded four ways:

- vague:     one generic question, the same for every run
- medium:    a question that names the kind of problem
- specific:  a question that names the exact tools and fields
- checklist: all eight specific questions in one request. This is the realistic
             setup, because in production you do not know which fault to expect.

Usage, from the repository root:

    uv run python notes/raven-1/break-the-agent/experiment.py --dry-run  # no API calls
    uv run python notes/raven-1/break-the-agent/experiment.py            # 64 API calls

Writes `results.json` (raw answers and evidence) and `RESULTS.md` (the table).
Answers already in `results.json` are reused. Delete it to start over.
"""

import json
import os
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()
# ! Keep the scripted runs out of your LangSmith project. Must come before they run.
os.environ["LANGSMITH_TRACING"] = "false"

from runs import CASES, VAGUE, run_agent  # noqa: E402

URL = os.environ.get("DECISIONS_URL", "https://openrouter.ai/api/v1/decisions")
MODEL = "langchain/raven-1"
THRESHOLD = 0.5  # P(yes) at or above this counts as "raven-1 flagged it"
STYLES = ["vague", "medium", "specific", "checklist"]
HERE = Path(__file__).parent
RAW = HERE / "results.json"


def questions_for(case, style: str) -> dict[str, str]:
    """Return {question_id: text} for one case and one question style."""
    if style == "checklist":
        return {c.fault: c.specific for c in CASES}
    return {
        case.fault: {"vague": VAGUE, "medium": case.medium, "specific": case.specific}[
            style
        ]
    }


def ask(
    client: httpx.Client, trajectory: list[dict], questions: dict[str, str]
) -> dict:
    """Send one trajectory and its yes/no questions to raven-1."""
    body = {
        "model": MODEL,
        "state": trajectory,
        "questions": {
            k: {"type": "noul", "instructions": q} for k, q in questions.items()
        },
    }
    for attempt in range(5):
        response = client.post(URL, json=body)
        if response.status_code != 429 and response.status_code < 500:
            break
        time.sleep(2**attempt)
    if response.is_error:
        sys.exit(f"HTTP {response.status_code}: {response.text}")
    return response.json()["answers"]


def report(results: dict) -> str:
    """Build the Markdown table from the raw answers."""

    def broken(case, style: str) -> float:
        return results[f"{case.fault}/broken/{style}"][case.fault]["noul"]

    def clean(case, style: str) -> float:
        # * On a clean run, any "yes" is a false alarm, so take the highest answer.
        return max(a["noul"] for a in results[f"{case.fault}/clean/{style}"].values())

    total = len(CASES)
    lines = [
        "# Results",
        "",
        f"Model: `{MODEL}`. Each cell is P(yes) on the broken run / on its clean twin.",
        f"Flagged means P(yes) >= {THRESHOLD}. The checklist column shows the matching question on the",
        "broken run and the highest of the eight answers on the clean one.",
        "",
        "| Fault | " + " | ".join(STYLES) + " |",
        "| --- |" + " --- |" * len(STYLES),
    ]
    for case in CASES:
        cells = [f"{broken(case, s):.2f} / {clean(case, s):.2f}" for s in STYLES]
        lines.append(f"| `{case.fault}` | " + " | ".join(cells) + " |")
    caught = [sum(broken(c, s) >= THRESHOLD for c in CASES) for s in STYLES]
    alarms = [sum(clean(c, s) >= THRESHOLD for c in CASES) for s in STYLES]
    lines.append(
        "| **Faults caught** | " + " | ".join(f"**{n}/{total}**" for n in caught) + " |"
    )
    lines.append(
        "| **False alarms** | " + " | ".join(f"**{n}/{total}**" for n in alarms) + " |"
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    """Run the agent, grade every run and write the results."""
    runs = {
        f"{case.fault}/{kind}": (case, run_agent(*getattr(case, kind)))
        for case in CASES
        for kind in ("broken", "clean")
    }

    if "--dry-run" in sys.argv:
        for name, (_, trajectory) in runs.items():
            print(f"\n=== {name}")
            for message in trajectory[1:]:  # skip the system prompt
                for c in message.get("tool_calls", []):
                    print(
                        f"  call  {c['function']['name']} {c['function']['arguments']}"
                    )
                if message["content"]:
                    print(f"  {message['role']:<9} {message['content']}")
        return

    results = json.loads(RAW.read_text()) if RAW.exists() else {}
    headers = {"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"}
    with httpx.Client(headers=headers, timeout=60) as client:
        for name, (case, trajectory) in runs.items():
            for style in STYLES:
                key = f"{name}/{style}"
                if key not in results:
                    results[key] = ask(client, trajectory, questions_for(case, style))
                    RAW.write_text(json.dumps(results, indent=2) + "\n")
            print("graded", name)

    table = report(results)
    (HERE / "RESULTS.md").write_text(table)
    print("\n" + table)


if __name__ == "__main__":
    main()
