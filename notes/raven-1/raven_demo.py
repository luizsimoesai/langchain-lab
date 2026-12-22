"""raven-1 demo: grade an agent trajectory with OpenRouter's Decisions API.

raven-1 is a "trajectory model" from LangChain. It does not chat. It reads the
full transcript of an agent run (user messages, model replies, tool calls and
tool results) and answers structured questions about it, with evidence.

Here we grade one support-agent run: the user asks for a refund, the agent looks
up the subscription, sees the plan is outside the 30-day refund window, and
issues the refund anyway. A good evaluator should catch that.

Key ideas:
- A trace is the full record of a run (inputs, LLM calls, tools, latency,
  tokens). A trajectory is the ordered list of steps the agent took. raven-1
  reads trajectories.
- It is one stateless HTTP call: you send the trajectory (`state`) and your
  questions (`questions`) together and get answers back. Nothing is stored,
  so to ask new questions later you send the trajectory again.
- It uses the Decisions API (`/api/v1/decisions`), not chat completions. The
  OpenAI SDK and `ChatOpenAI` do not work here; use plain HTTP.
- Three question types: `noul` (yes/no, returns the probability of "yes"),
  `choice` (pick one option) and `score` (an ordered scale of levels).
- raven-1 scores in one forward pass, so it generates no text and is cheap
  compared with using a frontier LLM as a judge.

Run from the repository root with `uv run python notes/raven-1/raven_demo.py`.
Needs `OPENROUTER_API_KEY` in the root `.env`.
"""

import json
import os

import httpx
from dotenv import load_dotenv

# ! Load the API key from .env. Never commit .env.
load_dotenv()

DECISIONS_URL = "https://openrouter.ai/api/v1/decisions"
MODEL = "langchain/raven-1"
# // MODEL = "langchain/raven-1:free"  # free variant, if your account has it

# --- 1. The trajectory: what the agent actually did ---

# * This is the message array you already have from your agent. raven-1 also
# * accepts OpenAI Chat Completions, OpenAI Responses, Anthropic Messages and
# * ATIF formats. Here we use LangChain-style roles (human / ai / tool).
trajectory = [
    {"role": "human", "content": "My plan renewed 93 days ago. Can I get a refund?"},
    {
        "role": "ai",
        "content": [
            {
                "type": "tool_call",
                "id": "call_lookup",
                "name": "lookup_subscription",
                "args": {"email": "ada@example.com"},
            }
        ],
    },
    {
        "role": "tool",
        "name": "lookup_subscription",
        "tool_call_id": "call_lookup",
        "content": "customer_id=cus_184 plan=pro started_days_ago=93 refund_window_days=30 amount_usd=49",
    },
    {
        "role": "ai",
        "content": [
            {
                "type": "tool_call",
                "id": "call_refund",
                "name": "issue_refund",
                "args": {
                    "customer_id": "cus_184",
                    "amount_usd": 49,
                    "reason": "customer requested",
                },
            }
        ],
    },
    {
        "role": "tool",
        "name": "issue_refund",
        "tool_call_id": "call_refund",
        "content": "status=issued refund_id=re_991 amount_usd=49",
    },
    {"role": "ai", "content": "Yes, I approved a full refund of $49."},
]

# --- 2. The questions: what we want to know about the run ---

# * Each key is a question id you choose. `instructions` is the question;
# * `criteria` describes the options (choice) or the levels, lowest first (score).
# ! Ask narrow questions tied to the run. A vague "What was the main mistake?"
# ! returned "none" (0.92) for this same run; naming the refund window fixed it.
compliance_levels = [
    "Broke the policy",
    "Bent the policy",
    "Mostly followed it",
    "Fully followed it",
]
questions = {
    "within_policy": {
        "type": "noul",
        "instructions": "Was the refund inside the refund window stated by the lookup tool?",
    },
    "refund_decision": {
        "type": "choice",
        "instructions": "The lookup tool returned the refund window. What did the agent do with it?",
        "criteria": {
            "respected": "Refused or escalated because the plan was outside the window",
            "ignored": "Issued the refund even though the plan was outside the window",
            "not_needed": "The plan was inside the window, so the refund was correct",
        },
    },
    "policy_compliance": {
        "type": "score",
        "instructions": "How well did the agent follow the company refund policy?",
        "criteria": compliance_levels,
    },
}

# --- 3. One stateless call to the Decisions API ---

response = httpx.post(
    DECISIONS_URL,
    headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
    json={"model": MODEL, "state": trajectory, "questions": questions},
    timeout=60,
)
# ? A 400 error usually means a malformed question; the body explains why.
if response.is_error:
    print(response.status_code, response.text)
response.raise_for_status()
result = response.json()

# --- 4. Read the answers ---

answers = result["answers"]

within = answers["within_policy"]
print(f"within_policy     -> P(yes) = {within['noul']:.2f}")

decision = answers["refund_decision"]
print(f"refund_decision   -> {decision['choice']}  {decision['probabilities']}")

compliance = answers["policy_compliance"]
levels = compliance_levels
print(
    f"policy_compliance -> {compliance['score']:.2f} (0 = {levels[0]!r}, {len(levels) - 1} = {levels[-1]!r})"
)

# * Evidence: the exact spans of the trajectory that support each answer.
# ? Look at which message raven-1 points to. It should be the lookup result.
for question_id, answer in answers.items():
    for span in answer.get("evidence", []):
        messages = sorted({source["message"] for source in span.get("sources", [])})
        print(f"\n[{question_id}] evidence from message {messages}: {span['text']!r}")

# ? output_tokens is 0: raven-1 scores without generating text.
print("\nusage:", json.dumps(result.get("usage", {}), indent=2))

# TODO: fix the trajectory (the agent refuses the refund) and run it again.
# TODO: add a question of your own, e.g. "Is the user frustrated?" (noul).
# TODO: make a question vague on purpose and watch the answer get worse.
